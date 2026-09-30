# claudebot14

## What the user asked (verbatim)

> go ahead with improvements in claudebot series. do it all on a branch and dont merge it before my approval and this branch will obv have more branches u can take inspo from our best performing bot botv4 and nextchanges.md to implement in your own bot and also the input the claudeswarm wins locally but has no standing online . figure out why might that be and yeah just iterate on the claudebot series.

> feel free to download more replays as well . if that effort is justified .

> do it autnomously over the night u dont need my permission to imrpove the claudebotseries and generate more diverse variety of bots. no changes in any other bots though.

> usebotv4 as ure competitor as well

## What it is

A copy of `bots/ourbot/botv4` at 8559e13 (our best bot on the real ladder), changed only here.
botv4 and every other bot are untouched. Plan: `bots/claudebots/docs/c14-plan.md`; evidence:
`bots/claudebots/docs/ladder-analysis-2-2026-09-30.md` and `bots/ourbot/botv4/next_changes.md`.

- Tests: `bots/claudebots/claudebot14/run_tests.sh` (copied from botv4, plus tests for every change).
- `bot.toml` lists the modules by name. unswbc matches `"*.py"` against file names as well as
  paths, so botv4's `include = [ "*.py" ]` also ships `tests/`. `tests/test_config.py` checks that
  the shipped set is exactly the top-level `.py` files.
- `docs/` in docstrings means `bots/ourbot/botv4/docs/` (not copied).

## How it was measured

- Local games on `arena/ladder` (the 10 ladder maps), both colours, no sandbox.
- A/B runs play a frozen copy of the bot (a snapshot) against `bots/ourbot/botv4`: 60 games each
  (repeats 3). Runs of the same code at different times varied from 30-29 to 38-22, so a single
  60-game run cannot separate changes of a few percent. Decisions also used the mechanism
  metrics below, computed from the replays.
- claudehive1 (the ladder-meta clone) is beaten 80-92% by every version here, so it separates nothing.
- CPU: `lab/cpucheck/run.py`, sandboxed. On the judge CPU points are what count, and hidden
  restarts are counted engine-side.

## Changes

| # | change | commit | evidence (vs botv4 unless noted) | kept |
|---|---|---|---|---|
| 1 | Portal warning against friendly head-ons | 9e13b03 | friendly head-ons 324 -> 26 per 60 games; 29-28-3 | yes |
| 2 | CPU budget per turn; round 0 skips the searches | a54e823, 1ee6a54, 533a917 | 0 turns over 80M, 0 hidden restarts (final check below); botv4 30 turns over 80M in the same games; 22-18 | yes |
| 3a | Grower mode (strict enemy check for long dragons) | ade1c8f | 10+ long dragons traded 77 -> 47 per 60 games; 34-25-1 | yes |
| 3b | Merge only when it helps our longest beat theirs | - | 26-34; r500 longest 34.3 vs 43.2 (same-time base 34-26, 43.8 vs 48.1) | **no** |
| 4 | Champion hunt (walk towards 15+ enemies late) | - | 32-28; 15+ enemies traded 18 (same-time base 38-22, 32) | **no** |
| 5a | next_changes #1: no remembered target for a trapped pearl | a46fdb9 | loop rounds 10.0 -> 5.2 per game; 36-24 | yes |
| 5b | next_changes #3: cheap first-turn scoring for split children | - | 28-31-1; r500 longest 38.6 vs 43.8 | **no** |
| 6 | next_changes #2: idle split window 175 -> 250 / 350 | - | 38-22 / 37-23 (base 32-28), but longest at r300 17.4 -> 11.7 / 5.6 | **no** |

### 1. Portal warning (friendly head-ons through portals)

**Problem.** botv4 lost 377 dragons, two at a time, to its own heads through portals on the
ladder. Vision never shows the far side of a portal, so a dragon steps onto an ally's head there.
Locally botv4 had 140 such events in 20 games against claudehive1. In a debug run, 11% of our
portal steps landed on an occupied tile. The movers came from the explorer (43), the pearl search
(25), remembered pearls (22) and split children's first turns (18).

