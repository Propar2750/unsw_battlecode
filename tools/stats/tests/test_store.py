"""Store: upserts replace rows by id, reads return dicts."""
from tools.stats.store import Store


def test_submission_maps_replaced_and_meta_delete():
    s = Store(":memory:")
    sub = {"id": 1, "name": "v1", "uploaded_at": "2026-10-01T00:00:00.000Z", "rating": 1500,
           "maps": {"A": {"rating": 1400, "wins": 1, "draws": 0, "losses": 0}}}
    s.upsert_submissions([sub])
    s.upsert_submissions([sub | {"maps": {"B": {"rating": 1600}}}])
    assert [m["map"] for m in s.submission_maps()] == ["B"]
    s.set_meta("last_error", "x")
    assert s.get_meta("last_error") == "x"
    s.set_meta("last_error", None)
    assert s.get_meta("last_error") is None


def test_series_games_replaced_and_complete_ids():
    s = Store(":memory:")
    row = {"id": 5, "complete": 0, "requested_at": "2026-10-01"}
    s.upsert_series(row, [{"id": 50, "series_id": 5, "idx": 0, "map": "A", "result": "pending"}])
    assert s.complete_series_ids() == set()
    s.upsert_series(row | {"complete": 1}, [{"id": 51, "series_id": 5, "idx": 0, "map": "A", "result": "win"}])
    assert s.complete_series_ids() == {5}
    assert [g["id"] for g in s.games()] == [51]
    assert s.counts() == {"submissions": 0, "series": 1, "games": 1}


def test_history_and_team_order():
    s = Store(":memory:")
    s.upsert_teams([{"id": 1, "name": "a", "elo": 1500, "rank": None, "history": [{"date": "d1", "elo": 1500}]},
                    {"id": 2, "name": "b", "elo": 1900, "rank": 1, "history": []}])
    assert [t["id"] for t in s.teams()] == [2, 1]
    assert s.history([1, 2, 3]) == {1: [{"date": "d1", "elo": 1500}], 2: [], 3: []}
    assert s.team(9) is None
