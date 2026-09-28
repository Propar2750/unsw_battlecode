"""claudebot10 survival fixes (documentation/onlyhuman/claudebotproblems.md: "dragon tried to
do an invalid move, that is moving its head into own(towards it body), which killed it,
even saw one dragon who could have simply split to save himself, but didnt").

- movement.neck_directions / fallback_direction(neck_dirs=...), cfg.fallback_avoid_neck:
  when every step is fatal, our own neck ranks below kelp and every body, above only a
  teammate's head. Full BLOCKED order: enemy head, unlinked portal (not the neck), body,
  kelp, own neck, teammate head.
- split.trapped_split, cfg.trapped_split: on an "all-trapped" turn whose best pocket holds
  fewer tiles than our length (tail not reached), split so the rear leaves as the child
  (legal, viable, within split.emergency_allowed's unit reserve).

Skipped for bots without these options."""
import pytest

from cb import geometry as g
from cb.budget import Budget
from cb.config import Config
from cb.movement import BLOCKED, RISKY, SAFE, fallback_direction
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import EDGE_KELP, EDGE_PORTAL, WorldMap

needs_trapped = pytest.mark.skipif(not hasattr(Config, "trapped_split"),
                                   reason="this bot has no trapped split")
needs_neck = pytest.mark.skipif(not hasattr(Config, "fallback_avoid_neck"),
                                reason="this bot has no neck rule in the all-blocked fallback")

W = H = 12


def I(x, y):
    return g.idx_of(x, y, W)


def snap_of(parts, my_id, head, facing, length, unit_count=3, rnd=100):
    return Snapshot(rnd, my_id, "A", length, unit_count, 64, facing, head, parts,
                    g.window_indices(head, 3, W, H), [], W, H)


def seen_world():
    world = WorldMap(W, H)
    world.last_seen = [0] * (W * H)
    return world


# ------------------------------------------------------------------ fallback_direction

@needs_neck
def test_neck_is_never_taken_while_another_fatal_step_exists():
    # facing N, neck S (tile 9): a body E, kelp W
    steps = [(BLOCKED, g.N, -1), (BLOCKED, g.E, 7), (BLOCKED, g.S, 9), (BLOCKED, g.W, -1)]
    assert fallback_direction(steps, g.N, neck_dirs=[g.S]) == g.E
    # without the neck rule the neck ties with the body (E first in N, E, S, W order), and
    # a facing of E made the neck win the tie before
    only = [(BLOCKED, g.N, -1), (BLOCKED, g.E, -1), (BLOCKED, g.S, 9), (BLOCKED, g.W, -1)]
    assert fallback_direction(only, g.N) == g.S                       # claudebot9: body > kelp
    assert fallback_direction(only, g.N, neck_dirs=[g.S]) == g.N      # kelp > neck, keep facing


@needs_neck
def test_neck_is_taken_when_it_is_the_only_direction_or_the_rest_are_teammate_heads():
    steps = [(BLOCKED, g.N, 3), (BLOCKED, g.E, 7), (BLOCKED, g.S, 9), (BLOCKED, g.W, 11)]
    team = {3, 7, 11}
    assert fallback_direction(steps, g.N, head_tiles=team, team_heads=team, neck_dirs=[g.S]) == g.S


@needs_neck
def test_blocked_ranking_order():
    """enemy head > unlinked portal > body > kelp > own neck > teammate head, each against
    the next one, in either order of directions; the other two steps are teammate heads."""
    team_head, enemy_head, neck, body = 20, 21, 22, 23
    heads, team = {team_head, enemy_head}, {team_head}
    order = [("enemy head", enemy_head), ("portal", -1), ("body", body), ("kelp", -1),
             ("neck", neck), ("team head", team_head)]
    for (better, bdest), (worse, wdest) in zip(order, order[1:]):
        for d_better, d_worse in ((g.N, g.S), (g.S, g.N)):
            dest = {d_better: bdest, d_worse: wdest, g.E: team_head, g.W: team_head}
            steps = [(BLOCKED, d, dest[d]) for d in g.DIRS]
            kind = {d_better: better, d_worse: worse}
            portals = [d for d in (g.N, g.S) if kind[d] == "portal"]
            necks = [d for d in (g.N, g.S) if kind[d] == "neck"]
            got = fallback_direction(steps, g.E, heads, team, portals, necks)
            assert got == d_better, (better, worse, d_better)


@needs_neck
def test_open_steps_still_beat_every_blocked_one_and_reverse_is_last_of_the_open():
    steps = [(BLOCKED, g.N, 5), (RISKY, g.E, 6), (BLOCKED, g.S, 9), (SAFE, g.W, 7)]
    assert fallback_direction(steps, g.E, head_tiles={5}, neck_dirs=[g.W]) == g.E


# ------------------------------------------------------------------ neck_directions

