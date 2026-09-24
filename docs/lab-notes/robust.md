# lab/robust

claudebot6 (frozen) plus robustness fixes found by a code review against the official rules and by
playing 22 generated maps (`arena/genmaps/`, see its README). Version string `lab-robust`.

## What was checked

- Code review of every `claudebot6/cb/*.py` module and `main.py` against map-files, kelp-and-portals,
  movement, splitting, pearls, protocol, death, execution-order, timeouts and vision:
  portal linking (all four directions, both orientations, border edges), split legality (child and
  parent >= 2, unit limit, UNIT_COUNT timing), sprint cost (the bot never sprints; `sprint_affordable`
  is right), pearl timing (`next_spawn = round + pearlIn`, checked against the engine: a tile showing
  countdown c in round r has its pearl in round r + c), vision parsing (7x7 window, 8x7 / 7x8 edge rows,
  wrap), and every exception path (`main.py` catches everything in the pipeline and falls back to a
  protocol-only move; `emergency_move` has its own catch-all `MOVE N`; Move/Split constructors reject
  illegal actions before printing).
- `WorldMap.nbr` built edge by edge equals the engine's movement rule on every tile of all 31 maps
  (`tests/test_robust_maps.py`); 145 real portal crossings in engine runs landed where `nbr` said.
- Engine runs: 132 games claudebot6 / claudebot5 / swarm on the generated maps, a debug build logging
  every decision (head, reason, step statuses, portal steps) on 13 maps, then deaths joined with the
  decision that preceded them.

Found in claudebot6 on the generated maps: **no** crashes, Python exceptions, `LOG ERROR` lines or bot
stderr, **no** `no valid action`, `hit a wall` or timeout deaths, **no** round 0/1 deaths (the only
round-1 deaths anywhere are the known help.map coil, identical for both bots), no harness errors.

## Bugs found and fixed

### 1. A segment coming out of a portal was taken for a dragon's tail

- **Where**: `claudebot6/cb/dragons.py:72` (`pointed_at` from the geometric step), `:82` (tail
  confirmation looked at the four geometric neighbours), `:96` (chain walk), and `:196`
  (`OwnBody._rebuild_from_view`).
- **Symptom**: a dragon whose body streams out of a portal inside our window, with the portal's other
  end outside the window, has its first segment past the portal reported as its *confirmed tail*
  (vacate 1), and the visible run as clearing one tile per turn, while the body keeps coming through
  the portal for as many turns as it is long. The BFS and the survival flood then count those tiles as
  free from step 2 on (optimistic, the unsafe direction). A chain that crosses a portal with both ends
  in view was cut in two (all unknown), and a split child or restarted process could not rebuild its
  own body across a portal.
- **Evidence**: `tests/test_robust_dragons.py::test_segment_that_just_left_a_portal_is_not_a_tail`;
  run against claudebot6's `reconstruct` the enemy's segment at (4,3) is `tail` with times [1, 2, 3].
- **Fix**: `reconstruct(snap, nbr=None)` and `OwnBody` follow facings through `WorldMap.nbr` (linked
  portals), and a tail candidate is confirmed only if every tile a step from it reaches is in the window
  (`_enclosed`: an unlinked portal counts as unknown, kelp as nothing). Without `nbr` the old geometric
  rule is kept. `strategy.decide` passes `world.nbr`. A side effect in the safe direction: a tail on the
  window edge whose outward side is kelp is now correctly confirmed.
- **Tests**: `tests/test_robust_dragons.py` (5 tests: emerging segment, no-portal control, kelp on the
  window edge, a chain through a linked portal, own-body rebuild through a portal).

### 2. Blind portal steps were taken over survivable local steps and died 39-58% of the time

- **Where**: `claudebot6/cb/strategy.py:66` (`open_steps`) and `:121` (`first_dirs`).
- **Symptom**: a step through a portal whose far side is outside the window (`movement.blind_step`,
  RISKY) was chosen whenever no SAFE step passed the trap check. The flood behind such a portal runs on
  memory with none of the bodies standing there, so it passes the trap check easily, while a SAFE step
  into a crowded visible area does not. Almost all of these deaths were `hit another dragon` on the far
  side (plus one `hit itself`: a split child walking into its own unseen rear).
