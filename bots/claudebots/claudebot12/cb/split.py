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
from .dragons import UNKNOWN_VACATE
from .world import part_id
from .movement import (pocket_certain, split_child_loose, split_child_safe_steps, split_child_viable,
                       split_legal)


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


def choose_split(world, occ, snap, segments: list[int], cfg, rounds_since_split: int,
                 parent_safe: bool, budget=None) -> int:
    """Segments to split off this turn as a voluntary split, or 0 for none. A non-zero
    answer is always legal (movement.split_legal) and its child has at least
    cfg.split_child_exits safe, survivable first steps (movement.split_child_viable).

    Returns 0 when any of these fails (checked cheapest first):
      - cfg.split_voluntary is on
      - snap.round < cfg.split_stop_round (late game: the length tiebreak counts the
        longest dragon, and a split only shortens us)
      - snap.unit_count < min(cfg.split_max_units, snap.unit_limit)
      - with cfg.split_respect_reserve, the unit reserve does not hold us back
        (reserve_blocks: the last slots are kept for long dragons' emergency splits)
      - cfg.split_min_length <= snap.length <= cfg.split_max_length (a dragon past
        the maximum is left to grow: the round-500 tiebreak is the longest dragon)
      - rounds_since_split >= cfg.split_cooldown (a new process starts at 0 turns: a
        fresh child waits too)
      - `segments` is our whole body (len == snap.length): the child is built from the
        rear segments, so an unknown rear means an unknown child
      - parent_safe: the parent has at least one survivable step this turn (strategy's
        trap check); a split in a pocket is the emergency split's job, not this one
      - our head is not next to a foreign head (occ.risky_tiles): standing still for a
        turn beside an enemy head invites a head-on
      - the child is viable (movement.split_child_viable with
        margin cfg.split_child_margin, and cfg.crowd_child_exits_unseen exits instead of
        cfg.split_child_exits when our tail, the child's head, is out of view; 0 = off)
    """
    if not cfg.split_voluntary or snap.round >= cfg.split_stop_round:
        return 0
    if snap.unit_count >= min(cfg.split_max_units, snap.unit_limit):
        return 0
    if cfg.split_respect_reserve and reserve_blocks(snap, cfg):
        return 0
    length = snap.length
    if not cfg.split_min_length <= length <= cfg.split_max_length or rounds_since_split < cfg.split_cooldown:
        return 0
    if len(segments) != length or not parent_safe or snap.head in occ.risky_tiles:
        return 0
    k = child_length(length, cfg)
    if not split_legal(length, k, snap.unit_count, snap.unit_limit):
        return 0
    if not split_child_viable(world, occ, segments, k, cfg.split_child_margin, cfg.trap_fill_cap,
                              cfg.trap_tail_slack, cfg.split_child_exits, budget,
                              cfg.crowd_child_exits_unseen or None):
        return 0
    return k


def reserve_blocks(snap, cfg) -> bool:
    """Whether the unit reserve forbids this dragon a split this turn: True when
    cfg.emergency_reserve_units > 0, the team has at least unit_limit - reserve dragons,
    and we are shorter than the exemption length. That length is
    cfg.emergency_reserve_min_length, or cfg.emergency_split_long_length when that is
    <= 0 (claudebot10's rule); an exemption length <= 0 exempts nobody.

    Why (feat/c10-champion, vs botv3): the team fills the 64 slots with short children
    and a boxed-in giant then has no legal split: 450 deaths by self-hit of dragons that
    had been 30+ long, all at 64/64. The last `reserve` slots are kept for giants.

    Edge cases: reserve <= 0 never blocks; unit_count == unit_limit - reserve - 1 is
    not blocked; a dragon exactly the exemption length is exempt.
    """
    reserve = cfg.emergency_reserve_units
    if reserve <= 0 or snap.unit_count < snap.unit_limit - reserve:
        return False
    exempt = cfg.emergency_reserve_min_length
    if exempt <= 0:
        exempt = cfg.emergency_split_long_length
    return not 0 < exempt <= snap.length


