# Handoff: claudebot for UNSW Battlecode

Written 2026-09-23, updated 2026-09-24. Read this first, then the files it points at.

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

## Current state (updated 2026-09-24, night)

- **claudebot9** (final of this push) = claudebot8 + an 8-slot unit reserve for long dragons' emergency
  splits (104-90 vs claudebot8 on the bench, 61-1 vs swarm). **claudebot8** (`7d0ceab`) = claudebot7 + a trade
  gate (no trades with < 3 dragons or > 2 enemy heads in view) + emergency split always allowed below the
  unit limit: 141-53 vs claudebot7, 194-0 vs swarm, sandbox max 45.96M points, 22.3MB per dragon.
- **claudebot7**: claudebot6 + portal fixes, head-on trades, crowd flood changes, huge-dragon emergency split
  (143-51 vs claudebot6). Lab write-ups: `docs/lab-notes/`.
- **Evaluation is the bench**: `arena/bench/` (97 maps, 194 games per pairing, ~8 min at `--jobs 22`
  on an idle machine; 1 SD ~7 games). 18-game runs are coin flips between near-equal builds.
- Harness: private bot copies per match, final lengths per game (Games table), `--mapdir`,
  `arena/variant.py` for config sweeps, progress lines flushed. Result `.json` files are not committed.

## Known problems

1. Small crowded maps (g22, g03 variants) and coiled starts (g11): remaining losses to swarm, by elimination.
2. Self-hits per dragon are still ~0.29 on the bench; most deaths are all-blocked turns in large teams.
3. Split policy and emergency caps were tuned on 9 maps with noisy 18-game runs; re-tune on the bench.
4. Round-500 tiebreak: no dragon knows if it is our longest (sonar unused).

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

1. Untested sweeps on claudebot9 (docs/lab-notes/sweep2.md): split_max_units 32, trap_fill_margin 6/10,
   split_max_length, split_stop_round, split_child_length 3; the reserve size (4/8/16).
2. selfhit's lead (docs/lab-notes/selfhit.md): target steps judged safe that teammates close 2-6 turns
   later (84% teammate-blocked); a survival flood that withholds tiles near crowded teammate heads.
3. Workflow: subagents in lab/<name> copies, time-boxed, screened on the bench vs the current best; they must
   not leave `until ...; sleep` wait loops behind (check `pgrep -f shell-snapshots` after each report).

## Conventions and gotchas

- Git: pull (with `--no-rebase`), commit and push each time a version changes. Never stage `bot/` or `parv1.md`.

- Directions are ints N=0,E=1,S=2,W=3; tile index `y*w+x`; slot `idx*4+d`. Vacate convention: a tile with
  `vacate_after == v` is blocked at step `t` iff `v >= t`; t=1 is this turn's move; own tail is blocked at t=1
  because the self-collision check runs before the tail advances.
- `cb/vision.py` is the only module allowed to touch the official `helper.py`. Everything else works on ints.
- `debug_log` and `indicator` in `cb/config.py` must be `False` in anything shipped (stdout costs points).
- `bot.toml` ships `*.py` and `cb/*.py`; subfolders are fine, tested.
- `bot/` and `documentation/onlyhuman/parv1.md` are the user's own earlier scratch work; leave them alone.
- Memory notes for Claude live in `~/.claude/projects/-data-College-Competitions-unsw-battlecode/memory/`.
