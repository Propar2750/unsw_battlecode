"""Index math for a wrapped grid. Pure functions over ints, no game objects.

Conventions used by every other module:
  - tile index  idx = y * w + x, with (0, 0) top left and y growing downwards
  - directions  N=0, E=1, S=2, W=3 (clockwise), so opposite is (d + 2) & 3
  - slot        slot = idx * 4 + d addresses the edge on side d of tile idx
"""
N, E, S, W = 0, 1, 2, 3
DIRS = (N, E, S, W)
DX = (0, 1, 0, -1)
DY = (-1, 0, 1, 0)
DIR_LETTERS = "NESW"
LETTER_TO_DIR = {"N": N, "E": E, "S": S, "W": W}

SYM_X, SYM_Y, SYM_ROT = 0, 1, 2   # mirror across the vertical axis, the horizontal axis, 180 degrees


def opposite(d: int) -> int:
    """The reverse direction. Any int works; only the low two bits matter."""
    return (d + 2) & 3


def left(d: int) -> int:
    """A quarter turn anticlockwise."""
    return (d + 3) & 3


def right(d: int) -> int:
    """A quarter turn clockwise."""
    return (d + 1) & 3


def check_size(w: int, h: int) -> None:
    """Raises ValueError unless both dimensions are positive ints (the game allows 10..64)."""
    if not isinstance(w, int) or not isinstance(h, int) or w <= 0 or h <= 0:
        raise ValueError(f"bad map size {w}x{h}")


def idx_of(x: int, y: int, w: int) -> int:
    """Tile index from coordinates. Coordinates are NOT wrapped here; use wrap_xy first if unsure."""
    return y * w + x


def xy_of(idx: int, w: int) -> tuple[int, int]:
    """Coordinates from a tile index."""
    return idx % w, idx // w


def wrap_xy(x: int, y: int, w: int, h: int) -> tuple[int, int]:
    """Wraps any integer coordinates (negative included) onto the board."""
    return x % w, y % h


def step(idx: int, d: int, w: int, h: int) -> int:
    """The geometric neighbour of idx in direction d, wrapped. Ignores kelp and portals."""
    x, y = idx % w, idx // w
    return ((y + DY[d]) % h) * w + ((x + DX[d]) % w)


def signed_delta(a: int, b: int, size: int) -> int:
    """Shortest signed offset from a to b on a wrapped axis of the given size.

    Result is in (-size/2, size/2]; ties (exactly half way) return the positive value.
    """
    d = (b - a) % size
    if d > size // 2:
        d -= size
    return d


def manhattan(a: int, b: int, w: int, h: int) -> int:
    """Wrapped Manhattan distance between two tile indices (lower bound on real path length)."""
    ax, ay = a % w, a // w
    bx, by = b % w, b // w
    dx = abs(ax - bx)
    dy = abs(ay - by)
    return min(dx, w - dx) + min(dy, h - dy)


def direction_towards(a: int, b: int, w: int, h: int) -> int | None:
    """The single direction that takes a to b in one wrapped step, or None if b is not adjacent."""
    if a == b:
        return None
    for d in DIRS:
        if step(a, d, w, h) == b:
            return d
    return None


def build_step_table(w: int, h: int) -> list[int]:
    """slot -> geometric neighbour index, for every tile and direction. Length 4*w*h.

    Equal to [step(idx, d, w, h) for idx in range(n) for d in DIRS], but built from
    slices of one list of tile ids: in the judge a Python loop iteration costs ~1.5k
    points, so the per-slot loop cost ~130M points on 64x64 (more than a whole turn),
    while this costs a few million. Every entry shares the int objects of `ids`.
    """
    check_size(w, h)
    n = w * h
    ids = list(range(n))
    table = [0] * (4 * n)
    # north: idx - w, wrapping the top row to the bottom one; south: idx + w
    table[N:4 * w:4] = ids[n - w:]
    table[4 * w + N::4] = ids[:n - w]
    table[S:4 * (n - w):4] = ids[w:]
    table[4 * (n - w) + S::4] = ids[:w]
    # east: idx + 1 and west: idx - 1, then fix the ends of every row (one wrap per row)
    table[E:4 * (n - 1):4] = ids[1:]
    table[4 + W::4] = ids[:n - 1]
    for base in range(0, n, w):
        last = base + w - 1
        table[4 * last + E] = ids[base]
        table[4 * base + W] = ids[last]
    return table


def mirror_idx(sym: int, idx: int, w: int, h: int) -> int:
    """The tile that idx maps to under a symmetry (SYM_X, SYM_Y or SYM_ROT)."""
    x, y = idx % w, idx // w
    if sym == SYM_X:
        return y * w + (w - 1 - x)
    if sym == SYM_Y:
        return (h - 1 - y) * w + x
    if sym == SYM_ROT:
        return (h - 1 - y) * w + (w - 1 - x)
    raise ValueError(f"unknown symmetry {sym}")


def mirror_dir(sym: int, d: int) -> int:
    """How a direction transforms under a symmetry: x mirror swaps E/W, y mirror swaps N/S, rotation both."""
    if sym == SYM_X:
        return W if d == E else E if d == W else d
    if sym == SYM_Y:
        return S if d == N else N if d == S else d
    if sym == SYM_ROT:
        return opposite(d)
    raise ValueError(f"unknown symmetry {sym}")


def window_indices(head_idx: int, radius: int, w: int, h: int) -> list[int]:
    """Indices of the (2r+1)^2 window around head, row by row from the top left, wrapped.

    A window larger than the map repeats tiles, exactly as the engine's vision does.
    """
    hx, hy = head_idx % w, head_idx // w
    out = []
    for dy in range(-radius, radius + 1):
        yy = (hy + dy) % h
        row = yy * w
        for dx in range(-radius, radius + 1):
            out.append(row + (hx + dx) % w)
    return out
