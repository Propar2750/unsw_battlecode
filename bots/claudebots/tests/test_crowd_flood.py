"""lab/crowd's crowd-survival rules (lab/crowd/VERSION.md):

- movement.head_free_steps / pressing_risky: the survival flood blocks a tile next to a
  foreign head only when that head has few free steps (cfg.flood_risky_max_free,
  cfg.flood_contested_max_free), instead of every tile next to every head;
- movement.fallback_direction: an unlinked portal (far end never seen) ranks above a
  body and kelp when every step is fatal;
- movement.split_child_viable(exits_unseen=...): a child born out of view needs more exits.

Config names: claudebot7 has one switch per rule (crowd_calm_heads / crowd_calm_max_free /
crowd_calm_max_area, crowd_body_slack, crowd_child_exits_unseen, crowd_blind_portal_fallback);
lab/crowd used flood_risky_max_free / flood_foreign_slack. The helpers below build either.
The parent-check tests need lab/crowd's off-by-default split_parent_check (not ported to
claudebot7) and skip without it.

Skipped for bots without these rules."""
import pytest

from cb import movement

if not hasattr(movement, "pressing_risky"):
    pytest.skip("this bot has no crowd rules (lab/crowd)", allow_module_level=True)

from cb import geometry as g
from cb.budget import Budget
from cb.config import Config
from cb.dragons import OwnBody, reconstruct
from cb.movement import (BLOCKED, RISKY, SAFE, build_occupancy, fallback_direction, flood,
                         head_free_steps, pressing_risky, split_child_viable)
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import EDGE_KELP, WorldMap

W = H = 12
NEW_NAMES = hasattr(Config, "crowd_calm_heads")


def calm_cfg(max_free, **kw):
    """Config with the calm-heads filter at max_free (4 = off, claudebot6's flood)."""
    if NEW_NAMES:
        return Config(crowd_calm_heads=max_free < 4, crowd_calm_max_free=max_free, **kw)
    return Config(flood_risky_max_free=max_free, flood_contested_max_free=4, **kw)


def slack_cfg(n):
    return Config(crowd_body_slack=n) if NEW_NAMES else Config(flood_foreign_slack=n)


def I(x, y):
    return g.idx_of(x, y, W)


def line(x0, y0, n, did, mine, facing):
    """Head at (x0, y0) facing `facing`, the body trailing straight the other way."""
    dx, dy = -g.DX[facing], -g.DY[facing]
    return [Part(I((x0 + dx * i) % W, (y0 + dy * i) % H), did, mine, i == 0, facing) for i in range(n)]


def snap_of(parts, my_id, head, rnd=10):
    length = sum(1 for p in parts if p.dragon_id == my_id)
    return Snapshot(rnd, my_id, "A", length, 3, 64, g.W, head, parts,
                    g.window_indices(head, 3, W, H), [], W, H)


def occupancy(world, snap):
    dragons, vac = reconstruct(snap)
    body = OwnBody(W, H)
    body.update(snap, dragons, [], 0)
    return build_occupancy(world, snap, dragons, vac, body.vacate_table(), 0)


# ------------------------------------------------------------------ head_free_steps

def test_free_steps_of_an_open_head_are_its_three_forward_tiles():
    world = WorldMap(W, H)
    me = line(2, 2, 3, 0, True, g.E)
    enemy = line(6, 6, 3, 1, False, g.E)           # head (6,6), neck (5,6)
    o = occupancy(world, snap_of(me + enemy, 0, I(2, 2)))
    assert sorted(head_free_steps(world, o, I(6, 6))) == sorted([I(6, 5), I(7, 6), I(6, 7)])


def test_free_steps_skip_kelp_bodies_and_heads():
    world = WorldMap(W, H)
    world.set_edge(I(6, 6), g.N, EDGE_KELP)
    me = line(4, 7, 3, 0, True, g.E)               # our body on (4,7), (3,7), (2,7)
    enemy = line(6, 6, 3, 1, False, g.E)
    other = line(7, 7, 2, 2, False, g.N)           # another head at (7,7), its body (7,8)
    o = occupancy(world, snap_of(me + enemy + other, 0, I(4, 7)))
    assert head_free_steps(world, o, I(6, 6)) == [I(7, 6), I(6, 7)]
    world.set_edge(I(6, 6), g.E, EDGE_KELP)
    assert head_free_steps(world, o, I(6, 6)) == [I(6, 7)]