- **Evidence** (debug build of claudebot6 vs swarm, decisions joined with the same-round death):

  | map | blind target steps | died that turn | other target steps died | all-trapped steps died |
  |---|---|---|---|---|
  | g03_small_portals | 26 | 15 (58%) | 0.3% | 1.6% |
  | g09_portal_heavy | 85 | 33 (39%) | 0.3% | 0.6% |
  | g20_huge_portal_maze | 17 | 2 (12%) | 0.1% | 0.1% |

  About half of them had another open step (SAFE or RISKY-by-head) that failed only the trap check.
  (The portal model itself is right: 145 crossings checked, see above.)
- **Fix**: `Config.avoid_blind_portals = True`: `Brain.decide` drops blind steps from the open steps
  whenever another step is open, so a blind step is the last resort before a fatal one. Off gives
  claudebot6's rule. With the fix (same debug build): g09 blind target steps 85 -> 41 and g03 26 -> 46
  over a much longer game (the game went from a loss at round 133 to a win at round 500); the rest are
  forced (the only open step).
- **Tests**: `tests/test_robust_strategy.py` (pocket step beats blind step; the old rule took the blind
  step; a blind step is still taken when it is the only open step; no change without portals).

## Found, not fixed

- `main.py:134`: the `LOG ERROR` line prints `str(exc)[:80]`, which could contain a newline; the rest
  would reach the engine as a separate, unparseable line, which the engine skips. Harmless; no exception
  was ever raised in any run.
- Head-on risk from the far side of a portal: a tile next to a portal edge whose other end is outside
  the window can be entered by an unseen head coming through. Such tiles are classed SAFE. Measured:
  0.7-1.1% same-turn head-to-head deaths on steps onto them against 0.3-0.9% elsewhere (g03, g09, g20);
  too small to act on without a strategy change.
- claudebot6 does not beat claudebot5 on unseen maps: 21-23 head to head on the 22 generated maps
  (59 vs 60 points in the 3-bot round robin), while it won 12-6 on the 9 standard maps. Maps where
  claudebot5 won both colours: g04, g06, g07, g10, g14, g16, g20, g21 (big mazes, many dragons).
  Not a bug; a strategy lead for the next version.
- Most deaths on every map are `all-blocked` turns (every step fatal) in crowded teams, and perfect
  mazes (g21) kill hundreds of dragons by `hit itself` in dead ends. Strategy, not bugs.

## Results

Before (claudebot6), `arena/results/20260924-104415-robust-gen-baseline.md` (22 generated maps, both
colours):

| # | bot | points / 88 | vs claudebot5 | vs swarm |
|---|---|---|---|---|
| 1 | claudebot5 | 60 | - | 37-7 |
| 2 | claudebot6 | 59 | 21-23 | 38-6 |
| 3 | swarm | 13 | | |

After (lab/robust, shown as `robust`):

| run | file | result |
|---|---|---|
| vs claudebot6, 22 generated maps | `20260924-111419-robust-vs-cb6-gen.md` | **24-20** (as A 10-12, as B 14-8); robust takes g03, g09 (portal maps), g06, g11, g13, g17, g22 in both colours |
| vs claudebot6, 9 standard maps | `20260924-112131-robust-vs-cb6-std.md` | 9-9 (self-hits per dragon 0.224 vs 0.230, deaths 2000 vs 2187) |
| vs swarm, 22 generated maps | `20260924-112444-robust-vs-swarm-gen.md` | **41-3** (claudebot6: 38-6) |

No errors, events, `hit a wall`, `no valid action` or timeout deaths in any of these runs.

Sandbox (`20260924-113512-robust-vs-cb6-sandbox.md`: robust vs claudebot6 on g06_max_open,
g07_max_maze, g09_portal_heavy, g20_huge_portal_maze, both colours, judge pricing):

| bot | max CPU points / turn | mean | turns sampled |
|---|---|---|---|
| robust | **44,477,829** | 23.4M | 109,622 |
| claudebot6 | 43,680,947 | 23.7M | 102,776 |

Both under 45M, no `exceeded CPU limit`, no timeouts; the fixes add no measurable cost (the extra
turns are dragons alive longer). In the sandbox the games diverge from the local ones (budget-limited
searches), and claudebot6 won 6 of these 8 (g07 and g20 in both colours, g06 and g09 split by colour);
8 games on 4 maps is too few to call, but it is the one result that does not favour the fixes.
An earlier sandbox pass with swarm as the opponent timed out at the harness's 600 s per match (swarm
fields 60+ dragons, each sandboxed); use claudebot6 or claudebot5 as the sandbox opponent, with
`--timeout 10800` (a 64x64 sandbox game takes 20-25 minutes at 3 jobs on a loaded machine).
