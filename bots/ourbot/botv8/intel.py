"""What each dragon learns from sonar, and what it sends: the queen's position, enemy reports, endgame status, pearl claims.

Spec docs/specs/2026-10-02-sonar.md §2 (receive) and §3 (send); the packet
format is communication.py. One instance per process, `board`: main calls
board.update right after enemy_length's update (before planning) and
board.send after body.predict (sonars are cast after the action).

User, 2026-10-02: "the first use case is for the queen to relay her position
so all the people who recieve this message will store that location" ...
"in a 11*11 box around the queen if we see any enemy we will send that
information over sonar, we can send 4 locations at most at once. so the
closest 4 to the queen is what we will send." ... "Queen bots location u can
treat the same uptill 2 more turns and u can treat the enemy locations the
same for one more turn."

Sonar is a ray that stops at the first dragon, so the queen's own word
reaches only the dragons in line with her; every normal dragon that knows
where she is re-sends it with its original round ("Re-send with age"). One
word per turn, in all four directions; a normal dragon's priority is the
user's "Merge > Enemies > queen relay".

Amendment (spec, 2026-10-02), user: "alright remove one enemy pos and relay
the queens pos instead with how old it is. 1. and it should not be more than
2-3 rounds old. 2-3 rounds is considered no information about queen". An
ENEMIES word holds the closest 3 enemy heads plus the sender's stored queen
position with its round, so a report relays her position too.

Distress (spec docs/specs/2026-10-02-distress.md §2), user, 2026-10-02: "if
it is a friendly bot it should send a distress message to that bot and on
recieving that distress message the bot should die. the distress message will
include the dragon id which the queen wants to die." The queen, splitting
because she has no legal step (movement.trapped), names the friendly dragons
touching her head; her DISTRESS word replaces QUEEN_POS that turn, and a
named normal dragon reads it the same round and sends nothing (normal_turn).

Pearl claims (spec docs/specs/2026-10-02-pearl-claims.md, issue #16), user,
2026-10-02: "lets also implement pearl target communication and subsequent
blacklisting through sonar, the number of turns it is blacklisted for is 2"
... "first claim heard wins." ... "pearl is the lowest priority
communication". A normal dragon claims the one pearl it moves towards this
turn (board.claim, set by normal_turn) and sends it last in priority: as
QUEEN_CLAIM (the queen relay and the claim in one word) when it knows the
queen, else as PEARL_CLAIM. A normal dragon that hears a claim skips that
pearl in its searches for PEARL_CLAIM_ROUNDS rounds (`claimed`, read as
pearls.claimed), unless it claimed the same pearl last turn. Claims are
never relayed; the queen never claims and ignores claims.

Merge relays (spec docs/specs/2026-10-03-merge-v2.md §2, issue #10), user,
2026-10-03: "all the bots who are walking towards a longer friendly should
now relay the longer friendlies position so everyone walks towards the
longer friendly". In the endgame a normal dragon with a merge target sends
TARGET (the target's head, length and sighting round) instead of STATUS;
heard TARGET words go into relay_msgs, which only set the walk target.
"""
import communication
import hyperparameters
import merge
import policy
from helper import Constants

# tile idx -> last round the pearl searches skip it: an ally claimed its pearl over
# sonar (spec docs/specs/2026-10-02-pearl-claims.md §4). Per process, like pearls.veto.
# It lives here, not in pearls, so that board.update can write it on a process's
# first turn without importing pearls (lazy imports); pearls.claimed is this dict.
claimed: dict[int, int] = {}


def _cheb(m, a: int, b: int) -> int:
    """Wrapped Chebyshev distance between tiles a and b."""
    w, h = m.w, m.h
    ay, ax = divmod(a, w)
    by, bx = divmod(b, w)
    dx = abs(ax - bx)
    dy = abs(ay - by)
    return max(min(dx, w - dx), min(dy, h - dy))


def _manh(m, a: int, b: int) -> int:
    """Wrapped Manhattan distance between tiles a and b."""
    w, h = m.w, m.h
    ay, ax = divmod(a, w)
    by, bx = divmod(b, w)
    dx = abs(ax - bx)
    dy = abs(ay - by)
    return min(dx, w - dx) + min(dy, h - dy)


