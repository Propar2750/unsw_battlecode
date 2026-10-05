"""Pearl timers (the ``pearlIn`` column of the 49 tile lines) for a replay.

The engine's rule, checked against 34,594 tile readings logged by a bot in a local game (engine 1.2.9):
every round starts by decrementing every spawning tile's countdown; a tile reaching 0 tries to spawn and is
reset right away (a ``pearl_countdown`` event in local replays); a dragon then reads the current value. So
with ``attempts`` = the rounds where a tile's countdown hits 0, the value read in round r is
``next attempt strictly after r, minus r``. Tiles that never spawn (``max_gap`` 0) read -1. A tile and its
mirror share one countdown (a "group").

Two sources:

- ``exact``: the replay has ``pearl_countdown`` events (local games). Attempts follow from them exactly.
- ``inferred``: ladder replays zero every ``TILE`` window and drop the countdown events, and the ladder engine
  draws other timers than a local run with the same seed (checked: tile (15,7), window 480-490, spawned in
  round 0 on the ladder). So attempts are rebuilt from what the replay does show: a pearl appearing in the
  spawn phase (``tile_change`` before the round's first ``turn_start``) on any tile of a group is an attempt.
  Windows come from the ladder's own map (API copy in ``ladder_replays/_api/maps.json``, fetched when a map is
  missing), else a local copy (``maps/``, ``arena/ladder/``), matched on size, tiles and edges.
  Gaps are filled like this:
    * gap between two seen attempts <= max: one interval (exact when gap < 2*min, else "likely");
    * gap > max: there were failed attempts (tile occupied) that left no trace. k = the fewest intervals that
      fit, spread evenly; exact when min == max, else "guess";
    * before the first seen attempt: taken as the first attempt ("likely"; the ladder's opening timers are not
      bound by the window);
    * after the last seen attempt, or a group that never spawned: no spawn was seen up to the game's last round,
      so the next attempt is put just after it (``end + 1``, kept within [min, max] of the last attempt;
      "guess"). Readings past the end of the game never reach a bot, so this is the guess that is right
      whenever no attempt was hidden by an occupied tile.
  ``quality(tile, round)`` says which case a reading came from, so the viewer can flag guessed timers.
"""

from __future__ import annotations

import bisect
import json
from pathlib import Path
from typing import Optional

from tools.replayview.model import Match, Point

ROOT = Path(__file__).resolve().parents[2]
MAP_DIRS = (ROOT / "maps", ROOT / "arena" / "ladder")
API_MAPS = ROOT / "ladder_replays" / "_api" / "maps.json"     # GET /api/v1/maps, written by fetch_api_maps
MAX_ROUNDS = 500


def _strip_windows(text: str) -> list[str]:
    out = []
    for line in text.replace("\r", "").splitlines():
        p = line.split()
        if p and p[0] == "TILE":
            out.append(f"TILE {p[1]} {p[2]}")
        elif p and p[0] in ("MAP", "EDGE", "SYMMETRY"):
            out.append(" ".join(p))
    return out


def map_candidates():
    """(label, map text) of every map we have: the ladder's current maps from the API first, then the local
    copies. The ladder edits maps in place (2026-10-05: Prisoners Dilemma, Trophy, Autarky and Slithery Fight
    have other pearl windows than maps/, Default and Schooltime another layout), so the API copy wins."""
    if API_MAPS.exists():
        for m in json.loads(API_MAPS.read_text()):
            yield f"ladder API map {m['id']} ({m['name']})", m["mapText"]
    for d in MAP_DIRS:
        for f in sorted(d.glob("*.map")):
            yield str(f.relative_to(ROOT)), f.read_text()


def fetch_api_maps() -> None:
    """Refresh ladder_replays/_api/maps.json from the API (needs BC_API_KEY, like /ladder-pull)."""
    import sys
    sys.path.insert(0, str(ROOT / ".claude" / "skills" / "ladder-pull"))
    import pull
    API_MAPS.parent.mkdir(parents=True, exist_ok=True)
    data = pull.fetch(pull.API + "/maps")
    API_MAPS.write_text(data.decode() if isinstance(data, bytes) else data)


def find_map(match: Match) -> Optional[tuple[str, str]]:
    """(label, text) of the map with the same size, symmetry, tiles and edges as the replay's map (TILE windows
    and DRAGON lines ignored: the ladder's copy of a map can start more dragons than ours, e.g. Prisoners
    Dilemma starts 10 on the ladder and 6 in maps/dilemma.map)."""
    want = _strip_windows(match.map.text)
    for label, text in map_candidates():
        if _strip_windows(text) == want:
            return label, text
    return None


def windows_from_text(text: str) -> dict[Point, tuple[int, int]]:
    out = {}
    for line in text.replace("\r", "").splitlines():
        p = line.split()
        if p and p[0] == "TILE" and len(p) >= 5:
            out[(int(p[1]), int(p[2]))] = (int(p[3]), int(p[4]))
    return out


def symmetry_groups(windows: dict[Point, tuple[int, int]], w: int, h: int, symmetry: Optional[str]) -> list[list[Point]]:
    """Tiles sharing one countdown. ``SYMMETRY xy`` is a 180-degree turn, ``x`` a left-right flip, ``y`` a
    top-bottom flip (the pairs a local engine run resets together on maps/dilemma.map: (14,0)-(17,15) on
    32x16). A tile whose mirror has another window, or no symmetry, is a group of its own."""
    def mirror(p):
        x, y = p
        if symmetry == "xy":
            return (w - 1 - x, h - 1 - y)
        if symmetry == "x":
            return (w - 1 - x, y)
        if symmetry == "y":
            return (x, h - 1 - y)
        return p
    seen, groups = set(), []
    for p in sorted(windows, key=lambda p: (p[1], p[0])):
        if windows[p][1] <= 0 or p in seen:
            continue
        q = mirror(p)
        g = [p] if q == p or windows.get(q) != windows[p] else [p, q]
        seen.update(g)
        groups.append(g)
    return groups


