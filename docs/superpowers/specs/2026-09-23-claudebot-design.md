# Claudebot Design

Date: 2026-09-23
Status: living document; each `claudebotN/` folder is one frozen version of this design.

## Intent (as understood from the request)

- Build a UNSW Battlecode bot ("claudebot") that is the top-ranked bot the moment it is submitted.
- Keep every version in its own folder (`claudebot1/`, `claudebot2/`, ...) so versions can be
  played against each other and against `mybot/` (the starter) with a tournament harness.
- Iterate continuously: each iteration copies the newest folder, changes one or a few things,
  and must beat the previous version in the harness before it becomes the new baseline.
- Lean hard into modularity so a separate agent can verify each module in isolation:
  one file per concern, helper functions for every repeated task, centralised map storage,
  a single vision/observation system, one movement module that owns every legality edge case,
  and explicit edge-case handling (and tests) for every public function.

Assumptions made because the user is not available to answer:

- Python first (per `documentation/onlyhuman/parv1.md`), with a C++ port only if points run out.
- The judge's per-turn budget is 100M CPU points; the helper's parsing already costs ~5M/turn and
  ~17M on the first turn. We keep total turn cost well under 60M and measure with `--sandbox`.
- Tests use pytest (installed into `.venv`), pure Python, no engine needed.
- Local matches run with `UNSWBC_PYTHON=.venv/bin/python` (CPython 3.13, same as the judge).

## Game facts that drive the design

- Grid 10-64 on a side, wraps on both axes. Kelp and portals live on edges, not tiles.
- Each dragon is its own process, sees a 7x7 window, communicates only by sonar (one uint32/turn
  along its facing). Split children start with no memory.
- Turns run in ascending id order. Lower ids have moved this round already; higher ids move
  after us. A split child gets the next id and moves later the same round.
- Death: kelp, any dragon segment (including own tail, checked before it advances), head-on
  (both die), no valid action, timeout/crash. A dead dragon of length L drops ceil(L/2) pearls.
- Win: eliminate the other team, else after 500 rounds longest single dragon, then total length.
- Pearl countdowns are visible per tile; mirrored tiles share a countdown on symmetric maps.
- Sprinting (`MOVE NNE`) costs one segment per extra step and is checked step by step.

## Repository layout

```
claudebotN/               one shipped bot version (zip = this folder)
  bot.toml                include = ["*.py", "cb/*.py"]
  helper.py               official helper, unmodified
  main.py                 entry point: game loop, try/except safety net, wires modules
  VERSION.md              what changed in this version and the harness result that justified it
  cb/                     the bot package (all pure Python, no engine dependency)
    __init__.py
    config.py             every tunable in one dataclass; nothing else hard-codes a number
    geometry.py           index math, wrap, direction constants, offsets, mirrors
    world.py              WorldMap: the single persistent store of everything ever seen
    vision.py             the only module that reads helper objects; turns them into a Snapshot
                          and feeds WorldMap.update
    dragons.py            per-turn dragon reconstruction: chains, tails, vacate times, own body
    movement.py           the single owner of move legality and safety (kelp, bodies, tail rule,
                          head-on risk, sprint affordability, flood-fill trap detection)
    pathing.py            bounded BFS over WorldMap.nbr with time-aware blockers
    targets.py            scoring of pearls, predicted spawns, exploration frontier
    strategy.py           per-turn decision pipeline -> Action; pure function of (world, snapshot)
    split.py              split policy (v1: never)
    comms.py              sonar encode/decode (v1: no-op)
    budget.py             perf_counter budget guard (points in the sandbox, wall time locally)
    actions.py            Action value types and their protocol serialisation
arena/                    tournament harness (never shipped)
  tournament.py           runs unswbc for bot pairs x maps x both colours in parallel,
                          parses result and death lines, writes JSON + markdown leaderboard
  results/                one JSON + one .md per run
tests/                    pytest, one file per cb module + harness tests
  fakes.py                .map parser and a fake helper Controller that serves 7x7 windows
docs/superpowers/specs/   this file
```

Version discipline: `claudebotN` is frozen once `claudebotN+1` exists. Tests target the bot named
by `CB_BOT` (default: the highest-numbered folder).

## Module contracts

Every public function documents: what it does, inputs, outputs, and how it behaves on each edge
case (empty input, off-map, unknown tile, wrap-around, portal, own tail, length-2 dragon, unit
limit reached, budget exhausted). Modules only import lower layers:

```
config, geometry  <-  world  <-  dragons, pathing  <-  movement, targets  <-  strategy  <-  main
vision reads helper and writes world; nothing else touches helper.
```

### geometry
Ints everywhere. `N=0, E=1, S=2, W=3`, opposite `(d+2)&3`, offsets table, `idx(x,y)`, `xy(idx)`,
`step(idx, d, w, h)` wrapped, `manhattan_wrapped`, mirror tables for x, y and rot180 symmetry.

