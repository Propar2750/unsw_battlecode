import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mapping import Map, OPEN
from model import Snapshot


def scene(body=(55, 54, 53), pearls=(), others=None, w=11, h=11, round_num=10,
          units=1, dragon_id=0, visible=None):
    world = Map(w, h)
    for c in range(w * h):
        for d in (0, 3):
            world.set_edge(c, d, OPEN)
    cells = range(w * h) if visible is None else visible
    tiles = {c: (c in pearls, -1) for c in cells}
    parts = {}
    for i, c in enumerate(body):
        if c < 0 or c not in tiles:
            continue
        direction = 1
        if i:
            direction = next((d for d in range(4) if world.geometric(c, d) == body[i - 1]), 1)
        parts[c] = (dragon_id, "A", i == 0, direction)
    parts.update(others or {})
    snapshot = Snapshot(round_num, dragon_id, "A", w, h, 64, len(body), units,
                        body[0], 1, tiles, parts, [])
    world.update(snapshot)
    return world, snapshot, tuple(body)


def wire(snapshot, world):
    lines = [f"ID {snapshot.id}", "TEAM A", f"MAP {snapshot.w} {snapshot.h}",
             "UNIT_LIMIT 64", f"ROUND {snapshot.round}", "DIR E",
             f"LENGTH {snapshot.length}", f"UNIT_COUNT {snapshot.units}", "NUM_MSGS 0"]
    hx, hy = world.xy(snapshot.head)
    cells = [world.idx(hx + dx, hy + dy) for dy in range(-3, 4) for dx in range(-3, 4)]
    for c in cells:
        p, count = snapshot.tiles.get(c, (False, -1))
        x, y = world.xy(c)
        lines.append(f"{x} {y} {int(p)} {count}")
    parts = [(c, p) for c, p in snapshot.parts.items() if c in cells]
    lines.append(f"DRAGON_BODIES {len(parts)}")
    for c, (did, team, head, direction) in parts:
        x, y = world.xy(c)
        lines.append(f"{team} {did} {x} {y} {'NESW'[direction]} {int(head)}")
    def token(c, d):
        kind = world.edge[4*c+d]
        return "w" if kind == 2 else str(world.portal_id[4*c+d]) if kind == 3 else "."
    for dy in range(-3, 5):
        lines.append(" ".join(token(world.idx(hx+dx, hy+dy), 0) for dx in range(-3, 4)))
    for dy in range(-3, 4):
        lines.append(" ".join(token(world.idx(hx+dx, hy+dy), 3) for dx in range(-3, 5)))
    return "\n".join(lines) + "\n"