**Fix.**
- **Warning.** A dragon whose head ends its turn on a tile with a portal edge sends its
  `(x, y, length)` word (botv4's merge format) by sonar through each such edge. It skips the edge
  behind it, since that ray would leave from its tail.
- **Why it arrives in time.** An ally about to cross the partner portal stands on the first tile
  that ray reaches, so it reads the warning at the start of its turn. This holds whichever of the
  two moves first: a lower id sends before the other moves; a higher id sent last round and hasn't
  moved yet.
- **Blocking.** `main.read_inbox` puts the named heads in `Map.ally_heads`. `movement.why_not`
  refuses a step onto one, and so does the first step of both pearl searches.
- **Unlinked portals.** A fresh child knows no portal exits. So a portal whose exit we haven't seen
  counts as blocked when any named ally head is out of view.
- **Children.** A split child's first turn takes a blind portal step only if nothing else is clear.

**Result.**
- 60 games vs botv4: friendly head-ons 324 (botv4) vs 26 (ours); pearls per game 719 vs 623;
  29-28-3.
- A first version without the unlinked-portal rule only got to 203.
- Of the remaining head-ons, 16 of ~30 are a split child whose head appears on the far tile before
  it can send anything.

### 2. CPU budget

**Evidence.**
- On the ladder the 35-long leader in M616673 died at 100M points at r438, and that game was lost
  35-36.
- 12,629 of botv4's 12,650 ladder turns over 60M were a process's first turn. Every round-0 turn
  cost 86-89M on the big maps.
- A sandboxed probe of a first turn:

| part | points |
|---|---|
| helper import | 14.4M |
| our modules | ~21M |
| heapq | 2.9M |
| first `Map.update` (all edges new) | ~11M |
| vision parse | ~3.5M |
| full planner on an unknown map (round 0) | up to 27M |

**Fix.**
- `budget.py` reads `time.perf_counter_ns()`. On the judge that clock advances with points, so it
  measures points exactly.
- **Soft limit.** Past `CPU_SOFT` (45M) the pearl search stops checking candidates, and the
  remembered-pearl search and the explorer are skipped.
- **Hard limit.** Past `CPU_HARD` (58M) `fallback_dir` takes a legal step without safety checks.
- **First turn.** A fresh process counts from its imports.
- **Round 0.** Round 0 takes the first-turn step, like a split child.
- **heapq.** It is imported only inside the unused `astar`.
- **Local games.** Off the judge the clock is wall time. CPython runs 50-100x faster than the judge
  charges, so local games play as if uncapped.

**Result.**
- With 50/65M limits (4 heavy maps, uncapped): max 70.5M (a warm turn), 0 turns over 80M, 0 hidden
  restarts. botv4 in the same games had 19 turns over 80M, max 84.9M.
- The limits were then lowered to 45/58M.
- The full 10-map check still had late warm turns of 65-72M: `fallback_dir` checked the budget
  once, then ran up to four safety searches. It now checks before each one (533a917). The final
  check is below.

### 3a. Grower mode

**Evidence.**
- Leading on longest at r300 against ≥1800 teams wins 18 of 50 games; otherwise 4 of 57.
- 62 of botv4's 10+ long dragons traded on the ladder died to 2-4 step sprints, only 7 to 1-step
  moves. botv4's enemy check needs a length record of at least 3 for a 2-step threat and ignores
  3 steps.

**Fix.** From round 150, a dragon at least 10 long uses `safety.enemy_check` in strict mode:
- **2 steps.** Any enemy head 2 steps away counts, unless we know for sure it is 2 long.
- **3 steps.** Any head 3 steps away over passable tiles counts, with the same exception.
- **Fallback.** `fallback_dir` tries the strict check first, then the plain one, and only then
  answers SPLIT.

**Result.** 60 games each vs botv4:

| variant | W-L | 10+ long dragons traded | r500 longest (ours vs theirs) |
|---|---|---|---|
| without grower mode | 35-25 | 77 | 42.3 vs 44.5 |
| reach 3, from length 10 (kept) | 34-25-1 | 47 | 43.4 vs 42.8 |
| reach 2 only | 33-26-1 | 67 | 42.0 vs 42.9 |
| reach 3, from length 15 | 32-27-1 | 47 | 39.2 vs 43.1 |

The win rate is within noise; the variant was kept because it loses fewer long dragons.

### 3b. Smarter merge (rejected)

**What was tried.**
- The sonar word carried `emax`, the longest enemy the sender knows of.
- A dragon did not feed an ally that was already 8+ longer than `emax`.
- A 15+ long feeder only died if its pearls could lift the ally past `emax`.

**Result.**
- 26-34 against a same-time baseline of 34-26.
- r500 longest 34.3 vs 43.2, against the baseline's 43.8 vs 48.1.
- `emax` is only a lower bound, and holding feeders back cost more than the total-length
  tiebreak saved.

The code is not in the bot.

### 4. Champion hunt (rejected)

**What was tried.** From r300, a dragon at most 8 long walked towards an enemy head in view of
known length 15+.

**Result.** 32-28, and it traded 18 enemies of 15+, against the same-time baseline's 38-22 and 32
trades.

**What stays.** botv4's `find_attack` already sprints a short dragon into any enemy that is
definitely longer and in reach. It traded 15-34 enemies of 15+ per 60 games in these runs (botv4:
12). That covers the "champion snipe" from the brief (M616652: our 5-long dragon killed their
48-long leader).

### 5a. next_changes #1: pearl-radius loop

**Problem.** `find_nearest_pearl` rejects a pearl within 5 steps whose eating is NO_WAY_BACK. The
remembered-pearl search then walked the dragon back to it from 6 steps.

**Fix.** A rejected pearl now goes into `Map.pearl_reject` for 20 rounds, and
`find_remembered_pearl` skips it until then.

**Result.** Rounds with a head held on 4 tiles or fewer over 20 rounds fell from 10.0 to 5.2 per
game. 36-24.

### 5b. next_changes #3: split child's first turn (rejected)

**Cost.** A fresh turn already costs 58-66M in the sandbox before any planning (see 2), so the
normal planner does not fit under 70M.

**What was tried.** A cheap score with no search: free tiles one step on from the target tile, plus
a pearl on it.

**Result.**
- Early child deaths fell 11%, from 46.6 to 41.4 per game within 3 rounds of birth.
- But the bot went 28-31-1, with fewer units at r100 (19.6 vs 23.9), and a shorter longest at
  r500.

Not kept.

### 6. next_changes #2: idle split window (not changed)

Same time, vs botv4 (60 games) and claudehive1 (40 games):

| cut-off | vs botv4 | longest at r300 | pearls per game | vs claudehive1 |
|---|---|---|---|---|
| 175 (kept) | 32-28 | 17.4 | 565 | 34-6 |
| 250 | 38-22 | 11.7 | 744 | 37-3 |
| 250, with 1 in 6 ids exempt from r125 | 35-25 | 13.6 | 750 | 36-4 |
| 350 | 37-23 | 5.6 | 893 | 36-4 |

- Later splitting wins locally, but it removes the long dragon at r300. On the ladder that dragon
  is what beats ≥1800 teams, and botv3_split150 won locally but did worse on the ladder.
- The cut-off does not change units at r100 at all: the r100 gap on the ladder comes from pearl
  intake, which local opponents can't show.
- So the cut-off stays at 175. This is the one to try on the ladder if a slot is spare.

## Final results

**Pool.** Head `a46fdb9` plus the budget fix `533a917`. The fix only binds on the judge, so local
games play the same. 10 ladder maps, both colours, repeats 2:

| opponent | claudebot14 W-L |
|---|---|
| botv4 | 23-17 (57.5%) |
| botv3 | 34-6 (85%) |
| gptbot | 39-1 (97.5%) |
| claudeswarm3 | 27-13 (67.5%) |
| claudebot13 | 37-3 (92.5%) |
| claudehive1 | 33-7 (82.5%) |

**Across all the A/B runs of the kept code against botv4:** 68-51-1 (57%) before the loop fix,
then 36-24 and 32-28.

**CPU.** Sandboxed, all 10 ladder maps, both colours, against botv4 at the judge's cap:
- Before `533a917`: max 72.2M (a warm turn, slithery fight r447), 0 turns over 80M, 0 hidden
  restarts, first-turn max 65.7M. botv4 in the same games: max 87.9M, 30 turns over 80M.
- After `533a917`: **max 67.4M** (warm, slithery fight r447), first-turn max 65.7M, 0 turns over
  80M, **0 hidden restarts**, 0 exceeded. botv4: max 84.9M, 29 turns over 80M.

## Known gaps

- Friendly head-ons remain where a split child's head appears on the far side before it can warn,
  and where an ally's body, not its head, is on the far tile.
- Grower mode is by length (10+ from r150), not "our single longest dragon". Dragons don't know
  their allies' lengths outside the merge window.
- The r100 economy gap against ladder swarms (4-8x fewer units on Schooltime, Devil and Trophy) is
  untouched. Local opponents can't reproduce it.
- **First turns still cost 58-66M** (imports ~37M). The helper's Enums and NamedTuple alone cost
  ~7M. Trimming them is the way to afford real first-turn planning (next_changes #3).
- On the judge the budget can make a heavy turn skip pearl checks, which local games never show.
