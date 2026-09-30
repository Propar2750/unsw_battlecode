"""Index math for the wrapped grid. Pure functions over ints.

Conventions used everywhere:
  - tile index  idx = y * w + x, (0, 0) top left, y grows downwards
  - directions  N=0, E=1, S=2, W=3 (clockwise); opposite is (d + 2) & 3
  - slot        slot = idx * 4 + d names the edge on side d of tile idx
"""
N, E, S, W = 0, 1, 2, 3
DIRS = (N, E, S, W)
DX = (0, 1, 0, -1)
DY = (-1, 0, 1, 0)
LETTERS = "NESW"
LETTER_TO_DIR = {"N": N, "E": E, "S": S, "W": W}


def step(idx: int, d: int, w: int, h: int) -> int:
    """The geometric neighbour of idx in direction d, wrapped. Ignores kelp and portals.

    Edge cases: any int d works (only the low two bits count); idx must be on the board.
    """
    d &= 3
    x, y = idx % w, idx // w
    return ((y + DY[d]) % h) * w + (x + DX[d]) % w


def manhattan(a: int, b: int, w: int, h: int) -> int:
    """Wrapped Manhattan distance between two tiles: a lower bound on any path length
    that ignores portals. a == b gives 0."""
    dx = abs(a % w - b % w)
    dy = abs(a // w - b // w)
    return min(dx, w - dx) + min(dy, h - dy)


def build_step_table(w: int, h: int) -> list:
    """slot -> geometric neighbour tile, for every tile and direction (length 4*w*h).

    Same as [step(i, d, w, h) for i in range(w*h) for d in DIRS], built from list
    slices because a Python loop over 16k slots would cost more than a whole turn in
    the judge. Raises ValueError for a non-positive size.
    """
    if w <= 0 or h <= 0:
        raise ValueError(f"bad map size {w}x{h}")
    n = w * h
    ids = list(range(n))
    table = [0] * (4 * n)
    table[N:4 * w:4] = ids[n - w:]
    table[4 * w + N::4] = ids[:n - w]
    table[S:4 * (n - w):4] = ids[w:]
    table[4 * (n - w) + S::4] = ids[:w]
    table[E:4 * (n - 1):4] = ids[1:]
    table[4 + W::4] = ids[:n - 1]
    for base in range(0, n, w):
        last = base + w - 1
        table[4 * last + E] = ids[base]
        table[4 * base + W] = ids[last]
    return table
