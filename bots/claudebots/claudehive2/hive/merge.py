"""The merge cascade (analysis 4.7), changed so that it wastes less length.

hive1 sent no action from r300 whenever a strictly longer teammate head was anywhere in
view. In a dense swarm nearly everyone has one, so vs botv4 it made 55 feeders per game
(mean length 2.2; B: 31, 3.6), its units collapsed at r300, and its pearl intake after
r300 was a third of B's.

hive2:
- From MERGE_ROUND a dragon with a strictly longer teammate head in view walks to that
  head (feed_target; steer heads for it) and dies only once its own head is next to it
  (FEED_DIST, Manhattan). The pearl our head drops is then one step from the eater, and
  the rest lie along our body behind it.
- From FINAL_ROUND it dies as soon as a longer teammate is in view: no time to walk.
- Near the unit cap (voluntary splits stop CAP_SLACK below it), before MERGE_ROUND, a
  2-long next to a longer teammate head dies: 1 lost segment buys a split slot.

The ally's length is known from vision alone: its parts in view are a lower bound, so
more visible parts than our length proves it is strictly longer. No sonar needed.
"""
from .grid import manhattan

MERGE_ROUND = 350
FINAL_ROUND = 475
FEED_DIST = 1              # die when our head is this close (Manhattan) to the eater's head
CAP_MERGE_MAX_LEN = 2      # before MERGE_ROUND, at the cap, only 2-long dragons feed an ally
CAP_SLACK = 2              # "at the cap" = within this of the unit limit (economy.SPLIT_RESERVE)


def feed_target(view):
    """The teammate we would feed: among teammate heads in view with more visible parts
    than our length, the longest (ties: the nearest, then the lowest id). None when
    there is none. An ally whose head is out of view never counts."""
    my_len = view.length
    w, h = view.w, view.h
    best, best_key = None, None
    for ally in view.heads(True):
        if ally.count <= my_len:
            continue
        key = (-ally.count, manhattan(ally.head, view.head, w, h), ally.id)
        if best_key is None or key < best_key:
            best, best_key = ally, key
    return best


def should_merge(view) -> bool:
    """True when this dragon should send no action to feed a longer ally now.

    Before MERGE_ROUND only a dragon of length <= CAP_MERGE_MAX_LEN at the unit cap
    does, and only next to the ally's head. From MERGE_ROUND any dragon next to a
    longer ally's head does; from FINAL_ROUND any dragon with one in view.
    Edge cases: ties never merge (the ally must show more parts than our length).
    """
    early = view.round < MERGE_ROUND
    if early and (view.units < view.limit - CAP_SLACK or view.length > CAP_MERGE_MAX_LEN):
        return False
    ally = feed_target(view)
    if ally is None:
        return False
    if view.round >= FINAL_ROUND:
        return True
    return manhattan(ally.head, view.head, view.w, view.h) <= FEED_DIST
