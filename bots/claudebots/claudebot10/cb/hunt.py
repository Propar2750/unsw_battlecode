"""Offence: when to spend one of our dragons on an enemy one (head-on trades).

Every other module is defensive. This one answers a single question per turn:
is there an enemy head on a tile our head can step onto *this turn*, and is it
worth both lives? Moving onto another dragon's head kills both dragons
(documentation/official/movement.md, death.md), and the window shows the board as it
stands at the start of our turn, so a head seen next to ours is still there when our
move is applied: the trade is certain, not a guess about where the enemy will go.

Why it pays (lab/hunt/VERSION.md, "Measurements"): between strong bots games end at
round 500 on the longest living dragon, then total length. On the crowded maps an
enemy head is next to one of our heads hundreds of times a game, and in about 40% of
those the enemy dragon is longer than ours. A short dragon of ours trading with a
long enemy one removes more enemy length than ours, and near the end it can remove the
enemy's longest dragon, which is the first tiebreak.

What a dragon can know: the enemy's length only from its segments in our 7x7 window
(a lower bound; exact when its whole body is in view, DragonView.complete). Its own
length exactly. Not whether either dragon is its team's longest.

Rules (trade_direction):
  - cfg.trade_enabled is on, and we are at most cfg.trade_max_length long (a long
    dragon of ours is probably one of the tiebreak candidates and is never traded);
  - the target is an enemy head (never a teammate) on the destination of one of our
    four steps (across portals too: WorldMap.nbr);
  - its known length (visible segments) is at least our length + cfg.trade_min_gain,
    and at least cfg.trade_min_enemy;
  - our team has at least cfg.trade_min_units dragons (a trade costs one of our lives:
    with 1 or 2 left it can end the game by elimination, lab/tight/VERSION.md);
  - at most cfg.trade_max_enemy_heads enemy heads are in view (0: no limit). In a crowd
    of enemy heads the enemy has lives to spare (swarm-like teams of 40-64 short dragons
    re-split at once), so a 1-for-1 trade only thins our own team;
  - the most valuable target wins (largest known enemy length), ties in N, E, S, W order.
Edge cases: no enemy head adjacent, or none worth it, returns None. The step is always
fatal for us by design; strategy takes it only from this function's answer.
"""
from .geometry import DIRS


def trade_direction(world, snap, dragons: dict, cfg) -> int | None:
    """The direction of an adjacent enemy head worth a head-on trade, or None.
    See the module docstring for the rules."""
    if not cfg.trade_enabled:
        return None
    if snap.length > cfg.trade_max_length or snap.unit_count < cfg.trade_min_units:
        return None
    heads = {}
    for dv in dragons.values():
        if not dv.is_mine and dv.head is not None:
            heads[dv.head] = dv
    if not heads:
        return None
    if cfg.trade_max_enemy_heads and len(heads) > cfg.trade_max_enemy_heads:
        return None
    nbr = world.nbr
    base = snap.head * 4
    need = max(cfg.trade_min_enemy, snap.length + cfg.trade_min_gain)
    best, best_len = None, -1
    for d in DIRS:
        dest = nbr[base + d]
        dv = heads.get(dest) if dest >= 0 else None
        if dv is None:
            continue
        known = len(dv.parts)
        if known >= need and known > best_len:
            best, best_len = d, known
    return best

