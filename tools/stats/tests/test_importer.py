"""Series parsing and the ladder_replays importer."""
import json

import pytest

from tools.stats.importer import game_result, import_dir, parse_series
from tools.stats.store import Store
from tools.stats.tests.helpers import load, replays_tree


def test_parse_our_side_a_ranked():
    row, games = parse_series(load("series_a.json"))
    assert row["our_side"] == "a" and row["opp_id"] == 70 and row["opp_name"] == "cheji bt"
    assert (row["our_elo"], row["opp_elo"], row["our_elo_change"]) == (2000, 2100, 12)
    assert row["complete"] == 1 and row["ranked"] == 1 and row["sub_id"] is None
    assert [g["result"] for g in games] == ["win", "win", "loss", "draw", "win"]
    assert [g["idx"] for g in games] == [0, 1, 2, 3, 4]


def test_parse_our_side_b_unranked_has_null_elo_change():
    row, games = parse_series(load("series_b_unranked.json"))
    assert row["our_side"] == "b" and row["opp_id"] == 46 and row["opp_name"] == "Sabotage-d"
    assert (row["our_elo"], row["opp_elo"]) == (2010, 1930)
    assert row["our_elo_change"] is None and row["ranked"] == 0
    assert [g["result"] for g in games] == ["loss", "win", "loss", "loss", "loss"]


def test_parse_pending_series_incomplete():
    row, games = parse_series(load("series_pending.json"))
    assert row["complete"] == 0 and row["our_elo_change"] is None
    assert [g["result"] for g in games] == ["loss", "pending", "pending", "pending", "pending"]


def test_parse_empty_games_is_incomplete_and_foreign_series_rejected():
    doc = load("series_a.json")
    assert parse_series(doc | {"games": []})[0]["complete"] == 0
    doc["match"]["teamAId"] = 5
    with pytest.raises(ValueError):
        parse_series(doc)


def test_game_result_draw_on_unknown_winner():
    assert game_result({"status": "completed", "winner": "x"}, "a") == "draw"
    assert game_result({"status": "completed", "winner": "a"}, "b") == "loss"


def test_import_counts_and_skips_complete(tmp_path):
    root = replays_tree(tmp_path, {
        "100-v1": [("1001.json", "series_a.json"), ("3001.json", "series_pending.json"), ("9.json", "{not json")],
        "200-v2": [("2001.json", "series_b_unranked.json")],
        "_analysis": [("1001.json", "series_a.json")],
    })
    s = Store(":memory:")
    assert import_dir(s, root) == {"stored": 3, "skipped": 0, "bad": 1}
    assert s.counts()["series"] == 3 and s.counts()["games"] == 15
    # second run: complete rows are skipped, the pending one is re-stored, bad file counted again
    assert import_dir(s, root) == {"stored": 1, "skipped": 2, "bad": 1}


def test_import_never_overwrites_complete_row(tmp_path):
    s = Store(":memory:")
    row, games = parse_series(load("series_a.json"))
    s.upsert_series(row, games)
    stale = load("series_pending.json")
    stale["match"]["id"] = 1001
    root = replays_tree(tmp_path, {"x": [("other.json", json.dumps(stale))]})
    assert import_dir(s, root) == {"stored": 0, "skipped": 1, "bad": 0}
    assert s.series()[0]["complete"] == 1


def test_import_missing_dir(tmp_path):
    assert import_dir(Store(":memory:"), str(tmp_path / "nope")) == {"stored": 0, "skipped": 0, "bad": 0}
