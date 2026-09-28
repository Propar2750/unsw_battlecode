"""
Length estimates for enemy dragons, from what the 7x7 window shows.

The engine never tells us another dragon's length, but every segment in view
carries its dragon id and a facing (a head faces its heading, a body segment
faces towards the head). So each turn we can count the segments of every enemy
in view, and sometimes prove the count is the whole dragon.

    table[id] = (last_seen, sure, est_length_min)
        sure=True   est_length_min is the exact length (round last_seen)
        sure=False  the length is at least est_length_min

Per turn, update(ct, m) — after Map.update and SelfBody.update:
    1. scan the 49 window tiles' occ; group enemy segments by id
       (facing per tile, plus the head tile if it is in view);
    2. per enemy id, walk tail-ward from the head: the next segment is a
       same-id, not yet visited neighbour p of the current tile t whose facing
       leads back to t (nbr[p*4+facing[p]] == t). nbr is symmetric and
       portal-aware, so the tail-ward neighbour is always among nbr[t*4+d];
    3. sure iff the head is in view, the walk visited every segment in view
       (one connected chain), and every neighbour of the last walked tile is
       kelp or in view this turn (so a further segment there would have been
       seen and walked);
    4. table[id] = (now, sure, segments seen). Ids out of view keep their old
       record; nothing is ever deleted.

Edge cases handled here:
  - teammates and our own id (an own segment SelfBody couldn't link, put in
    occ for this turn) are skipped: no table entry;
  - head facing into its own body: the head starts in `visited`, so it is
    never taken as a successor even though its facing points at a segment;
  - coiled / looped body (2x2 loop, U-turn): `visited` holds every walked
    tile, so the walk never revisits and ends within `seen` steps;
  - two enemies side by side: segments are grouped by id, only same-id
    tiles can continue a walk;
  - head out of view (only body in view): unsure, min = segments seen;
  - head-only sighting: the walk stops at the head; sure only if all four
    neighbours of the head are kelp or in view;
  - dragon leaving view and coming back (disconnected pieces of one id):
    the walk misses some pieces -> unsure, min = all segments seen;
  - tail at the window edge: its outward neighbour isn't in view -> unsure,
    unless that edge is kelp;
  - portals: a linked portal whose exit tile is in view counts like any
    neighbour; an unknown exit (nbr == -2) or an exit out of view -> unsure;
  - board wrap: window tiles and nbr both wrap, so chains crossing the board
    edge walk normally;
  - boards narrower than 7: the window repeats tiles; grouping by tile index
    counts each segment once.
"""
from __future__ import annotations


class EnemyLengths:
    __slots__ = ("table",)

    def __init__(self) -> None:
        # snake_id -> (last_seen, sure, est_length_min)
        self.table: dict[int, tuple[int, bool, int]] = {}

    def update(self, ct, m) -> None:
        """Re-estimate every enemy dragon in the 7x7 window around our head.

        Called once per turn after SelfBody.update (so occ holds this turn's
        view). `now` is the round Map.update stamped on the visible tiles.
        """
        w, h = m.w, m.h
        occ = m.occ
        last_seen = m.last_seen
        nbr = m.nbr
        my_team = m.my_team
        my_id = m.my_id

        pos = ct.get_position()
        hx, hy = pos.x, pos.y
        now = last_seen[hy * w + hx]

        # 1. enemy segments in view, grouped by id: id -> {idx: facing}, id -> head idx
        cols = [(hx + dx) % w for dx in range(-3, 4)]
        segs: dict[int, dict[int, int]] = {}
        heads: dict[int, int] = {}
        for dy in range(-3, 4):
            base = ((hy + dy) % h) * w
            for x in cols:
                idx = base + x
                v = occ[idx]
                if not v:
                    continue
                if ((v >> 1) & 1) == my_team:
                    continue                      # teammate
                did = v >> 5
                if did == my_id:
                    continue                      # our own unlinked segment
                f = segs.get(did)
                if f is None:
                    f = segs[did] = {}
                f[idx] = (v >> 3) & 3
                if (v >> 2) & 1:
                    heads[did] = idx

        if not segs:
            return

        table = self.table
        for did, facing in segs.items():
            seen = len(facing)
            head = heads.get(did, -1)
            sure = False
            if head >= 0:
                # 2. walk tail-ward from the head
                visited = {head}
                t = head
                while True:
                    nxt = -1
                    tb = t * 4
                    for d in range(4):
                        p = nbr[tb + d]
                        if p >= 0 and p in facing and p not in visited and nbr[p * 4 + facing[p]] == t:
                            nxt = p
                            break
                    if nxt < 0:
                        break
                    visited.add(nxt)
                    t = nxt
                # 3. one chain, and nothing unseen could follow the last tile
                if len(visited) == seen:
                    sure = True
                    tb = t * 4
                    for d in range(4):
                        q = nbr[tb + d]
                        if q == -1:
                            continue                  # kelp
                        if q < 0 or last_seen[q] != now:
                            sure = False              # unknown portal exit, or out of view
                            break
            # 4. overwrite this id's record
            table[did] = (now, sure, seen)
