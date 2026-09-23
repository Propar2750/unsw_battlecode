"""Symmetry inference and mirror fill (cb/symmetry.py, WorldMap's mirror storage), and the
survival flood's use of mirror-filled tiles. Skipped for bots before claudebot4."""
import random

import pytest

symmetry = pytest.importorskip("cb.symmetry")

from cb import geometry as g
from cb.config import Config
from cb.movement import Occupancy, flood
from cb.symmetry import SymmetryTracker, mirror_tables
from cb.vision import observe
from cb.world import EDGE_KELP, EDGE_OPEN, EDGE_UNKNOWN, SPAWN_NEVER, WorldMap
from tests.conftest import ROOT
from tests.fakes import Board, FakeController, MapData, make_game, parse_map

SYMS = (g.SYM_X, g.SYM_Y, g.SYM_ROT)


# ------------------------------------------------------------------ helpers

def mirror_xy(sym, x, y, w, h):
    i = g.mirror_idx(sym, y * w + x, w, h)
    return i % w, i // w


def sym_map(w, h, sym, seed=1, kelp=0.12, portals=True, never=0.1):
    """A random map symmetric under `sym` only: symmetrised kelp, a portal pair whose mirror
    is a pair with another id, spawn ranges and never-spawning tiles."""
    rng = random.Random(seed)
    m = MapData(w, h)
    for y in range(h):
        for x in range(w):
            for d in (g.E, g.S):
                if rng.random() < kelp:
                    mx, my = mirror_xy(sym, x, y, w, h)
                    m.set_edge(x, y, d, 1)
                    m.set_edge(mx, my, g.mirror_dir(sym, d), 1)
            gap = (0, 0) if rng.random() < never else (1, 30)
            m.gaps[(x, y)] = gap
    for y in range(h):          # spawn ranges symmetric too
        for x in range(w):
            m.gaps[mirror_xy(sym, x, y, w, h)] = m.gaps[(x, y)]
    if portals:
        a, b = (1, 1), (4, h // 2 - 2)
        for pid, (x, y) in ((0, a), (0, b)):
            m.set_edge(x, y, g.E, 2, pid)
        for x, y in (a, b):
            mx, my = mirror_xy(sym, x, y, w, h)
            m.set_edge(mx, my, g.mirror_dir(sym, g.E), 2, 1)
    return m


def empty_map(w, h):
    m = MapData(w, h)
    for y in range(h):
        for x in range(w):
            m.gaps[(x, y)] = (1, 30)
    return m


def look(board, world, x, y, rnd=1):
    """Serves the window around (x, y) to `world`, as the engine would at round rnd."""
    w, h = board.w, board.h
    board.dragons = {0: (0, [(x, y), (x, (y + 1) % h)])}
    return observe(FakeController(board, 0), make_game(board, rnd), world)


def sweep(board, world, rnd=1, xs=None, ys=None):
    """Looks at the whole map (or the given head columns and rows), one window per turn."""
    xs = range(0, board.w, 7) if xs is None else xs
    ys = range(0, board.h, 7) if ys is None else ys
    for y in ys:
        for x in xs:
            look(board, world, x, y, rnd)


def tracked(w, h, **kw):
    world = WorldMap(w, h)
    world.sym = SymmetryTracker(world, **kw)
    return world


def truth_edge(m, idx, d):
    return m.edge_at(idx % m.w, idx // m.w, d)[0] + 1      # map kind -> world EDGE_*


def wrong_edges(world, m):
    return [(i, d) for i in range(world.n) for d in g.DIRS
            if world.edge[i * 4 + d] != EDGE_UNKNOWN and world.edge[i * 4 + d] != truth_edge(m, i, d)]


# ------------------------------------------------------------------ tables

@pytest.mark.parametrize("w,h", [(10, 10), (11, 13), (64, 64), (25, 35)])
def test_mirror_tables_match_geometry_and_are_involutions(w, h):
    tabs = mirror_tables(w, h)
    for sym in SYMS:
        tab = tabs[sym]
        assert len(tab) == w * h
        assert all(tab[i] == g.mirror_idx(sym, i, w, h) for i in range(w * h))
        assert all(tab[tab[i]] == i for i in range(w * h))
    with pytest.raises(ValueError):
        symmetry.mirror_table(7, w, h)


# ------------------------------------------------------------------ inference

@pytest.mark.parametrize("sym", SYMS)
@pytest.mark.parametrize("w,h", [(14, 12), (15, 11)])
def test_static_inference_finds_each_symmetry_and_fills_correctly(sym, w, h):
    m = sym_map(w, h, sym, seed=sym * 7 + w)
    board = Board(m)
    world = tracked(w, h)
    sweep(board, world)
    tr = world.sym
    assert tr.candidates() == [sym]
    assert tr.resolved == sym
    assert wrong_edges(world, m) == []


def test_real_map_files_resolve_to_a_consistent_symmetry():
    for name, expect in (("default_small", g.SYM_ROT), ("trophy", g.SYM_X), ("schooltime", g.SYM_X)):
        m = parse_map(str(ROOT / "maps" / f"{name}.map"))
        board = Board(m)
        world = tracked(m.w, m.h)
        # only the left half of the map is looked at; the rest comes from the mirror
        sweep(board, world, xs=range(0, m.w // 2 + 3, 7))
        assert world.sym.resolved == expect, name
        for _ in range(200):                     # drain the backlog
            look(board, world, 0, 0)
        assert wrong_edges(world, m) == [], name
        assert sum(world.mirrored) > 0, name


def test_nothing_is_mirrored_while_more_than_one_candidate_remains():
    m = sym_map(30, 30, g.SYM_ROT, seed=3)
    board = Board(m)
    world = tracked(30, 30)
    look(board, world, 7, 7)       # no window here overlaps its mirror under any candidate
    look(board, world, 8, 7)
    look(board, world, 9, 7)
    tr = world.sym
    assert len(tr.candidates()) > 1 and tr.resolved < 0
    assert sum(world.mirrored) == 0
    unseen = [i for i in range(world.n) if world.last_seen[i] < 0]
    assert all(world.spawns[i] == 0 for i in unseen)


def test_a_map_symmetric_every_way_never_resolves_without_shared_timing():
    """big_empty/arena: all three symmetries fit the static data. With independent
    countdowns (an undeclared map) timing refutes every candidate: nothing is mirrored."""
    m = empty_map(16, 16)
    board = Board(m)
    rng = random.Random(5)
    board.countdown = {(x, y): rng.randint(2, 40) for x in range(16) for y in range(16)}
    world = tracked(16, 16)
    sweep(board, world)
    sweep(board, world, xs=range(3, 16, 7), ys=range(3, 16, 7))
    tr = world.sym
    assert tr.candidates() == list(SYMS)
    assert tr.timing_ok == [False, False, False]
    assert tr.resolved < 0 and sum(world.mirrored) == 0


def test_shared_countdowns_resolve_the_declared_symmetry_and_mirror_timing():
    """Colosseum/big_empty: static data fits every candidate; the countdowns are shared
    under the declared one (here the rotation) only."""
    w = h = 16
    m = empty_map(w, h)
    board = Board(m)
    rng = random.Random(9)
    for y in range(h):
        for x in range(w):
            mx, my = mirror_xy(g.SYM_ROT, x, y, w, h)
            if (x, y) not in board.countdown:
                board.countdown[(x, y)] = board.countdown[(mx, my)] = rng.randint(5, 60)
    world = tracked(w, h, mirror_timing=True)
    for x in (6, 7, 8):          # windows around the centre see pairs of every candidate
        look(board, world, x, 7, rnd=1)
        look(board, world, x, 8, rnd=1)
    tr = world.sym
    assert tr.timing_ok == [False, False, True]
    assert tr.resolved == g.SYM_ROT and tr.timing_confirmed
    look(board, world, 3, 3, rnd=1)          # a new corner: its mirror gets its spawn round
    far = g.idx_of(15, 15, w)
    assert world.last_seen[far] < 0 and world.mirrored[far]
    assert world.next_spawn[far] == 1 + board.countdown[(0, 0)]
    assert world.pearl[far] == 0


def test_timing_needs_enough_distinct_matches():
    """A few equal countdowns prove nothing: resolution waits for timing_matches pairs."""
    w = h = 10
    world = tracked(w, h, timing_matches=6)
    tr = world.sym
    now = 5

    def see(pairs, rnd):
        fresh = []
        for a, b, ns_a, ns_b in pairs:
            for t, ns in ((a, ns_a), (b, ns_b)):
                if world.last_seen[t] < 0:
                    fresh.append(t)
                world.last_seen[t] = rnd
                world.next_spawn[t] = ns
                world.spawns[t] = 1
                for d in g.DIRS:
                    world.set_edge(t, d, EDGE_OPEN)
        world.fresh = fresh
        tr.update(rnd, [t for p in pairs for t in p[:2]])

    rot = mirror_tables(w, h)[g.SYM_ROT]
    xt = mirror_tables(w, h)[g.SYM_X]
    yt = mirror_tables(w, h)[g.SYM_Y]
    # x and y mirrors disagree once each, rotation pairs agree
    see([(0, xt[0], 20, 21), (1, yt[1], 30, 31)], now)
    assert tr.timing_ok == [False, False, True]
    for k in range(2, 6):                         # 1 + 4 = 5 distinct rotation matches
        see([(k, rot[k], 10 + k, 10 + k)], now)
    assert len(tr.matches[g.SYM_ROT]) == 4 and tr.resolved < 0
    see([(6, rot[6], 40, 40), (7, rot[7], 41, 41)], now)
    assert len(tr.matches[g.SYM_ROT]) >= 6 and tr.resolved == g.SYM_ROT


def test_stale_or_repeated_timing_is_not_evidence():
    w = h = 10
    world = tracked(w, h, timing_matches=2)
    tr = world.sym
    rot = mirror_tables(w, h)[g.SYM_ROT]
    a, b = 11, rot[11]
    for t in (a, b):
        world.last_seen[t] = 1
        world.spawns[t] = 1
        for d in g.DIRS:
            world.set_edge(t, d, EDGE_OPEN)
    world.fresh = [a, b]
    tr.update(1, [a, b])
    world.next_spawn[a], world.next_spawn[b] = 3, 9       # b's round is stale by now = 9
    tr.update(9, [a, b])
    assert tr.timing_ok[g.SYM_ROT] and not tr.matches[g.SYM_ROT]
    world.next_spawn[a] = world.next_spawn[b] = 30
    for rnd in (10, 11, 12):                               # one pair seen three times
        tr.update(rnd, [a, b])
    assert len(tr.matches[g.SYM_ROT]) == 1 and tr.resolved < 0


def test_static_contradiction_eliminates_a_candidate():
    w = h = 10
    world = tracked(w, h)
    tr = world.sym
    xt = mirror_tables(w, h)[g.SYM_X]
    t = g.idx_of(2, 3, w)
    m = xt[t]
    for idx, kinds in ((t, (EDGE_OPEN, EDGE_KELP, EDGE_OPEN, EDGE_OPEN)),
                       (m, (EDGE_OPEN, EDGE_OPEN, EDGE_OPEN, EDGE_OPEN))):   # m's W should be kelp
        world.last_seen[idx] = 1
        world.spawns[idx] = 1
        for d in g.DIRS:
            world.set_edge(idx, d, kinds[d])
    world.fresh = [t, m]
    tr.update(1, [t, m])
    assert not tr.static_ok[g.SYM_X] and tr.static_ok[g.SYM_Y] and tr.static_ok[g.SYM_ROT]


def test_spawn_mismatch_eliminates_a_candidate():
    w = h = 10
    world = tracked(w, h)
    tr = world.sym
    yt = mirror_tables(w, h)[g.SYM_Y]
    t = g.idx_of(4, 1, w)
    for idx, sp in ((t, 1), (yt[t], SPAWN_NEVER)):
        world.last_seen[idx] = 1
        world.spawns[idx] = sp
        for d in g.DIRS:
            world.set_edge(idx, d, EDGE_OPEN)
    world.fresh = [t, yt[t]]
    tr.update(1, [])
    assert not tr.static_ok[g.SYM_Y] and tr.static_ok[g.SYM_X]


def test_brain_attaches_the_tracker_on_the_second_turn_and_keeps_first_turn_tiles():
    from cb.budget import Budget
    from cb.strategy import Brain
    m = sym_map(14, 12, g.SYM_X, seed=2)
    board = Board(m)
    world = WorldMap(14, 12)
    brain = Brain(Config(), world)
    snap = look(board, world, 5, 5)
    brain.decide(snap, Budget(10**15, 10**15))
    assert world.sym is None and len(world.fresh) == 49
    snap = look(board, world, 6, 5)
    brain.decide(snap, Budget(10**15, 10**15))
    tr = world.sym
    assert isinstance(tr, SymmetryTracker) and tr.tabs is None
    look(board, world, 7, 5)
    assert world.fresh == [] and len(tr.seen) == 49 + 7 + 7 and tr.tabs is not None


# ------------------------------------------------------------------ fill

def test_mirror_fill_kelp_spawns_and_portals_match_the_real_map():
    w, h = 14, 12
    m = sym_map(w, h, g.SYM_Y, seed=4)
    board = Board(m)
    truth = WorldMap(w, h)
    sweep(board, truth)                        # no tracker: every tile really seen
    world = tracked(w, h)
    sweep(board, world, ys=(3,))               # the top half only (plus wrap)
    look(board, world, 3, 3)
    tr = world.sym
    assert tr.resolved == g.SYM_Y
    for _ in range(40):
        look(board, world, 3, 3)
    assert tr.backlog == []
    assert wrong_edges(world, m) == []
    mirrored = [i for i in range(world.n) if world.mirrored[i]]
    assert mirrored and all(world.last_seen[i] < 0 for i in mirrored)
    for i in mirrored:
        assert world.spawns[i] == truth.spawns[i]
        assert world.nbr[i * 4:i * 4 + 4] == truth.nbr[i * 4:i * 4 + 4]
    # the portal pair's mirror is linked although its ids were never seen
    portal_slots = [s for s in world.portal_slots if world.portal_id[s] < 0]
    assert portal_slots
    for s in portal_slots:
        assert world.nbr[s] == truth.nbr[s] >= 0


def test_mirror_fill_is_incremental_and_bounded_per_turn():
    w, h = 14, 12
    m = sym_map(w, h, g.SYM_ROT, seed=6, portals=False)
    board = Board(m)
    world = tracked(w, h, fill_per_turn=10)
    sweep(board, world)
    tr = world.sym
    assert tr.resolved == g.SYM_ROT
    before = sum(world.mirrored)
    left = len(tr.backlog)
    look(board, world, 0, 0)
    assert len(tr.backlog) == max(0, left - 10)
    assert sum(world.mirrored) - before <= 10 + 49


def test_mirror_tile_keeps_real_edges_and_flags_a_disagreement():
    w = h = 10
    world = WorldMap(w, h)
    tab = mirror_tables(w, h)[g.SYM_X]
    perm = tuple(g.mirror_dir(g.SYM_X, d) for d in g.DIRS)
    src = g.idx_of(1, 1, w)
    world.last_seen[src] = 0
    world.spawns[src] = 1
    for d, k in zip(g.DIRS, (EDGE_KELP, EDGE_OPEN, EDGE_OPEN, EDGE_OPEN)):
        world.set_edge(src, d, k)
    world.set_mirror(tab, perm)
    dst = tab[src]
    assert world.mirror_tile(src, dst)
    assert world.edge[dst * 4 + g.N] == EDGE_KELP and world.dest(dst, g.N) < 0
    assert world.mirrored[dst] == 1 and world.spawns[dst] == 1
    assert not world.mirror_tile(src, src)
    other = g.idx_of(5, 5, w)
    world.last_seen[other] = 0
    for d in g.DIRS:
        world.set_edge(other, d, EDGE_OPEN)
    world.set_edge(tab[other], g.N, EDGE_KELP)    # a known edge that disagrees
    world.mirror_tile(other, tab[other])
    assert world.sym_conflict


def test_a_wrong_symmetry_is_undone_when_real_sight_contradicts_it():
    """Forced to adopt a wrong symmetry (impossible through inference), the first tile seen
    for real that disagrees with its inferred data undoes the whole fill."""
    w, h = 14, 12
    m = sym_map(w, h, g.SYM_X, seed=8)
    board = Board(m)
    world = tracked(w, h)
    look(board, world, 3, 3)
    look(board, world, 3, 4)
    tr = world.sym
    assert tr.resolved < 0
    tr._resolve(g.SYM_Y)                        # wrong on purpose
    tr.backlog = tr.seen[:]
    sweep(board, world)                         # walks over the wrongly filled tiles
    assert tr.broken
    assert sum(world.mirrored) == 0 and world.mirror_tab is None
    assert wrong_edges(world, m) == []
    look(board, world, 0, 0)                    # stays off
    assert sum(world.mirrored) == 0


def test_real_sight_of_a_mirrored_portal_records_its_id():
    w, h = 14, 12
    m = sym_map(w, h, g.SYM_X, seed=4)
    board = Board(m)
    world = tracked(w, h)
    sweep(board, world, xs=(3, 7))
    for _ in range(40):
        look(board, world, 3, 3)
    unknown_ids = [s for s in world.portal_slots if world.portal_id[s] < 0]
    assert world.sym.resolved == g.SYM_X and unknown_ids
    sweep(board, world)
    assert not world.sym.broken
    assert all(world.portal_id[s] >= 0 for s in world.portal_slots)
    assert all(world.nbr[s] >= 0 for s in world.portal_slots)


def test_brain_attaches_a_tracker_only_when_configured():
    from cb.strategy import Brain
    world = WorldMap(10, 10)
    brain = Brain(Config(), world)
    assert brain.sym_wanted and world.sym is None
    brain._attach_symmetry()
    assert isinstance(world.sym, SymmetryTracker) and not brain.sym_wanted
    plain = WorldMap(10, 10)
    assert not Brain(Config(mirror_fill=False), plain).sym_wanted


# ------------------------------------------------------------------ flood

def test_flood_expands_mirror_filled_tiles_but_not_unknown_ones():
    """seen_only: a never-seen tile is counted, not expanded; a tile whose static data is
    mirror-filled counts as seen (its edges are known)."""
    w, h = 12, 5
    world = WorldMap(w, h)
    row = [g.idx_of(x, 2, w) for x in range(w)]
    for idx in row[:3]:
        world.last_seen[idx] = 1
    occ = Occupancy({}, set(), set(), seen_only=True)
    blind = flood(world, occ, row[0], 0, 100, 400)[0]
    for idx in range(world.n):
        if world.last_seen[idx] < 0:
            world.mirrored[idx] = 1
    known = flood(world, occ, row[0], 0, 100, 400)[0]
    assert blind < known == world.n
    loose = Occupancy({}, set(), set(), seen_only=False)
    assert flood(world, loose, row[0], 0, 100, 400)[0] == known


def test_flood_sees_the_mirrored_kelp_wall():
    """A pocket whose far wall is known only from the mirror is a pocket."""
    w, h = 12, 12
    world = WorldMap(w, h)
    tab = mirror_tables(w, h)[g.SYM_X]
    perm = tuple(g.mirror_dir(g.SYM_X, d) for d in g.DIRS)
    # a 2x2 room at x 0..1, y 0..1 walled by kelp, seen for real on the right side (x 10..11)
    for y in range(2):
        for x in (10, 11):
            idx = g.idx_of(x, y, w)
            world.last_seen[idx] = 1
            world.spawns[idx] = 1
            for d in g.DIRS:
                nx, ny = (x + g.DX[d]) % w, (y + g.DY[d]) % h
                inside = nx in (10, 11) and ny in (0, 1)
                world.set_edge(idx, d, EDGE_OPEN if inside else EDGE_KELP)
    world.set_mirror(tab, perm)
    for y in range(2):
        for x in (10, 11):
            idx = g.idx_of(x, y, w)
            world.mirror_tile(idx, tab[idx])
    occ = Occupancy({}, set(), set(), seen_only=True)
    count, room, _ = flood(world, occ, g.idx_of(0, 0, w), 0, 50, 400)
    assert count == 4 and room == 4


def test_confirm_tile_edges_checks_inferred_data_against_real_sight():
    w = h = 10
    world = WorldMap(w, h)
    idx = g.idx_of(4, 4, w)
    for d, k in zip(g.DIRS, (EDGE_KELP, EDGE_OPEN, EDGE_OPEN, EDGE_OPEN)):
        world.set_edge(idx, d, k)
    world.mirrored[idx] = 1
    assert world.confirm_tile_edges(idx, (EDGE_KELP, EDGE_OPEN, EDGE_OPEN, EDGE_OPEN), (-1,) * 4)
    assert world.mirrored[idx] == 0 and not world.sym_conflict
    world.mirrored[idx] = 1
    assert not world.confirm_tile_edges(idx, (EDGE_OPEN, EDGE_OPEN, EDGE_KELP, EDGE_OPEN), (-1,) * 4)
    assert world.sym_conflict
    assert world.edge[idx * 4 + g.N] == EDGE_OPEN and world.dest(idx, g.N) == g.step(idx, g.N, w, h)
    assert world.edge[idx * 4 + g.S] == EDGE_KELP and world.dest(idx, g.S) < 0


def test_copied_spawn_round_keeps_a_due_attempt_as_a_probable_pearl():
    """The mirror had an attempt due since it was last seen: the shared countdown fired
    there too, so a pearl is probable; the new pending round replaces the old one."""
    w = h = 10
    world = tracked(w, h, mirror_timing=True)
    tr = world.sym
    tr.tabs = mirror_tables(w, h)
    tr.resolved = g.SYM_ROT
    t = g.idx_of(2, 2, w)
    m = tr.tabs[g.SYM_ROT][t]
    world.next_spawn[t] = 40
    world.next_spawn[m], world.last_seen[m] = 25, 10     # due at 25, last looked at 10
    tr._copy_spawn(t, m, 30)
    assert world.next_spawn[m] == 40 and world.pearl[m] == 1
    world.next_spawn[t] = 35                             # older than what m holds: kept
    tr._copy_spawn(t, m, 30)
    assert world.next_spawn[m] == 40
    world.spawns[m] = SPAWN_NEVER
    world.next_spawn[t] = 60
    tr._copy_spawn(t, m, 30)
    assert world.next_spawn[m] == 40


def test_without_mirror_timing_spawn_rounds_stay_unmirrored():
    w = h = 16
    board = Board(empty_map(w, h))
    rng = random.Random(9)
    for y in range(h):
        for x in range(w):
            if (x, y) not in board.countdown:
                board.countdown[(x, y)] = board.countdown[mirror_xy(g.SYM_ROT, x, y, w, h)] = rng.randint(5, 60)
    world = tracked(w, h)                       # the tracker's default: no timing mirror
    for x in (6, 7, 8):
        look(board, world, x, 7)
        look(board, world, x, 8)
    look(board, world, 3, 3)
    far = g.idx_of(15, 15, w)
    assert world.sym.resolved == g.SYM_ROT and world.mirrored[far]
    assert world.next_spawn[far] == 0