# ------------------------------------------------------------------ pressing_risky

def test_calm_head_is_not_pressing_a_cornered_one_is():
    world = WorldMap(W, H)
    me = line(2, 2, 3, 0, True, g.E)
    calm = line(8, 8, 3, 1, False, g.E)            # three free steps
    boxed = line(6, 3, 3, 2, False, g.E)           # head (6,3): kelp N and E, one free step S
    world.set_edge(I(6, 3), g.N, EDGE_KELP)
    world.set_edge(I(6, 3), g.E, EDGE_KELP)
    o = occupancy(world, snap_of(me + calm + boxed, 0, I(2, 2)))
    assert {I(8, 7), I(9, 8), I(8, 9), I(6, 4)} <= o.risky_tiles
    p1 = pressing_risky(world, o, 1)
    assert I(6, 4) in p1
    assert not {I(8, 7), I(9, 8), I(8, 9)} & p1
    assert pressing_risky(world, o, 3) >= {I(8, 7), I(9, 8), I(8, 9), I(6, 4)}
    assert pressing_risky(world, o, 4) is o.risky_tiles
    assert pressing_risky(world, o, 0) == set()
    # the same filter on another tile set (the contested tiles)
    assert pressing_risky(world, o, 1, {I(8, 7), I(6, 4), I(0, 0)}) == {I(6, 4)}


def test_flood_counts_the_ring_of_a_calm_head_only_when_told():
    """A corridor two tiles wide, walled by kelp; an enemy head sits in it. By default the
    flood treats the three tiles next to that head as blocked; with the calm filter
    (occ.flood_risky narrowed) they count."""
    world = WorldMap(W, H)
    me = line(2, 5, 3, 0, True, g.E)
    enemy = line(6, 8, 2, 1, False, g.S)           # head (6,8), neck (6,7)
    o = occupancy(world, snap_of(me + enemy, 0, I(2, 5)))
    full = flood(world, o, I(5, 8), 1, 10_000, 10_000)[0]
    o.flood_risky = pressing_risky(world, o, 1)
    calm = flood(world, o, I(5, 8), 1, 10_000, 10_000)[0]
    assert calm > full
    assert I(5, 8) in o.risky_tiles                # still RISKY as a first step
    from cb.movement import classify_step
    assert classify_step(world, o, I(4, 8), g.E, 1)[0] == RISKY


def test_brain_sets_the_flood_filter_from_config():
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    me = line(5, 5, 3, 0, True, g.W)
    enemy = line(8, 2, 3, 1, False, g.S)
    snap = snap_of(me + enemy, 0, I(5, 5))
    captured = {}
    real = movement.pressing_risky

    def spy(world_, occ_, max_free, tiles=None):
        captured.setdefault("calls", []).append(max_free)
        return real(world_, occ_, max_free, tiles)

    import cb.strategy as strategy_mod
    old = strategy_mod.pressing_risky
    strategy_mod.pressing_risky = spy
    try:
        Brain(calm_cfg(4), world).decide(snap, Budget(10**15, 10**15))
        assert "calls" not in captured               # 4: claudebot6's flood, no filter
        Brain(calm_cfg(1), world).decide(snap, Budget(10**15, 10**15))
        assert captured["calls"][0] == 1
        if NEW_NAMES:                                # big maps only with crowd_calm_max_area 0
            n = len(captured["calls"])
            Brain(calm_cfg(1, crowd_calm_max_area=W * H - 1), world).decide(snap, Budget(10**15, 10**15))
            assert len(captured["calls"]) == n
            Brain(calm_cfg(1, crowd_calm_max_area=0), world).decide(snap, Budget(10**15, 10**15))
            assert len(captured["calls"]) == n + 1
    finally:
        strategy_mod.pressing_risky = old


# ------------------------------------------------------------------ fallback_direction

