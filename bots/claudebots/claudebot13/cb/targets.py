"""Scores candidate destinations reached by the BFS: pearls we can see, pearls we
remember, spawns we can predict, and unexplored space. Returns the best first."""
from operator import itemgetter

from .config import Config
from .geometry import manhattan
from .world import SPAWN_NEVER, WorldMap

KIND_VISIBLE, KIND_REMEMBERED, KIND_PREDICTED, KIND_EXPLORE, KIND_PORTAL = 0, 1, 2, 3, 4
_SCORE = itemgetter(0)


class Target:
    __slots__ = ("score", "idx", "kind", "dist", "first")

    def __init__(self, score: float, idx: int, kind: int, dist: int, first: int):
        self.score = score
        self.idx = idx
        self.kind = kind
        self.dist = dist
        self.first = first

    def __repr__(self) -> str:
        return f"Target(score={self.score:.3f}, idx={self.idx}, kind={self.kind}, dist={self.dist}, first={self.first})"


def score_targets(world: WorldMap, snap, res, cfg: Config, enemy_heads: list[int],
                  first_status: dict[int, int], limit: int | None = None,
                  portals=None, forbid=None) -> list[Target]:
    """Every reached tile that is worth going to, best first.

    - visible pearl: full value; remembered pearl: less; predicted spawn: less still, with
      the wait until the spawn added to the distance; stale/unseen spawning tiles: explore value.
    - a pearl an enemy head can reach at least as fast is discounted (contested)
    - the first step's status discounts risky directions (head-on chance)
    - an empty result means nothing reached is worth anything (e.g. a sealed pocket)
    - ties keep BFS order (the sort is stable)
    - limit: return only the best `limit` targets (the same ones, in the same order, as
      the head of the full list); strategy asks for 1. None returns them all.
    - portals: tiles next to an unlinked portal (WorldMap.unlinked_portal_tiles), or
      None. Each one reached is a KIND_PORTAL target worth cfg.value_portal_explore at
      its distance + 1 (the crossing), never contested: the BFS cannot plan through a
      portal whose far end is unknown, so this is what draws an exploring dragon to
      one (strategy.decide crosses it once the head stands there).
    - forbid: a set of tiles, or None (off). Pearls and predicted spawns on these tiles
      are not targets (the merge's champion's food, merge.Plan.reserve); explore targets
      there still are. An empty set is the same as None.

    Runs once per reached tile, so it is written for the judge's pricing (~0.5k points
    per bytecode): tiles that can never spawn are skipped first, per-direction factors
    are looked up rather than branched on, and Target objects are only built for the
    returned targets. The arithmetic is the same, operation for operation.
    """
    now = snap.round
    w, h = world.w, world.h
    visible = set(snap.visible)
    pearl, next_spawn, last_seen, spawns = world.pearl, world.next_spawn, world.last_seen, world.spawns
    v_vis, v_rem, v_pred, v_exp = (cfg.value_visible_pearl, cfg.value_remembered_pearl,
                                   cfg.value_predicted_spawn, cfg.value_explore)
    stale_after = cfg.explore_stale_rounds
    contested = cfg.contested_penalty
    # per first direction: the head-on factor (x1.0 is exact) and the straight bonus (+0.0 is exact)
    factor = [cfg.head_on_penalty if first_status.get(f, 2) == 1 else 1.0 for f in range(4)]
    bonus = [cfg.straight_bonus if f == snap.facing else 0.0 for f in range(4)]
    scored = []
    append = scored.append
    dist_map, first_map = res.dist, res.first
    if not forbid:
        forbid = None
    for idx in res.order:
        if forbid is not None and idx in forbid and (pearl[idx] or next_spawn[idx] > 0):
            continue
        if pearl[idx]:
            d = dist_map[idx]
            eff = d
            if idx in visible:
                value, kind = v_vis, KIND_VISIBLE
            else:
                value, kind = v_rem, KIND_REMEMBERED
        else:
            if spawns[idx] == SPAWN_NEVER:
                continue
            d = dist_map[idx]
            value, kind, eff = 0.0, -1, d
            ns = next_spawn[idx]
            if ns > 0:
                arrival = now + d - 1           # the round in which step d happens
                if ns <= arrival:
                    if idx in visible and ns <= now:
                        value = 0.0            # we are looking at it and it is empty
                    elif last_seen[idx] < ns:
                        value, kind = v_pred, KIND_PREDICTED
                else:
                    wait = ns - arrival
                    if wait <= 8:
                        value, kind, eff = v_pred, KIND_PREDICTED, d + wait
            if value == 0.0:
                seen = last_seen[idx]
                if seen < 0:
                    value, kind = v_exp, KIND_EXPLORE    # v_exp * min(1.0, 10_000 / 60.0 + 0.3)
                else:
                    stale = now - seen
                    if stale >= stale_after:
                        value, kind = v_exp * min(1.0, stale / 60.0 + 0.3), KIND_EXPLORE
        if value <= 0.0:
            continue
        if kind != KIND_EXPLORE and enemy_heads:
            for eh in enemy_heads:
                if manhattan(eh, idx, w, h) <= d:
                    value *= contested
                    break
        f = first_map[idx]
        append((value * factor[f] / (eff + 1.0) + bonus[f], idx, kind, d, f))
    if portals:
        v_portal = cfg.value_portal_explore
        for idx in portals:
            f = first_map.get(idx)
            if f is not None:
                d = dist_map[idx]
                append((v_portal * factor[f] / (d + 2.0) + bonus[f], idx, KIND_PORTAL, d, f))
    scored.sort(key=_SCORE, reverse=True)       # stable: equal scores keep BFS order
    if limit is not None:
        del scored[max(limit, 0):]
    return [Target(*t) for t in scored]
