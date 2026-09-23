"""Split policy. Version 1 never splits: one long dragon wins the length tiebreak and
a child would start with no memory. Kept as a module so later versions can change
only this file."""


def choose_split(snap, cfg) -> int:
    """Number of segments to split off this turn, or 0 for none. Always legal when non-zero:
    child >= 2, parent keeps >= 2, and the team is under its unit limit."""
    return 0