### world (WorldMap)
Flat lists sized `n = w*h`; slot `= idx*4+d` for per-edge data. Static layer (`edge`, `portal_id`,
`nbr`, `spawns`) written on first sight, never stale. Dynamic layer (`last_seen`, `pearl`,
`next_spawn` absolute round, `occ`) overwritten for the 49 visible tiles each turn. Portals link
both ends once both are seen; `nbr = -2` while one end is unknown, and pathing treats -2 as blocked.
Symmetry candidates {x, y, rot180} are eliminated by contradiction and, once unique, static data is
mirror-filled. `probable_pearl(idx, now)` = seen pearl still unrefuted, or a predicted spawn whose
absolute round has passed since we last looked.

### vision
`observe(ct, game, world) -> Snapshot`. Snapshot holds round, my id/team/length/unit_count/facing,
head idx, visible dragon parts as plain tuples, and sonar messages. This is the only place helper
enums are converted to ints. Missing tile (should not happen) is skipped, not fatal.

### dragons
From visible parts: rebuild chains by following body `facing` toward the head; find tails
(segments nothing points to); assign `vacate_after[idx]` = number of turns until that segment is
gone assuming the dragon neither eats nor dies (tail = 1, next = 2, ...; head = length unknown so
treated as staying). Own body is tracked exactly across turns from our own move history and
eating (length delta), so trap detection knows our full body even outside the window.

### movement (single owner of legality)
`classify_step(world, snapshot, dragons, from_idx, d, t)` -> BLOCKED / RISKY / SAFE with a reason:
kelp, unlinked portal, own segment still present at time t, other segment still present at t,
enemy head that could reach the tile at t (head-on risk), or clear. `legal_first_steps()`,
`sprint_affordable(length, steps)`, `flood_area(from_idx, blocked_fn, limit)`, and
`trap_score(step)` (reachable free tiles vs own length, and whether own tail is reachable).
`fallback_move()` always returns something: the safest of the four, and never a suicide when any
non-fatal step exists.

### pathing
`bfs(world, start, blocked_at(idx, t), goal_fn, max_nodes)` -> (dist, first_step, path). Time-aware:
a tile is free at distance t if it will have vacated by t. Stops at `max_nodes` and reports
`None` for unreachable within budget. Multi-source variant for exploration frontiers.

### targets
Candidates: visible pearls, remembered pearls, predicted spawns arriving on time, exploration
frontier (tiles with the oldest `last_seen` weighted by distance). Score = value / (dist + 1) with
a competition penalty when an enemy head is closer to the same pearl. Returns an ordered list.

### strategy
`decide(world, snapshot, dragons, budget) -> Action`:
1. legal first steps from movement; if none non-fatal, return the least-bad one.
2. pick the best target whose first step is legal and not a trap.
3. otherwise the safest legal step by trap score, preferring to keep facing direction.
Budget checked between phases; on exhaustion, skip to step 3.

### main
Reads init, loops `update -> observe -> decide -> emit -> end_turn`. Any exception is caught, a
fallback safe move is emitted, and the error is logged once (logging costs points).

## Harness (`arena/tournament.py`)

`python arena/tournament.py claudebot2 claudebot1 mybot --maps all --repeats 1 --jobs 8`
runs every unordered pair on every map in both colours, parses `team A wins ... (reason)` /
`draw`, death lines, and rounds, and writes `arena/results/<timestamp>.json` and `.md` with a
leaderboard (win = 1, draw = 0.5), per-map breakdown, and death-reason counts per bot. `--sandbox`
adds max/mean points per turn for Python bots. Exit code is 0 even if bots lose, so the loop can
read the file.

## Testing

- Unit tests per module with hand-built worlds from `tests/fakes.py`; each edge case named in a
  contract has a test.
- Integration: `tests/test_engine_smoke.py` runs one real `unswbc run` on `arena.map` and asserts
  the bot survives more rounds than `mybot` and never dies from "no valid action".
- Promotion rule for a new version: strictly more points than the previous version across all
  maps in both colours, and no `no valid action`, `hit wall`, or timeout deaths.

## Roadmap (one version per loop iteration, roughly)

1. claudebot1: world map, vision, movement legality, BFS to nearest pearl, trap avoidance,
   exploration fallback, budget guard. No split, no sonar.
2. claudebot2: symmetry inference + mirror fill, predicted spawn targeting, vacate-time pathing.
3. claudebot3: split policy (children as independent collectors) and unit-count strategy.
4. claudebot4: opponent modelling: blocking enemy heads with our body, avoiding contested pearls.
5. claudebot5: sonar map sharing between teammates.
6. Later: sprint use for pearl races and escapes; C++ port if points bind.