def too_dense(snap, cfg) -> bool:
    """Density cap for involuntary splits (feat/c12-wait-spacing): True when
    cfg.involuntary_split_cells_per_dragon > 0, the team has more dragons than the map
    has room for (unit_count * cells > map area) and we are shorter than
    cfg.involuntary_split_min_length. emergency_allowed then says no, so such a dragon
    neither emergency-splits nor trapped-splits: it takes the least-bad move instead.

    Why: forced splits filled the team to 52 dragons (64 - reserve 12) on big maps from
    round ~150 (stronghold 16 -> 36, every split above 16 involuntary); more dragons,
    more crowding, more traps, and 28-51% of forced children died within 10 turns.
    Edge cases: cells <= 0 is off; a snapshot without a map size (hand-built, e.g.
    harvest's future snapshot) is never dense; the small-map profile turns it off
    (small_involuntary_split_cells_per_dragon), where numbers win by elimination.
    """
    cells = cfg.involuntary_split_cells_per_dragon
    if cells <= 0 or snap.length >= cfg.involuntary_split_min_length:
        return False
    area = getattr(snap, "w", 0) * getattr(snap, "h", 0)
    return 0 < area < snap.unit_count * cells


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
    feat/c10-champion: the exemption length is cfg.emergency_reserve_min_length when
    that is > 0 (see reserve_blocks). feat/c12-wait-spacing: False too when the team is
    too dense for a short dragon's forced split (too_dense).

    Edge cases: emergency_split_long_length <= 0 disables the exemption (claudebot3's
    rule); a dragon shorter than 4 gets True here but emergency_split still returns 0
    (no legal split); unit_count == unit_limit - 1 is allowed (the split is legal).
    """
    if not cfg.emergency_split or snap.unit_count >= snap.unit_limit:
        return False
    if reserve_blocks(snap, cfg) or too_dense(snap, cfg):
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
        with cfg.split_child_margin, cfg.split_child_exits, cfg.crowd_child_exits_unseen;
        or, with cfg.trapped_split_loose_child (feat/c10-sacrifice), loose: a SAFE first
        step and either k >= 4 (it can split again) or cfg.trapped_loose_min_pearls pearls
        within cfg.trapped_loose_reach tiles (movement.split_child_loose). dilemma round 0:
        the child runs down the other dead end of our kelp column, eats its pearls and
        splits again there; split_child_viable wanted room for its whole length.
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
    if split_child_viable(world, occ, segments, k, cfg.split_child_margin, cfg.trap_fill_cap,
                          cfg.trap_tail_slack, cfg.split_child_exits, budget,
                          cfg.crowd_child_exits_unseen or None):
        return k
    if cfg.trapped_split_loose_child and split_child_loose(
            world, occ, segments, k, cfg.trapped_loose_min_pearls, cfg.trapped_loose_reach, budget):
        return k
    return 0


def own_candidate(segments: list[int], length: int, neighbours) -> bool:
    """Whether emergency_split has an own segment to free next to the head: some
    segments[j], 2 <= j <= length - 2, among `neighbours` (the four step destinations)."""
    near = set(n for n in neighbours if n >= 0)
    return any(segments[j] in near for j in range(2, min(len(segments), length - 1)))


class WaitTracker:
    """Whether a boxed-in dragon may wait (split off 2 and stand still) this turn: the
    `wait_ok` of emergency_choice (feat/c12-wait-spacing). Brain keeps one.

    Why: the giants' wait (cfg.emergency_wait_huge) split off 2 EVERY turn while a
    blocking body was expected to vacate. In pearl fields the blocker is usually a
    teammate giant that eats every step, so its tail never moves: claudebot11, 28 games,
    2,996 such 2-long children of 20+ dragons, 49% dead within 10 turns; help #650 waited
    96 turns in a row (238 -> 46 long) and died anyway.

      - cfg.emergency_wait_max_turns (> 0): at most that many emergency splits of 2 in a
        row (`streak`, reset by any turn that is not one)
      - cfg.emergency_wait_requires_moving: some blocked step destination holds a foreign
        dragon whose tail advanced last turn: a tile it held last round, in view now, no
        longer holds it. A dragon that ate, or is itself stuck, keeps every tile; one
        whose tail is out of view gives no evidence and counts as not moving.
    observe(snap) once per turn before deciding; record(k) after an emergency split.
    Edge cases: no previous turn (a new process) or a previous turn that was not the
    round before gives no evidence; a blocked destination outside the window (through a
    portal) is ignored; our own segments never count as a blocker.
    """
    __slots__ = ("streak", "_split2", "_prev", "_cur", "_prev_round", "_cur_round")

    def __init__(self):
        self.streak = 0
        self._split2 = False
        self._prev = self._cur = ()
        self._prev_round = self._cur_round = None

    def observe(self, snap) -> None:
        """Start of a turn: keeps last turn's parts (a reference, no copy) and ends the
        streak unless last turn was an emergency split of 2."""
        if not self._split2:
            self.streak = 0
        self._split2 = False
        self._prev, self._prev_round = self._cur, self._cur_round
        self._cur, self._cur_round = snap.parts, snap.round

    def record(self, k: int) -> None:
        """This turn's emergency split (0: none): a split of 2 extends the streak."""
        if k == 2:
            self.streak += 1
            self._split2 = True

    def moved(self, world, occ, snap, dests) -> bool:
        """Whether some foreign dragon on a blocked destination in `dests` freed a tile
        it held last turn (its tail advanced; see the class docstring)."""
        if self._prev_round is None or self._prev_round != snap.round - 1:
            return False
        vis = occ.visible
        now_occ = world.occ
        blockers = set()
        for x in dests:
            if x >= 0 and x not in occ.own and (not vis or x in vis) and now_occ[x]:
                did = part_id(now_occ[x])
                if did != snap.my_id:
                    blockers.add(did)
        if not blockers:
            return False
        for p in self._prev:
            if p.dragon_id in blockers and (not vis or p.idx in vis):
                packed = now_occ[p.idx]
                if not packed or part_id(packed) != p.dragon_id:
                    return True
        return False

    def allowed(self, world, occ, snap, dests, cfg) -> bool:
        """emergency_choice's wait_ok for this turn."""
        cap = cfg.emergency_wait_max_turns
        if cap > 0 and self.streak >= cap:
            return False
        return not cfg.emergency_wait_requires_moving or self.moved(world, occ, snap, dests)