@needs_neck
def test_neck_directions_by_tile_then_by_facing():
    from cb.movement import neck_directions
    steps = [(BLOCKED, g.N, -1), (BLOCKED, g.E, 7), (BLOCKED, g.S, 9), (BLOCKED, g.W, -1)]
    assert neck_directions(steps, g.N, 9) == [g.S]                 # the step onto the neck tile
    assert neck_directions(steps, g.E, 9) == [g.S]                 # tile wins over a stale facing
    # the neck is behind an unlinked portal (no step reaches its tile): the reverse of facing
    assert neck_directions(steps, g.E, 40) == [g.W]
    # the reverse leads to a known tile that is not our neck: no neck direction
    assert neck_directions(steps, g.W, 40) == []
    # neck unknown: the reverse of facing
    assert neck_directions(steps, g.W, None) == [g.E]
    assert neck_directions([], g.N, None) == []


# ------------------------------------------------------------------ Brain

def boxed_two_long(avoid_neck):
    """A 2-long dragon (no split possible), head (5,5) facing N, neck (5,6) S, kelp N and
    E, another dragon's body W: every step is fatal."""
    world = seen_world()
    head = I(5, 5)
    world.set_edge(head, g.N, EDGE_KELP)
    world.set_edge(head, g.E, EDGE_KELP)
    me = [Part(head, 4, True, True, g.N), Part(I(5, 6), 4, True, False, g.N)]
    other = [Part(I(4, 3), 2, False, True, g.N), Part(I(4, 4), 2, False, False, g.N),
             Part(I(4, 5), 2, False, False, g.N), Part(I(4, 6), 2, False, False, g.N)]
    snap = snap_of(me + other, 4, head, g.N, 2)
    return Brain(Config(fallback_avoid_neck=avoid_neck), world).decide(snap, Budget(10**15, 10**15))


@needs_neck
def test_brain_all_blocked_takes_the_body_not_the_neck():
    dec = boxed_two_long(True)
    assert dec.reason == "all-blocked" and dec.action.dirs == [g.W]
    # claudebot9's order: the neck (S) and the body (W) tie, S comes first
    dec = boxed_two_long(False)
    assert dec.reason == "all-blocked" and dec.action.dirs == [g.S]


@needs_neck
def test_brain_does_not_take_the_unlinked_portal_behind_it():
    """The head has just come out of a portal (facing E) whose other end this process has
    not linked (a fresh process: a restart). The step back crosses it into our own neck;
    kelp N and S, another dragon's body E. The body and the neck are both fatal; the neck
    is not "unknown, may be free"."""
    world = seen_world()
    head = I(5, 5)
    world.set_edge(head, g.N, EDGE_KELP)
    world.set_edge(head, g.S, EDGE_KELP)
    world.set_edge(head, g.W, EDGE_PORTAL, 7)       # other end never seen: unlinked
    me = [Part(head, 4, True, True, g.E)]           # the neck is across the portal, out of view
    other = [Part(I(6, 3), 2, False, True, g.N), Part(I(6, 4), 2, False, False, g.N),
             Part(I(6, 5), 2, False, False, g.N), Part(I(6, 6), 2, False, False, g.N)]
    snap = snap_of(me + other, 4, head, g.E, 2)
    dec = Brain(Config(), world).decide(snap, Budget(10**15, 10**15))
    assert dec.reason == "all-blocked" and dec.action.dirs == [g.E]
    dec = Brain(Config(fallback_avoid_neck=False), world).decide(snap, Budget(10**15, 10**15))
    assert dec.action.dirs == [g.W]                  # claudebot9 took the portal: its own neck


# ------------------------------------------------------------------ trapped split

WB = HB = 16


def J(x, y):
    return g.idx_of(x, y, WB)


def corridor(length=10, open_west=False, unit_count=3, walled_tail=False, extra=()):
    """Head (5,5) facing N at the mouth of a 2-tile dead end ((5,4), (5,3); kelp on both
    sides from (5,5) up and on the north of (5,3)); the body runs straight south to the
    tail (5, 4 + length) in open water. open_west removes the kelp west of (5,4), so the
    pocket opens; walled_tail puts kelp round the tail so the child has no exit."""
    world = WorldMap(WB, HB)
    world.last_seen = [0] * (WB * HB)
    for y in (3, 4, 5):
        world.set_edge(J(5, y), g.E, EDGE_KELP)
        if not (open_west and y == 4):
            world.set_edge(J(5, y), g.W, EDGE_KELP)
    world.set_edge(J(5, 3), g.N, EDGE_KELP)
    tail = J(5, (4 + length) % HB)
    if walled_tail:
        for d in (g.E, g.S, g.W):
            world.set_edge(tail, d, EDGE_KELP)
    me = [Part(J(5, (5 + i) % HB), 4, True, i == 0, g.N) for i in range(length)]
    head = J(5, 5)
    snap = Snapshot(100, 4, "A", length, unit_count, 64, g.N, head, me + list(extra),
                    g.window_indices(head, 3, WB, HB), [], WB, HB)
    return world, snap


