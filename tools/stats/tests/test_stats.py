"""Pure aggregation: payload shapes, hidden versions, filters, maps offsets, missing cells."""
import pytest

from tools.stats import stats

SUBS = [
    {"id": 1, "name": "botv1", "uploaded_at": "2026-10-01T00:00:00Z", "rating": None, "wins": 1, "draws": 0, "losses": 1},
    {"id": 2, "name": "ClaudeSwarm", "uploaded_at": "2026-10-02T00:00:00Z", "rating": 1700, "wins": 0, "draws": 0, "losses": 5},
    {"id": 3, "name": "v2", "uploaded_at": "2026-10-03T00:00:00Z", "rating": 1800, "wins": 3, "draws": 1, "losses": 1},
    {"id": 4, "name": "v3", "uploaded_at": "2026-10-04T00:00:00Z", "rating": 1750, "wins": 2, "draws": 0, "losses": 3},
]
TEAMS = [{"id": 178, "name": "Kaizen", "elo": 1750, "rank": 3}, {"id": 70, "name": "cheji bt", "elo": 2100, "rank": 1},
         {"id": 46, "name": "Sabotage", "elo": 1900, "rank": 2}, {"id": 9, "name": "new", "elo": 1500, "rank": None}]


def series(id_, opp, sub, ranked=1, req=None, name=None):
    return {"id": id_, "ranked": ranked, "requested_at": req or f"2026-10-0{id_ % 9 + 1}T00:00:00Z", "opp_id": opp,
            "opp_name": name or f"team{opp}", "sub_id": sub, "opp_elo": 2000, "our_elo": 1800, "our_elo_change": 3}


def games(sid, results):
    return [{"id": sid * 10 + i, "series_id": sid, "idx": i, "map": f"M{i}", "result": r} for i, r in enumerate(results)]


SERIES = [series(1, 70, 3), series(2, 70, 2), series(3, 46, 4, ranked=0), series(4, 70, 4), series(5, 46, None)]
GAMES = (games(1, ["win", "loss", "draw", "win", "win"]) + games(2, ["loss"] * 5) + games(3, ["win"] * 5)
         + games(4, ["loss", "pending", "pending", "pending", "pending"]) + games(5, ["win", "loss", "loss", "loss", "loss"]))


def test_is_hidden():
    assert stats.is_hidden("claudebot13") and stats.is_hidden("CLAUDEswarm2") and not stats.is_hidden("v38")
    assert not stats.is_hidden(None) and not stats.is_hidden("myclaude")


def test_query_parsing():
    assert stats.parse_ranked(None) is True and stats.parse_ranked("0") is False
    assert stats.parse_version("all", SUBS) is None and stats.parse_version("3", SUBS) == 3
    assert stats.parse_top(None) == 5 and stats.parse_top("0") == 0
    for bad in [lambda: stats.parse_ranked("yes"), lambda: stats.parse_version("2", SUBS),
                lambda: stats.parse_version("99", SUBS), lambda: stats.parse_version("x", SUBS),
                lambda: stats.parse_top("-1"), lambda: stats.parse_top("51")]:
        with pytest.raises(stats.BadQuery):
            bad()


def test_rating_payload_hides_claude_and_deltas():
    hist = {178: [{"date": "d", "elo": 1500}], 70: [{"date": "d", "elo": 1600}]}
    out = stats.rating_payload(178, TEAMS, hist, SUBS, top=5)
    assert out["team"] == {"id": 178, "name": "Kaizen", "elo": 1750, "rank": 3, "history": [{"date": "d", "elo": 1500}]}
    assert [o["id"] for o in out["others"]] == [70, 46]  # us and the unranked team excluded
    assert out["others"][1]["history"] == []
    assert [(v["name"], v["delta"]) for v in out["versions"]] == [("botv1", None), ("v2", None), ("v3", -50)]
    assert stats.rating_payload(178, TEAMS, hist, SUBS, top=1)["others"][0]["id"] == 70


def test_teams_and_status_payloads():
    assert [t["id"] for t in stats.teams_payload(TEAMS)] == [70, 46, 178, 9]
    st = stats.status_payload(False, None, None, {"submissions": 0, "series": 0, "games": 0}, None, 178)
    assert st["team"] == {"id": 178, "name": None, "elo": None, "rank": None}


