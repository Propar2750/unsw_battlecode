"""Which rules a dragon plays by: NORMAL, or the stricter QUEEN.

Every setting that differs between the queen and the other dragons lives in a
Policy. main.py picks one at startup (the queen is our dragon with id 0 or 1)
and passes it, as the required keyword `pol`, into every function that makes
a risky choice (safety, movement, pearls, explorer, routes, fallback). The
functions stay the same for both; only these values differ.
Spec: docs/specs/2026-10-02-queen.md; strategy: docs/strategy/queen.md.
The queen's 3x3 sprint bubble and no portals for her: docs/specs/2026-10-02-queen-bubble.md.
The queen splits by the normal rules too (may_split True for both, queen_turn
step 1b): docs/specs/2026-10-02-queen-split.md.
The queen avoids portal-side tiles (avoid_portal_tiles):
docs/specs/2026-10-02-queen-survival.md §1.
Normal dragons don't box in an ally (avoid_boxing_allies, safety.friendly_check);
the queen never runs that check: docs/specs/2026-10-02-friendly-check.md §4.
Normal dragons' explorer prefers fog no ally head in view is closer to
(explore_ally_penalty); the queen's sort is unchanged (0):
docs/specs/2026-10-02-explore-ally-penalty.md §2.
"""
import hyperparameters as hp
from helper import Constants


class Policy:
    """A dragon's rule settings. A plain class with __slots__ rather than a
    NamedTuple: creating a NamedTuple class compiles generated code, a few
    million points in every process (spec docs/specs/2026-10-03-cpu-cuts.md §P).

    Built positionally in _fields order, like the NamedTuple it replaces.
    Kept from it: attribute access, _fields, _replace(**changes) (tests), ==
    and hash by value. Not a tuple any more: nothing indexes or unpacks a
    Policy. NORMAL and QUEEN are compared by identity (pol is policy.QUEEN).
    """
    __slots__ = _fields = (
        "name",                    # "NORMAL" / "QUEEN", for logs
        "may_split",               # strategic splits, splitting.decide (True for both; the queen's trapped fallback split is separate)
        "may_trade",               # trades: movement.last_resort into an enemy head, attacks, merges
        "room_tiles",              # tiles the safety room search must reach to call it room
        "unseen_counts_as_room",   # safety.escape_check may count unseen tiles as room (ESCAPE_FOG_TILES)
        "allow_unknown_no_path",   # safe_check may answer UNKNOWN_NO_PATH (else ROOM or NO_WAY_BACK, by fog_room_tiles)
        "fog_room_tiles",          # without allow_unknown_no_path: UNKNOWN_NO_PATH after this many tiles counts as ROOM
        "cross_unknown_portals",   # step into a portal whose exit we haven't seen
        "fear_all_enemy_heads",    # enemy_check: every head in reach, not only ones that see us as longer
        "unsure_enemy_extra",      # added to an unsure enemy length ("at least n") in enemy_check
        "avoid_reported_enemies",  # enemy_check also flags tiles a sonar-reported enemy head could see (safety.reported_danger)
        "sprint_radius",           # movement.sprint_steps never enters a tile farther than this (wrapped Chebyshev) from the turn's start head
        "cross_portals",           # step across any portal, linked or not (False: why_not, sprints, path and room searches all refuse)
        "avoid_portal_tiles",      # enemy_check also flags a tile with a portal edge (safety.portal_side): an enemy can come out next to her unseen
        "avoid_boxing_allies",     # safety.friendly_check runs: planners avoid a move that takes an ally head's last free neighbour
        "explore_ally_penalty",    # explorer.explore_dir adds this to a candidate an ally head in view is closer to (0 = off)
    )

    def __init__(self, *values) -> None:
        if len(values) != len(self._fields):
            raise TypeError(f"Policy takes {len(self._fields)} values, got {len(values)}")
        for f, v in zip(self._fields, values):
            setattr(self, f, v)

    def _values(self) -> tuple:
        return tuple(getattr(self, f) for f in self._fields)

    def _replace(self, **changes) -> "Policy":
        """A copy with the given fields changed (as NamedTuple._replace)."""
        bad = set(changes) - set(self._fields)
        if bad:
            raise ValueError(f"unknown Policy fields {sorted(bad)}")
        return Policy(*(changes.get(f, getattr(self, f)) for f in self._fields))

    def __eq__(self, other) -> bool:
        return isinstance(other, Policy) and self._values() == other._values()

    def __hash__(self) -> int:
        return hash(self._values())

    def __repr__(self) -> str:
        return "Policy(" + ", ".join(f"{f}={getattr(self, f)!r}" for f in self._fields) + ")"

NORMAL = Policy("NORMAL", True, True, hp.ROOM_TILES, True, True, 0, True, False, 0, False,
                Constants.VISION_RADIUS, True, False, True, hp.EXPLORE_ALLY_PENALTY)
QUEEN = Policy("QUEEN", True, False, hp.QUEEN_ROOM_TILES, False, False, hp.QUEEN_FOG_TILES, False, True,
               hp.QUEEN_UNSURE_EXTRA, True, hp.QUEEN_SPRINT_RADIUS, False, True, False, 0)


def for_id(dragon_id: int) -> Policy:
    """QUEEN for ids 0 and 1 (the two queens; the other one is the enemy's), else NORMAL."""
    return QUEEN if dragon_id <= 1 else NORMAL
