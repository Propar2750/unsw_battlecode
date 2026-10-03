# Claudebot iteration workflow

How each loop iteration produces the next version. Written for whoever (human or agent)
picks this up cold.

## Folders

- `claudebotN/` is one shippable bot (`unswbc submit claudebotN`). Frozen once `claudebotN+1` exists.
- `arena/` is the tournament harness; `arena/results/latest.md` is the current leaderboard.
- `bots/claudebots/tests/` targets the newest folder by default (`CB_BOT=claudebot2 bots/claudebots/run_tests.sh` to pick one).
- `docs/superpowers/specs/2026-09-23-claudebot-design.md` is the architecture; module docstrings
  are the contracts.

## One iteration

1. Pick one improvement from the roadmap in the spec (or from a weakness the last tournament
   showed: death reasons, maps lost, colour asymmetry).
2. `cp -r claudebotN claudebotN+1` (drop `.unswbc-build/`), bump `version` in `cb/config.py`,
   start `VERSION.md` with the hypothesis.
3. Write the task spec for a subagent: which module(s) change, the contract, the edge cases,
   the tests to add. Dispatch; verification agents can run in parallel on disjoint files.
4. `bots/claudebots/run_tests.sh` must pass. Then run the harness:
   `env -u PYTHONPATH .venv/bin/python arena/tournament.py claudebotN+1 claudebotN mybot --maps all --jobs 8`
   and, before any submission, a sandbox pricing pass on the biggest maps:
   `... --maps big_empty,help,schooltime --sandbox` (max points per turn must stay under 70M).
5. Promotion rule: the new version scores strictly more points than the old one over all maps
   in both colours, and has zero deaths by `hit wall`, `no valid action`, `hit itself` or timeout.
   If it fails, either fix or record the negative result in VERSION.md and try something else.
6. Record the result in `VERSION.md` (what changed, harness numbers, sandbox max points) and commit.

## Local vs judge

- Local runs use `UNSWBC_PYTHON=.venv/bin/python` (CPython 3.13, as the judge).
- `--sandbox` prices Python in judge points; a plain run only measures wall time.
- Logging costs points: `debug_log` and `indicator` in `cb/config.py` stay `False` in shipped versions.