def test_maps_payload_offsets_and_missing_cells():
    maps = [{"sub_id": 3, "map": "Zeta", "rating": 1850, "wins": 1, "draws": 0, "losses": 0},
            {"sub_id": 4, "map": "Alpha", "rating": 1700, "wins": 0, "draws": 0, "losses": 0},
            {"sub_id": 1, "map": "Alpha", "rating": 1600, "wins": 1, "draws": 0, "losses": 1},
            {"sub_id": 2, "map": "Hidden", "rating": 1700, "wins": 0, "draws": 0, "losses": 5}]
    out = stats.maps_payload(SUBS, maps)
    assert out["versions"] == [{"id": 1, "name": "botv1"}, {"id": 3, "name": "v2"}, {"id": 4, "name": "v3"}]
    assert out["maps"] == ["Alpha", "Zeta"]
    assert out["cells"]["Zeta"] == {"3": {"rating": 1850, "offset": 50, "wins": 1, "draws": 0, "losses": 0}}
    assert out["cells"]["Alpha"]["4"]["offset"] == -50
    assert out["cells"]["Alpha"]["1"]["offset"] is None  # overall rating unknown
    assert "3" not in out["cells"]["Alpha"]  # no cell where the API gave no map


def test_opponents_all_ranked_excludes_hidden_and_unranked():
    out = stats.opponents_payload(SERIES, GAMES, TEAMS, SUBS, None, True)
    # series 2 (hidden version) and 3 (unranked) dropped; 5 (no version) kept
    assert out["coverage"] == {"series": 3, "first": "2026-10-02T00:00:00Z", "last": "2026-10-06T00:00:00Z"}
    rows = {r["team_id"]: r for r in out["rows"]}
    assert (rows[70]["wins"], rows[70]["draws"], rows[70]["losses"], rows[70]["series"]) == (3, 1, 2, 2)
    assert rows[70]["win_pct"] == 50.0 and rows[70]["elo"] == 2100 and rows[70]["name"] == "cheji bt"
    assert rows[70]["last_met"] == "2026-10-05T00:00:00Z"
    assert (rows[46]["wins"], rows[46]["losses"], rows[46]["win_pct"]) == (1, 4, 20.0)
    assert [r["team_id"] for r in out["rows"]] == [70, 46]


def test_opponents_version_and_unranked_filters():
    out = stats.opponents_payload(SERIES, GAMES, TEAMS, SUBS, 4, False)
    rows = {r["team_id"]: r for r in out["rows"]}
    assert out["coverage"]["series"] == 2
    assert (rows[46]["wins"], rows[46]["losses"]) == (5, 0)
    assert (rows[70]["wins"], rows[70]["losses"], rows[70]["win_pct"]) == (0, 1, 0.0)
    assert [r["team_id"] for r in out["rows"]] == [46, 70]  # by games played
    empty = stats.opponents_payload([], [], TEAMS, SUBS, None, True)
    assert empty == {"coverage": {"series": 0, "first": None, "last": None}, "rows": []}


def test_opponents_unknown_team_and_only_pending():
    s = [series(6, 555, 3, name="ghost")]
    out = stats.opponents_payload(s, games(6, ["pending"] * 5), TEAMS, SUBS, None, True)
    assert out["rows"] == [{"team_id": 555, "name": "ghost", "elo": None, "series": 1, "wins": 0, "draws": 0,
                            "losses": 0, "win_pct": None, "last_met": s[0]["requested_at"]}]


def test_opponent_detail():
    out = stats.opponent_payload(70, SERIES, GAMES, TEAMS, SUBS, None, True)
    assert out["team"] == {"id": 70, "name": "cheji bt", "elo": 2100, "rank": 1}
    assert [s["id"] for s in out["series"]] == [4, 1]  # newest first, hidden-version series 2 left out
    assert out["series"][0]["version"] == "v3" and out["series"][0]["ranked"] is True
    assert [g["result"] for g in out["series"][0]["games"]] == ["loss"] + ["pending"] * 4
    assert stats.opponent_payload(46, SERIES, GAMES, TEAMS, SUBS, None, True)["series"][0]["version"] is None
    assert stats.opponent_payload(12345, SERIES, GAMES, TEAMS, SUBS, None, True) is None
    assert stats.opponent_payload(9, SERIES, GAMES, TEAMS, SUBS, None, True)["series"] == []
    ghost = stats.opponent_payload(555, [series(6, 555, 3, name="ghost")], [], TEAMS, SUBS, None, True)
    assert ghost["team"] == {"id": 555, "name": "ghost", "elo": None, "rank": None}
