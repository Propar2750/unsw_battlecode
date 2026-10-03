"""
Exact tracking of our own dragon's body.

The engine only tells us our head tile and length. But every segment sits on
a tile the head passed through, so the body is the `length` most recent head
tiles. Each turn:

    predict(ct, m)  — after the planner has sent its action — replays it on
                      the body with the pearls the planner saw:
                        each step: add the tile at the head;
                                   drop one tail tile unless it had a pearl;
                                   drop one more once past the first ceil(L/4)
                                   steps, L = length when the move starts (sprint cost)
                        split k:   drop k tail tiles
    update(ct, m)   — next turn — takes the prediction, lets the engine's
                      length and head win (logging the mismatch under DEBUG),
                      lets the 7x7 window overwrite what it can see, and
                      writes the self layer into the Map.

`tiles` is tail first, head last: a step is append(), a trim is del tiles[:k].
-1 marks a tile we don't know (fresh start; an unknown portal exit).

Self layer: Map.self_seq[idx] is the head-step sequence number when we last
stood on idx. A tile is ours iff head_seq - self_seq[idx] < my_length, so
trimming never clears anything.

Edge cases handled here:
  - first turn of a process (spawn or split child): body built from the window;
  - unknown portal exit or kelp mid-walk: -1 placeholders keep indices right;
  - sprint longer than the body can pay: predict clamps, never raises (engine kills us);
  - engine length differs from prediction: tail restored from the dropped list, or padded/trimmed;
  - engine head differs from prediction: walked tiles marked unknown, head fixed;
  - own segments seen but not linked to the head (a fresh child's tail looping
    back into view): put in occ for this turn, so they block like any other
    dragon (at every step: we don't know their segment index).
"""
from __future__ import annotations

import actions
import config
from helper import Direction
from mapping import pack_occ

_DIR_INDEX = {Direction.NORTH: 0, Direction.EAST: 1, Direction.SOUTH: 2, Direction.WEST: 3}


