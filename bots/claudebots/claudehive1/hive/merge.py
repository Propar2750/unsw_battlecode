"""The merge cascade (analysis 4.7): late in the game, or whenever the team is at the
unit cap, a dragon with a strictly longer ally head in view sends no action and dies.
Its body drops ceil(L/2) pearls right next to that ally, so length flows small ->
medium -> large, and at the cap a unit slot frees up for another split. Each death
drops only half its length, so at the cap only 2-long dragons do it (1 lost segment
buys a split slot); letting every short dragon go made 166 at-cap suicides in
r100-300 of one Slithery Fight game, and our total length stopped growing.

The ally's length is known from vision alone: its parts in view are a lower bound, so
more visible parts than our length proves it is strictly longer. No sonar needed.
"""
MERGE_ROUND = 300
CAP_MERGE_MAX_LEN = 2      # before MERGE_ROUND, at the cap, only 2-long dragons feed an ally


def should_merge(view) -> bool:
    """True when this dragon should die to feed a longer ally.

    Requires round >= MERGE_ROUND (or, at the unit cap, length <= CAP_MERGE_MAX_LEN:
    B's deliberate deaths before r300 are rare, and at the cap nearly every short dragon
    in a dense swarm has a longer teammate in view), and an ally head in view (every
    part in view is within Chebyshev distance 3) whose visible part count exceeds our
    length. Edge cases: an ally whose head is out of view never counts; an ally of
    unknown length counts only by what we see of it, so ties never merge.
    """
    if view.round < MERGE_ROUND and (view.units < view.limit or view.length > CAP_MERGE_MAX_LEN):
        return False
    my_len = view.length
    for ally in view.heads(True):
        if ally.count > my_len:
            return True
    return False
