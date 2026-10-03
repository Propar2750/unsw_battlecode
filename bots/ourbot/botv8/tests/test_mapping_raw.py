"""Map.update's raw-line path == the Tile-object path (spec docs/specs/2026-10-03-cpu-cuts.md §A).

Each turn is real PROTOCOL 3 text, read by helper.update into a real
Controller. One Map takes Map.update (raw lines), the other _update_objects
(ct.get_tiles()); every layer must match after every turn. The world is
random but consistent: kelp, portal pairs, pearls and spawn timers, our own
body, allies and enemies, a head wandering over the wrapped board.
"""
import io
import random
import sys

import pytest

import helper
from helper import Controller, Direction, Game, Team, Vision
from mapping import Map

FIELDS = ("last_seen", "pearl", "next_spawn", "spawns", "occ", "pearl_tiles", "enemy_view", "ally_heads",
          "edge", "portal_id", "nbr", "_portals", "my_id", "my_team", "complete")


def _world(rng, w, h):
    """Physical edges: ("H", x, y) is the north edge of (x, y), ("V", x, y) its west edge -> token."""
    edges = {}
    for x in range(w):
        for y in range(h):
            for kind in ("H", "V"):
                edges[kind, x, y] = "w" if rng.random() < 0.12 else "."
    keys = sorted(edges)
    for pid in range(1, 4):                       # three portal pairs
        a, b = rng.sample(keys, 2)
        edges[a] = edges[b] = str(pid)
    spawn = {(x, y): rng.choice([-1, -1, -1, rng.randrange(0, 30)]) for x in range(w) for y in range(h)}
    return edges, spawn


def _turn_text(rng, w, h, edges, spawn, rnd, hx, hy, my_id, facing, extra_parts):
    lines = [f"ROUND {rnd}", f"DIR {facing}", "LENGTH 5", "UNITS 3", "SONAR 0"]
    for r in range(7):
        for c in range(7):
            x, y = (hx - 3 + c) % w, (hy - 3 + r) % h
            pt = spawn[x, y]
            pearl = "1" if rng.random() < 0.15 else "0"
            lines.append(f"{x} {y} {pearl} {pt if pt < 0 else (pt - rnd) % 30}")
    parts = [f"A {my_id} {hx} {hy} {rng.choice('NESW')} 1"] + extra_parts   # our head: the DIR line wins
    lines.append(f"PARTS {len(parts)}")
    lines += parts
    for r in range(8):                            # horizontal: north edge of window row r (r = 7: south of row 6)
        lines.append(" ".join(edges["H", (hx - 3 + c) % w, (hy - 3 + r) % h] for c in range(7)))
    for r in range(7):                            # vertical: west edge of window column c (c = 7: east of col 6)
        lines.append(" ".join(edges["V", (hx - 3 + c) % w, (hy - 3 + r) % h] for c in range(8)))
    return "\n".join(lines) + "\n\n"


def _parts(rng, w, h, hx, hy, my_id):
    out = []
    for _ in range(rng.randrange(0, 9)):
        x, y = (hx + rng.randrange(-3, 4)) % w, (hy + rng.randrange(-3, 4)) % h
        if (x, y) == (hx, hy):
            continue
        kind = rng.random()
        team, did = ("A", my_id) if kind < 0.3 else ("A", rng.choice([0, 1, 7, 9])) if kind < 0.6 \
            else ("B", rng.choice([0, 1, 8, 12]))
        out.append(f"{team} {did} {x} {y} {rng.choice('NESW')} {rng.choice('01') if did != my_id else '0'}")
    return out


@pytest.mark.parametrize("w,h,seed,lazy", [(12, 10, 1, False), (12, 10, 2, True), (64, 64, 3, True),
                                           (7, 9, 4, False), (31, 17, 5, True)])
def test_raw_path_matches_object_path(w, h, seed, lazy, monkeypatch):
    rng = random.Random(seed)
    edges, spawn = _world(rng, w, h)
    my_id = 5
    game = Game(w, h, 64)
    ct = Controller(my_id, Team.A, Direction.NORTH, Vision([], [], [], None, game), 64)
    monkeypatch.setattr(helper, "game", game)
    monkeypatch.setattr(helper, "ct", ct)
    fast, slow = Map(w, h, lazy=lazy), Map(w, h, lazy=lazy)
    hx, hy = rng.randrange(w), rng.randrange(h)
    for rnd in range(120):
        text = _turn_text(rng, w, h, edges, spawn, rnd, hx, hy, my_id, rng.choice("NESW"),
                          _parts(rng, w, h, hx, hy, my_id))
        monkeypatch.setattr(sys, "stdin", io.StringIO(text))
        assert helper.update(ct, game)
        for mp in (fast, slow):
            if not mp.complete:
                if rnd == 0:
                    mp.build_rows(hy, 5)
                else:
                    mp.build_all()
        fast.update(ct, rnd)
        slow._update_objects(ct, rnd)
        for f in FIELDS:
            assert getattr(fast, f) == getattr(slow, f), (f, rnd)
        assert list(fast.self_view.items()) == list(slow.self_view.items()), rnd
        d = rng.randrange(4)                      # wander: 1 step, or a jump now and then
        hx, hy = (hx + (0, 1, 0, -1)[d]) % w, (hy + (-1, 0, 1, 0)[d]) % h
        if rng.random() < 0.05:
            hx, hy = rng.randrange(w), rng.randrange(h)


def test_object_without_raw_lines_takes_the_object_path():
    """The tests' FakeCt has no .vision: Map.update falls back to _update_objects (no AttributeError)."""
    from conftest import FakeCt
    m = Map(9, 9)
    ct = FakeCt(9, 9, (4, 4))
    m.update(ct, 1)
    assert m.last_seen[4 * 9 + 4] == 1
