"""Scores candidate destinations reached by the BFS: pearls we can see, pearls we
remember, spawns we can predict, and unexplored space. Returns the best first."""
from .config import Config
from .geometry import manhattan
from .world import SPAWN_NEVER, WorldMap

KIND_VISIBLE, KIND_REMEMBERED, KIND_PREDICTED, KIND_EXPLORE = 0, 1, 2, 3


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
                  first_status: dict[int, int]) -> list[Target]:
    """Every reached tile that is worth going to, best first.

    - visible pearl: full value; remembered pearl: less; predicted spawn: less still, with
      the wait until the spawn added to the distance; stale/unseen spawning tiles: explore value.
    - a pearl an enemy head can reach at least as fast is discounted (contested)
    - the first step's status discounts risky directions (head-on chance)
    - an empty result means nothing reached is worth anything (e.g. a sealed pocket)
    """
    now = snap.round
    w, h = world.w, world.h
    visible = set(snap.visible)
    pearl, next_spawn, last_seen, spawns = world.pearl, world.next_spawn, world.last_seen, world.spawns
    v_vis, v_rem, v_pred, v_exp = (cfg.value_visible_pearl, cfg.value_remembered_pearl,
                                   cfg.value_predicted_spawn, cfg.value_explore)
    stale_after = cfg.explore_stale_rounds
    out = []
    dist_map, first_map = res.dist, res.first
    for idx in res.order:
        d = dist_map[idx]
        f = first_map[idx]
        value, kind, eff = 0.0, -1, d
        if pearl[idx]:
            if idx in visible:
                value, kind = v_vis, KIND_VISIBLE
            else:
                value, kind = v_rem, KIND_REMEMBERED
        else:
            ns = next_spawn[idx]
            if ns > 0 and spawns[idx] != SPAWN_NEVER:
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
            if value == 0.0 and spawns[idx] != SPAWN_NEVER:
                seen = last_seen[idx]
                stale = 10_000 if seen < 0 else now - seen
                if stale >= stale_after:
                    value, kind = v_exp * min(1.0, stale / 60.0 + 0.3), KIND_EXPLORE
        if value <= 0.0:
            continue
        if kind != KIND_EXPLORE and enemy_heads:
            for eh in enemy_heads:
                if manhattan(eh, idx, w, h) <= d:
                    value *= cfg.contested_penalty
                    break
        status = first_status.get(f, 2)
        if status == 1:
            value *= cfg.head_on_penalty
        score = value / (eff + 1.0)
        if f == snap.facing:
            score += cfg.straight_bonus
        out.append(Target(score, idx, kind, d, f))
    out.sort(key=lambda t: -t.score)
    return out