def emergency_choice(world, occ, snap, segments: list[int], dests: list[int], cfg, budget=None,
                     wait_ok: bool = True) -> int:
    """The emergency split to make this turn (strategy calls it once emergency_allowed
    said yes and every step is fatal): emergency_split with the Config's choices, then
    the stuck-child rule. 0 = no legal split.

      - keep_front: cfg.emergency_keep_front and we are at least
        cfg.emergency_split_long_length long (claudebot5)
      - wait: cfg.emergency_wait_max > 0 and a blocked neighbour tile (`dests`, the
        four step destinations, -1 for an edge) frees within that many turns (lab/maze);
        with cfg.emergency_wait_huge also whenever we are at least
        cfg.emergency_split_huge_length long, known vacate time or not. Against botv3
        halving took 30+ long dragons 176 -> 88 -> 44 -> 22 -> 11 -> 6 -> dead
        (654 halvings by 30+ dragons in 18 games); waiting pays 2 segments a turn.
      - stuck child (cfg.emergency_stuck_child): when the split would leave the parent
        fewer than half our segments (2k > length) and the child would have no safe,
        survivable first step (movement.split_child_viable, exits 1, margin
        cfg.split_child_margin), split off 2 instead: the bulk would go to a child that
        cannot move and halves itself to death (g06 r232: parent 7, child 176, walled in
        by an enemy). The child's head is our tail whatever k is, so a stuck bulk child
        cannot be fixed by another k; 2 keeps the length in the parent.
        Only with our whole body known (len(segments) == length), else unchanged.
      - sacrifice the front (cfg.emergency_sacrifice_front, feat/c10-sacrifice): when the
        parent is doomed (no own segment next to the head to free, and no blocked
        neighbour is a foreign segment that may free within cfg.emergency_doomed_free turns:
        kelp, edges, our own neck and body, bodies with a known later vacate time), split
        off length - 2 (the parent keeps 2 and dies in place) whenever the child (head on
        our tail, facing away) has a SAFE first step (movement.split_child_safe_steps), for
        any length >= 4. With our tail out of sight (len(segments) < length) the child
        cannot be checked; cfg.emergency_sacrifice_blind makes the split anyway: the child's
        head is our tail whatever the split, so halving would not help it, only leave half
        of us in the doomed parent (dilemma round 2: the rear of an 13-long dragon started
        in a column is out of view for ten turns). dilemma/autarky: dragons start in
        1-wide kelp columns whose ends are every-round pearl tiles; halving there gave
        13 -> 7 -> 4 -> 2 -> dead in five rounds, botv3's "keep 2 at the front" shuttles
        +2 -2 and holds 13-17 all game.
      - wait_ok (WaitTracker.allowed; True unless strategy says otherwise): False turns
        both waits off, and a keep_front dragon then counts as doomed for the sacrifice
        (a blocker that does not move, or waiting too long, frees nothing): the child
        takes the bulk when it has a SAFE first step; else the halving and stuck-child
        rules below, the stuck-child rule then also for an exact half (2k == length): 2 a
        turn is the least harmful when the child cannot move either, where halving
        hands half of us to a stuck child every turn.
    Order: an own segment to free (emergency_split's candidates) first; then a real wait
    (keep_front and a foreign neighbour freeing within emergency_wait_max) splits off 2;
    then, doomed, the sacrifice when the child can step; then the giants' wait
    (emergency_wait_huge: 2), else halving, each followed by the stuck-child rule. The
    sacrifice comes before the giants' wait because a parent walled by kelp and its own
    neck never frees: waiting would pay 2 a turn to the end.

    Edge cases: every non-zero answer passes movement.split_legal (the stuck rule only
    switches to 2 when 2 is legal); length < 4 or a team at the unit limit gives 0; a
    foreign neighbour of unknown vacate time may free, so it is never doomed.
    """
    length = snap.length
    long_len = cfg.emergency_split_long_length
    keep_front = cfg.emergency_keep_front and 0 < long_len <= length
    wait = wait_ok and cfg.emergency_wait_max > 0 and min(
        (occ.vacate.get(x, 0) for x in dests if x >= 0), default=UNKNOWN_VACATE) <= cfg.emergency_wait_max
    if (cfg.emergency_sacrifice_front and length >= 4 and segments
            and not (keep_front and wait) and not own_candidate(segments, length, dests)
            and ((keep_front and not wait_ok)
                 or not any(x >= 0 and x not in occ.own and (occ.vacate.get(x, 0) >= UNKNOWN_VACATE
                                                            or occ.vacate.get(x, 0) <= cfg.emergency_doomed_free)
                            for x in dests))
            and split_legal(length, length - 2, snap.unit_count, snap.unit_limit)
            and (split_child_safe_steps(world, occ, segments, length - 2) if len(segments) == length
                 else cfg.emergency_sacrifice_blind)):
        return length - 2
    huge = cfg.emergency_split_huge_length
    if cfg.emergency_wait_huge and 0 < huge <= length and wait_ok:
        wait = True
    k = emergency_split(snap, segments, dests, keep_front, wait)
    if (k > 2 and (2 * k > length or (not wait_ok and 2 * k == length)) and cfg.emergency_stuck_child
            and len(segments) == length
            and split_legal(length, 2, snap.unit_count, snap.unit_limit)
            and not split_child_viable(world, occ, segments, k, cfg.split_child_margin, cfg.trap_fill_cap,
                                       cfg.trap_tail_slack, 1, budget)):
        return 2
    return k
