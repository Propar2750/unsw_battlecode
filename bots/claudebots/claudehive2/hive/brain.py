"""One turn's decision, in the ladder meta's priority order:

1. trade heads with an enemy we are not longer than (adjacent, else a 2-3 step sprint);
2. merge: late (or at the unit cap) die next to a strictly longer teammate's head;
   late, a dragon with a longer teammate in view walks to it (see merge.py);
3. pick a step; if every step is fatal, or the best one leads into a pocket smaller
   than SMALL_ROOM that is too small for us and holds no food, split off all but 2
   when we can (the tail walks out), else send no action (only when every step is
   fatal). A farmed pocket is eaten out first: the split comes at its dead end;
4. split a length-4+ dragon (2+2) unless a diving enemy head is within 2 steps or no
   step leaves room for the 2-long piece that stays;
5. otherwise take the step.

decide() returns the protocol line of the action: "MOVE ...", "SPLIT k", or "" for
no action (the engine then kills the dragon, which is what 2 and 3 want).
"""
from .danger import threats
from .economy import escape_split, split_size
from .grid import LETTERS
from .merge import MERGE_ROUND, feed_target, should_merge
from .roam import give_up, goal_for
from .steer import SMALL_ROOM, choose_step
from .trade import find_trade

SPLIT_SAFE_K = 2       # no voluntary split while a diving enemy reaches our head in <= this


def decide(view, world, roam) -> str:
    """The action line for this turn (see the module doc). Reads view and world, and
    updates only the roaming goal in `roam` (a roam.Roam kept for the process).
    Edge cases: every step fatal at length < 4 (or at the unit cap) gives ""."""
    move = find_trade(view, world)
    if move is not None:
        return move
    if should_merge(view):
        return ""
    threat = threats(view, world)
    ally = feed_target(view) if view.round >= MERGE_ROUND else None
    choice = choose_step(view, world, threat, goal_for(roam, view), ally.head if ally else -1)
    if choice.target == view.head:
        give_up(roam)
    if choice.d is None or (choice.trapped and choice.room < SMALL_ROOM and not choice.food):
        k = escape_split(view)
        if k:
            return f"SPLIT {k}"
        if choice.d is None:
            return ""
    k = split_size(view, world)
    if k and choice.roomy and (threat.head_k is None or threat.head_k > SPLIT_SAFE_K):
        return f"SPLIT {k}"
    return "MOVE " + LETTERS[choice.d]
