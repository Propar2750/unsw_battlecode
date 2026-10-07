"""Pure aggregation: store rows (lists of dicts) in, JSON payloads out. No I/O, no store access.

Hidden versions (names starting with 'claude', any case) are left out of version tables, the heatmap, the
version filter and the opponent tables; they stay in the Elo curve.
"""
MAX_TOP = 50


class BadQuery(ValueError):
    """A query value the API rejects with 400."""


def is_hidden(name):
    """True for submissions named claude* (case-insensitive). Edge cases: None name -> not hidden."""
    return (name or "").lower().startswith("claude")


def visible_subs(subs):
    """Non-hidden submissions, oldest upload first. Edge cases: missing uploaded_at sorts first, ties by id;
    failed builds (status 'failed') are left out: they never played and have no ratings."""
    return sorted((s for s in subs if not is_hidden(s.get("name")) and s.get("status") != "failed"),
                  key=lambda s: (s.get("uploaded_at") or "", s["id"]))


def team_info(team, team_id, fallback_name=None):
    """{id, name, elo, rank} for a teams row. Edge cases: team None (not on the leaderboard yet) -> name
    fallback_name, elo and rank None; rank None = unranked."""
    team = team or {}
    return {"id": team_id, "name": team.get("name", fallback_name), "elo": team.get("elo"), "rank": team.get("rank")}


# --- query parsing -------------------------------------------------------------------------------------

def parse_ranked(value):
    """ranked query -> bool. '1' (default, also None/'') = ranked only, '0' = all. Anything else -> BadQuery."""
    if value in (None, "", "1"):
        return True
    if value == "0":
        return False
    raise BadQuery(f"ranked must be 0 or 1, got {value!r}")


def parse_version(value, subs):
    """version query -> None (all) or a visible submission id.

    Edge cases: None/''/'all' -> None; a non-integer, unknown or hidden (claude*) id -> BadQuery."""
    if value in (None, "", "all"):
        return None
    if not value.isdigit() or int(value) not in {s["id"] for s in visible_subs(subs)}:
        raise BadQuery(f"unknown version {value!r}")
    return int(value)


def parse_top(value):
    """top query -> int in 0..MAX_TOP, default 5. Anything else -> BadQuery."""
    if value in (None, ""):
        return 5
    if not value.isdigit() or int(value) > MAX_TOP:
        raise BadQuery(f"top must be an integer 0..{MAX_TOP}, got {value!r}")
    return int(value)


# --- payloads ------------------------------------------------------------------------------------------

def status_payload(syncing, last_sync, last_error, counts, team, team_id):
    """GET /api/status. Edge cases: before the first leaderboard sync the team has null name/elo/rank."""
    return {"syncing": syncing, "last_sync": last_sync, "last_error": last_error, "counts": counts,
            "team": team_info(team, team_id)}


def top_ids(teams, team_id, top):
    """Ids of the `top` best-ranked teams, excluding us. Edge cases: unranked teams never count; fewer
    ranked teams than `top` -> all of them."""
    ranked = sorted((t for t in teams if t.get("rank") is not None and t["id"] != team_id), key=lambda t: t["rank"])
    return [t["id"] for t in ranked[:top]]


def version_rows(subs):
    """Visible versions oldest first with delta = rating - previous shown version's rating.

    Edge cases: first version delta None; delta None when either rating is None (old or failed builds)."""
    rows, prev = [], None
    for s in visible_subs(subs):
        delta = None if prev is None or prev.get("rating") is None or s.get("rating") is None \
            else s["rating"] - prev["rating"]
        rows.append({k: s.get(k) for k in ("id", "name", "uploaded_at", "rating", "wins", "draws", "losses")}
                    | {"delta": delta})
        prev = s
    return rows


def rating_payload(team_id, teams, histories, subs, top):
    """GET /api/rating: our Elo curve, the top teams' curves and the version table.

    teams: all teams rows; histories: {team_id: [{date, elo}]} covering us and top_ids(...).
    Edge cases: hidden versions are not in `versions` (their effect stays in the curve); a team missing
    from histories gets []."""
    by_id = {t["id"]: t for t in teams}
    others = [team_info(by_id[i], i) | {"history": histories.get(i, [])} for i in top_ids(teams, team_id, top)]
    return {"team": team_info(by_id.get(team_id), team_id) | {"history": histories.get(team_id, [])},
            "others": others, "versions": version_rows(subs)}


def teams_payload(teams):
    """GET /api/teams: [{id, name, elo, rank}] ranked first by rank, then unranked by Elo."""
    order = sorted(teams, key=lambda t: (t.get("rank") is None, t.get("rank") or 0, -(t.get("elo") or 0), t["id"]))
    return [team_info(t, t["id"]) for t in order]


def history_payload(team, history):
    """GET /api/team/<id>/history: {id, name, history}. Caller 404s when team is None."""
    return {"id": team["id"], "name": team.get("name"), "history": history}


