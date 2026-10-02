"""What each dragon learns from sonar, and what it sends: the queen's position, enemy reports, endgame status.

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
"""
import communication
import hyperparameters
import merge
import policy
from helper import Constants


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
                (x, y, MAX_LENGTH) (normal dragons only).
    queen       a normal dragon's (x, y, round) of our queen's head, or None.
    reported    the queen's enemy head tiles reported this turn (age <=
                ENEMY_REPORT_MAX_AGE), each once, none inside her own 7x7 view.
    """

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        """Forget everything (a new process, and tests)."""
        self.merge_msgs = []
        self.queen = None
        self.reported = []

    def update(self, ct, m, now: int, pol) -> None:
        """Read this turn's sonar inbox once and refill merge_msgs, queen and reported (spec §2).

        A word's age is (now - r4) mod 4; its round is now - age.
          - STATUS: into merge_msgs unless it names our head (ct.get_position():
            our own ray coming back);
          - QUEEN_POS (normal dragons): age 0 into merge_msgs as MAX_LENGTH;
            age <= QUEEN_POS_MAX_AGE offered as the queen's position;
          - ENEMIES (the queen): age <= ENEMY_REPORT_MAX_AGE, union of every
            report, each tile once, then minus every tile within VISION_RADIUS
            (wrapped Chebyshev) of her head: she sees those herself;
          - a normal dragon also looks for the queen's head in its own view
            this round (ally head with dragon id m.my_team, last_seen == now):
            round = now, and it wins a tie with a heard one.
        Newest round wins for the queen's position, the stored one included.

        Edge cases: the queen ignores QUEEN_POS (her own relayed position); a
        normal dragon ignores ENEMIES; reports are rebuilt from scratch each
        turn, never carried over; age 3 (or any age past the limits) dropped;
        a position off the map (x >= w or y >= h: a false-positive word) or a
        round before 0 dropped; STATUS outside the endgame is harmless (only
        merge_msgs).
        """
        is_queen = pol is policy.QUEEN
        pos = ct.get_position()
        w, h = m.w, m.h
        msgs = self.merge_msgs = []
        reported = {}
        q_max = hyperparameters.QUEEN_POS_MAX_AGE
        e_max = hyperparameters.ENEMY_REPORT_MAX_AGE
        for word in ct.get_sonar_messages():
            msg = communication.decode(word)
            if msg is None:
                continue
            typ = msg[0]
            if typ == communication.TYPE_STATUS:
                if (msg[1], msg[2]) != (pos.x, pos.y):
                    msgs.append(msg[1:])
                continue
            age = (now - msg[-1]) % 4
            if age > now:
                continue                                    # a round before 0: garbage
            if typ == communication.TYPE_QUEEN_POS:
                x, y = msg[1], msg[2]
                if is_queen or x >= w or y >= h:
                    continue
                if age == 0:
                    msgs.append((x, y, communication.MAX_LENGTH))
                if age <= q_max:
                    self._offer(x, y, now - age)
            elif is_queen and age <= e_max:                 # ENEMIES
                for x, y in msg[1]:
                    if x < w and y < h:
                        reported[y * w + x] = None
        if is_queen:
            head = m.idx(pos.x, pos.y)
            r = Constants.VISION_RADIUS
            self.reported = [t for t in reported if _cheb(m, t, head) > r]
        else:
            self._look(m, pos, now)

    def _offer(self, x: int, y: int, rnd: int) -> None:
        """Keep (x, y, rnd) as the queen's position unless the stored one is newer."""
        if self.queen is None or rnd >= self.queen[2]:
            self.queen = (x, y, rnd)

    def _look(self, m, pos, now: int) -> None:
        """Offer the queen's head if it is in our 7x7 view this round (an ally head with id m.my_team).

        Our queen is the lowest id on our team: 0 for team A (my_team 0), 1 for
        team B (my_team 1). occ: bit 0 occupied, bit 1 team, bit 2 head, bits
        3-4 direction (ignored here), bits 5+ id. Cost: 49 tiles.
        """
        team = m.my_team
        want = (team << 5) | (team << 1) | 5
        occ, last_seen = m.occ, m.last_seen
        w, h = m.w, m.h
        r = Constants.VISION_RADIUS
        for dy in range(-r, r + 1):
            row = ((pos.y + dy) % h) * w
            for dx in range(-r, r + 1):
                t = row + (pos.x + dx) % w
                if occ[t] & ~0x18 == want and last_seen[t] == now:
                    self._offer(t % w, t // w, now)
                    return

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
        """(x, y) of the enemy heads seen this round within ENEMY_REPORT_RADIUS of q = (x, y), closest 4 first.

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
        The queen: QUEEN_POS(her head, now) every turn, endgame included.
        A normal dragon, the first that applies (merge > enemies > relay):
          1. endgame (merge.merging) with our head known: STATUS(head, length);
          2. it knows the queen and sees enemy heads within
             ENEMY_REPORT_RADIUS of her: ENEMIES (closest 4), r4 = now;
          3. it knows the queen: QUEEN_POS relay with her stored round;
          4. nothing.

        Edge cases: head unknown (no predicted body, or its head < 0): the
        queen sends nothing; a normal dragon in the endgame falls through to
        2/3. In the endgame normal dragons send only STATUS, so reports and
        relays stop. The box is measured from the queen's stored position
        (up to QUEEN_POS_MAX_AGE rounds old).
        """
        tiles = body.predicted
        head = tiles[-1] if tiles else -1
        if pol is policy.QUEEN:
            if head >= 0:
                x, y = m.xy(head)
                communication.send_all(ct, communication.encode_queen(x, y, now))
            return
        if head >= 0 and merge.merging(now):
            x, y = m.xy(head)
            communication.send_all(ct, communication.encode_status(x, y, len(tiles)))
            return
        q = self.queen_xy(now)
        if q is None:
            return
        xys = self.enemies_near_queen(m, q, now)
        if xys:
            communication.send_all(ct, communication.encode_enemies(xys, now))
            return
        communication.send_all(ct, communication.encode_queen(q[0], q[1], self.queen[2]))


# The one memory for this process: main updates it every turn and sends from it.
board = Intel()
