# Handoff: claudebot for UNSW Battlecode

Written 2026-09-23, updated the same evening. Read this first, then the files it points at.

## The goal

Build "claudebot", a bot for UNSW Battlecode (snake-like dragons, docs in `documentation/official/`),
that is the top-ranked bot the moment it is submitted. Keep every version in its own folder
(`claudebot1/`, `claudebot2/`, ...) and play versions against each other with the tournament harness.
The user wants Claude to be the **orchestrator**: write specs and module contracts, dispatch subagents
to implement and verify, review the results. Modularity is a hard requirement: one file per concern,
helper functions for repeated tasks, a centralised map store, one vision system, one movement module
that owns every legality edge case, every public function documenting and testing its edge cases.

## Read in this order

1. `docs/superpowers/specs/2026-09-23-claudebot-design.md` — architecture, module contracts, roadmap.
2. `docs/claudebot-workflow.md` — how one iteration works and the promotion rule.
3. `claudebot1/cb/__init__.py` and the docstring at the top of each `claudebot1/cb/*.py` — the contracts.
4. `arena/README.md` — the harness. `arena/results/latest.md` — the current leaderboard.
5. `documentation/onlyhuman/parv1.md` — the user's own notes (Python first, C++ only if points bind).
6. Game rules you must not get wrong: `documentation/official/execution-order.md`, `movement.md`,
   `death.md`, `timeouts.md` (100M CPU points per turn in the judge, first turn included).

## Current state (updated 2026-09-23, evening)

- **claudebot1 is frozen** (`7220bcf`); its VERSION.md has all numbers. It fits the judge CPU budget:
  round 0 at most 38.6M, steady turns at most 33.7M on the 64x64 maps. The helper import is replaced
  by `cb/protocol.py`, and `main.py` preloads the compiled modules. It beats mybot 18/18.
  The queen_of_spades teammate head-to-head is fixed; the regression fixtures were wrong, not the bot.
- **Refbots** (`arena/refbots/`, README there) all run. Smoke tournament
  (`arena/results/20260923-181643-refbots-smoke.md`): swarm 69-0-3, hunter 46-0-26,
  claudebot1 36-2-34, greedy 21-2-49, mybot 6-0-66.
- **claudebot1's weakness:** 76 of 123 deaths are "hit itself". It boxes itself in on crowded boards,
  never splits, and goes 1-17 vs swarm.
- **claudebot2 is frozen** (`48b232c`). Its survival flood counts only seen tiles; it also handles hidden
  segments, floods that hit their cap, and a survival check at the end of each planned path. It beats
  claudebot1 11-0-7 and came 2nd of 6 in `arena/results/20260923-193312-cb2-selftrap.md`
  (swarm 83-0-7, claudebot2 56-0-34, hunter 54-0-36, claudebot1 43-2-45). It still loses to swarm 4-14.
  Self-hits: 85 against claudebot1's 97. Its emergency split is implemented but off.
- **claudebot3** (`48b232c`) is a copy of claudebot2. Its hypothesis: a real splitting policy.
  A subagent is working on it (uncommitted edits). Check claudebot3/VERSION.md and `git status`.
- Tests: `CB_BOT=claudebot3 ./run_tests.sh` gives 294 passed at 48b232c.

## Known problems

1. Self-trap deaths: reduced in claudebot2. The main remaining cause is unseen kelp (symmetry mirror fill would help), plus corridor cut-offs.
2. No splitting: swarm wins by numbers (claudebot3, in progress).
3. Under judge pricing, long late-game dragons trip the soft budget (516 of about 1,300 turns fell
   back to a local move on big_empty). The next lever is cheaper floods.
4. On help, one dragon per team dies at round 0 ("hit itself"); mybot does too. Probably the map.

## How to run things

```
./run_tests.sh                       # pytest with a clean env; never call pytest directly (ROS on PYTHONPATH)
CB_BOT=claudebot2 ./run_tests.sh     # test a specific version (default: highest-numbered folder)
env -u PYTHONPATH .venv/bin/python arena/tournament.py claudebot1 mybot --maps all --jobs 8
env -u PYTHONPATH .venv/bin/python arena/tournament.py claudebot1 mybot --maps big_empty,help --sandbox   # judge pricing
UNSWBC_PYTHON=.venv/bin/python unswbc run maps/arena.map claudebot1 mybot --no-replay -v         # one match, every turn printed
```

`unswbc` 0.3.5 is at `/home/propar/.local/bin/unswbc`. `.venv` is CPython 3.13 with numpy and pytest.
Local runs otherwise use `/usr/bin/python3` (3.10), so keep the code 3.10-compatible. No auth key is set
(`unswbc auth set bc_...` is needed before `unswbc submit`); do not submit without the user.

## Next steps, in order

1. Finish claudebot3 (splitting), run the cb3-split tournament, record the results, and promote or reject it.
2. claudebot4: symmetry mirror fill of static map data (unseen kelp was the biggest self-trap cause).
3. Then cheaper floods under judge pricing, symmetry inference and mirror fill
   (`docs/superpowers/specs/2026-09-21-map-storage-design.md`), opponent modelling, and sonar.
4. Before any submission: a sandbox pricing pass on the three biggest maps, zero
   hit-wall / no-valid-action / hit-itself / timeout deaths, and the user's go-ahead.

## Conventions and gotchas

- Directions are ints N=0,E=1,S=2,W=3; tile index `y*w+x`; slot `idx*4+d`. Vacate convention: a tile with
  `vacate_after == v` is blocked at step `t` iff `v >= t`; t=1 is this turn's move; own tail is blocked at t=1
  because the self-collision check runs before the tail advances.
- `cb/vision.py` is the only module allowed to touch the official `helper.py`. Everything else works on ints.
- `debug_log` and `indicator` in `cb/config.py` must be `False` in anything shipped (stdout costs points).
- `bot.toml` ships `*.py` and `cb/*.py`; subfolders are fine, tested.
- `bot/` and `documentation/onlyhuman/parv1.md` are the user's own earlier scratch work; leave them alone.
- Memory notes for Claude live in `~/.claude/projects/-data-College-Competitions-unsw-battlecode/memory/`.
