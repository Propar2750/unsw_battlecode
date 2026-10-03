"""
Sonar messages between our dragons: typed packets with a checksum.

Spec docs/specs/2026-10-02-sonar.md §1. One message is one u64 word:

     63   61 60                                       6 5       0
    +-------+------------------------------------------+---------+
    | type 3|               payload 55                 | check 6 |
    +-------+------------------------------------------+---------+

    type      TYPE_QUEEN_POS (1), TYPE_ENEMIES (2), TYPE_STATUS (3),
              TYPE_DISTRESS (4), TYPE_PEARL_CLAIM (5), TYPE_QUEEN_CLAIM (6) or
              TYPE_TARGET (7); 0 is never sent (the all-zero word would pass
              the check)
    payload   the type's fields, packed from bit 60 downwards in the order
              below; unused low payload bits are 0
    check     the number of 1-bits in bits 63..6 (0..58, fits in 6 bits): the
              user's "sum of all the earlier 58 bits"

    type 1 QUEEN_POS  x 6, y 6, r4 2                     where the queen's head is
    type 2 ENEMIES    n-1 2, 3 slots of (x 6, y 6), r4 2, enemy heads near the queen, plus
                      queen x 6, queen y 6, queen r4 2     the queen's position the sender
                                                          measured them from, with its own
                                                          round (spec amendment 2026-10-02)
    type 3 STATUS     x 6, y 6, length 10                 endgame merge (x, y, length)
    type 4 DISTRESS   n-1 2, 3 slots of id 16               dragons the trapped queen wants dead
                                                          (docs/specs/2026-10-02-distress.md §2)
    type 5 PEARL_CLAIM  x 6, y 6                          "I am heading for the pearl on (x, y)
                                                          this turn" (docs/specs/2026-10-02-pearl-claims.md §1)
    type 6 QUEEN_CLAIM  queen x 6, queen y 6, queen r4 2, a QUEEN_POS relay and a PEARL_CLAIM
                        claim x 6, claim y 6              in one word; the queen part means
                                                          exactly what a QUEEN_POS word means
    type 7 TARGET     x 6, y 6, length 10, r16 4          a longer ally's head at (x, y), true in
                                                          round r16 (mod 16): an endgame walker's
                                                          relay of its merge target
                                                          (docs/specs/2026-10-03-merge-v2.md §2)

    r4 is the round the information was true, mod 4: the receiver's age is
    (now - r4) mod 4. A relayed word keeps the original r4, so it ages
    correctly over any number of hops. Claims carry no round: the receiver
    counts their window from when it hears them, and they are never relayed.
    TARGET carries r16, the sighting round mod 16: the receiver's age is
    (now - r16) mod 16, and a relay is only sent while its age is at most
    MERGE_TARGET_MAX_AGE (7), so mod 16 is enough.

Sonars are cast after the sender's action, so the sender describes its head
after this turn's move (intel.board.send, after body.predict). The receiver
reads them at the start of its turn (intel.board.update).

Endgame merge v2 (docs/specs/2026-10-03-merge-v2.md): should_suicide takes
an equal-length tie rule (ties), and MergeTarget keeps the round a target's
position was true and hears TARGET relays as well as direct messages.

Edge cases handled here:
    - words from the other team or garbage: dropped unless the check matches
      and the type is 1..7 (an ENEMIES or a DISTRESS with n-1 = 3,
      four entries, is dropped too: only 3 slots); a random word passes about 10% of the time
      (check ~1/9 x type 7/8; 8% before TARGET, 5% before the claim types), a known, accepted
      false positive: a false claim blacklists a random tile for
      PEARL_CLAIM_ROUNDS rounds, which is harmless, and a false TARGET sets
      a wrong merge walk target for at most MERGE_TARGET_MAX_AGE rounds;
    - STATUS and TARGET length > 1023: capped (MAX_LENGTH), never spills into y or r16;
    - x, y outside 0..63: masked to 6 bits (cannot happen on a legal map);
    - encode_enemies with more than MAX_REPORTED positions packs the first
      MAX_REPORTED; with none is not allowed (callers never send an empty report);
      the queen part is always filled (a sender knows her position: the box
      round her needs it) and decoded as is: an off-map queen x/y is the
      receiver's to drop (intel.py), the enemy slots stay usable;
    - encode_distress with more than MAX_DISTRESS ids packs the first
      MAX_DISTRESS; with none is not allowed (the queen only sends a non-empty
      list); ids >= 65536 are masked to 16 bits (cannot happen in practice).
"""
import hyperparameters
from helper import Constants, Direction

