# claudehive1

## What the user asked (verbatim)

> do it autnomously over the night u dont need my permission to imrpove the claudebotseries and generate more diverse variety of bots. no changes in any other bots though.

## What it is

A small, fresh-code clone of the strategy that every 1800-2100 ladder team plays (team "B"
in `bots/claudebots/docs/ladder-analysis-2026-09-29.md`). It has two jobs: a ladder
candidate, and the local sparring partner that our local tests lacked. Fidelity to B came
before cleverness.

The decision code is new. `helper.py` and `bot.toml` come from claudebot13. `hive/protocol.py`,
the portal linking in `hive/world.py`, and the `.pyc` preload in `main.py` are adapted from
claudebot13. The bot is about 1,230 lines (`main.py` plus `hive/`). It sends no sonar, so it
stays on protocol 2.

## Design (one concern per module)

| module | job |
|---|---|
| `hive/grid.py` | index math, wrap-around, step table |
| `hive/world.py` | per-process memory: edges, portal links, last-seen round, pearls, spawn rounds |
| `hive/view.py` | parses a round block into a `View`: other dragons' length (visible parts; "exact" when no part is on the window's ring), and our own body chained from the head. From that, `blocked`: the last step at which each tile is still occupied. Our tail frees up as we move; the neck is always blocked, even across a portal |
| `hive/search.py` | bounded BFSs: `reach` (time-aware, from the head), `distances` (plain, stops once our head's neighbours are labelled, node cap), `room` (flood fill) |
| `hive/danger.py` | the trade rule (`we_trade`: we are not longer; `they_dive`: they are not longer), and the tiles that diving enemy heads reach in 1-3 steps |
| `hive/trade.py` | rule 2: step or sprint (2-3 steps; needs length k+1) into the head of an enemy we are not longer than. Equal or unknown length: every other round only |
| `hive/merge.py` | rule 7: from r300, die (no action) next to a strictly longer teammate head in view. Before r300 this happens only at the unit cap, and only for 2-long dragons |
| `hive/economy.py` | rule 1: split at length >= 4 (4 → 2+2, 5 → 3+2, longer halves) while below the cap. After r300, only 4-5 long dragons with no teammate in view split. No split if the child would be born boxed in. Escape split (rule 8): keep 2, the rest walks out |
| `hive/roam.py` | idle goal: a hashed far-away tile per dragon, redrawn every 40 rounds or when it cannot be approached |
| `hive/steer.py` | rules 3-6: scores each non-fatal first step. Traps (a pocket smaller than 10 tiles for length <= 3; smaller than L+2 for longer dragons, except a pocket shorter than a 4-6 long dragon that holds 2+ pearls). Diving enemies' reach (-3000/-600/-100 for 1/2/3 steps), -20 per enemy head within 3, teammate spacing -20 per missing step below 3. Target: the nearest pearl no closer teammate is heading for, else an unlinked portal, else the roam goal. Momentum. A linked portal whose exit is out of view costs 30 steps |
| `hive/brain.py` | priority: trade > merge > (no step or tiny trap → escape split / no action) > split (roomy, no diving enemy within 2 steps) > step |

Tests: `CB_BOT=claudehive1 ./run_tests.sh` (50 tests: `tests/test_hive_*.py`, board helper
`tests/hive_board.py`). `tests/conftest.py` collects only `test_hive_*` for claudehive bots and
skips them for every other bot. The claudebot13 suite still passes (716 passed, 22 skipped).

## Important: arena/ladder has no pearl spawns

Every `TILE` line in `arena/ladder/*.map` is `0 0`. The ladder replays zero out the spawn
windows, so on those maps no pearl ever spawns. Games there are pure attrition over the
starting length, and they cannot measure any economy (units at r100 were 5-11 for us). The
same holds for the earlier local baseline in `c14-plan.md` ("everyone 41-45%").

For the economy and fidelity numbers I used `lab/ladderfed/*.map` (git-ignored). This is the
spawn reconstruction the claudeswarm4 agent built from the ladder replays (its
`scratchpad/build_fed.py`). I copied it from worktree `agent-a2ba5cc7fb9f4556c`:
- Schooltime, Autarky, Trauma, Trophy, Default: the local `maps/` TILE lines.
- Prisoners Dilemma and Queen Of Spades: partly estimated.
- Portals and Slithery Fight: fully estimated from the replays.

Worth committing as its own map set; I did not, because it is another agent's work in progress.

## Fidelity vs B (final version f110b69, 20 games vs botv4, lab/ladderfed, both colours)

B's numbers are from the analysis (sections 4.1-4.7). "vs botv4" means batch b4 (5 ladder games).

| metric | B | claudehive1 |
|---|---|---|
| units at r100, Schooltime | 64 (vs swarm2), 32 (vs botv4) | 37, 34 |
| units at r100, Slithery Fight | 60-64 (vs swarm2), 46 (vs botv4) | 38, 37 |
| 2+2 share of splits | 53-83% | 92% (keep-2: 166 in 20 games) |
| steps into an adjacent enemy head, we shorter | 59-95% | 81% (144/178) |
| same, equal | 32-64% | 48% (80/167) |
| same, we longer | 10-35% | 2% (3/126) |
| moves with an enemy head within Manhattan 3 | 11-15% | median 19% (2-44%; small maps high) |
| mean distance to the nearest teammate head | 3.1-3.8 | median 4.9 |
| units r300 → end, Slithery Fight | 54-64 → 3-27 | 36-38 → 7-13 |
| total length at r300, Slithery | 253-254 | 110-111 |
| longest at r499, Slithery | 39-62 | 35, 4 |
| longest at r499, Schooltime / Portals | (games ended early) / 53, 39 | 54, 38 / 3, 0 |
| sprints | 0.7-16 per 1000 actions, mostly trades | ~1-3 per 1000 (e.g. 18 in 11,764 turns), all trades |

On arena/ladder (no spawns) the same run gave 2+2 63%, dives 62% / 45% / 0%, enemy within 3
6%, and nearest teammate 9.1.

Summary:
- **B-like:** the split pattern, the trade and dive behaviour, the spread, units at r100 on
  Slithery Fight, and the merge's unit collapse from r300.
- **Not B-like:** mid-game growth. Our total length at r300 is about half of B's, so the
  late merge builds a shorter champion. The champion is also often traded away (a 26-28 long
  dragon in a head-on) before r499.

## Round-robin (final version, repeats 1, both colours, per opponent)

**arena/ladder (no pearl spawns), hive1 W-D-L:**

| opponent | total | per map (aut, def, por, pd, pd6, qos, sch, sli, tra, tro) |
|---|---|---|
| botv4 | 4-1-15 | 0-0-2, 0-0-2, 1-0-1, 0-0-2, 1-0-1, 0-0-2, 0-0-2, 0-0-2, 1-1-0, 1-0-1 |
| botv3 | 4-3-13 | 0-0-2, 1-0-1, 1-0-1, 0-0-2, 1-0-1, 0-0-2, 0-0-2, 0-0-2, 0-2-0, 1-1-0 |
| gptbot | 6-0-14 | 0-0-2, 1-0-1, 0-0-2, 0-0-2, 1-0-1, 1-0-1, 0-0-2, 0-0-2, 1-0-1, 2-0-0 |
| claudeswarm3 | 3-2-15 | 0-0-2, 0-0-2, 0-0-2, 0-0-2, 0-0-2, 0-0-2, 0-1-1, 0-0-2, 2-0-0, 1-1-0 |
| claudebot13 | 3-2-15 | 1-0-1, 0-0-2, 1-0-1, 0-1-1, 1-0-1, 0-0-2, 0-0-2, 0-0-2, 0-1-1, 0-0-2 |

Most losses are "on length": we split everything into 2s and the pieces cannot regrow on
these maps.

**lab/ladderfed (spawns reconstructed), hive1 W-D-L:**

| opponent | total | per map (aut, def, por, pd, pd6, qos, sch, sli, tra, tro) |
|---|---|---|
| botv4 | 4-0-16 | 1-0-1, 2-0-0, 0-0-2, 0-0-2, 0-0-2, 0-0-2, 1-0-1, 0-0-2, 0-0-2, 0-0-2 |
| botv3 | 9-0-11 | 1-0-1, 2-0-0, 0-0-2, 1-0-1, 0-0-2, 1-0-1, 2-0-0, 0-0-2, 0-0-2, 2-0-0 |
| gptbot | 18-0-2 | 2-0-0 x8, trauma 0-0-2, trophy 2-0-0 |
| claudeswarm3 | 6-0-14 | 0-0-2, 0-0-2, 1-0-1, 0-0-2, 0-0-2, 1-0-1, 2-0-0, 2-0-0, 0-0-2, 0-0-2 |
| claudebot13 | 2-0-18 | 0-0-2, 1-0-1, 0-0-2, 0-0-2, 0-0-2, 0-0-2, 1-0-1, 0-0-2, 0-0-2, 0-0-2 |

## CPU (sandbox, lab/cpucheck/run.py, vs botv4, seed 1, both colours)

| maps | turns | max per turn | first-turn max | hidden restarts | turns > 80M |
|---|---|---|---|---|---|
| arena/ladder slithery_fight + schooltime | 11,050 | 31.6M | 31.1M | 0 | 0 |
| lab/ladderfed slithery_fight + schooltime | 47,210 | 31.9M (a first turn) | 31.9M | 0 | 0 |

Warm turns peak at 30.3M. The first turn costs about 30M: the interpreter, our `.pyc`
preload, and a WorldMap for up to 64x64. Two regressions were found and fixed on the way
(see the log).

## Measured log (every change; 20 games vs botv4 on lab/ladderfed unless noted)

| commit | change | result |
|---|---|---|
| 25698a1 | first complete bot | 3-17. Found: after crossing a portal the neck is out of view and was stepped into (fixed before commit: neck always blocked). 60 pairs of our own heads collided at portal exits in one Schooltime game |
| 14b113a | roam by plain distance; redraw an unapproachable goal; escape split only in pockets under 10 tiles | 3-17. Idle dragons no longer circle against Schooltime's kelp border for dozens of rounds |
| f869b68 | reverse search stops once our head's neighbours are labelled | CPU: sandbox max 70-86M → about 58M. Slowest local decide 6.5 → 1.0 ms |
| 2017c72 | 4+ dragons may farm pockets shorter than themselves; a blind linked-portal exit costs 30 steps | 4-1-15. Negative side: Autarky became a stub mill (248 keep-2 splits in one game) |
| da52e33 | a pocket needs 2+ pearls | keep-2 on Autarky 248 → 2-3 per game |
| 1fdcd39 | equal trades on every other round | equal-dive rate 75-95% → 44-55% (B 32-64%) |
| e5a69aa | no voluntary split if the child is born boxed in | 1-19 in that run (noise-level). Stops the early deaths of 2-long pieces cut from Slithery's coiled start dragons |
| 34e4942 | only 4-6 long dragons farm pockets | A 25-long had escape-split through ten "pockets" in 40 rounds on Schooltime. 4-16 |
| 35edae3 | a teammate claims only its own nearest pearl | 4-16. Units at r100 on Slithery 28/34 → 40/54 |
| 5458546 | at the cap before r300, only 2-long dragons merge | 4-16. It had made 166 at-cap suicides in r100-300 of one Slithery game; B's early deliberate deaths are rare |
| f110b69 | reverse-search node cap | CPU: warm max 80.1M → 30.3M (a 2-long in a dead-end corridor flooded the whole map). 0 hidden restarts |

## Known gaps and weaknesses

- **Weak against our local bots on the fed maps.** Record: 4-16 vs botv4, 2-18 vs
  claudebot13, 6-14 vs claudeswarm3; B beat botv4 5-0 on the ladder. Where it loses:
  - Prisoners Dilemma (0-4 vs botv4): its pearls spawn almost only in the centre pockets, and
    botv4 farms them faster.
  - The r499 tiebreak: our total length at r300 is about half of B's. The merge loses half of
    every dying dragon, and our champion often dies in a head-on late.
  - Being eliminated on small maps (Trophy, Queen Of Spades).
- **Portals.** Rule 6 (step through unlinked portals when idle) sends 2-3 long dragons into
  2-tile rooms they cannot leave. Two of our dragons also cross the same portal pair from
  both sides and hit head-on: 100 such pairs in 20 games vs botv4, most at portals. Vision
  stops at portals, and there is no sonar to coordinate.
- **Crowding in 1-wide mazes (Schooltime).** 2-3 long dragons get boxed in by teammates:
  about 60 no-action deaths of 2-long dragons before r300 per game. B shows the same failure
  (b2: 970 kelp deaths with no free move).
- **The fed maps are estimates.** Local botv4 reaches 44-61 units by r100 on fed Schooltime;
  on the real ladder vs B it had 9. Local results remain a rough guide to the ladder.
- **Not implemented:** sonar (vision proved enough for the merge); B's variation between
  teams (b1 sprints often, b2/b3 suicide into their own neck instead of sending no action).
