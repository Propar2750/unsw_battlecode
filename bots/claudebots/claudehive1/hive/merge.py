"""The merge cascade (analysis 4.7): late in the game, or whenever the team is at the
unit cap, a dragon with a strictly longer ally head in view sends no action and dies.
Its body drops ceil(L/2) pearls right next to that ally, so length flows small ->
medium -> large, and at the cap a unit slot frees up for another split.

The ally's length is known from vision alone: its parts in view are a lower bound, so
more visible parts than our length proves it is strictly longer. No sonar needed.
"""
MERGE_ROUND = 300


def should_merge(view) -> bool:
    """True when this dragon should die to feed a longer ally.

    Requires round >= MERGE_ROUND or units >= limit, and an ally head in view (every
    part in view is within Chebyshev distance 3) whose visible part count exceeds our
    length. Edge cases: an ally whose head is out of view never counts; an ally of
    unknown length counts only by what we see of it, so ties never merge.
    """
    if view.round < MERGE_ROUND and view.units < view.limit:
        return False
    my_len = view.length
    for ally in view.heads(True):
        if ally.count > my_len:
            return True
    return False
