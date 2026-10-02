""" In human words: We try and store all the actions when we are using this file, so it just the action command and storing it . The actual helpers for that action will be made seperately and in those helpers the final move will be called here."""

"""The only way botv4 sends an action.

Each call records what it sent, then forwards to the helper, so the body
tracker (selfbody.py) can replay the action next turn. The record is module
state: one process is one dragon. Later calls overwrite earlier ones, which
matches the engine's "last action wins" rule. take() hands the record over
and clears it; SelfBody.predict calls it once per turn.

Never call ct.make_move / make_moves / do_split anywhere else
(tests/test_no_raw_sends.py enforces this).
"""
_sent = None


def move(ct, d) -> None:
    """One step in direction d."""
    global _sent
    _sent = ("move", [d])
    ct.make_move(d)


def moves(ct, dirs) -> None:
    """A sprint: one step per direction; the first ceil(L/4) are free (L = our length
    now), each step after them costs a segment."""
    global _sent
    dirs = list(dirs)
    _sent = ("move", dirs)
    ct.make_moves(dirs)


def split(ct, k: int) -> None:
    """Split k tail segments off as a new dragon. Check ct.can_split(k) first."""
    global _sent
    _sent = ("split", k)
    ct.do_split(k)


def take():
    """The action recorded this turn (None if nothing was sent), and clear it."""
    global _sent
    a = _sent
    _sent = None
    return a