class Intel:
    """This process's sonar memory.

    merge_msgs  this turn's (x, y, length) for the endgame merge: every STATUS
                not naming our own head, and every QUEEN_POS of age 0 as
                (x, y, MAX_LENGTH) (normal dragons only; never an ENEMIES
                word's queen part).
    relay_msgs  this turn's (x, y, length, sighting round) from TARGET words
                (normal dragons, if MERGE_RELAY): a walker's relay of its
                merge target. They feed only merge.suicide_now's
                merge_target.hear (walk only), never should_suicide (spec
                docs/specs/2026-10-03-merge-v2.md §2).
    queen       a normal dragon's (x, y, round) of our queen's head, or None.
    reported    the queen's enemy head tiles reported this turn (age <=
                ENEMY_REPORT_MAX_AGE), each once, none inside her own 7x7 view.
    distress    the queen's: ids of the friendly dragons touching her head
                that she wants dead this turn (set by call_distress, sent
                instead of QUEEN_POS), else []. Cleared every update.
    doomed      a normal dragon's: True if a DISTRESS word this turn names
                our id (normal_turn then sends nothing). Cleared every update.
    claim       a normal dragon's: the pearl tile it is moving towards this
                turn (normal_turn sets it when a route or pearl move is
                sent), else -1. The queen's is always -1. Set to -1 every
                update (spec docs/specs/2026-10-02-pearl-claims.md §2).
    last_claim  the previous turn's claim (update rolls it over), for "first
                claim heard wins".

    update also writes m.reserved, the ring next to our queen's head this
    round (ring; spec docs/specs/2026-10-02-queen-survival.md §3).
    """

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        """Forget everything (a new process, and tests)."""
        self.merge_msgs = []
        self.relay_msgs = []
        self.queen = None
        self.reported = []
        self.distress = []
        self.doomed = False
        self.claim = -1
        self.last_claim = -1

    def update(self, ct, m, now: int, pol) -> None:
        """Read this turn's sonar inbox once and refill merge_msgs, relay_msgs, queen and reported (spec §2).

        A word's age is (now - r4) mod 4; its round is now - age.
          - STATUS: into merge_msgs unless it names our head (ct.get_position():
            our own ray coming back);
          - QUEEN_POS (normal dragons): age 0 into merge_msgs as MAX_LENGTH;
            age <= QUEEN_POS_MAX_AGE offered as the queen's position;
          - ENEMIES, the queen: the enemy slots, age (of the enemy r4) <=
            ENEMY_REPORT_MAX_AGE, union of every report, each tile once, then
            minus every tile within VISION_RADIUS (wrapped Chebyshev) of her
            head: she sees those herself; the queen part is ignored;
          - ENEMIES, a normal dragon: the enemy slots are ignored; the queen
            part (queen x, y, queen r4) is offered like a heard QUEEN_POS
            (age <= QUEEN_POS_MAX_AGE), but never goes into merge_msgs;
          - DISTRESS (normal dragons): doomed if its ids include ct.get_id();
          - PEARL_CLAIM, and QUEEN_CLAIM's claim part (normal dragons, if
            PEARL_CLAIMS): the tile (x, y) goes into `claimed` until round
            now + PEARL_CLAIM_ROUNDS - 1 (this round and the next), keeping a
            later round already there; dropped if off the map or if it is
            our last_claim (user: "first claim heard wins": we were heading
            there already; our own ray coming back is dropped the same way);
          - QUEEN_CLAIM's queen part: exactly a QUEEN_POS word (x, y, r4);
          - TARGET (normal dragons, if MERGE_RELAY; spec
            docs/specs/2026-10-03-merge-v2.md §2): age (now - r16) mod 16;
            (x, y, length, now - age) into relay_msgs if age <=
            MERGE_TARGET_MAX_AGE; handled before the claim test, so a
            type-7 word is never read as a claim;
          - a normal dragon also looks for the queen's head in its own view
            this round (ally head with dragon id 0 or 1, last_seen == now):
            round = now, and it wins a tie with a heard one.
        Newest round wins for the queen's position, the stored one included.
        First of all, last_claim takes last turn's claim and claim is -1.
        Last, m.reserved is refilled: the ring round the queen's head for a
        normal dragon (ring), always empty for the queen.

        Edge cases: the queen ignores QUEEN_POS (her own relayed position) and
        an ENEMIES word's queen part; a normal dragon ignores an ENEMIES
        word's enemy slots; reports are rebuilt from scratch each turn, never
        carried over; age 3 (or any age past the limits) dropped; a position
        off the map (x >= w or y >= h: a false-positive word) or a round
        before 0 dropped, each part of an ENEMIES word on its own (an off-map
        queen part leaves the enemy slots usable, an off-map slot the rest); STATUS outside the endgame is harmless (only
        merge_msgs); the queen ignores DISTRESS; several DISTRESS words naming
        us: doomed once; distress and doomed are cleared first, every turn.
        Claims (spec docs/specs/2026-10-02-pearl-claims.md §4): the queen
        ignores PEARL_CLAIM and QUEEN_CLAIM's claim part (her `claimed` stays
        empty), and a QUEEN_CLAIM's queen part like any QUEEN_POS; a claim
        heard again extends its window, never shortens it; two allies
        claiming the same pearl in the same round each claimed before
        hearing the other, so both keep it; stale entries are never pruned
        (bounded by the map's tiles). PEARL_CLAIMS False: words of type 5
        and 6 are dropped whole (as before they existed), so nothing is
        written.
        TARGET: the queen ignores it; off the map or a round before 0
        dropped; never into merge_msgs (a relay never triggers a suicide);
        a relay of our own old position is ignored later by MergeTarget
        when it is on one of our body tiles or its length is not longer
        than ours now. MERGE_RELAY False:
        words of type 7 are dropped whole.
        """
        self.distress = []
        self.doomed = False
        self.last_claim, self.claim = self.claim, -1    # a new turn: no claim yet (normal_turn sets it)
        is_queen = pol is policy.QUEEN
        pos = ct.get_position()
        w, h = m.w, m.h
        msgs = self.merge_msgs = []
        relays = self.relay_msgs = []
        reported = {}
        q_max = hyperparameters.QUEEN_POS_MAX_AGE
        e_max = hyperparameters.ENEMY_REPORT_MAX_AGE
        claims = hyperparameters.PEARL_CLAIMS
        for word in ct.get_sonar_messages():
            msg = communication.decode(word)
            if msg is None:
                continue
            typ = msg[0]
            if typ == communication.TYPE_TARGET:            # before the claim test: type 7 is never a claim
                if hyperparameters.MERGE_RELAY and not is_queen:
                    x, y = msg[1], msg[2]
                    age = (now - msg[4]) % 16
                    if x < w and y < h and age <= hyperparameters.MERGE_TARGET_MAX_AGE and age <= now:
                        relays.append((x, y, msg[3], now - age))
                continue
            if typ >= communication.TYPE_PEARL_CLAIM:      # PEARL_CLAIM (5) or QUEEN_CLAIM (6)
                if not claims:
                    continue                                # switched off: dropped as before the types existed
                if not is_queen:
                    self._hear_claim(msg[-2], msg[-1], w, h, now)
                if typ == communication.TYPE_PEARL_CLAIM:
                    continue
                typ = communication.TYPE_QUEEN_POS         # QUEEN_CLAIM's queen part: a QUEEN_POS word
            if typ == communication.TYPE_DISTRESS:
                if not is_queen and ct.get_id() in msg[1]:
                    self.doomed = True
                continue
            if typ == communication.TYPE_STATUS:
                if (msg[1], msg[2]) != (pos.x, pos.y):
                    msgs.append(msg[1:])
                continue
            if typ == communication.TYPE_QUEEN_POS:
                x, y = msg[1], msg[2]
                age = (now - msg[3]) % 4
                if is_queen or x >= w or y >= h or age > now:   # age > now: a round before 0, garbage
                    continue
                if age == 0:
                    msgs.append((x, y, communication.MAX_LENGTH))
                if age <= q_max:
                    self._offer(x, y, now - age)
            elif is_queen:                                  # ENEMIES: the enemy slots
                age = (now - msg[2]) % 4
                if age <= e_max and age <= now:
                    for x, y in msg[1]:
                        if x < w and y < h:
                            reported[y * w + x] = None
            else:                                           # ENEMIES: the queen part, not a merge msg
                x, y = msg[3], msg[4]
                age = (now - msg[5]) % 4
                if x < w and y < h and age <= now and age <= q_max:
                    self._offer(x, y, now - age)
        if is_queen:
            head = m.idx(pos.x, pos.y)
            r = Constants.VISION_RADIUS
            self.reported = [t for t in reported if _cheb(m, t, head) > r]
            m.reserved = set()                              # never a ring in her own process
        else:
            self._look(m, pos, now)
            m.reserved = self.ring(m, now)

    def _hear_claim(self, x: int, y: int, w: int, h: int, now: int) -> None:
        """A heard claim for (x, y): `claimed` keeps the tile through round now + PEARL_CLAIM_ROUNDS - 1.

        Edge cases: off the map (x >= w or y >= h: a false-positive word)
        dropped; our own last_claim dropped (first claim heard wins); an
        entry with a later round is kept (a repeat extends, never shortens).
        """
        if x >= w or y >= h:
            return
        t = y * w + x
        if t == self.last_claim:
            return
        until = now + hyperparameters.PEARL_CLAIM_ROUNDS - 1
        if claimed.get(t, -1) < until:
            claimed[t] = until

    def ring(self, m, now: int) -> set:
        """The tiles next to our queen's head this round: m.reserved for a normal dragon.

        User, 2026-10-02: "tell friendly dragons to avoid going near queens
        head maybe consider those tiles blocked in the map itself so that all
        the functions are able to follow this - basically never go adjacent
        to queens head". Spec docs/specs/2026-10-02-queen-survival.md §3.
        Her head is used only as of this round: seen in our view this round
        (_look) or heard by sonar with age 0 (she moves before all our other
        dragons, so that is exact). The ring is her head's 4 neighbours over
        m.nbr (a linked portal counts) that are real tiles (nbr >= 0).

        Edge cases: no stored position, or one older than this round (the
        queen dead, out of touch, or only heard late): empty set, no ring (a
        dragon close enough to block her sees her). Kelp or an unknown portal
        next to her: no tile on that side. The enemy queen never makes a
        ring (_look and QUEEN_POS only know ours).
        """
        q = self.queen
        if q is None or q[2] != now:
            return set()
        b = m.idx(q[0], q[1]) * 4
        return {t for t in m.nbr[b:b + 4] if t >= 0}

    def _offer(self, x: int, y: int, rnd: int) -> None:
        """Keep (x, y, rnd) as the queen's position unless the stored one is newer."""
        if self.queen is None or rnd >= self.queen[2]:
            self.queen = (x, y, rnd)

    def _look(self, m, pos, now: int) -> None:
        """Offer the queen's head if it is in our 7x7 view this round (an ally head with id 0 or 1).

        Ids 0 and 1 are the two queens, one per team, but which team holds id 0
        isn't fixed (the ladder gives it to team B in about half the games), so
        our queen is our dragon with id 0 or 1. occ: bit 0 occupied, bit 1
        team, bit 2 head, bits 3-4 direction, bits 5+ id; masking bits 3-5
        (~0x38) ignores the direction and the id's low bit, so the compare
        passes for an occupied ally head whose id is 0 or 1. Cost: 49 tiles.

        Edge cases: an enemy head with id 0 or 1 never matches (team bit);
        our own head never matches (normal dragons have id >= 2); several
        matches (can't happen): the first scanned wins.
        """
        want = (m.my_team << 1) | 5                  # occupied, our team, head
        occ, last_seen = m.occ, m.last_seen
        w, h = m.w, m.h
        r = Constants.VISION_RADIUS
        for dy in range(-r, r + 1):
            row = ((pos.y + dy) % h) * w
            for dx in range(-r, r + 1):
                t = row + (pos.x + dx) % w
                if occ[t] & ~0x38 == want and last_seen[t] == now:
                    self._offer(t % w, t // w, now)
                    return

    def call_distress(self, ct, m, head: int, now: int) -> None:
        """The queen, splitting with no legal step: store the ids of the friendly
        dragons touching her head as this turn's distress (movement.trapped).

        For each of her head's 4 neighbours (m.nbr >= 0), N, E, S, W order: a
        segment seen this round (occ != 0, last_seen == now) of our team
        (occ bit 1 == m.my_team) whose id (occ >> 5) isn't hers (ct.get_id());
        distinct ids, at most 3 in practice (her neck is one neighbour).

        Edge cases: head unknown (< 0): none; trapped only by enemies, kelp or
        her own body: none ([] sends QUEEN_POS as usual); her split child this
        turn isn't in occ yet (and is her rear, not next to her head).
        """
        ids = []
        if head >= 0:
            nbr, occ, last_seen = m.nbr, m.occ, m.last_seen
            team, me = m.my_team, ct.get_id()
            for d in range(4):
                t = nbr[head * 4 + d]
                if t < 0:
                    continue
                v = occ[t]
                if v and last_seen[t] == now and (v >> 1) & 1 == team:
                    did = v >> 5
                    if did != me and did not in ids:
                        ids.append(did)
        self.distress = ids

    def queen_xy(self, now: int):
        """(x, y) of the queen's head while her stored round is at most QUEEN_POS_MAX_AGE old, else None (and forgets it)."""
        q = self.queen
        if q is None:
            return None
        if now - q[2] > hyperparameters.QUEEN_POS_MAX_AGE:
            self.queen = None
            return None
        return q[0], q[1]

    def enemies_near_queen(self, m, q, now: int) -> list:
        """(x, y) of the enemy heads seen this round within ENEMY_REPORT_RADIUS of q = (x, y), closest MAX_REPORTED (3) first.

        Heads: m.enemy_view, occ bit 2, last_seen == now, each tile once.
        Closest: wrapped Chebyshev to q, then wrapped Manhattan, then tile index.
        Only heads are reported (bodies can't attack).
        """
        qt = m.idx(q[0], q[1])
        occ, last_seen = m.occ, m.last_seen
        rad = hyperparameters.ENEMY_REPORT_RADIUS
        cands = []
        done = set()
        for t in m.enemy_view:
            if not occ[t] & 4 or t in done or last_seen[t] != now:    # bit 2: is_head
                continue
            done.add(t)
            c = _cheb(m, t, qt)
            if c <= rad:
                cands.append((c, _manh(m, t, qt), t))
        cands.sort()
        return [m.xy(t) for _, _, t in cands[:communication.MAX_REPORTED]]

    def send(self, ct, m, body, now: int, pol) -> None:
        """Send this turn's one word in all four directions (spec §3). Call after body.predict.

        "Our head" is the head after this turn's move, body.predicted[-1].
        The queen: DISTRESS(distress) on a turn she called one (call_distress),
        else QUEEN_POS(her head, now), endgame included.
        A normal dragon, the first that applies (merge > enemies > relay >
        pearl claim; spec docs/specs/2026-10-02-pearl-claims.md §3):
          0. endgame (merge.merging), MERGE_RELAY and a merge target (the
             walk's test, merge_target.get(now, our length) not None):
             TARGET(its x, y, length and sighting round), not STATUS
             (spec docs/specs/2026-10-03-merge-v2.md §2), whether or not
             this turn's action is the walk, our head known or not;
          1. endgame (merge.merging) with our head known: STATUS(head, length);
          2. it knows the queen and sees enemy heads within
             ENEMY_REPORT_RADIUS of her: ENEMIES (closest 3), r4 = now, with
             her stored position and stored round as the queen part (the
             position the box was measured from);
          3. it knows the queen: QUEEN_CLAIM(her stored position and round,
             our claim) if we claimed a pearl this turn (claim >= 0, set by
             normal_turn), else the QUEEN_POS relay with her stored round;
          4. it claimed a pearl this turn: PEARL_CLAIM(claim);
          5. nothing.

        Edge cases: head unknown (no predicted body, or its head < 0): the
        queen sends nothing; a normal dragon in the endgame without a
        target falls through to 2/3/4. In the endgame normal dragons send
        only TARGET or STATUS, so reports, queen relays and claims stop (a
        walker that heard the queen relays her as TARGET, length 1023). A
        dragon that suicides this turn sends nothing: the engine casts no
        sonar for a dead dragon. MERGE_RELAY False: walkers send STATUS
        as before. The box is measured from the queen's stored
        position (up to QUEEN_POS_MAX_AGE rounds old). A claim never goes out
        with ENEMIES or STATUS (those turns it is lost), and claims are never
        relayed: only our own claim of this turn. The queen's claim is always
        -1 and her branch never reads it. PEARL_CLAIMS False: normal_turn
        never sets a claim, so the words are the same as before claims.
        """
        tiles = body.predicted
        head = tiles[-1] if tiles else -1
        if pol is policy.QUEEN:
            if self.distress:
                communication.send_all(ct, communication.encode_distress(self.distress))
            elif head >= 0:
                x, y = m.xy(head)
                communication.send_all(ct, communication.encode_queen(x, y, now))
            return
        if merge.merging(now):
            target = communication.merge_target
            if hyperparameters.MERGE_RELAY and target.get(now, ct.get_length()) is not None:
                tx, ty, tlen, trnd = target.best
                communication.send_all(ct, communication.encode_target(tx, ty, tlen, trnd))
                return
            if head >= 0:
                x, y = m.xy(head)
                communication.send_all(ct, communication.encode_status(x, y, len(tiles)))
                return
        q = self.queen_xy(now)
        claim = self.claim
        if q is None:
            if claim >= 0:
                cx, cy = m.xy(claim)
                communication.send_all(ct, communication.encode_claim(cx, cy))
            return
        xys = self.enemies_near_queen(m, q, now)
        if xys:
            communication.send_all(ct, communication.encode_enemies(xys, now, q[0], q[1], self.queen[2]))
            return
        if claim >= 0:
            cx, cy = m.xy(claim)
            communication.send_all(ct, communication.encode_queen_claim(q[0], q[1], self.queen[2], cx, cy))
            return
        communication.send_all(ct, communication.encode_queen(q[0], q[1], self.queen[2]))


# The one memory for this process: main updates it every turn and sends from it.
board = Intel()