TYPE_QUEEN_POS = 1
TYPE_ENEMIES = 2
TYPE_STATUS = 3
TYPE_DISTRESS = 4
TYPE_PEARL_CLAIM = 5
TYPE_QUEEN_CLAIM = 6
TYPE_TARGET = 7
MAX_LENGTH = (1 << 10) - 1
MAX_REPORTED = 3          # enemy positions one ENEMIES word holds (fixed by the packet; the queen's position takes the 4th slot)
MAX_DISTRESS = 3          # dragon ids one DISTRESS word holds (fixed by the packet; her neck takes a 4th side)

_DIRS = (Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST)


def checksum(word: int) -> int:
    """The number of 1-bits in bits 63..6 of word."""
    return bin(word >> 6).count("1")


def _seal(typ: int, fields) -> int:
    """The word of type typ whose payload is fields ((value, bits), packed from bit 60 down), with its check."""
    word = typ << 61
    pos = 61
    for value, bits in fields:
        pos -= bits
        word |= (value & ((1 << bits) - 1)) << pos
    return word | checksum(word)


def encode_queen(x: int, y: int, rnd: int) -> int:
    """QUEEN_POS: the queen's head at (x, y) in round rnd."""
    return _seal(TYPE_QUEEN_POS, ((x, 6), (y, 6), (rnd, 2)))


def encode_enemies(xys, rnd: int, qx: int, qy: int, qrnd: int) -> int:
    """ENEMIES: the first MAX_REPORTED (x, y) of xys (at least one), seen in round rnd,
    and the queen's head (qx, qy) as the sender stored it, true in round qrnd.

    Bits from 60 down: n-1 2, 3 slots of (x 6, y 6) (unused slots 0), r4 2,
    queen x 6, queen y 6, queen r4 2; bit 6 is 0.
    """
    xys = list(xys)[:MAX_REPORTED]
    fields = [(len(xys) - 1, 2)]
    for i in range(MAX_REPORTED):
        x, y = xys[i] if i < len(xys) else (0, 0)
        fields.append((x, 6))
        fields.append((y, 6))
    fields.append((rnd, 2))
    fields.append((qx, 6))
    fields.append((qy, 6))
    fields.append((qrnd, 2))
    return _seal(TYPE_ENEMIES, fields)


def encode_status(x: int, y: int, length: int) -> int:
    """STATUS: a head at (x, y) with that length (capped at MAX_LENGTH)."""
    return _seal(TYPE_STATUS, ((x, 6), (y, 6), (min(length, MAX_LENGTH), 10)))


def encode_distress(ids) -> int:
    """DISTRESS: the first MAX_DISTRESS dragon ids of ids (at least one), each masked to 16 bits."""
    ids = list(ids)[:MAX_DISTRESS]
    fields = [(len(ids) - 1, 2)]
    for i in range(MAX_DISTRESS):
        fields.append((ids[i] if i < len(ids) else 0, 16))
    return _seal(TYPE_DISTRESS, fields)


def encode_claim(x: int, y: int) -> int:
    """PEARL_CLAIM: we are heading for the pearl on (x, y) this turn (no round: the
    receiver counts from when it hears it; spec docs/specs/2026-10-02-pearl-claims.md §1)."""
    return _seal(TYPE_PEARL_CLAIM, ((x, 6), (y, 6)))