class PearlClock:
    """``value(tile, round)`` = the pearlIn a dragon read; ``quality(tile, round)`` = exact|likely|guess."""

    def __init__(self, windows: dict[Point, tuple[int, int]], groups: list[list[Point]],
                 attempts: dict[int, list[tuple[int, str]]], source: str):
        self.windows = windows
        self.source = source
        self.group_of: dict[Point, int] = {}
        for i, g in enumerate(groups):
            for p in g:
                self.group_of[p] = i
        self.attempts = {i: sorted(a) for i, a in attempts.items()}
        self._rounds = {i: [r for r, _ in a] for i, a in self.attempts.items()}

    def _next(self, tile: Point, rnd: int) -> Optional[tuple[int, str]]:
        g = self.group_of.get(tile)
        if g is None:
            return None
        rs = self._rounds.get(g, [])
        k = bisect.bisect_right(rs, rnd)
        return self.attempts[g][k] if k < len(rs) else (rnd + 10**6, "guess")

    def value(self, tile: Point, rnd: int) -> int:
        n = self._next(tile, rnd)
        return -1 if n is None else n[0] - rnd

    def quality(self, tile: Point, rnd: int) -> str:
        n = self._next(tile, rnd)
        return "exact" if n is None else n[1]


def exact_clock(match: Match) -> Optional[PearlClock]:
    """From ``pearl_countdown`` events, or None when the replay has none (ladder replays)."""
    events = [(-1, e) for e in match.init_events if e.type == "pearl_countdown"]
    events += [(r.round, e) for r in match.rounds for e in r.events if e.type == "pearl_countdown"]
    if not events:
        return None
    attempts: dict[Point, list[tuple[int, str]]] = {}
    for rnd, e in events:
        # init countdown c: first attempt in round c-1; a reset to v in round r: next attempt in round r+v
        at = e.countdown - 1 if rnd < 0 else rnd + e.countdown
        attempts.setdefault(e.tile, []).append((at, "exact"))
    tiles = sorted(attempts, key=lambda p: (p[1], p[0]))
    windows = windows_from_text(match.map.text)
    for t in tiles:
        windows.setdefault(t, (1, 1))
    return PearlClock(windows, [[t] for t in tiles], {i: attempts[t] for i, t in enumerate(tiles)}, "exact")


def inferred_clock(match: Match, windows: dict[Point, tuple[int, int]]) -> PearlClock:
    w, h = match.map.width, match.map.height
    groups = symmetry_groups(windows, w, h, match.map.symmetry)
    group_of = {p: i for i, g in enumerate(groups) for p in g}
    seen: dict[int, set[int]] = {i: set() for i in range(len(groups))}
    for r in match.rounds:
        for e in r.events:
            if e.type == "turn_start":
                break
            if e.type == "tile_change" and e.has_pearl and e.tile in group_of:
                seen[group_of[e.tile]].add(r.round)
    end = match.rounds[-1].round if match.rounds else 0
    attempts: dict[int, list[tuple[int, str]]] = {}
    for i, g in enumerate(groups):
        lo, hi = windows[g[0]]
        lo = max(lo, 1)
        s = sorted(seen[i])
        out: list[tuple[int, str]] = []
        if s:
            out.append((s[0], "likely"))
            for a, b in zip(s, s[1:]):
                gap = b - a
                if gap <= hi:
                    out.append((b, "exact" if gap < 2 * lo or lo == hi else "likely"))
                    continue
                k = -(-gap // hi)                       # fewest intervals that fit
                q = "exact" if lo == hi and gap % lo == 0 else "guess"
                for j in range(1, k):
                    out.append((a + round(gap * j / k), q))
                out.append((b, "likely"))
            r = s[-1]
        else:
            r = None
        # after the last seen attempt: no spawn was seen until the game ended, so the next attempt most likely
        # comes after the end (end+1, but at least min and at most max rounds later). Past max there must have
        # been attempts on an occupied tile: one every max rounds is the latest they could be.
        if r is None:
            out.append((end + 1, "guess"))
        else:
            while r <= end:
                r += min(max(end + 1 - r, lo), hi)
                out.append((r, "guess"))
        attempts[i] = out
    return PearlClock(windows, groups, attempts, "inferred")


def clock_for(match: Match) -> tuple[PearlClock, str]:
    """The best clock for this replay and a one-line note on where its timers came from."""
    c = exact_clock(match)
    if c is not None:
        return c, "pearl timers: exact (replay has countdown events)"
    found = find_map(match)
    if found is None:
        try:
            fetch_api_maps()
        except Exception as e:                      # no key / offline: say so, keep going without windows
            print(f"could not refresh ladder maps from the API: {e}")
        found = find_map(match)
    if found is None:
        # the game was played on a map version we do not have: every tile that spawned at least once is a spawn
        # tile with a window of 1..MAX_ROUNDS, every other tile never spawns. Much rougher (said in the note).
        spawned = set()
        for r in match.rounds:
            for e in r.events:
                if e.type == "turn_start":
                    break                           # spawn phase only: later pearls are dropped by deaths
                if e.type == "tile_change" and e.has_pearl:
                    spawned.add(e.tile)
        windows = {p: (1, MAX_ROUNDS) for p in spawned}
        return inferred_clock(match, windows), ("pearl timers: ROUGH - this map version is unknown (not in the "
                                                "API maps or maps/), spawn tiles taken from the pearls seen")
    label, text = found
    return inferred_clock(match, windows_from_text(text)), f"pearl timers: inferred from spawns, windows from {label}"
