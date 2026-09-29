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


def split_size(view) -> int:
    """The child size of this turn's voluntary split, or 0 for no split.

    Edge cases: length < 4 or a team at the unit cap never splits (an illegal split
    kills the parent); both halves are always >= 2.
    """
    length = view.length
    if length < SPLIT_AT or view.units >= view.limit:
        return 0
    if view.round >= MERGE_ROUND and (length > LATE_SPLIT_MAX or view.heads(True)):
        return 0
    return length // 2


def escape_split(view) -> int:
    """The child size for a trapped dragon (rule 8): keep 2 segments at the dead end so
    the rest walks out from the tail. 0 when the dragon is shorter than 4 or the team
    is at the unit cap."""
    if view.length < SPLIT_AT or view.units >= view.limit:
        return 0
    return view.length - 2
