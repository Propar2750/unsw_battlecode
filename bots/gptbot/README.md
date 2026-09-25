# GPTBot

An independent Python bot for UNSW Battlecode. Uses exact current-turn movement,
body memory, cautious map symmetry, pearl routing, selective sprints, safe opening
splits, local threat estimates, and optional sonar hints.

- [Design and strategy corrections](docs/design.md)
- [Development workflow](docs/workflow.md)
- [Implementation and module guide](docs/implementation.md)
- [Goal dependencies and arrival-state planning](docs/goals.md)
- [Coverage of both strategy documents](docs/strategy-coverage.md)
- [Edge cases and approximation boundaries](docs/edge-cases.md)
- [Exploration diagnosis and fix](docs/exploration.md)
- [Attack setup, portals and pocket fixes](docs/attacks-portals-and-pockets.md)
- [Long-snake replay analysis and attack missions](docs/long-snake-analysis.md)
- [Validation results](docs/validation.md)

From the workspace containing `git/` and `.venv/`:

```sh
.venv/bin/python -m unittest discover -s git/bots/gptbot/tests -v
.venv/bin/python git/bots/gptbot/tools/engine_checks.py
.venv/bin/python git/bots/gptbot/tools/sandbox_stress.py
.venv/bin/python git/bots/gptbot/tools/benchmark.py --sandbox --opponent git/bots/claudebots/claudebot9
.venv/bin/unswbc run git/maps/arena.map git/bots/gptbot git/bots/starterbot
```

`bot.toml` lists the standalone runtime files explicitly. No runtime dependencies
outside Python's standard library. The wire parser is tested against the included
unchanged official helper. Voluntary attack rollout is controlled by
`ATTACKS_ENABLED` (currently enabled); see the validation report before changing a benchmark setting.
Parameters are in `config.py`. This project does not submit or activate itself.
