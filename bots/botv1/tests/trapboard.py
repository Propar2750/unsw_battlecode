"""Board builders for trap tests: carve open regions out of kelp, place bodies."""
from mapping import Map

N, E, S, W = 0, 1, 2, 3


def blank(w=12, h=12, now=1):
    m = Map(w, h)
    m.last_seen = [now] * m.n
    m.next_spawn = [-1] * m.n
    return m


def see_all(m):
    """Every edge seen and open."""
    for idx in range(m.n):
        for d in range(4):
            m.set_edge(idx, d, 1, -1)
    return m


def carve(m, open_xy, unseen=()):
    """Open the tiles in open_xy to each other; kelp between them and everything else.

    unseen: (x, y, d) edges left unwritten (so optimistic searches treat them as open).
    """
    open_idx = {m.idx(x, y) for x, y in open_xy}
    skip = {(m.idx(x, y), d) for x, y, d in unseen}
    for idx in open_idx:
        for d in range(4):
            if (idx, d) in skip:
                continue
            nb = m._geo_nbr[idx * 4 + d]
            m.set_edge(idx, d, 1 if nb in open_idx else 2, -1)
    return m


def tiles(m, xys):
    """Tile indices for a list of (x, y); (x, y) = None gives -1."""
    return [-1 if p is None else m.idx(*p) for p in xys]


def stamp_self(m, body_tail_first):
    """Write a real self layer for a tail-first tile list (no -1s)."""
    L = len(body_tail_first)
    for i, idx in enumerate(body_tail_first):
        m.self_seq[idx] = i
    m.head_seq, m.my_length = L - 1, L


def put_pearl(m, x, y):
    """A pearl seen on (x, y): sets m.pearl and m.pearl_tiles, as Map.update would."""
    idx = m.idx(x, y)
    m.pearl[idx] = 1
    m.pearl_tiles.add(idx)
    return idx


def put_spawn(m, x, y, rnd):
    """(x, y) is a spawn tile with its next spawn due in round rnd (in m.pearl_tiles)."""
    idx = m.idx(x, y)
    m.next_spawn[idx] = rnd
    m.pearl_tiles.add(idx)
    return idx
