"""Scores candidate destinations reached by the BFS: pearls we can see, pearls we
remember, spawns we can predict, and unexplored space. Returns the best first."""
from operator import itemgetter

from .config import Config
from .geometry import manhattan
from .world import SPAWN_NEVER, WorldMap

KIND_VISIBLE, KIND_REMEMBERED, KIND_PREDICTED, KIND_EXPLORE = 0, 1, 2, 3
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
                  first_status: dict[int, int], limit: int | None = None, spread=None,
                  forbid=None, frontier=None) -> list[Target]:
    """Every reached tile that is worth going to, best first.

    - visible pearl: full value; remembered pearl: less; predicted spawn: less still, with
      the wait until the spawn added to the distance; stale/unseen spawning tiles: explore value.
    - a pearl an enemy head can reach at least as fast is discounted (contested)
    - the first step's status discounts risky directions (head-on chance)
    - an empty result means nothing reached is worth anything (e.g. a sealed pocket)
    - ties keep BFS order (the sort is stable)
    - limit: return only the best `limit` targets (the same ones, in the same order, as
      the head of the full list); strategy asks for 1. None returns them all.
    - spread (claudeswarm1; swarm.spread_tables, None = off): (near, sector, on_x). A
      target in `near` (within the radius of a teammate head in view) is worth x
      cfg.spread_team_repel when it is an explore target, else x
      cfg.spread_team_contested when that head is strictly closer than our BFS distance;
      an explore target is also worth x sector[column] (on_x) or x sector[row]. Applied
      after the contested and before the first-step factors.
    - forbid (claudeswarm1; a set of tiles, None = off): pearls and predicted spawns on these
      tiles are not targets (the merge's champion's food, swarm.Plan.reserve); explore
      targets there still are.
    - frontier (claudeswarm3; a dict tile -> value, None = off): extra explore targets, the
      tiles next to a portal whose other end is unknown (world.unlinked_portal_tiles),
      scored as value x the first-step factor / (distance + 1) + the straight bonus even
      when the tile never spawns (a room's only exit may be such a portal: stronghold,
      trauma). A frontier tile the BFS did not reach, or our own head's tile, adds
      nothing; one that is also an ordinary target appears twice (harmless).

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
    near = sector = None
    on_x = False
    if spread is not None:
        near, sector, on_x = spread
        if not near:
            near = None
        repel, team_cont = cfg.spread_team_repel, cfg.spread_team_contested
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
        if near is not None:
            td = near.get(idx)
            if td is not None:
                if kind == KIND_EXPLORE:
                    value *= repel
                elif td < d:
                    value *= team_cont
        if sector is not None and kind == KIND_EXPLORE:
            value *= sector[idx % w] if on_x else sector[idx // w]
        f = first_map[idx]
        append((value * factor[f] / (eff + 1.0) + bonus[f], idx, kind, d, f))
    if frontier:
        for idx, value in frontier.items():
            d = dist_map.get(idx)
            if d:
                f = first_map[idx]
                append((value * factor[f] / (d + 1.0) + bonus[f], idx, KIND_EXPLORE, d, f))
    scored.sort(key=_SCORE, reverse=True)       # stable: equal scores keep BFS order
    if limit is not None:
        del scored[max(limit, 0):]
    return [Target(*t) for t in scored]
