"""Split policy: when to split and how many segments the child takes. strategy.py only
asks this module; whether a split is legal and whether its child can survive its first
move is decided by movement.py (split_legal, split_child_viable), never here.

Why split at all (see VERSION.md, "Rules"): about nine games in ten end by elimination,
so a team of several dragons is far harder to wipe out than one, and a SPLIT is the one
action that does not move the head. The round-500 tiebreak is the LONGEST living
dragon, then total length, so splitting also costs length where it matters most: a
split never makes our longest dragon longer.

Voluntary split (choose_split): a dragon of at least cfg.split_min_length splits off a
short child (child_length) while the team is under cfg.split_max_units, before round
cfg.split_stop_round, at most once per cfg.split_cooldown rounds, only when it knows its
whole body, has a survivable step itself, no foreign head is next to its head (the
parent stands still for a turn), and the child has a safe, survivable first step.
The parent keeps the bulk, so the longest dragon stays long; the children are cheap
extra lives that grow and later split in turn.

Emergency split (emergency_split): when every step this turn is fatal, split instead,
so the parent lives through the turn and the child carries on. emergency_allowed says
when: a small team (claudebot3's rule), or, from claudebot5 on, a long dragon whatever
the team size (up to cfg.emergency_split_long_max_units). A long dragon keeps the bulk
of its body as the parent (keep_front), because at round 500 only the longest living
dragon counts and a dead one counts for nothing.

What a dragon can know here: its own length, the round, the team's dragon count and its
own body. It cannot know whether it is the team's longest (no dragon sees more than its
7x7 window, and sonar reaches whoever its ray hits), so the length rule is a threshold
every process applies alone, not a designated champion.
"""
from .movement import pocket_certain, split_child_viable, split_legal


