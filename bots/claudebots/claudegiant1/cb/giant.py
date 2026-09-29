"""The giant strategy's per-turn rules (claudegiant1; config.apply_giant_profile sets
cfg.giant_active on maps bigger than cfg.small_map_area).

botv3's style: the team keeps the dragons it starts with (no voluntary splits, except
an optional early scout or two), one dragon, the gossip's champion (cb/merge.py), is
kept whole and grows very long, and splits happen when forced (trapped, doomed, or a
decoy against a sprint head-on). The config twins do most of the work (no voluntary
split, the champion role from round 0, the sprint defence from length 8, looser sprint
trades for the short pieces); this module holds the few rules that need the turn:

  - scout_ok: whether this turn's voluntary split is a scout split
  - may_explore: whether this dragon may explore through blind portals at all

Nothing here decides legality or survival (movement.py does) or splits (split.py).
"""
from .merge import ROLE_FEEDER, ROLE_NORMAL


def scout_ok(cfg, rnd: int, first_round, scouts_made: int) -> bool:
    """Whether a voluntary split this turn may be a scout split: cfg.giant_active, the
    dragon played round 0 (`first_round` == 0: a split child or a restarted process
    never scouts), fewer than cfg.giant_scouts scout splits made by this process, and
    rnd < cfg.giant_scout_rounds. The split itself still goes through
    split.choose_split's checks (legal, viable child, parent safe, cooldown).
    Edge cases: first_round None (no turn yet) is False; giant_scouts <= 0 is False."""
    return (cfg.giant_active and first_round == 0 and scouts_made < cfg.giant_scouts
            and rnd < cfg.giant_scout_rounds)


def may_explore(cfg, role: int, length: int) -> bool:
    """Whether a dragon of this merge role and length may explore through blind portals
    (strategy then applies claudebot13's idle / crowd trigger).

    claudebot13 (giant profile off): only ROLE_NORMAL dragons. Giant profile: any role
    but a feeder (the champion is the one dragon that must find food, and on stronghold
    and trauma the home rooms reach the rest of the map only through portals), and only
    while shorter than cfg.giant_portal_max_length (> 0): a long dragon that lands in an
    unseen room full of pearls coils there, and its length is the game."""
    if not cfg.giant_active:
        return role == ROLE_NORMAL
    if role == ROLE_FEEDER:
        return False
    cap = cfg.giant_portal_max_length
    return cap <= 0 or length < cap
