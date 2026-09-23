# claudebot4

Based on claudebot3 (frozen at 7fe99c4).

## Hypothesis

Unseen kelp was the biggest cause of self-traps in claudebot2's diagnosis. Each child starts with an
empty map. Every map has a declared symmetry (the SYMMETRY line in map files; see map-info.md), so
every static tile we see also tells us its mirror image. Inferring the symmetry, then mirror-filling
kelp, portals and spawn tiles into the world map (design: docs/superpowers/specs/2026-09-21-map-storage-design.md),
should make the survival flood and pathing see much more of the map, especially for new children.

**Verdict: not confirmed.** Mirror fill works: it is correct on every map (0 wrong edges) and stays
inside the CPU budget. But it does not beat claudebot3: 58 points against 61 in cb4-mirror, 8-10 head
to head, and 0.269 self-hits per dragon against 0.263. claudebot4 is **not promoted**; see Results.

## What a bot can know (findings)

- **The symmetry is not given.** The init block is `ID`, `TEAM`, `MAP w h`, `UNIT_LIMIT` and nothing
  else (protocol.md; `cb/protocol.py` reads exactly that). map-info.md: "Dragons are not able to easily
  query the symmetry of the map; that one's up to you!" It has to be inferred, by every process;
  a split child starts from nothing.
- **Declared symmetries** (`SYMMETRY` lines in `maps/*.map`): `xy` on Colosseum, default,
  default_small, big_empty and queen_of_spades; `y` on schooltime and trophy; none on arena and help.
  Checked against the tiles: the file's `y` is the mirror across the vertical axis (x -> w-1-x, our
  `SYM_X`), and `xy` is the 180-degree rotation (`SYM_ROT`). No map uses y -> h-1-y (`SYM_Y`).
- **Real static symmetries** (every edge and spawn range compared):

  | map | declared | static data symmetric under |
  |---|---|---|
  | Colosseum | xy | x, y and rotation |
  | arena | none | x, y and rotation |
  | big_empty | xy | x, y and rotation (no kelp at all) |
  | default, default_small, queen_of_spades | xy | rotation only |
  | help | none | rotation only |
  | schooltime, trophy | y | x only |

  So on three maps the static data alone can never tell the candidates apart. Any of them fills
  correctly there, but "mirror only when certain" means nothing is mirrored unless timing decides.
- **Static data**: kelp, open edges, portal edges, portal pairings, and whether a tile ever spawns
  (`pearlIn = -1`). Spawn ranges are symmetric on every map, but bots cannot see them.
- **Pearl countdowns are shared only under the declared symmetry.** Recorded engine input
  (claudebot3 vs swarm, every tile pair seen in the same round):

  | map | x mirror equal/differ | y mirror | rotation |
  |---|---|---|---|
  | Colosseum (xy) | 282/21224 | 290/21210 | **21780/0** |
  | schooltime (y) | **5948/0** | 0/8245 | 0/4555 |
  | help (none) | 734/8208 | 584/6856 | 316/4578 |
  | arena (none) | 46/746 | 48/530 | 22/580 |

  On undeclared maps the countdowns are independent (5-9% equal by chance, from the gap ranges). On
  Colosseum, x and y are valid static symmetries but do not share countdowns. So timing is evidence
  for the declared symmetry, never a requirement.
- **Portal ids do not mirror to themselves.** The mirror of pair p is some pair q: Colosseum
  rotation 0<->1, 2<->3 (but x mirror 0->0, 1->1, 2<->3); default 0<->1, 2<->9, 3<->8, ...;
  schooltime 0<->1, 2<->3, ...; help 0<->1, 2<->3, .... On every map the mirror of a connected pair is
  a connected pair (kelp-and-portals.md guarantees it), so mirrored portals are linked by geometry,
  with their ids unknown until seen.

## Design

