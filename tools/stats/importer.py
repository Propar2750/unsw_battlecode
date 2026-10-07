"""Series parsing (API detail / on-disk series JSON -> store rows) and the ladder_replays importer."""
import glob
import json
import os

TEAM_ID = 178  # our team: teamId of our submissions


def game_result(game, our_side):
    """'win' / 'loss' / 'draw' / 'pending' for one entry of a series' games[].

    Edge cases: any status other than 'completed' -> 'pending'; a completed game whose winner is
    neither 'a' nor 'b' (null or anything else) -> 'draw'."""
    if game.get("status") != "completed":
        return "pending"
    winner = game.get("winner")
    if winner == our_side:
        return "win"
    if winner == ("b" if our_side == "a" else "a"):
        return "loss"
    return "draw"


def parse_series(doc, team_id=TEAM_ID):
    """(series_row, game_rows) from a series document {match, teamAName, teamBName, teamAElo, teamBElo, games}.

    Edge cases: our side is 'a' when match.teamAId == team_id, else 'b' (a series with neither id is
    rejected with ValueError); our_elo_change is None for unranked series (and None while the API has no
    value yet); complete is False when games[] is empty or any game is not completed; sub_id is left
    None (sync recomputes it). Missing keys raise KeyError/TypeError for the caller to count."""
    m = doc["match"]
    if team_id not in (m["teamAId"], m["teamBId"]):
        raise ValueError(f"series {m['id']}: team {team_id} not in it")
    side = "a" if m["teamAId"] == team_id else "b"
    opp = "B" if side == "a" else "A"
    us = side.upper()
    ranked = bool(m.get("ranked"))
    games = [{"id": g["id"], "series_id": m["id"], "idx": i, "map": g.get("mapName"),
              "result": game_result(g, side)} for i, g in enumerate(doc["games"])]
    row = {
        "id": m["id"], "ranked": int(ranked), "requested_at": m.get("requestedAt"),
        "completed_at": m.get("completedAt"), "opp_id": m[f"team{opp}Id"], "opp_name": doc.get(f"team{opp}Name"),
        "our_elo": doc.get(f"team{us}Elo"), "opp_elo": doc.get(f"team{opp}Elo"),
        "our_elo_change": m.get(f"eloChange{us}") if ranked else None, "our_side": side,
        "complete": int(bool(games) and all(g["result"] != "pending" for g in games)), "sub_id": None,
    }
    return row, games


def series_files(replays_dir):
    """Paths of <replays_dir>/*/series/*.json.

    Edge cases: folders starting with '_' (_api, _analysis) are not submission folders and are skipped;
    a missing replays_dir gives []."""
    paths = glob.glob(os.path.join(glob.escape(replays_dir), "*", "series", "*.json"))
    return sorted(p for p in paths if not os.path.basename(os.path.dirname(os.path.dirname(p))).startswith("_"))


def _file_id(path):
    """Series id from the file name, or None when the name is not an integer."""
    stem = os.path.splitext(os.path.basename(path))[0]
    return int(stem) if stem.isdigit() else None


def import_dir(store, replays_dir, team_id=TEAM_ID):
    """Store every local series file the store has no complete row for. Returns {stored, skipped, bad}.

    Edge cases: a file named after an id already stored complete is skipped without reading it; bad JSON,
    a wrong shape or a series without our team counts as bad and is skipped; an incomplete local copy
    is stored only when the store has no complete row (it never overwrites a complete one); the same
    id in two folders is stored once if the first copy was complete."""
    done = store.complete_series_ids()
    counts = {"stored": 0, "skipped": 0, "bad": 0}
    for path in series_files(replays_dir):
        if _file_id(path) in done:
            counts["skipped"] += 1
            continue
        try:
            with open(path, encoding="utf-8") as f:
                row, games = parse_series(json.load(f), team_id)
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            counts["bad"] += 1
            continue
        if row["id"] in done:
            counts["skipped"] += 1
            continue
        store.upsert_series(row, games)
        if row["complete"]:
            done.add(row["id"])
        counts["stored"] += 1
    return counts
