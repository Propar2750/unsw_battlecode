"""The economy (analysis 4.1): split every dragon that reaches length 4, all game, as
long as the team is below the unit cap. SPLIT k makes a child of the rear k segments
(reversed, head at our old tail); we keep the front and the head.

Length 4 splits 2+2 and length 5 splits 3+2; longer dragons (made by the cap or by
eating several pearls at once) halve. From MERGE_ROUND on, only a length 4-5 dragon
with no teammate head in view splits: a dragon next to teammates is where the merge
cascade pours pearls, and it must keep them to grow (B's longest reaches 40-60).
"""
from .merge import MERGE_ROUND

SPLIT_AT = 4
LATE_SPLIT_MAX = 5
GROW_ROUND = 150           # from here some dragons stop splitting and grow (see is_grower)
GROW_LEN = 6
GROW_EVERY = 8
SPLIT_RESERVE = 2          # voluntary splits stop this far below the cap, so a boxed-in
                           # dragon can still split its way out (escape_split); at the cap a
                           # boxed long dragon dies whole (8-21 long ones did, on Schooltime)


def is_grower(view) -> bool:
    """Whether this dragon keeps its length instead of splitting: from GROW_ROUND, one
    that is GROW_LEN+ long, or 4+ long with an id divisible by GROW_EVERY (about one
    in GROW_EVERY dragons, chosen with no messages). Growers are the long dragons the
    late merge pours into; without them the swarm was all 2-4 long at r300 and the
    merge built only 15-25 long champions (botv4 ends at 35-50)."""
    if view.round < GROW_ROUND:
        return False
    return view.length >= GROW_LEN or (view.length >= SPLIT_AT and view.my_id % GROW_EVERY == 0)


def split_size(view, world) -> int:
    """The child size of this turn's voluntary split, or 0 for no split.

    Edge cases: length < 4, or a team within SPLIT_RESERVE of the unit cap, never
    splits (an illegal split kills the parent); both halves are always >= 2; no split
    when the child would be born boxed in (see child_can_move), e.g. inside the
    coiled start dragons of Slithery Fight.
    """
    length = view.length
    if length < SPLIT_AT or view.units >= view.limit - SPLIT_RESERVE or is_grower(view):
        return 0
    if view.round >= MERGE_ROUND and (length > LATE_SPLIT_MAX or view.heads(True)):
        return 0
    if not child_can_move(view, world):
        return 0
    return length // 2


def child_can_move(view, world) -> bool:
    """Whether a child split off now has a first step: its head is our tail tile, so it
    needs a neighbour of that tile across no kelp with no dragon part on it. True when
    our tail is out of view (we cannot tell)."""
    if len(view.body) < view.length:
        return True
    tail = view.body[-1]
    nbr = world.nbr
    occupied = view.occupied
    for d in range(4):
        n = nbr[tail * 4 + d]
        if n >= 0 and n not in occupied:
            return True
    return False


def escape_split(view) -> int:
    """The child size for a trapped dragon (rule 8): keep 2 segments at the dead end so
    the rest walks out from the tail. 0 when the dragon is shorter than 4 or the team
    is at the unit cap."""
    if view.length < SPLIT_AT or view.units >= view.limit:
        return 0
    return view.length - 2