def test_unlinked_portal_beats_body_and_kelp_but_not_an_enemy_head():
    team, heads = {I(5, 4)}, {I(5, 4), I(6, 5)}
    steps = [(BLOCKED, g.N, I(5, 4)),                # a teammate's head
             (BLOCKED, g.E, -1),                     # kelp
             (BLOCKED, g.S, I(5, 6)),                # a body
             (BLOCKED, g.W, -1)]                     # an unlinked portal
    assert fallback_direction(steps, g.E, heads, team, [g.W]) == g.W
    assert fallback_direction(steps, g.E, heads, team) == g.S          # no portal info: body > kelp
    steps[1] = (BLOCKED, g.E, I(6, 5))                                 # an enemy head
    assert fallback_direction(steps, g.E, heads, team, [g.W]) == g.E


def test_unlinked_portal_is_never_preferred_over_an_open_step():
    steps = [(BLOCKED, g.N, -1), (RISKY, g.E, I(6, 5)), (BLOCKED, g.S, -1), (BLOCKED, g.W, -1)]
    assert fallback_direction(steps, g.N, set(), set(), [g.N, g.S, g.W]) == g.E


def test_brain_all_blocked_takes_the_unlinked_portal_not_the_kelp():
    """queen_of_spades (lab/crowd vs swarm, round 125): a split child born behind a portal,
    kelp north and east, its parent's head south, the unlinked portal west. It took the
    kelp ("hit a wall"); the portal is at least not certain death."""
    from cb.world import EDGE_PORTAL
    world = WorldMap(W, H)
    head = I(5, 5)
    world.set_edge(head, g.N, EDGE_KELP)
    world.set_edge(head, g.E, EDGE_KELP)
    world.set_edge(head, g.W, EDGE_PORTAL, 7)       # the other end is never seen: unlinked
    me = [Part(head, 9, True, True, g.E), Part(I(5, 6), 9, True, False, g.N)]
    parent = [Part(I(5, 7), 3, True, True, g.N), Part(I(5, 8), 3, True, False, g.N)]
    snap = Snapshot(125, 9, "A", 2, 12, 64, g.E, head, me + parent,
                    g.window_indices(head, 3, W, H), [], W, H)
    dec = Brain(Config(), world).decide(snap, Budget(10**15, 10**15))
    assert dec.reason in ("all-blocked", "emergency-split")
    if dec.reason == "all-blocked":
        assert dec.action.dirs == [g.W]


def test_brain_all_blocked_without_the_portal_rule_is_claudebot6():
    """The same box with crowd_blind_portal_fallback off: the portal ranks with kelp,
    below a body, so our own neck (S) is taken, as claudebot6 did."""
    if not NEW_NAMES:
        pytest.skip("lab/crowd has no switch for the portal fallback")
    from cb.world import EDGE_PORTAL
    world = WorldMap(W, H)
    head = I(5, 5)
    world.set_edge(head, g.N, EDGE_KELP)
    world.set_edge(head, g.E, EDGE_KELP)
    world.set_edge(head, g.W, EDGE_PORTAL, 7)
    me = [Part(head, 9, True, True, g.E), Part(I(5, 6), 9, True, False, g.N)]
    parent = [Part(I(5, 7), 3, True, True, g.N), Part(I(5, 8), 3, True, False, g.N)]
    snap = Snapshot(125, 9, "A", 2, 12, 64, g.E, head, me + parent,
                    g.window_indices(head, 3, W, H), [], W, H)
    kw = {"fallback_avoid_neck": False} if hasattr(Config, "fallback_avoid_neck") else {}
    dec = Brain(Config(crowd_blind_portal_fallback=False, **kw), world).decide(snap, Budget(10**15, 10**15))
    assert dec.reason == "all-blocked" and dec.action.dirs == [g.S]


