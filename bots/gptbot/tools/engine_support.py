"""Offline-only adapter for the installed real WASM engine's callback API."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from model import Snapshot


def parse(init, block):
    info = dict(line.split(maxsplit=1) for line in init.decode().strip().splitlines())
    width, height = map(int, info["MAP"].split())
    lines = iter(block.decode().strip().splitlines())
    rnd = int(next(lines).split()[1])
    facing = "NESW".index(next(lines).split()[1])
    length = int(next(lines).split()[1])
    units = int(next(lines).split()[1])
    nmessages = int(next(lines).split()[1])
    messages = [int(next(lines)) for _ in range(nmessages)]
    cells, tiles, parts, edges = [], {}, {}, []
    for _ in range(49):
        x, y, pearl, countdown = map(int, next(lines).split())
        cell = y * width + x
        cells.append(cell)
        tiles[cell] = bool(pearl), countdown
    nparts = int(next(lines).split()[1])
    for _ in range(nparts):
        team, did, x, y, direction, head = next(lines).split()
        parts[int(y)*width+int(x)] = int(did), team, head == "1", "NESW".index(direction)
    horizontal = [next(lines).split() for _ in range(8)]
    vertical = [next(lines).split() for _ in range(7)]
    for i, cell in enumerate(cells):
        row, col = divmod(i, 7)
        tokens = (horizontal[row][col], vertical[row][col+1], horizontal[row+1][col], vertical[row][col])
        for d, token in enumerate(tokens):
            kind = 1 if token == "." else 2 if token == "w" else 3
            edges.append((cell, d, kind, int(token) if kind == 3 else -1))
    return Snapshot(rnd, int(info["ID"]), info["TEAM"], width, height,
                    int(info["UNIT_LIMIT"]), length, units, cells[24], facing,
                    tiles, parts, edges, messages)


def make_map(bodies, tiles=(), edges=(), width=11, height=11):
    """bodies: [(team, [(x,y), ...])]; edges: [(x,y,N-or-W,kind,pid)]."""
    lines = [f"MAP {width} {height}", f"TILE_COUNT {len(tiles)}"]
    lines += [f"TILE {x} {y} {lo} {hi}" for x, y, lo, hi in tiles]
    lines.append(f"EDGE_COUNT {len(edges)}")
    for x, y, direction, kind, pid in edges:
        index = (2*y + (direction == "W")) * (width+1) + x
        lines.append(f"EDGE {index} {kind} {pid}")
    lines.append(f"DRAGON_COUNT {len(bodies)}")
    for team, body in bodies:
        lines.append(f"DRAGON {team} {len(body)} " + " ".join(f"{x} {y}" for x,y in body))
    return ("\n".join(lines) + "\n").encode()
