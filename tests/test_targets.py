"""targets.score_targets: ordering of pearls, predicted spawns and exploration."""
import pytest

from cb import geometry as g
from cb.config import Config
from cb.movement import RISKY, SAFE, Occupancy
from cb.pathing import bfs
from cb.targets import KIND_EXPLORE, KIND_PREDICTED, KIND_REMEMBERED, KIND_VISIBLE, score_targets
from cb.vision import Snapshot
from cb.world import SPAWN_NEVER, WorldMap

W = H = 12
NOW = 20
HEAD = g.idx_of(5, 5, W)
CFG = Config()


def I(x, y):
    return g.idx_of(x, y, W)


def fresh(facing=g.W):
    """A fully explored, empty 12x12 world seen this round, our head at (5,5).

    Every tile's next spawn is far away so nothing is a target until a test says so.
    Facing W by default: no test target lies to the west, so the straight bonus stays out.
    """
    world = WorldMap(W, H)
    for idx in range(world.n):
        world.observe_tile(idx, NOW, False, 100, 0)
    snap = Snapshot(NOW, 0, "A", 3, 1, 64, facing, HEAD, [], g.window_indices(HEAD, 3, W, H), [], W, H)
    res = bfs(world, Occupancy({}, set(), set()), HEAD, 10_000)
    return world, snap, res


def score(world, snap, res, enemy_heads=(), first_status=None):
    return score_targets(world, snap, res, CFG, list(enemy_heads), first_status or {})


def test_nothing_is_a_target_in_a_fully_seen_empty_world():
    world, snap, res = fresh()
    assert score(world, snap, res) == []


def test_visible_beats_remembered_beats_predicted_at_equal_distance():
    world, snap, res = fresh()
    vis, rem, pred = I(7, 7), I(9, 5), I(5, 9)         # all at distance 4; only (7,7) is in the window
    assert vis in snap.visible and rem not in snap.visible and pred not in snap.visible
    world.pearl[vis] = 1
    world.pearl[rem], world.last_seen[rem] = 1, NOW - 3
    world.next_spawn[pred], world.last_seen[pred] = NOW + 3, NOW - 3   # fires the round we step on it
    targets = score(world, snap, res)
    assert [(t.idx, t.kind) for t in targets] == [(vis, KIND_VISIBLE), (rem, KIND_REMEMBERED), (pred, KIND_PREDICTED)]
    assert all(t.dist == 4 for t in targets)
    assert targets[0].score == pytest.approx(CFG.value_visible_pearl / 5)
    assert targets[1].score == pytest.approx(CFG.value_remembered_pearl / 5)
    assert targets[2].score == pytest.approx(CFG.value_predicted_spawn / 5)


def test_nearer_pearl_wins():
    world, snap, res = fresh()
    near, far = I(7, 5), I(8, 5)
    world.pearl[near] = world.pearl[far] = 1
    targets = score(world, snap, res)
    assert [t.idx for t in targets] == [near, far]
    assert targets[0].dist == 2 and targets[1].dist == 3
    assert targets[0].first == g.E


def test_predicted_spawn_adds_wait_to_effective_distance():
    world, snap, res = fresh()
    late, on_time = I(9, 5), I(5, 9)                 # both distance 4
    world.next_spawn[late], world.last_seen[late] = NOW + 6, NOW - 1        # arrive at round 23, spawns at 26
    world.next_spawn[on_time], world.last_seen[on_time] = NOW + 3, NOW - 1  # spawns the round we arrive
    targets = score(world, snap, res)
    by_idx = {t.idx: t for t in targets}
    assert by_idx[late].kind == KIND_PREDICTED and by_idx[late].dist == 4
    assert by_idx[late].score == pytest.approx(CFG.value_predicted_spawn / (4 + 3 + 1))
    assert by_idx[on_time].score == pytest.approx(CFG.value_predicted_spawn / 5)
    assert targets[0].idx == on_time
    # a spawn too far in the future is not worth planning for
    world.next_spawn[late] = NOW + 20
    assert I(9, 5) not in {t.idx for t in score(world, snap, res)}


