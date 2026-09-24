# arena/genmaps: generated robustness maps

The ladder plays maps we have never seen, and `maps/` holds only nine. `generate.py`
writes 22 more, valid by `documentation/official/map-files.md` and fair (symmetric in
shape, spawn timing and starting dragons), chosen to hit the edge cases a bot can get
wrong: every symmetry type, sizes from 10x10 to 64x64 (and 10x64 / 64x10), odd sizes,
kelp mazes with long dead ends, rooms, 1-wide corridors, kelp on the wrap border, many
portals (and halves joined only by portals), sparse and rich pearl spawns, 2 to 24
starting dragons, and long or tightly coiled starting dragons (one pair with no free
first step, as on `help.map`).

```
python3 arena/genmaps/generate.py                    # rewrite the fixed set (seed 20260924)
python3 arena/genmaps/generate.py --only g07,g20     # just some of them
python3 arena/genmaps/generate.py --seed 5 --out /tmp/more   # a different set elsewhere
python3 arena/genmaps/generate.py --check maps/*.map arena/genmaps/*.map   # validate files

env -u PYTHONPATH .venv/bin/python arena/tournament.py claudebot6 claudebot5 arena/refbots/swarm \
    --mapdir arena/genmaps --jobs 6
```

## The maps

| map | size | sym | what it tests |
|---|---|---|---|
| g01_tiny_open | 10x10 | xy | smallest board, 1v1, window covers most of it |
| g02_tiny_maze | 10x10 | y | smallest board as a braided maze, 2v2 |
| g03_small_portals | 12x12 | xy | 9 portal pairs on a tiny board (blind portal steps) |
| g04_thin_tall | 10x64 | x | narrow and tall, 2-wide corridors, portals |
| g05_thin_wide | 64x10 | y | wide and flat, dead-end combs, portals |
| g06_max_open | 64x64 | xy | largest board, 16 dragons of lengths 2-6 (CPU) |
| g07_max_maze | 64x64 | x | largest board as a maze with portals (CPU, pathing) |
| g08_rooms | 40x40 | xy | rooms with two doors, portal clusters, rich/poor spawn zones |
| g09_portal_heavy | 32x32 | y | 44 portal pairs |
| g10_corridors | 30x20 | xy | 1-wide corridors broken by gaps |
| g11_coils | 20x20 | x | coiled starting dragons of length 8-10, two with no free step |
| g12_sparse_pearls | 48x36 | xy | spawn gaps 60-400, sealed pillar tiles reopened |
| g13_rich_pearls | 24x24 | y | spawn gaps 1-5 (fast growth, self-trapping) |
| g14_many_dragons | 32x32 | xy | 24 starting dragons |
| g15_long_dragons | 36x36 | x | four starting dragons of length 20 |
| g16_odd_maze | 33x17 | xy | odd sizes (the centre tile is its own mirror) |
| g17_deadends | 28x28 | y | forty 1-wide dead-end pockets |
| g18_border_kelp | 20x30 | x | kelp on the wrap border (both file indices) |
| g19_portal_islands | 40x24 | xy | a kelp wall splits the board; the halves meet only through portals |
| g20_huge_portal_maze | 64x48 | y | big maze with 47 portal pairs (CPU) |
| g21_pillars_perfect_maze | 26x26 | x | a perfect maze (no loops): every branch a dead end |
| g22_crowded_small | 14x14 | y | 12 starting dragons on a small board |

## Rules the generator follows (and `validate` checks)

- `MAP w h` first, 10 <= w, h <= 64; `TILE` for every tile (`maxGap 0`: never spawns);
  counts match; only non-open `EDGE` lines. North of (x, y) is index `2y(w+1) + x`,
  west of (x, y) is `(2y+1)(w+1) + x`. Kelp on the wrap border is written at both of its
  indices (x = 0 and x = w, row 0 and row 2h), as the official editor does.
- `SYMMETRY x` mirrors y (y -> h-1-y), `y` mirrors x (x -> w-1-x), `xy` is the 180
  degree rotation. Checked against the engine with a probe bot: mirrored tiles report
  the same pearl countdown. The official maps agree (trophy and schooltime are `y` and
  mirror x).
- Every kelp edge, portal, spawn gap and dragon is placed together with its mirror. A
  portal pair is either an edge and its own mirror, or a quad a-b / mirror(a)-mirror(b);
  ends have the same orientation, never lie on the border or on a line of symmetry.
- Dragons: head first, adjacent segments (never across kelp, a portal or the wrap),
  no overlaps, team B the mirror of team A, file order alternates A, B.
- Every tile is reachable from every other (portals count); kelp is removed in mirrored
  pairs until it is.

The movement model used for the connectivity check (`Map.dest`: kelp blocks, a portal
leads out of its partner edge on the far side, the board wraps) was checked against the
engine: a probe bot on g09, and claudebot6 on g03, g09 and g20, walked through portals
in all four directions, 145 crossings, and always landed where the model said. `tests/test_robust_maps.py`
checks that the bot's `WorldMap.nbr` agrees with the model on every tile of every map
here and in `maps/`, that the generator is deterministic, and that the checked-in files
are what the fixed seed produces.

Every map loads and plays in `unswbc run`.
