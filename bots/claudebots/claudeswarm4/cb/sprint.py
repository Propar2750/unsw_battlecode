"""Exact simulation of one turn's MOVE, single step or sprint (several directions).

The engine applies a MOVE's steps in order (documentation/official/movement.md,
execution-order.md); for step k (1-based):
  1. k > 1: the dragon must pay one segment. A dragon of length 2 cannot and dies
     ("no valid action"): DEAD_UNPAID.
  2. The destination is across the edge faced: kelp kills (DEAD_KELP), a linked portal
     leads out of its partner, otherwise the wrapped neighbour.
  3. The destination is checked against our own body first, INCLUDING the tile of the
     tail, which has not moved yet (DEAD_SELF); then against other dragons: another
     dragon's head there kills both (HEAD_ON, with that dragon's id), any other segment
     kills only us (DEAD_BODY).
  4. The head moves. A pearl there is eaten and the tail does not advance, otherwise
     the tail advances; if k > 1 one further tail segment is removed.
So a dragon of length L can take at most L - 1 steps, plus one per pearl eaten on the
way, and each later step is checked against the body as the previous step left it.

Nothing else moves during our turn (dragons act one at a time, execution-order.md), so
every foreign segment and head in the window stays where it is for the whole MOVE:
`blocked` and `heads` are static, and a head-on found here is certain.

API (ints and tuples only; no objects, cheap in the judge):
  advance(nbr, body, length, eaten, k, d, blocked, heads, pearls, visible)
      -> (status, body, length, eaten, victim)   one step, the rules above
  simulate(nbr, body, blocked, heads, pearls, visible, dirs, length=None)
      -> (status, steps, victim, body, length, eaten)   a whole MOVE
where
  nbr      WorldMap.nbr (destination per slot; NBR_BLOCKED kelp, NBR_UNLINKED portal)
  body     our segments, head first, as a tuple; may be a prefix of the true body
           (OwnBody.segments of a long dragon): `length` is then the true length and
           the list is only cut once it is longer than that
  blocked  set of tiles holding a segment that is not in `body` (other dragons, and our
           own visible segments beyond a known prefix); heads may be in it or not
  heads    dict tile -> dragon id of every other head in view, teammates included
           (a head-on with a teammate is reported like any other: the caller rejects it)
  pearls   set of tiles with a pearl now; a pearl is eaten once (`eaten`, a tuple)
  visible  set of the window's tiles: a destination outside it is UNKNOWN
Statuses: OK (every step taken), DEAD_SELF, DEAD_BODY, DEAD_KELP, DEAD_UNPAID, UNKNOWN
(an unlinked portal, or a tile outside the window), HEAD_ON (victim = the other id).
simulate's `steps` is the 1-based step the MOVE ended on (len(dirs) when OK), and
`body`/`length`/`eaten` are as the last completed step left them.

Edge cases: an empty `dirs` is OK with 0 steps; a step whose destination is our own
head tile (a 1-wide wrap) is DEAD_SELF; the death checks run in the engine's order
(pay, edge, own body, head, other body), so a length-2 dragon's second step is
DEAD_UNPAID even onto an enemy head; a pearl on the first step grows us by one, a pearl
on a later step pays for that step (length unchanged).
"""
from .world import NBR_BLOCKED

OK, DEAD_SELF, DEAD_BODY, DEAD_KELP, DEAD_UNPAID, UNKNOWN, HEAD_ON = 0, 1, 2, 3, 4, 5, 6
STATUS_NAMES = ("ok", "dead-self", "dead-body", "dead-kelp", "dead-unpaid", "unknown", "head-on")


def advance(nbr, body: tuple, length: int, eaten: tuple, k: int, d: int, blocked, heads: dict,
            pearls, visible):
    """Step k (1-based) of a MOVE in direction d. Returns (status, body, length, eaten,
    victim); on anything but OK the body is returned unchanged and victim is the other
    dragon's id for HEAD_ON, else -1. See the module docstring."""
    if k > 1 and length <= 2:
        return DEAD_UNPAID, body, length, eaten, -1
    dest = nbr[body[0] * 4 + d]
    if dest < 0:
        return (DEAD_KELP if dest == NBR_BLOCKED else UNKNOWN), body, length, eaten, -1
    if dest not in visible:
        return UNKNOWN, body, length, eaten, -1
    if dest in body:
        return DEAD_SELF, body, length, eaten, -1
    victim = heads.get(dest)
    if victim is not None:
        return HEAD_ON, body, length, eaten, victim
    if dest in blocked:
        return DEAD_BODY, body, length, eaten, -1
    if dest in pearls and dest not in eaten:
        eaten = eaten + (dest,)
        length += 1
    if k > 1:
        length -= 1
    return OK, ((dest,) + body)[:length], length, eaten, -1


def simulate(nbr, body, blocked, heads: dict, pearls, visible, dirs, length: int | None = None):
    """A whole MOVE from `body` (head first). Returns (status, steps, victim, body,
    length, eaten); see the module docstring."""
    body = tuple(body)
    if length is None:
        length = len(body)
    eaten = ()
    k = 0
    for d in dirs:
        k += 1
        status, body, length, eaten, victim = advance(nbr, body, length, eaten, k, d, blocked, heads,
                                                      pearls, visible)
        if status != OK:
            return status, k, victim, body, length, eaten
    return OK, k, -1, body, length, eaten
