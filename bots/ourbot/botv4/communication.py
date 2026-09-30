"""
Sonar messages between our dragons: each one says where an ally's head is and how long it is.

One message is one u64 word:

     63           48 47   42 41   36 35       26 25              0
    +---------------+-------+-------+-----------+----------------+
    |  TEAM_TAG 16  |  x 6  |  y 6  | length 10 |   unused 26    |
    +---------------+-------+-------+-----------+----------------+

    TEAM_TAG  fixed; a word whose top 16 bits differ is not ours (enemy sonars
              reach us too), so decode drops it
    x, y      the sender's head, 0..63 (maps are at most 64 x 64)
    length    the sender's length, capped at 1023
    unused    zero; free for later fields

Sonars are cast after the sender's action, so send the head and length the
dragon has AFTER this turn's move (SelfBody.predicted), i.e. call send_all
after body.predict and before end_turn. The receiver reads them at the start
of its next turn, before the sender moves again, so what it reads is current.

Edge cases handled here:
    - words from the other team or garbage: tag mismatch -> dropped;
    - our own ray coming back (it hit our body, or wrapped round the map): at
      the start of our turn our head is exactly where we said it was, so a
      message naming our own head is ours -> dropped by read();
    - length > 1023: capped, so it never spills into the y bits;
    - x, y outside 0..63: masked to 6 bits (cannot happen on a legal map).
"""
import hyperparameters
from helper import Constants, Direction

TEAM_TAG = 0xB07A
MAX_LENGTH = (1 << 10) - 1

_DIRS = (Direction.NORTH, Direction.EAST, Direction.SOUTH, Direction.WEST)


def encode(x: int, y: int, length: int) -> int:
    """The u64 word for a head at (x, y) with that length."""
    return ((TEAM_TAG << 48) | ((x & 0x3F) << 42) | ((y & 0x3F) << 36)
            | (min(length, MAX_LENGTH) << 26))


def decode(word: int) -> tuple[int, int, int] | None:
    """(x, y, length) if the word is ours, else None."""
    if word >> 48 != TEAM_TAG:
        return None
    return (word >> 42) & 0x3F, (word >> 36) & 0x3F, (word >> 26) & 0x3FF


def send_all(ct, x: int, y: int, length: int) -> None:
    """Send our (x, y, length) in all four directions."""
    word = encode(x, y, length)
    for d in _DIRS:
        ct.send_sonar(d, word)


def read(ct) -> list[tuple[int, int, int]]:
    """(x, y, length) of every ally message that reached us since our last turn,
    in the order they were sent, without our own."""
    pos = ct.get_position()
    out = []
    for word in ct.get_sonar_messages():
        msg = decode(word)
        if msg is not None and (msg[0], msg[1]) != (pos.x, pos.y):
            out.append(msg)
    return out


def should_suicide(msgs, x: int, y: int, length: int, w: int, h: int) -> bool:
    """Endgame merge: True if some ally in msgs is longer than us and its head is
    within vision range of ours (|dx|, |dy| <= VISION_RADIUS, wrapped round the map).

    Dying drops a pearl on every second segment from our head; in vision range the
    longer ally sees them and its normal pearl search eats them, so the team's
    longest dragon grows for the round-500 tiebreak.

    msgs: (x, y, length) from read(). w, h: map size.

    Edge cases:
      - equal lengths: nobody dies (strictly longer only);
      - lengths are capped at 1023 in the message, so a sender over 1023 counts as 1023;
      - no messages: False.
    """
    r = Constants.VISION_RADIUS
    for ox, oy, olen in msgs:
        if olen <= length:
            continue
        dx = abs(ox - x) % w
        dy = abs(oy - y) % h
        if min(dx, w - dx) <= r and min(dy, h - dy) <= r:
            return True
    return False


class MergeTarget:
    """The ally we last heard that is longer than us: where a shorter dragon walks to merge into it.

    best is (x, y, length, round heard), or None.

    Edge cases:
      - new signals override old ones: any message this turn from an ally
        longer than us replaces the remembered one, even a longer one;
      - among this turn's such messages the longest wins, ties the last read;
      - messages from allies not longer than us are ignored, so they never
        cancel a valid target;
      - no such message: the remembered ally is kept until it is older than
        MERGE_TARGET_MAX_AGE rounds, then dropped;
      - lengths are capped at 1023 in the message, like should_suicide.
    """

    def __init__(self) -> None:
        self.best = None

    def hear(self, msgs, now: int, length: int) -> None:
        """Remember the longest ally in msgs ((x, y, length) from read()) longer than
        length (ours), heard at round now; keep the old one if there is none."""
        new = None
        for x, y, n in msgs:
            if n > length and (new is None or n >= new[2]):
                new = (x, y, n, now)
        if new is not None:
            self.best = new
        elif self.best is not None and now - self.best[3] > hyperparameters.MERGE_TARGET_MAX_AGE:
            self.best = None

    def get(self, now: int, length: int):
        """(x, y) of the remembered ally's head if it was heard within MERGE_TARGET_MAX_AGE
        rounds and is longer than length (ours), else None."""
        b = self.best
        if b is None or now - b[3] > hyperparameters.MERGE_TARGET_MAX_AGE or b[2] <= length:
            return None
        return b[0], b[1]


# The one memory for this process: main feeds it every merging turn.
merge_target = MergeTarget()