def encode_queen_claim(qx: int, qy: int, qrnd: int, cx: int, cy: int) -> int:
    """QUEEN_CLAIM: a QUEEN_POS relay (the queen's head (qx, qy), true in round qrnd)
    and a PEARL_CLAIM for (cx, cy) in one word.

    Bits from 60 down: queen x 6, queen y 6, queen r4 2, claim x 6, claim y 6;
    bits 34..6 are 0.
    """
    return _seal(TYPE_QUEEN_CLAIM, ((qx, 6), (qy, 6), (qrnd, 2), (cx, 6), (cy, 6)))


def encode_target(x: int, y: int, length: int, rnd: int) -> int:
    """TARGET: a longer ally's head at (x, y) with that length (capped at MAX_LENGTH),
    true in round rnd (sent as rnd mod 16; spec docs/specs/2026-10-03-merge-v2.md §2).

    Bits from 60 down: x 6, y 6, length 10, r16 4; bits 34..6 are 0.
    """
    return _seal(TYPE_TARGET, ((x, 6), (y, 6), (min(length, MAX_LENGTH), 10), (rnd, 4)))


def decode(word: int):
    """None if the word isn't ours, else (TYPE_QUEEN_POS, x, y, r4),
    (TYPE_ENEMIES, [(x, y), ...], r4, qx, qy, qr4), (TYPE_STATUS, x, y, length),
    (TYPE_DISTRESS, [id, ...]), (TYPE_PEARL_CLAIM, x, y),
    (TYPE_QUEEN_CLAIM, qx, qy, qr4, cx, cy) or (TYPE_TARGET, x, y, length, r16)."""
    if word < 0 or word >> 64 or word & 0x3F != checksum(word):
        return None
    typ = word >> 61
    if typ == TYPE_QUEEN_POS:
        return typ, (word >> 55) & 0x3F, (word >> 49) & 0x3F, (word >> 47) & 3
    if typ == TYPE_ENEMIES:
        n = ((word >> 59) & 3) + 1
        if n > MAX_REPORTED:
            return None
        xys = [((word >> (53 - 12 * i)) & 0x3F, (word >> (47 - 12 * i)) & 0x3F) for i in range(n)]
        return typ, xys, (word >> 21) & 3, (word >> 15) & 0x3F, (word >> 9) & 0x3F, (word >> 7) & 3
    if typ == TYPE_STATUS:
        return typ, (word >> 55) & 0x3F, (word >> 49) & 0x3F, (word >> 39) & 0x3FF
    if typ == TYPE_DISTRESS:
        n = ((word >> 59) & 3) + 1
        if n > MAX_DISTRESS:
            return None
        return typ, [(word >> (43 - 16 * i)) & 0xFFFF for i in range(n)]
    if typ == TYPE_PEARL_CLAIM:
        return typ, (word >> 55) & 0x3F, (word >> 49) & 0x3F
    if typ == TYPE_QUEEN_CLAIM:
        return (typ, (word >> 55) & 0x3F, (word >> 49) & 0x3F, (word >> 47) & 3,
                (word >> 41) & 0x3F, (word >> 35) & 0x3F)
    if typ == TYPE_TARGET:
        return typ, (word >> 55) & 0x3F, (word >> 49) & 0x3F, (word >> 39) & 0x3FF, (word >> 35) & 0xF
    return None


def send_all(ct, word: int) -> None:
    """Send word in all four directions (one sonar per direction per turn)."""
    for d in _DIRS:
        ct.send_sonar(d, word)


def should_suicide(msgs, x: int, y: int, length: int, w: int, h: int, ties: bool = False) -> bool:
    """Endgame merge: True if some ally in msgs is longer than us (or, with ties, as long
    as us) and its head is within vision range of ours (|dx|, |dy| <= VISION_RADIUS,
    wrapped round the map).

    Dying drops a pearl on every second segment from our head; in vision range the
    longer ally sees them and its normal pearl search eats them, so the team's
    longest dragon grows for the round-500 tiebreak.

    msgs: (x, y, length) of allies heard directly this turn (STATUS words and the
    queen's QUEEN_POS of age 0, our own left out; never relayed TARGETs). w, h: map
    size. ties: an equal ally counts too (spec docs/specs/2026-10-03-merge-v2.md §1;
    merge.suicide_now passes it when MERGE_EQUAL_DIES and we have no merge target).

    Edge cases:
      - equal lengths: nobody dies unless ties (then the one that hears the other
        first dies; the dead one sends nothing, so the pair can't both die);
      - lengths are capped at 1023 in the message, so a sender over 1023 counts as 1023;
      - no messages: False.
    """
    r = Constants.VISION_RADIUS
    for ox, oy, olen in msgs:
        if olen < length or (olen == length and not ties):
            continue
        dx = abs(ox - x) % w
        dy = abs(oy - y) % h
        if min(dx, w - dx) <= r and min(dy, h - dy) <= r:
            return True
    return False