def test_choose_split_passes_the_unseen_exit_count():
    if not NEW_NAMES:
        pytest.skip("lab/crowd names it split_child_exits_unseen")
    import cb.split as split_mod
    world = WorldMap(W, H)
    segs, parts = own_line(8)
    snap = Snapshot(10, 0, "A", 8, 1, 64, g.E, segs[0], parts, g.window_indices(segs[0], 3, W, H), [], W, H)
    o = occupancy(world, snap)
    seen = []
    real = split_mod.split_child_viable

    def spy(*args):
        seen.append(args[-1])
        return real(*args)

    split_mod.split_child_viable = spy
    try:
        for n in (2, 0):
            split_mod.choose_split(world, o, snap, segs, Config(crowd_child_exits_unseen=n), 99, True, None)
    finally:
        split_mod.split_child_viable = real
    assert seen == [2, None]


# ------------------------------------------------------------------ split_child_viable

def own_line(n, y=5, x0=9):
    segs = [I((x0 - i) % W, y) for i in range(n)]
    parts = [Part(s, 0, True, i == 0, g.E) for i, s in enumerate(segs)]
    return segs, parts


def test_child_out_of_view_needs_more_exits():
    """Our tail (2,5) is four tiles behind the head (9,5)... out of the 7x7 window. With
    kelp north of it the child has two exits (S, W): enough for exits_unseen=2, not 3.
    In view (a coiled body) one exit is enough as before."""
    world = WorldMap(W, H)
    segs, parts = own_line(8)
    world.set_edge(segs[-1], g.N, EDGE_KELP)
    snap = Snapshot(10, 0, "A", 8, 1, 64, g.E, segs[0], parts, g.window_indices(segs[0], 3, W, H), [], W, H)
    o = occupancy(world, snap)
    assert segs[-1] not in o.visible
    assert split_child_viable(world, o, segs, 3, 4, 140, exits=1, exits_unseen=2)
    assert not split_child_viable(world, o, segs, 3, 4, 140, exits=1, exits_unseen=3)
    assert split_child_viable(world, o, segs, 3, 4, 140, exits=1)            # no unseen rule: as before
    world.set_edge(segs[-1], g.S, EDGE_KELP)                                 # one exit left (W)
    assert not split_child_viable(world, o, segs, 3, 4, 140, exits=1, exits_unseen=2)
    assert split_child_viable(world, o, segs, 3, 4, 140, exits=1)


def test_child_in_view_keeps_the_normal_exit_count():
    world = WorldMap(W, H)
    segs, parts = own_line(4, x0=6)                  # tail (3,5), in view of the head (6,5)
    world.set_edge(segs[-1], g.N, EDGE_KELP)
    world.set_edge(segs[-1], g.S, EDGE_KELP)
    snap = Snapshot(10, 0, "A", 4, 1, 64, g.E, segs[0], parts, g.window_indices(segs[0], 3, W, H), [], W, H)
    o = occupancy(world, snap)
    assert segs[-1] in o.visible
    assert split_child_viable(world, o, segs, 2, 4, 140, exits=1, exits_unseen=4)


# ------------------------------------------------------------------ foreign slack

def test_foreign_slack_delays_other_bodies_not_ours():
    """A dead-end corridor (5,5)..(10,5), kelp all round, is closed at (6,5) by an enemy
    tail that vacates at t = 1: the flood from (5,5) (entered at t = 1) passes it at
    t = 2 and counts all 6 tiles. With slack 1 the tail is still there at t = 2 and only
    (5,5) counts. Our own tail is never delayed."""
    world = WorldMap(W, H)
    for x in range(5, 11):
        world.set_edge(I(x, 5), g.N, EDGE_KELP)
        world.set_edge(I(x, 5), g.S, EDGE_KELP)
    world.set_edge(I(5, 5), g.W, EDGE_KELP)
    world.set_edge(I(10, 5), g.E, EDGE_KELP)
    from cb.movement import Occupancy
    o = Occupancy({I(6, 5): 1}, set(), set())
    open_count = flood(world, o, I(5, 5), 1, 10_000, 10_000)[0]
    o.slack = 1
    shut = flood(world, o, I(5, 5), 1, 10_000, 10_000)[0]
    assert (open_count, shut) == (6, 1)
    # our own tail on the same tile: not delayed by slack
    own = Occupancy({I(6, 5): 1}, set(), set(), {I(6, 5): 1})
    own.slack = 1
    assert flood(world, own, I(5, 5), 1, 10_000, 10_000)[0] == open_count