- **`cb/symmetry.py` (new): `SymmetryTracker`**, one per process, fed by vision after every
  observation.
  - Candidates `SYM_X`, `SYM_Y`, `SYM_ROT`, each with a `static_ok` and a `timing_ok` flag.
  - `static_ok` is cleared when a tile seen for the first time and its mirror (also seen for real)
    disagree on an edge kind or on spawns. The true symmetry can never be cleared.
  - `timing_ok` is cleared when a tile in view and its mirror both hold a pending spawn round
    (`next_spawn > now`, so neither is stale) and the rounds differ. Equal rounds on distinct pairs
    are counted as matches. The same pair seen again does not count twice.
  - **Resolved** when exactly one candidate is `static_ok` (certain), or when exactly one is both
    `static_ok` and `timing_ok` with at least `sym_timing_matches = 6` distinct matches. The declared
    symmetry always shares countdowns. On an undeclared map a chance survivor needs six matches and
    no mismatch, about 1 in 10^6.
  - **Until then nothing is mirrored.** Maps symmetric every way (arena; big_empty and Colosseum
    without timing) never resolve statically.
- **Mirror fill.** Once resolved, every tile seen for the first time fills its mirror at once. Tiles
  seen before the resolution fill from a backlog, newest first, `mirror_fill_per_turn = 30` a turn.
  The resolving turn itself fills nothing.
- **Storage in `cb/world.py`.**
  - `mirrored[idx]` is 1 while a tile's static data is only inferred.
  - `mirror_tile` copies edges and spawns (a flat fast path for four open edges).
  - `confirm_tile_edges` checks inferred data when the tile comes into view and records the real id
    of a mirrored portal.
  - `relink_portals` pairs portal edges from real ids, plus the mirror image of every real pair.
  - `unmirror` and `_clear_edge` undo a wrong fill.
  - `fresh` holds the tiles seen for the first time.
- **Safety net.** A disagreement between real sight and inferred data sets `world.sym_conflict`. This
  can also happen in `mirror_tile`, when a known shared edge disagrees. The tracker then undoes every
  fill (`unmirror`) and stops for good. It never fired in any replay or test game; it is tested by
  forcing a wrong symmetry.
- **The survival flood (`movement.flood`, `flood_seen_only`)** expands a mirror-filled tile as if it
  were seen. The seen-only rule exists because a never-seen tile's edges are unknown, and a
  mirror-filled tile's edges are known. Its dynamic data (pearls, bodies) is as unknown as that of a
  tile seen long ago, which the flood already expands. Tiles neither seen nor mirrored are still
  counted but not expanded. Pathing reads `nbr`, so mirrored kelp and portal links reach the BFS
  directly.
- **Pearl timing mirror (`mirror_timing`)** gives the mirror of each tile in view its pending spawn
  round, once timing has confirmed the symmetry. It is implemented and tested, but **off**: it won
  58 of 72 dev games against 60 without it.
- **Wiring.** `strategy.Brain` attaches the tracker from a process's second turn on (`mirror_fill`),
  and imports `symmetry` lazily. It is not in main.py's preload list, so nothing new runs on a first
  turn except the first-sight bookkeeping. world.fresh keeps the first turn's tiles until then.