def decide(world, snap, **kw):
    return Brain(Config(**kw), world).decide(snap, Budget(10**15, 10**15))


@needs_trapped
def test_trapped_split_saves_the_rear_from_a_pocket_smaller_than_us():
    from cb.actions import Split
    world, snap = corridor()
    dec = decide(world, snap)
    assert dec.reason == "trapped-split"
    # pocket of 2 tiles: the parent keeps the minimum 2, the child (head on our tail) the other 8
    assert isinstance(dec.action, Split) and dec.action.count == 8
    dec = decide(world, snap, trapped_split=False)
    assert dec.reason == "all-trapped" and dec.action.dirs == [g.N]


@needs_trapped
def test_no_trapped_split_when_a_survivable_step_exists():
    world, snap = corridor(open_west=True)
    dec = decide(world, snap)
    assert dec.reason not in ("trapped-split", "all-trapped")
    assert dec.action.dirs == [g.N]


@needs_trapped
def test_no_trapped_split_when_the_child_is_not_viable_or_the_split_not_allowed():
    world, snap = corridor(walled_tail=True)
    assert decide(world, snap).reason == "all-trapped"            # the child would be boxed in
    world, snap = corridor(length=8, unit_count=60)                # short dragon, reserve slots
    assert decide(world, snap).reason == "all-trapped"
    world, snap = corridor(length=12, unit_count=60)               # long dragons may use them
    old_reserve = {"emergency_reserve_min_length": 0} if hasattr(Config, "emergency_reserve_min_length") else {}
    assert decide(world, snap, **old_reserve).reason == "trapped-split"   # (exempt from length 10)
    world, snap = corridor(unit_count=64)                          # unit limit: never legal
    assert decide(world, snap).reason == "all-trapped"


@needs_trapped
def test_trapped_split_needs_a_pocket_smaller_than_our_length():
    from cb.movement import build_occupancy
    from cb.dragons import OwnBody, reconstruct
    from cb.split import trapped_split
    world, snap = corridor()
    dragons, vac = reconstruct(snap, world.nbr)
    body = OwnBody(WB, HB, world.nbr)
    body.update(snap, dragons, [], 0)
    occ = build_occupancy(world, snap, dragons, vac, body.vacate_table(), 0)
    segs = body.segments
    cfg = Config()
    assert trapped_split(world, occ, snap, segs, cfg, (0, 2, 2)) == 8
    assert trapped_split(world, occ, snap, segs, cfg, (0, 9, 9)) == 5       # parent keeps 9 - 4 = 5
    assert trapped_split(world, occ, snap, segs, cfg, (0, 10, 10)) == 0     # count >= length
    assert trapped_split(world, occ, snap, segs, cfg, (1, 2, 2)) == 0       # tail reached
    assert trapped_split(world, occ, snap, segs, cfg, None) == 0
    assert trapped_split(world, occ, snap, segs[:9], cfg, (0, 2, 2)) == 0   # body not known
    assert trapped_split(world, occ, snap, segs, Config(trapped_split=False), (0, 2, 2)) == 0


@needs_trapped
def test_strict_trapped_split_ignores_a_pocket_only_a_foreign_head_can_close():
    """The pocket's exit (4,4) is open water, but an enemy head (3,4) could step onto it:
    the survival flood counts the pocket as 2 tiles. Only the loose rule splits; the strict
    one (movement.pocket_certain) sees room once that head moves elsewhere."""
    if not hasattr(Config, "trapped_split_strict"):
        pytest.skip("no strict trapped split")
    from cb.movement import pocket_certain
    enemy = [Part(J(3 - i, 4), 7, False, i == 0, g.E) for i in range(3)]
    world, snap = corridor(open_west=True, extra=enemy)
    kw = dict(crowd_calm_heads=False)
    assert decide(world, snap, **kw).reason == "all-trapped"
    dec = decide(world, snap, trapped_split_strict=False, **kw)
    assert dec.reason == "trapped-split" and dec.action.count == 8
    world, snap = corridor()
    from cb.dragons import OwnBody, reconstruct
    from cb.movement import build_occupancy
    dragons, vac = reconstruct(snap, world.nbr)
    body = OwnBody(WB, HB, world.nbr)
    body.update(snap, dragons, [], 0)
    occ = build_occupancy(world, snap, dragons, vac, body.vacate_table(), 0)
    assert pocket_certain(world, occ, J(5, 4), 10, 140, body.tail())
    assert not pocket_certain(world, occ, J(5, 4), 2, 140, body.tail())    # 2 tiles hold 2
    assert not pocket_certain(world, occ, J(5, 4), 1, 140, body.tail())