def test_spawn_that_fired_while_visible_and_empty_is_not_a_target():
    world, snap, res = fresh()
    watched, unwatched = I(7, 5), I(9, 5)
    world.next_spawn[watched] = NOW          # in view, empty, attempt already happened: it failed
    world.next_spawn[unwatched], world.last_seen[unwatched] = NOW, NOW - 3   # out of view: may have worked
    targets = score(world, snap, res)
    idxs = {t.idx: t for t in targets}
    assert watched not in idxs
    assert idxs[unwatched].kind == KIND_PREDICTED


def test_never_spawning_tiles_are_never_explore_targets():
    world, snap, res = fresh()
    never = I(9, 5)
    world.spawns[never], world.next_spawn[never], world.last_seen[never] = SPAWN_NEVER, -1, -1
    assert score(world, snap, res) == []
    world.last_seen[never] = NOW - 100
    assert score(world, snap, res) == []


def test_unseen_tiles_are_explore_targets_worth_less_than_any_pearl():
    world, snap, res = fresh()
    unseen, vis, pred = I(9, 5), I(7, 7), I(5, 9)         # all at distance 4
    world.last_seen[unseen], world.spawns[unseen], world.next_spawn[unseen] = -1, 0, 0
    world.pearl[vis] = 1
    world.next_spawn[pred], world.last_seen[pred] = NOW + 3, NOW - 3
    targets = score(world, snap, res)
    assert [(t.idx, t.kind) for t in targets] == [(vis, KIND_VISIBLE), (pred, KIND_PREDICTED), (unseen, KIND_EXPLORE)]
    assert targets[-1].score == pytest.approx(CFG.value_explore / 5)
    assert targets[-1].score < min(t.score for t in targets[:-1])
    # a tile seen long ago is also explore-worthy, a recently seen one is not
    stale, recent = I(5, 1), I(1, 5)
    world.last_seen[stale] = NOW - CFG.explore_stale_rounds
    world.last_seen[recent] = NOW - CFG.explore_stale_rounds + 1
    idxs = {t.idx for t in score(world, snap, res)}
    assert stale in idxs and recent not in idxs


def test_contested_pearl_is_discounted():
    world, snap, res = fresh()
    pearl = I(8, 5)                                   # distance 3 from us
    world.pearl[pearl] = 1
    base = score(world, snap, res)[0].score
    assert base == pytest.approx(CFG.value_visible_pearl / 4)
    tied = score(world, snap, res, enemy_heads=[I(8, 8)])[0].score      # enemy also 3 away
    assert tied == pytest.approx(base * CFG.contested_penalty)
    closer = score(world, snap, res, enemy_heads=[I(8, 6)])[0].score    # enemy 1 away
    assert closer == pytest.approx(base * CFG.contested_penalty)
    farther = score(world, snap, res, enemy_heads=[I(8, 9)])[0].score   # enemy 4 away
    assert farther == pytest.approx(base)


def test_explore_targets_are_not_contested():
    world, snap, res = fresh()
    unseen = I(9, 5)
    world.last_seen[unseen] = -1
    alone = score(world, snap, res)[0].score
    with_enemy = score(world, snap, res, enemy_heads=[I(9, 6)])[0].score
    assert with_enemy == pytest.approx(alone)


def test_risky_first_direction_is_discounted():
    world, snap, res = fresh()
    pearl = I(8, 5)
    world.pearl[pearl] = 1
    safe = score(world, snap, res, first_status={g.E: SAFE})[0]
    risky = score(world, snap, res, first_status={g.E: RISKY})[0]
    assert safe.first == risky.first == g.E
    assert risky.score == pytest.approx(safe.score * CFG.head_on_penalty)
    other = score(world, snap, res, first_status={g.N: RISKY})[0]
    assert other.score == pytest.approx(safe.score)


def test_straight_bonus_breaks_ties():
    world, snap, res = fresh(facing=g.E)
    east, south = I(8, 5), I(5, 8)                   # both distance 3, one straight ahead
    world.pearl[east] = world.pearl[south] = 1
    targets = score(world, snap, res)
    assert [t.idx for t in targets] == [east, south]
    assert targets[0].score - targets[1].score == pytest.approx(CFG.straight_bonus)
    snap.facing = g.S
    assert [t.idx for t in score(world, snap, res)] == [south, east]