def test_brain_sets_the_slack_from_config():
    world = WorldMap(W, H)
    me = line(5, 5, 3, 0, True, g.W)
    snap = snap_of(me, 0, I(5, 5))
    captured = []
    import cb.strategy as strategy_mod
    real = strategy_mod.first_steps

    def spy(world_, occ_, head):
        captured.append(occ_.slack)
        return real(world_, occ_, head)

    strategy_mod.first_steps = spy
    try:
        Brain(slack_cfg(2), world).decide(snap, Budget(10**15, 10**15))
        Brain(slack_cfg(0), world).decide(snap, Budget(10**15, 10**15))
    finally:
        strategy_mod.first_steps = real
    assert captured == [2, 0]


# ------------------------------------------------------------------ parent check

def test_parent_occupancy_tables():
    """Body (5,5) head, (4,5), (3,5), (2,5), (1,5) tail; SPLIT 2. The parent keeps
    (5,5), (4,5), (3,5) as its own (vacate 3, 2, 1); the child is (1,5) head, (2,5) tail:
    its tail is gone after its first move, its head stays one step; the free
    neighbours of the child's head are where it may go."""
    if not hasattr(movement, "parent_occupancy"):
        pytest.skip("no split_parent_check (lab/crowd only)")
    from cb.movement import Occupancy, parent_occupancy
    world = WorldMap(W, H)
    segs = [I(5, 5), I(4, 5), I(3, 5), I(2, 5), I(1, 5)]
    own = {s: 5 - i for i, s in enumerate(segs)}
    o = Occupancy(dict(own), set(), set(), dict(own))
    p = parent_occupancy(world, o, segs, 2)
    assert p.own == {I(5, 5): 3, I(4, 5): 2, I(3, 5): 1}
    assert p.vacate[I(1, 5)] == 1 and I(2, 5) not in p.vacate
    assert {I(0, 5), I(1, 4), I(1, 6)} <= p.flood_risky
    assert parent_occupancy(world, o, segs, 4) is None and parent_occupancy(world, o, segs, 1) is None


def test_parent_check_refuses_a_split_in_a_pocket_that_only_holds_the_parent():
    """Our dragon (length 6) is coiled in a kelp box of 4 x 3 = 12 tiles; its step east
    (5,4) is taken as survivable (parent_safe). claudebot6's rule splits off a child of
    2 there; after the split the parent (length 4) would share the box with the child
    and the check (movement.parent_occupancy + trap_rank) refuses."""
    if not hasattr(movement, "parent_occupancy"):
        pytest.skip("no split_parent_check (lab/crowd only)")
    from cb.split import choose_split
    world = WorldMap(W, H)
    for x in range(3, 7):
        world.set_edge(I(x, 3), g.N, EDGE_KELP)
        world.set_edge(I(x, 5), g.S, EDGE_KELP)
    for y in range(3, 6):
        world.set_edge(I(3, y), g.W, EDGE_KELP)
        world.set_edge(I(6, y), g.E, EDGE_KELP)
    world.last_seen = [0] * (W * H)
    body = [I(4, 4), I(4, 3), I(3, 3), I(3, 4), I(3, 5), I(4, 5)]    # head (4,4) facing S, tail (4,5)
    facing = [g.S, g.S, g.E, g.N, g.N, g.W]
    parts = [Part(s, 0, True, i == 0, f) for i, (s, f) in enumerate(zip(body, facing))]
    snap = Snapshot(50, 0, "A", 6, 2, 64, g.S, body[0], parts, g.window_indices(body[0], 3, W, H), [], W, H)
    o = occupancy(world, snap)
    dests = [I(5, 4)]
    off = Config(split_child_margin=0, split_parent_check=False)
    on = Config(split_child_margin=0, split_parent_check=True)
    assert choose_split(world, o, snap, body, off, 10, True, None, dests) == 2
    assert choose_split(world, o, snap, body, on, 10, True, None, dests) == 0
    assert choose_split(world, o, snap, body, on, 10, True, None, None) == 2     # no destinations: no check