- **Harness.** `arena/tournament.py` now always runs `unswbc run -v` (no measurable slowdown). It
  counts the distinct dragon ids per team from the per-bot lines (`parse_result`'s `dragons`) and
  adds a "Dragons" table with self-hits per dragon. Tests are in `tests/test_tournament.py`.

How often it resolves (offline replay of every process of one claudebot3-vs-swarm game per map;
the tracker attached from turn 1, Brain attaches it one turn later):

| map | processes resolved | turns resolved | median turns to resolve | wrong edges |
|---|---|---|---|---|
| Colosseum | 12/13 | 318/363 | 2 | 0 |
| default_small | 6/6 | 159/178 | 3 | 0 |
| trophy | 6/9 | 139/223 | 8 | 0 |
| default | 8/9 | 268/406 | 17 | 0 |
| schooltime | 6/8 | 180/317 | 19 | 0 |
| queen_of_spades | 1/2 | 36/100 | 15 | 0 |
| help | 2/17 | 29/723 | 37 | 0 |
| big_empty | 1/16 | 13/605 | 42 | 0 |
| arena | 0/23 | 0/369 | never (all three fit, no shared timing) | 0 |

A pair can only be compared once both tiles have been seen, so a dragon has to have looked near an
axis (or across one). Small maps resolve in a few turns. On the 64x64 maps most processes never do.

## CPU (judge pricing, `--sandbox`)

- `arena/results/20260923-225414-cb4-sandbox.md` (vs mybot on big_empty, help and schooltime):
  max **42.7M** points per turn, mean 26.3M.
- vs swarm, 500 rounds, every dragon's turns (scratch runs, logs not kept):

  | map | colour | our dragons | first turns max | steady max | steady mean |
  |---|---|---|---|---|---|
  | big_empty | A / B | 36 / 36 | 41.9M / 42.3M | 30.5M / 30.4M | 26.3M / 26.2M |
  | schooltime | A / B | 43 / 37 | 41.1M / 39.8M | 29.9M / 30.0M | 23.9M / 24.1M |
  | default | A | 31 | 39.1M | 30.0M | 26.7M |
  | help | A / B | 265 / 289 | 44.4M / 44.3M | 39.4M / 38.6M | 24.9M / 24.6M |
  | help (claudebot3) | A / B | 243 / 257 | 42.9M / 43.0M | 39.1M / 38.7M | 25.3M / 25.2M |

- **The first turn** costs ~0.9M more than claudebot3 (arena, round 0: 34.7M against 33.8M). Most of
  it is importing the larger world.py; ~0.15M is the first-sight bookkeeping.
- **Help child first turns** reach 44.4M against claudebot3's 43.0M: under the 45M target, with
  little margin. They sit near the budget thresholds, so the exact maximum depends on the game. An
  earlier build reached 44.9M before the first-sight bookkeeping was made cheaper; lowering the
  first-turn budget credit to 8.5M bought only ~0.5M and was reverted.
- **What was needed to fit.**
  - A mirror-table build with `map(int.__sub__, ...)` allocated 4096 ints and cost ~16M.
  - Filling 200 tiles a turn cost up to ~20M.
  - Building the tables on the first turn added ~7M.
  - Now: the tables are slice copies of one id list, the fill is 30 tiles a turn, and nothing runs
    before the second turn.

## Tests

`CB_BOT=claudebot4 ./run_tests.sh`: 374 passed, 1 skipped. `CB_BOT=claudebot3` still passes, and
the new tests skip on older bots.

- `tests/test_symmetry.py` covers:
  - mirror tables (every symmetry, odd sizes, involutions);
  - static inference of each symmetry on random symmetric maps, 2 sizes each;
  - the real maps default_small, trophy and schooltime, seen from one half only, with 0 wrong edges;
  - nothing mirrored while more than one candidate remains;
  - a map symmetric every way with independent countdowns never resolving;
  - shared countdowns resolving the rotation and mirroring timing;
  - timing needing 6 distinct matches, with stale or repeated pairs not counting;
  - static and spawn contradictions eliminating a candidate;
  - mirror fill of kelp, spawns and portal links matching a fully seen world, and the per-turn fill
    bound;
  - `mirror_tile` keeping real edges and flagging a disagreement;
  - a forced wrong symmetry being undone on sight;
  - a mirrored portal's real id being recorded;
  - `confirm_tile_edges`;
  - the Brain attaching the tracker on turn 2 without losing turn-1 tiles;
  - the flood expanding mirror-filled tiles but not unknown ones, and seeing a mirrored kelp wall.
- `tests/test_regressions.py`:
  - The default r296 regression (unseen room behind a portal) now runs with `mirror_fill=False`,
    which keeps its original meaning.
  - A new test replays the same turn with mirror fill. The dragon has resolved the rotation, all
    4076 known edges are correct, and the room north is measured (24 pearl-free tiles, as many as it
    needs) instead of stopping at its edge.
- `tests/test_tournament.py`: dragon counting, the always-verbose command, and the Dragons table
  (self-play included).

## Results

### Final tournament

`arena/results/20260923-224825-cb4-mirror.md`: claudebot4, claudebot3, swarm, hunter and greedy on
all 9 maps, both colours, 180 games. There were 0 errors and no round-1 mass deaths. The 40 deaths
at rounds 0-1 are all on help ("hit another dragon" / "hit itself"): the known coiled help spawns,
not a build race.

| # | bot | W-D-L | points | as A | as B |
|---|---|---|---|---|---|
| 1 | claudebot3 | 61-0-11 | 61 | 31 | 30 |
| 2 | claudebot4 | 58-0-14 | 58 | 31 | 27 |
| 3 | swarm | 40-0-32 | 40 | 21 | 19 |
| 4 | hunter | 16-0-56 | 16 | 8 | 8 |
| 5 | greedy | 5-0-67 | 5 | 2 | 3 |

- **Head to head.** claudebot4 vs claudebot3 8-10, every game on length at round 500:
  - claudebot4 won as A on default, default_small, help, queen_of_spades and schooltime;
  - claudebot4 won as B on arena, queen_of_spades and schooltime.
- **Against the refbots.** vs swarm 14-4 (claudebot3 16-2), vs hunter 18-0 (18-0), vs greedy 18-0
  (17-1).
- **Deaths.**

  | bot | hit a wall | no valid action | timeouts | hit itself | hit another dragon | head-to-head |
  |---|---|---|---|---|---|---|
  | claudebot4 | 0 | 0 | 0 | 1166 | 1745 | 656 |
  | claudebot3 | 0 | 0 | 0 | 1101 | 1703 | 655 |

- **Self-hits per dragon** (the harness's new Dragons table: distinct dragon ids from `-v`, the
  same count as the claudebot3 agent's runner): claudebot4 1166 / 4334 = **0.269**; claudebot3
  1101 / 4193 = **0.263**. That matches claudebot3's 0.263 in cb3-split.

**Promotion bar:**

| requirement | met |
|---|---|
| more points than claudebot3 (58 against 61) | **no** |
| wins the head-to-head in both colours (5-4 as A, 3-6 as B) | **no** |
| self-hits per dragon at most claudebot3's (0.269 against 0.263) | **no** |
| zero wall, no-valid-action and timeout deaths | yes |

### Dev runs

All maps, both colours. The engine is deterministic, so a rerun of the same build gives the same
games: repeats add no samples, and every difference below is between distinct games.

| build | vs swarm, hunter, greedy, claudebot3 (72) | vs claudebot2, claudebot1, mybot (54) | self-hits per dragon (refbot games) |
|---|---|---|---|
| claudebot3 | 51 of 54 (no self-game; swarm 16-2) | 54 | 0.272 |
| mirror fill + timing | 58 (swarm 14-4, cb3 9-9) | 51 | 0.261 |
| mirror fill, no timing (**shipped**) | 60 (swarm 13-5, cb3 11-7) | 53 | 0.265 |
| fill, flood ignores mirrored tiles | 55 (swarm 14-4, cb3 5-13) | - | - |
| fill for pathing only (no flood, no timing) | 58 (swarm 14-4, cb3 9-9) | 53 | - |

On big_empty (no kelp, 3 repeats, which are identical games) claudebot3 won 18 of 18 at 0.262
self-hits per dragon. Mirror fill with timing won 12 of 18 at 0.351. Each single component also
gave 0.346. There, mirror fill can only change the flood horizon and the targets, since there is no
kelp to learn.

## Why it did not help, as far as the data shows

1. **It rarely applies where the self-traps are.**
   - On the 64x64 maps (help, big_empty) 1-2 of 16-17 processes ever resolve.
   - arena never can.
   - A child starts from nothing and needs both a tile and its mirror in view, i.e. near an axis.
   - claudebot3's self-hits are mostly short children in crowds and all-blocked dragons under length
     4 (claudebot3/VERSION.md), not long dragons walking into unseen kelp rooms. That was claudebot2's
     dominant cause, and claudebot2's seen-only flood already removed much of it.
2. **Where it applies, it changes the flood's horizon, not only its kelp.** The mirror of our side
   is the enemy's side. Letting the flood expand mirror-filled tiles there counts space as room that
   is full of enemy bodies nobody has seen. The seen-only rule had been protective for those as well
   as for kelp. big_empty, with no kelp to gain, got worse. Restricting the flood (the "flood ignores
   mirrored tiles" build) did not help either.
3. **Everything else is inside the chaos of 500-round length games.** All claudebot4-claudebot3
   games end on length at round 500, and the per-map swings go both ways: schooltime and
   queen_of_spades better, Colosseum, big_empty and trophy worse.

## Next

- Keep the tracker, but use it where it is information and not horizon:
  - mirrored kelp in the planner's BFS and in after_path;
  - the flood's seen-only frontier only across kelp known from the mirror, not across open
    mirrored space.
- Give children the symmetry. Sonar is the only channel, and the child spawns behind the parent,
  so this needs a relay. Otherwise the gain on the big maps stays near zero.
- claudebot3 stays the submission candidate.