class MergeTarget:
    """The ally we last heard that is longer than us: where a shorter dragon walks to merge into it.

    best is (x, y, length, sighting round), or None. The sighting round is
    the round the position was true (spec docs/specs/2026-10-03-merge-v2.md
    §2): the round heard for a direct message (STATUS, or the queen's
    QUEEN_POS of age 0), the carried round for a relayed TARGET.

    Edge cases:
      - this turn's best candidate (below) replaces the remembered target
        only if (user: "Longer or not older") the remembered one is not
        valid (none, its sighting round more than MERGE_TARGET_MAX_AGE
        rounds old, or no longer longer than us), or the candidate is
        longer, or its sighting round is >= the remembered one's. A direct
        message carries round now, so it always replaces (new signals
        win); an older relayed sighting never overwrites a fresher target;
      - among this turn's such messages the longest wins; on equal length
        the newest sighting round wins; on equal length and round the last
        read (direct messages are read before relays);
      - messages from allies not longer than us are ignored, so they never
        cancel a valid target;
      - messages whose (x, y) is one of our own body tiles at the start of
        the turn are ignored (user: "Ignore targets on our body"): after a
        split a relay of our own old head is longer than us; filtered at
        hearing only, the remembered target is not re-checked later;
      - a relay whose sighting round is more than MERGE_TARGET_MAX_AGE
        rounds old is ignored on hearing (intel drops those already);
      - no such message: the remembered ally is kept until its sighting
        round is more than MERGE_TARGET_MAX_AGE rounds old, then dropped;
      - lengths are capped at 1023 in the message, like should_suicide.
    """

    def __init__(self) -> None:
        self.best = None

    def hear(self, msgs, now: int, length: int, relays=(), own=(), w: int = 0) -> None:
        """Remember the longest ally longer than length (ours) heard this turn, newest
        sighting first on equal length, if it is longer or not older than the
        remembered one (or that one is no longer valid); else keep the old one.

        msgs: (x, y, length) heard directly this turn, true in round now.
        relays: (x, y, length, sighting round) from TARGET words (intel.board.relay_msgs).
        own: our body's tile indices (y * w + x) at the start of the turn, w the map
        width; a message on one of them is ignored.
        """
        max_age = hyperparameters.MERGE_TARGET_MAX_AGE
        new = None
        for x, y, n in msgs:
            if n > length and (new is None or n > new[2] or (n == new[2] and now >= new[3])) \
                    and y * w + x not in own:
                new = (x, y, n, now)
        for x, y, n, rnd in relays:
            if n > length and now - rnd <= max_age and (
                    new is None or n > new[2] or (n == new[2] and rnd >= new[3])) \
                    and y * w + x not in own:
                new = (x, y, n, rnd)
        b = self.best
        if new is not None and (b is None or now - b[3] > max_age or b[2] <= length
                                or new[2] > b[2] or new[3] >= b[3]):
            self.best = new
        elif b is not None and now - b[3] > max_age:
            self.best = None

    def get(self, now: int, length: int):
        """(x, y) of the remembered ally's head if its sighting round is within
        MERGE_TARGET_MAX_AGE rounds and it is longer than length (ours), else None."""
        b = self.best
        if b is None or now - b[3] > hyperparameters.MERGE_TARGET_MAX_AGE or b[2] <= length:
            return None
        return b[0], b[1]


# The one memory for this process: main feeds it every merging turn.
merge_target = MergeTarget()
