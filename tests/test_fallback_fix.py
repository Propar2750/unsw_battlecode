"""claudebot10 survival fixes (documentation/onlyhuman/claudebotproblems.md: "dragon tried to
do an invalid move, that is moving its head into own(towards it body), which killed it,
even saw one dragon who could have simply split to save himself, but didnt").

- movement.neck_directions / fallback_direction(neck_dirs=...), cfg.fallback_avoid_neck:
  when every step is fatal, our own neck ranks below kelp and every body, above only a
  teammate's head. Full BLOCKED order: enemy head, unlinked portal (not the neck), body,
  kelp, own neck, teammate head.

Skipped for bots without these options."""
import pytest

from cb import geometry as g
from cb.budget import Budget
from cb.config import Config
from cb.movement import BLOCKED, RISKY, SAFE, fallback_direction
from cb.strategy import Brain
from cb.vision import Part, Snapshot
from cb.world import EDGE_KELP, EDGE_PORTAL, WorldMap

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