def maps_payload(subs, sub_maps):
    """GET /api/maps: versions oldest -> newest, maps sorted by name, cells[map][sub_id].

    Edge cases: a cell exists only where the API gave that map for that version (versions with no byMap,
    e.g. failed builds, have no cells); offset is None when the map or overall rating is None; maps only
    seen on hidden versions are left out; sub_id keys are strings (JSON)."""
    versions = visible_subs(subs)
    overall = {s["id"]: s.get("rating") for s in versions}
    cells = {}
    for m in sub_maps:
        if m["sub_id"] not in overall:
            continue
        base, rating = overall[m["sub_id"]], m.get("rating")
        cells.setdefault(m["map"], {})[str(m["sub_id"])] = {
            "rating": rating, "offset": None if rating is None or base is None else rating - base,
            "wins": m.get("wins"), "draws": m.get("draws"), "losses": m.get("losses")}
    return {"versions": [{"id": s["id"], "name": s.get("name")} for s in versions],
            "maps": sorted(cells), "cells": cells}


def filter_series(series, subs, version, ranked):
    """Series kept by the version/ranked filters.

    version None = all non-hidden: series attributed to a hidden version are dropped, series with no version
    (before the first upload) are kept. ranked True keeps ranked series only."""
    hidden = {s["id"] for s in subs if is_hidden(s.get("name"))}
    return [r for r in series
            if (not ranked or r["ranked"])
            and (r["sub_id"] == version if version is not None else r["sub_id"] not in hidden)]


def _games_by_series(games):
    """{series_id: [game rows in idx order]}."""
    out = {}
    for g in sorted(games, key=lambda g: (g["series_id"], g["idx"])):
        out.setdefault(g["series_id"], []).append(g)
    return out


def _win_pct(w, d, l):
    """wins / (w+d+l) * 100, one decimal. Edge cases: no finished games -> None."""
    n = w + d + l
    return round(w * 100 / n, 1) if n else None


def opponents_payload(series, games, teams, subs, version, ranked):
    """GET /api/opponents: coverage of the filtered series + one row per opponent.

    Counts are games, pending games excluded. Edge cases: name = current leaderboard name, else the newest
    series' name; elo None when the team is not on the leaderboard; an opponent with only pending games has
    0 counts and win_pct None; sorted by games played desc, then last met desc."""
    kept = filter_series(series, subs, version, ranked)
    by_series, by_team = _games_by_series(games), {t["id"]: t for t in teams}
    rows = {}
    for s in sorted(kept, key=lambda s: s["requested_at"] or "", reverse=True):
        r = rows.setdefault(s["opp_id"], {"team_id": s["opp_id"], "name": s["opp_name"], "series": 0, "wins": 0,
                                          "draws": 0, "losses": 0, "last_met": s["requested_at"]})
        r["series"] += 1
        for g in by_series.get(s["id"], []):
            key = {"win": "wins", "draw": "draws", "loss": "losses"}.get(g["result"])
            if key:
                r[key] += 1
    out = []
    for r in rows.values():
        t = by_team.get(r["team_id"])
        out.append({"team_id": r["team_id"], "name": t["name"] if t else r["name"], "elo": t["elo"] if t else None,
                    "series": r["series"], "wins": r["wins"], "draws": r["draws"], "losses": r["losses"],
                    "win_pct": _win_pct(r["wins"], r["draws"], r["losses"]), "last_met": r["last_met"]})
    out.sort(key=lambda r: r["last_met"] or "", reverse=True)
    out.sort(key=lambda r: r["wins"] + r["draws"] + r["losses"], reverse=True)
    dates = [s["requested_at"] for s in kept if s["requested_at"]]
    return {"coverage": {"series": len(kept), "first": min(dates, default=None), "last": max(dates, default=None)},
            "rows": out}


def opponent_payload(team_id, series, games, teams, subs, version, ranked):
    """GET /api/opponents/<team_id>: the team + its filtered series newest first, or None (404) when the team
    is neither on the leaderboard nor in any stored series.

    Edge cases: `version` in each series is the version name (None before the first upload); pending games
    are listed with result 'pending'; a known team with no series under the filters gets series []."""
    team = next((t for t in teams if t["id"] == team_id), None)
    theirs = [s for s in series if s["opp_id"] == team_id]
    if team is None and not theirs:
        return None
    newest = max(theirs, key=lambda s: s["requested_at"] or "", default=None)
    names = {s["id"]: s.get("name") for s in subs}
    by_series = _games_by_series(games)
    kept = sorted(filter_series(theirs, subs, version, ranked), key=lambda s: (s["requested_at"] or "", s["id"]),
                  reverse=True)
    return {"team": team_info(team, team_id, newest and newest["opp_name"]),
            "series": [{"id": s["id"], "requested_at": s["requested_at"], "version": names.get(s["sub_id"]),
                        "ranked": bool(s["ranked"]), "opp_elo": s["opp_elo"], "our_elo": s["our_elo"],
                        "our_elo_change": s["our_elo_change"],
                        "games": [{"id": g["id"], "map": g["map"], "result": g["result"]}
                                  for g in by_series.get(s["id"], [])]}
                       for s in kept]}