class SelfBody:
    __slots__ = ("tiles", "length", "head_seq", "predicted", "predicted_seq",
                 "last_action", "eaten", "_added", "_dropped")

    def __init__(self) -> None:
        self.tiles: list[int] = []          # tail first, head last
        self.length: int = 0
        self.head_seq: int = 0
        self.predicted: list[int] | None = None
        self.predicted_seq: int = 0
        self.last_action = None
        self.eaten: list[int] = []          # tiles predict expected to eat on
        self._added: int = 0                # tiles appended by the last action
        self._dropped: list[int] = []       # tail tiles dropped by the last action, in order

    # --- reads ----------------------------------------------------------

    def head(self) -> int:
        return self.tiles[-1]

    def tail(self) -> int:
        return self.tiles[0]

    def known(self) -> int:
        return sum(1 for t in self.tiles if t >= 0)

    # --- end of turn ----------------------------------------------------

    def predict(self, ct, m) -> None:
        """Apply the action we sent this turn to the body, per the body rules."""
        act = actions.take()
        self.last_action = act
        if not self.tiles:
            # No update() yet this process: nothing to replay a move onto.
            self.predicted = None
            return
        tiles = list(self.tiles)
        seq = self.head_seq
        eaten: list[int] = []
        dropped: list[int] = []
        added = 0

        def drop(k: int) -> None:
            k = min(k, len(tiles) - 1)          # always keep a head tile
            dropped.extend(tiles[:k])
            del tiles[:k]

        if act is not None:
            kind, arg = act
            if kind == "move":
                nbr, pearl = m.nbr, m.pearl
                head = tiles[-1] if tiles else -1
                free = (self.length + 3) // 4   # ceil(L/4) free steps, L fixed at the start
                for i, d in enumerate(arg):
                    t = nbr[head * 4 + _DIR_INDEX[d]] if head >= 0 else -1
                    if t < 0:
                        t = -1                  # kelp / unknown exit: unknown from here on
                    tiles.append(t)
                    added += 1
                    seq += 1
                    k = 0 if i < free else 1    # sprint cost
                    if t >= 0 and pearl[t]:
                        eaten.append(t)
                    else:
                        k += 1                  # tail advances
                    if k:
                        drop(k)
                    head = t
            else:                               # ("split", k)
                drop(arg)

        self.predicted = tiles
        self.predicted_seq = seq
        self.eaten = eaten
        self._added = added
        self._dropped = dropped

    # --- start of turn --------------------------------------------------

    def update(self, ct, m) -> None:
        """Reconcile the prediction with the engine and the window; write the self layer."""
        pos = ct.get_position()
        head = m.idx(pos.x, pos.y)
        length = ct.get_length()
        now = m.last_seen[head]                 # m.update has just run
        debug = config.DEBUG

        # 1. take the prediction, or start fresh (first turn of this process)
        if self.predicted is None:
            if debug:
                ct.output_log("BODY start", now, length)
            tiles = [-1] * (length - 1) + [head]
            # A genuine process start has no prior tiles: seq can start at
            # length - 1 (keeps every stamp >= 0, -1 means never). But a
            # *skipped* predict mid-game still has old self_seq stamps lying
            # around; restarting seq low would let head_seq - self_seq dip
            # back under my_length for tiles the tail already left, reviving
            # them as self. Sequence numbers never go down: jump ahead of
            # every possible old stamp instead (they're all <= head_seq).
            seq = length - 1 if not self.tiles else self.head_seq + length
            added = 0
            dropped: list[int] = []
        else:
            tiles = self.predicted
            seq = self.predicted_seq
            added = self._added
            dropped = self._dropped
            self.predicted = None

        # 2. the engine's length wins
        if len(tiles) != length:
            if debug:
                ct.output_log("BODY len", now, self.last_action, "predicted", len(tiles),
                              "got", length, "eaten", self.eaten)
            if len(tiles) > length:
                del tiles[: len(tiles) - length]
            else:
                need = length - len(tiles)
                back = dropped[-need:] if need <= len(dropped) else dropped
                tiles[0:0] = [-1] * (need - len(back)) + back

        # 3. the engine's head wins; if the walk was wrong its tiles are unknown
        if tiles[-1] != head:
            if debug:
                ct.output_log("BODY head", now, self.last_action, "predicted", tiles[-1], "got", head)
            for i in range(max(0, len(tiles) - added), len(tiles)):
                tiles[i] = -1
            tiles[-1] = head

        # 4. the window wins: chain own-id parts back from the head
        view, nbr = m.self_view, m.nbr
        self_seq = m.self_seq
        n = len(tiles)
        t = head
        i = n - 1
        while i > 0:
            nxt = -1
            for d in range(4):
                p = nbr[t * 4 + d]
                # p != head: the head faces its heading, not its predecessor,
                # so it can falsely pass this test when it faces into its own
                # body (it is never itself a "predecessor" segment).
                if p >= 0 and p != head and p in view and nbr[p * 4 + view[p]] == t:
                    nxt = p
                    break
            if nxt < 0:
                break
            i -= 1
            if tiles[i] >= 0 and tiles[i] != nxt:
                if debug:
                    ct.output_log("BODY window", now, "segment", n - 1 - i,
                                  "history", tiles[i], "seen", nxt)
                # The replaced tile may still carry the stamp that would mark
                # it as this very segment; clear only that stamp; a stamp
                # from some *other* segment (or a later revisit) is left
                # alone.
                if self_seq[tiles[i]] == seq - (n - 1 - i):
                    self_seq[tiles[i]] = -1
            tiles[i] = nxt
            t = nxt

        # 5. write the self layer (and clear any pearl still marked under a
        # body tile: a pearl can't share a tile with a segment, and a tile
        # eaten mid-sprint may already be out of view by the time we'd
        # otherwise see it cleared)
        for i, t in enumerate(tiles):
            if t >= 0:
                s = seq - (n - 1 - i)
                if self_seq[t] != s:
                    self_seq[t] = s
                m.pearl[t] = 0
        m.head_seq = seq
        m.my_length = length

        # 6. own parts in view that step 5 didn't stamp (not linked to the head,
        # and not known from history) go in occ. Map.update rewrites occ for
        # every visible tile each turn, so they last exactly this turn.
        # Step 4 linked n - i parts (head included): if that's every part in
        # view, there is nothing to do.
        if len(view) > n - i:
            occ, team, my_id = m.occ, m.my_team, m.my_id
            for p, d in view.items():
                s = self_seq[p]
                if s < 0 or seq - s >= length:     # not m.is_self(p)
                    occ[p] = pack_occ(team, 0, d, my_id)

        self.tiles = tiles
        self.length = length
        self.head_seq = seq
