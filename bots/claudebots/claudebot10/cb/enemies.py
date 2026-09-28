"""Enemy length memory: a lower bound on each enemy dragon's length, kept across turns.

The window shows at most 49 tiles, so an enemy's visible segment count says little about
a dragon of 100-300 (a giant looks like a 40-long one). One process (one dragon of ours)
keeps, per enemy id, the best lower bound it has seen:

    table[id] = [last_round, bound, exact]

Two sources, both from reconstruct()'s DragonViews each turn (update):
  - the count in view: len(dv.chain) when dv.complete (exact: tail to head in view),
    else len(dv.parts) (a lower bound);
  - the trail (cfg.enemy_trail): the tile of every enemy head in view is remembered with
    the round, trail[tile] = (id, round). When a later turn shows a body segment of the
    same id on that tile, the dragon has moved at least round_now - round steps since its
    head was there (every turn moves the head at least one step, a sprint more) and the
    body still reaches back to it, so its length is at least round_now - round + 1; we use
    round_now - round. This is what sees a giant: our dragon passes its head once and its
    body 60 rounds later.
The bound kept is max(fresh old bound, new sightings); an exact count replaces it (it can
be lower: the enemy split or sprinted, both shrink it).

Shrinking, kept simple: a bound is only used for cfg.enemy_memory_rounds rounds after it
was last raised or confirmed (estimate), and an exact sighting resets it. In between, an
enemy that split or sprinted (both keep its id and cut its tail) keeps its old, too high
bound. Trail errors, all small: a split turn does not move the head (bound one too high per
split in the interval); a head that came back to the tile unseen by us makes the bound too
high by the time between the two visits (rare: the body usually still covers the tile).
Our teammates and our own id never get an entry. The memory is per process: a split child
starts empty (documentation/official/splitting.md).
"""


class EnemyLengths:
    __slots__ = ("table", "trail")

    def __init__(self):
        self.table = {}     # enemy id -> [last_round, bound, exact]
        self.trail = {}     # tile -> (enemy id, round its head was there)

    def update(self, rnd: int, dragons: dict, trail: bool = True) -> None:
        """Folds this turn's DragonViews (reconstruct) into the table."""
        table = self.table
        tr = self.trail
        for dv in dragons.values():
            if dv.is_mine:
                continue
            did = dv.dragon_id
            parts = dv.parts
            if dv.complete:
                n, exact = len(dv.chain), True
            else:
                n, exact = len(parts), False
            if trail and tr:
                for idx in parts:
                    t = tr.get(idx)
                    if t is not None and t[0] == did and rnd - t[1] > n:
                        n = rnd - t[1]
            rec = table.get(did)
            if rec is None or exact:
                table[did] = [rnd, n, exact]
            elif n >= rec[1]:
                rec[0], rec[1], rec[2] = rnd, n, False
            if trail and dv.head is not None:
                tr[dv.head] = (did, rnd)

    def estimate(self, dv, rnd: int, keep: int) -> int:
        """The best known length of the enemy dragon dv this turn: its visible count, or a
        bound raised or confirmed within `keep` rounds if larger (call after update)."""
        n = len(dv.parts)
        rec = self.table.get(dv.dragon_id)
        if rec is not None and rnd - rec[0] <= keep and rec[1] > n:
            return rec[1]
        return n