def child_length(length: int, cfg) -> int:
    """Segments a voluntary split gives the child: max(cfg.split_child_length,
    int(length * cfg.split_child_ratio)), clipped so the parent keeps at least as many
    as the child and never fewer than 2. 0 when no legal split exists (length < 4).

    Edge cases: length 4 gives 2 (2 + 2 is the only legal split); a ratio of 0 means
    the fixed length; a child length above length // 2 is cut to length // 2 (the
    parent keeps the bulk: it is the one that already knows the map).
    """
    if length < 4:
        return 0
    k = max(2, cfg.split_child_length, int(length * cfg.split_child_ratio))
    return min(k, length // 2)


def is_grower(first_round: int, first_length: int, cfg) -> bool:
    """Whether this process is a grower (strategy asks once, on its first turn): its first
    turn is round 0 (an original dragon), or it starts at least cfg.grower_inherit_length
    long (> 0).

    The second rule: an emergency or trapped split can leave the parent 2 long and hand
    the bulk to the child (stronghold, gt5 vs botv3: the 14-long original kept 2 and its
    12-long child, a fresh process and so no grower, split itself down 10+2, 8+2 at once).
    A voluntary split's child is cfg.split_child_length (2) long, so it never qualifies.
    Edge cases: a process restarted after round 0 (CPU timeout) is a grower only through
    its length; the result does not depend on cfg.grower (grower_holds checks that).
    """
    if first_round == 0:
        return True
    inherit = cfg.grower_inherit_length
    return 0 < inherit <= first_length


def grower_holds(snap, cfg, grower: bool) -> bool:
    """Whether the grower rule forbids a voluntary split this turn (choose_split asks).

    True when cfg.grower is on, `grower` (strategy: is_grower on this process's first turn)
    and either cfg.grower_never_split, snap.length >= cfg.grower_min_length, or the team
    has at least cfg.grower_min_team dragons (> 0; the grower splits off the first few
    children itself, so a team that starts small still gets its spare lives); or, for any
    dragon, when 0 < cfg.grower_late_round <= snap.round and snap.length >=
    cfg.grower_late_length.

    Why: on the scarce-pearl maps (autarky, dilemma, stronghold, trauma) every dragon split
    down to a few segments, so our longest was 4-17 while botv3's single dragon reached
    31-95 and won the round-500 tiebreak (the longest living dragon) with a smaller total.
    A process cannot know whether it is the team's longest, but it knows whether it started
    at round 0: the originals are the growers, the children stay the cheap extra lives.
    Edge cases: a process restarted after round 0 (CPU timeout) is a child to this rule;
    emergency and trapped splits never ask it.
    """
    if not cfg.grower:
        return False
    length = snap.length
    if grower and (cfg.grower_never_split or length >= cfg.grower_min_length
                   or 0 < cfg.grower_min_team <= snap.unit_count):
        return True
    late = cfg.grower_late_round
    return 0 < late <= snap.round and length >= cfg.grower_late_length


def choose_split(world, occ, snap, segments: list[int], cfg, rounds_since_split: int,
                 parent_safe: bool, budget=None, grower: bool = False) -> int:
    """Segments to split off this turn as a voluntary split, or 0 for none. A non-zero
    answer is always legal (movement.split_legal) and its child has at least
    cfg.split_child_exits safe, survivable first steps (movement.split_child_viable).

    Returns 0 when any of these fails (checked cheapest first):
      - cfg.split_voluntary is on
      - snap.round < cfg.split_stop_round (late game: the length tiebreak counts the
        longest dragon, and a split only shortens us)
      - snap.unit_count < min(cfg.split_max_units, snap.unit_limit)
      - cfg.split_min_length <= snap.length <= cfg.split_max_length (a dragon past
        the maximum is left to grow: the round-500 tiebreak is the longest dragon)
      - grower_holds is False (the grower role: `grower` is strategy's "first turn was
        round 0")
      - rounds_since_split >= cfg.split_cooldown (a new process starts at 0 turns: a
        fresh child waits too)
      - `segments` is our whole body (len == snap.length): the child is built from the
        rear segments, so an unknown rear means an unknown child
      - parent_safe: the parent has at least one survivable step this turn (strategy's
        trap check); a split in a pocket is the emergency split's job, not this one
      - our head is not next to a foreign head (occ.risky_tiles): standing still for a
        turn beside an enemy head invites a head-on
      - fewer than cfg.split_max_team_in_view (> 0) of our other heads are in view
        (occ.team_heads): where our children already crowd, another one only takes the
        room and the pearls the grower needs
      - the child is viable (movement.split_child_viable with
        margin cfg.split_child_margin, and cfg.crowd_child_exits_unseen exits instead of
        cfg.split_child_exits when our tail, the child's head, is out of view; 0 = off)
    """
    if not cfg.split_voluntary or snap.round >= cfg.split_stop_round:
        return 0
    if snap.unit_count >= min(cfg.split_max_units, snap.unit_limit):
        return 0
    length = snap.length
    if not cfg.split_min_length <= length <= cfg.split_max_length or rounds_since_split < cfg.split_cooldown:
        return 0
    if grower_holds(snap, cfg, grower):
        return 0
    if len(segments) != length or not parent_safe or snap.head in occ.risky_tiles:
        return 0
    crowd = cfg.split_max_team_in_view
    if crowd > 0 and len(occ.team_heads) >= crowd:
        return 0
    k = child_length(length, cfg)
    if not split_legal(length, k, snap.unit_count, snap.unit_limit):
        return 0
    if not split_child_viable(world, occ, segments, k, cfg.split_child_margin, cfg.trap_fill_cap,
                              cfg.trap_tail_slack, cfg.split_child_exits, budget,
                              cfg.crowd_child_exits_unseen or None):
        return 0
    return k


def emergency_allowed(snap, cfg) -> bool:
    """Whether the emergency split may be used this turn (strategy asks before calling
    emergency_split). True when cfg.emergency_split is on, the team is below
    snap.unit_limit (a split at the limit is illegal and kills us), and either the team
    has fewer than cfg.emergency_split_max_units dragons or we are at least
    cfg.emergency_split_long_length long and the team has fewer than
    cfg.emergency_split_long_max_units dragons.

    Why the length exemption (claudebot5/VERSION.md, "Measurements"): claudebot3 kept the
    team cap of 8 for every dragon, so in the late game (7-10 dragons) a long dragon with
    every step fatal simply died. 785 of the deaths of dragons of length >= 10 in 45
    measured games were such "all-blocked" turns with 8 or more dragons, 121 of them the
    team's longest. A split keeps most of that length alive for the round-500 tiebreak.

    lab/maze: a dragon at least cfg.emergency_split_huge_length long (> 0; 0 = off) is
    allowed whatever the team size. On arena/genmaps' big maps the team sits at the 32
    cap from round ~100 on, and every one of the 668 deaths of dragons of length >= 30 on
    an all-blocked turn (44 games, both sides) happened with 32+ dragons. 48, not 30:
    tests/test_endgame.py pins "40 long at 32 dragons: no split" (claudebot5's contract).

    lab/endgame: with cfg.emergency_reserve_units > 0, a dragon shorter than
    cfg.emergency_split_long_length (or any dragon when that is <= 0) gets False once
    the team has unit_limit - reserve dragons or more: the last `reserve` unit slots are
    kept for long dragons, which otherwise die on all-blocked turns at the unit limit
    where no split is legal (the tiebreak counts the longest living dragon).

    Edge cases: emergency_split_long_length <= 0 disables the exemption (claudebot3's
    rule); a dragon shorter than 4 gets True here but emergency_split still returns 0
    (no legal split); unit_count == unit_limit - 1 is allowed (the split is legal).
    """
    if not cfg.emergency_split or snap.unit_count >= snap.unit_limit:
        return False
    reserve = cfg.emergency_reserve_units
    if (reserve > 0 and snap.unit_count >= snap.unit_limit - reserve
            and not 0 < cfg.emergency_split_long_length <= snap.length):
        return False
    if snap.unit_count < cfg.emergency_split_max_units:
        return True
    huge = cfg.emergency_split_huge_length
    if 0 < huge <= snap.length:
        return True
    long_len = cfg.emergency_split_long_length
    return 0 < long_len <= snap.length and snap.unit_count < cfg.emergency_split_long_max_units


def emergency_split(snap, segments: list[int], neighbours, keep_front: bool = False,
                    wait: bool = False) -> int:
    """How many rear segments to split off when every step this turn is fatal, or 0.

    A split moves nothing, so the parent survives the turn; the child (the rear segments
    reversed, its head on our old tail) takes its turn later this round and moves away,
    which frees the tile of its own tail: the segment just behind the parent's new tail.
    So if one of our own segments s_j (segments[j], head is segments[0]) lies on one of
    the head's `neighbours` (the destinations of this turn's four steps), splitting off
    length - j segments makes s_j the child's tail, and it is free for our next move
    (unless the child dies first or eats). Among such j the most even split wins
    (largest min(j, length - j)), then the smaller j. With no such segment (walled in by
    kelp or other dragons) the rear half is split off: the parent still lives this turn
    and the child keeps half of our length alive whatever happens next.

    keep_front (strategy sets it for a dragon at least cfg.emergency_split_long_length
    long): among the candidate j the largest wins instead, so the parent keeps the bulk
    of the body. For the round-500 tiebreak the longest piece is what counts, and the
    parent is the piece that knows the map and its whole body; a long child starts a new
    process with an empty map and does not know its own body for length moves. The
    fallback (no candidate) is unchanged: the rear half, unless `wait`.

    wait (strategy sets it, with cfg.emergency_wait_max > 0, when a blocked neighbour
    tile frees within that many turns): with keep_front the fallback is the smallest
    legal split (2 segments) instead of the rear half. The parent stands still while the
    body in front of it moves on, paying 2 segments per turn of waiting, where halving
    every turn lost a 147-long dragon in four turns (lab/maze/VERSION.md: 147 -> 74 ->
    37 -> 19 -> dead). Without keep_front `wait` changes nothing.

    Edge cases (0 = no split possible, the caller dies anyway): length < 4 (child and
    parent both need 2); snap.unit_count >= snap.unit_limit (the split would be illegal
    and kill us with "no valid action"); only j in [2, length - 2] are candidates (parent
    keeps j >= 2 segments, child length - j >= 2); `segments` may be shorter than the
    true length (only the part of us we have seen), then only the known ones are used.
    Every non-zero answer passes movement.split_legal.
    (help: dragons spawn coiled round their head and die at round 0 without this.)
    """
    length = snap.length
    if length < 4 or snap.unit_count >= snap.unit_limit:
        return 0
    near = set(n for n in neighbours if n >= 0)
    best_j, best_key = 0, None
    for j in range(2, min(len(segments), length - 1)):
        if segments[j] in near:
            key = (j,) if keep_front else (min(j, length - j), -j)
            if best_key is None or key > best_key:
                best_j, best_key = j, key
    k = length - best_j if best_j else (2 if keep_front and wait else length // 2)
    return k if split_legal(length, k, snap.unit_count, snap.unit_limit) else 0


def trapped_split(world, occ, snap, segments: list[int], cfg, pocket, dest: int = -1,
                  budget=None) -> int:
    """Segments to split off on an "all-trapped" turn (open steps, but every one a pocket),
    or 0 for none. A non-zero answer is always legal (movement.split_legal) and its child
    viable (movement.split_child_viable, as for a voluntary split).

    `pocket` is the best open step's (tail reached, pearl-free room, reachable tiles), as
    strategy's trap check reports it (areas[d]; see Brain._best_local). Walking into a
    pocket whose tiles are fewer than our length, without reaching our own tail, is death
    within that many turns (the flood already lets our body clear out of it on time). A
    split keeps the head where it is for a turn and cuts the part that must fit: the
    parent keeps the front, P = count - cfg.trapped_split_margin segments (at least 2), so
    it fits the pocket, which only grows once the child has moved off; the child, the rear
    length - P segments with its head on our tail, takes the bulk back the way we came.

    Returns 0 when any of these fails:
      - cfg.trapped_split is on
      - the pocket is certain death: its tail flag is 0 and its count is below our length,
        and with cfg.trapped_split_strict also when nobody else closes it
        (movement.pocket_certain from `dest`, the best step's tile; skipped when dest < 0).
        The survival flood blocks every tile a foreign head may take, so on its own the
        count is pessimistic: claudebot10 vs claudebot9, 28 games, only about 40% of the
        dragons whose best pocket was below their length died within 15 turns.
      - `segments` is our whole body (the child is built from the rear)
      - split.emergency_allowed: below the unit limit, and the unit reserve for long
        dragons (cfg.emergency_reserve_units) is respected
      - the child (k = length - P, k >= 2) is legal and viable: movement.split_child_viable
        with cfg.split_child_margin, cfg.split_child_exits, cfg.crowd_child_exits_unseen
    Edge cases: length < 4 has no legal split; a pocket of count <= margin + 2 leaves the
    parent 2 long (the smallest legal); a count of length - 1 still splits off 2 at least
    only if length - P >= 2.
    """
    if not cfg.trapped_split or pocket is None:
        return 0
    tail, _, count = pocket
    length = snap.length
    if tail or count >= length or length < 4 or len(segments) != length:
        return 0
    if not emergency_allowed(snap, cfg):
        return 0
    if cfg.trapped_split_strict and dest >= 0 and not pocket_certain(
            world, occ, dest, length, cfg.trap_fill_cap, segments[-1], budget):
        return 0
    p = max(2, min(length - 2, count - cfg.trapped_split_margin))
    k = length - p
    if not split_legal(length, k, snap.unit_count, snap.unit_limit):
        return 0
    if not split_child_viable(world, occ, segments, k, cfg.split_child_margin, cfg.trap_fill_cap,
                              cfg.trap_tail_slack, cfg.split_child_exits, budget,
                              cfg.crowd_child_exits_unseen or None):
        return 0
    return k
