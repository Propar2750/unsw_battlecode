"""The queen's defence. Called first in queen_turn.execute_turn, before pearls.

Skeleton only (spec docs/specs/2026-10-02-queen.md §4): the user writes the two
sections below, then defend() is built from them. Until then defend() never
acts, so the queen's turn goes straight on to pearls.

When the queen uses defense
---------------------------
(to be written by the user)

What defense does
-----------------
(to be written by the user)

Already fixed by docs/strategy/queen.md ("Free sprint steps and defense.py"):
  - only free sprint steps (pathfinding.free_steps), so defending never costs length;
  - each step is checked against our body as the previous step left it
    (movement.sprint_steps does this);
  - the end position must pass the queen's checks: a confirmed way out
    (safety.safe_check with policy.QUEEN is ROOM) and out of reach of every
    enemy head (safety.enemy_check with policy.QUEEN).
"""


def defend(ct, m, body, now: int) -> bool:
    """Defend the queen this turn if needed. Returns True if an action was sent.

    Skeleton: never acts (returns False).
    """
    return False
