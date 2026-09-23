# Handoff: claudebot for UNSW Battlecode

Written 2026-09-23 (session paused mid-iteration). Read this first, then the files it points at.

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

## Current state (commit 2812d33 = last fully green state; a WIP commit follows it)

`claudebot1/` is a complete, tested baseline:
- Persistent world map (kelp, portals, spawn countdowns, pearls, occupancy) built from the 7x7 window.
- Exact own-body tracking; other dragons reconstructed from segment facings to get vacate times.
- Eating-aware safety model: a step that eats keeps the tail one more turn, and the trap flood fill
  counts only pearl-free reachable tiles as room (this fixed a "hit itself" death).
- Bounded time-aware BFS to the best of visible pearl, remembered pearl, predicted spawn, unexplored tile.
- No splitting, no sonar yet.

Harness result vs the starter bot (`arena/results/20260923-152428-v1-vs-starter.md`): 17 wins of 18
over all 9 maps in both colours. Tests at 2812d33: 119 passed, 2 xfailed. At the WIP commit: 123 passed, 3 failed (see below).

## Known problems (the two blockers before any submission)

1. **First turn exceeds the judge's CPU limit.** Under `--sandbox` pricing claudebot1 dies on round 0
   ("exceeded CPU limit"). Prime suspect: `from dataclasses import dataclass` in `cb/config.py` (pulls in
   `inspect`), plus `WorldMap.__init__` building 4n tables on 64x64 maps. The starter costs ~17M points
   on round 0 and ~5M after. Target: first turn < 45M, steady turns < 35M on `big_empty`/`help`.
2. **Teammate head-to-head.** On `queen_of_spades` as team B, our two dragons died at round 117 by
   moving into each other's head. `movement.classify_step` should BLOCK any head tile; suspects are the
   "blind portal" rule (the map has 4 portal edges) or a mis-parsed head at the window edge.

Also seen: two deaths on `trophy` from multi-round enemy cut-offs that a one-step trap check cannot see
(roadmap: opponent modelling in claudebot4).

## Work that was interrupted (committed as WIP, see `git log`)

Three subagents were cut off by a usage limit part-way through. Their partial edits are committed in
the WIP commit after 2812d33 so nothing is lost, but **`./run_tests.sh` has 3 failing tests** in
`tests/test_regressions.py` (the unfinished head-to-head fix). State per task:

| Task | Done | Not done |
|---|---|---|
| Cut sandbox CPU cost | `cb/config.py` no longer uses `dataclasses` (measured: the import cost ~11M points and applying `@dataclass` ~12M, a quarter of the first turn). | Nothing else was measured or changed. Still to do: price `WorldMap.__init__` on 64x64, per-turn phases, and produce the sandbox table for arena/default/big_empty/help. Verify round 0 now passes under `--sandbox`. |
| Teammate head-to-head bug | `movement.build_occupancy`: a lower-id teammate's head neighbours are no longer risky (it already moved; the lower id yields). New `blind_step()` helper: a linked-portal step onto an unseen tile is RISKY. `strategy`: RISKY first steps are only used when no SAFE step survives the trap check. `fallback_direction` and `bfs(max_nodes<=0)` contract fixes landed and their xfail markers were removed. Three new regression tests were written from the round-117 trace. | The three new tests fail: `test_qos_117_blind_portal_step_onto_a_teammate_head_is_not_taken`, `test_qos_117_bot3_then_survives_its_own_turn`, `test_visible_head_on_the_far_side_of_a_portal_is_blocked`. Read those tests first: they encode the exact situation. The root cause has not been confirmed. Re-run `UNSWBC_PYTHON=.venv/bin/python unswbc run maps/queen_of_spades.map mybot claudebot1 --no-replay` after fixing. |
| Reference sparring bots | `arena/refbots/{greedy,hunter,swarm}/` exist; `arena/tournament.py` gained `display_names()` and `pathA`/`pathB` so bots can be given as paths. | Not verified to run; no `arena/refbots/README.md`; the `--tag refbots-smoke` tournament was not run; `tests/test_tournament.py` may need a case for `display_names`. |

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

1. Finish the three interrupted tasks above (start with the failing regression tests); get the suite green; commit.
2. Fill in `claudebot1/VERSION.md` with the harness and sandbox numbers; commit. claudebot1 is then frozen.
3. Start `claudebot2/` per `docs/claudebot-workflow.md`. Roadmap item: symmetry inference + mirror fill of
   static map data (a full design already exists in `docs/superpowers/specs/2026-09-21-map-storage-design.md`),
   better predicted-spawn targeting, and whatever the refbot tournament exposes as the biggest weakness.
4. Then splitting policy (claudebot3), opponent modelling / cut-offs (claudebot4), sonar map sharing (claudebot5).
5. Before any submission: sandbox pricing pass on the three biggest maps, zero `hit wall` / `no valid action`
   / `hit itself` / timeout deaths, and the user's go-ahead.

## Conventions and gotchas

- Directions are ints N=0,E=1,S=2,W=3; tile index `y*w+x`; slot `idx*4+d`. Vacate convention: a tile with
  `vacate_after == v` is blocked at step `t` iff `v >= t`; t=1 is this turn's move; own tail is blocked at t=1
  because the self-collision check runs before the tail advances.
- `cb/vision.py` is the only module allowed to touch the official `helper.py`. Everything else works on ints.
- `debug_log` and `indicator` in `cb/config.py` must be `False` in anything shipped (stdout costs points).
- `bot.toml` ships `*.py` and `cb/*.py`; subfolders are fine, tested.
- `bot/` and `documentation/onlyhuman/parv1.md` are the user's own earlier scratch work; leave them alone.
- Memory notes for Claude live in `~/.claude/projects/-data-College-Competitions-unsw-battlecode/memory/`.
