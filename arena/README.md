# arena: local tournament harness

`arena/tournament.py` plays every unordered pair of the listed bots on every selected
map, in **both colour orders** (turn order depends on team colour), `--repeats` times,
in parallel, and writes a leaderboard plus per-match records.

## Run

```
env -u PYTHONPATH .venv/bin/python arena/tournament.py BOT [BOT ...] \
    [--maps all|name,name] [--mapdir DIR] [--repeats N] [--jobs N] [--sandbox] [--replays] \
    [--tag TEXT] [--timeout SECS]
```

Examples:

```
# smoke test on three maps
env -u PYTHONPATH .venv/bin/python arena/tournament.py claudebot1 mybot \
    --maps arena,default_small,Colosseum --jobs 6 --tag smoke

# full round robin of three versions, every map, 3 repeats, with CPU pricing
env -u PYTHONPATH .venv/bin/python arena/tournament.py claudebot2 claudebot1 mybot \
    --maps all --repeats 3 --sandbox --tag v2

# one bot on its own plays itself
env -u PYTHONPATH .venv/bin/python arena/tournament.py claudebot1
```

| option | default | meaning |
|---|---|---|
| `BOT ...` | | bot project directories relative to the repo root (`mybot`, `claudebot1`, `arena/refbots/greedy`, ...). The leaderboard uses the folder name. One bot plays itself. |
| `--maps` | `all` | `all` or comma-separated names from `maps/` (with or without `.map`) |
| `--mapdir` | `maps` | folder the maps are read from (relative to the repo root), e.g. `arena/genmaps` for the generated robustness maps (`arena/genmaps/README.md`) |
| `--repeats` | 1 | times each (map, colour order) pairing is played |
| `--jobs` | 8 | matches run concurrently (each match spawns its own bot processes) |
| `--sandbox` | off | `unswbc run --sandbox -v`: judge's sandbox; collects CPU points per turn |
| `--replays` | off | keep a `.replay` per match under `arena/results/<stem>-replays/` |
| `--tag` | | suffix for the output files |
| `--timeout` | 600 | seconds per match before it is recorded as an error |

The harness sets `UNSWBC_PYTHON` to `<repo>/.venv/bin/python` (CPython 3.13, like the
judge) unless it is already set, and strips `PYTHONPATH`. It always exits 0 unless
the arguments are wrong (missing bot directory or map), so scripts can go on to read
the results even when our bot loses.

Reference sparring bots (`greedy`, `hunter`, `swarm`) live in `arena/refbots/`; see
`arena/refbots/README.md`.

## Output

Written to `arena/results/`:

- `<timestamp>[-tag].json`: `meta` (arguments, wall time), `summary` (below) and
  `records`, one per match: `map`, `botA`, `botB`, `repeat`, `winner` (`A`/`B`/`draw`),
  `winner_bot`, `rounds`, `reason`, `deaths` (round, bot index, team, bot name, reason),
  `events` (other notices, e.g. `exceeded CPU limit`; also `stderr output` once per bot
  stderr block and `LOG ERROR <exception>` for our bots' caught exceptions, with the
  line in `detail`), `points` (sandbox CPU points
  max/mean/turns per bot), `duration`, `elapsed`, `error`, `command`, `replay`.
- `<timestamp>[-tag].md`: leaderboard (played, wins, draws, losses, points with
  win = 1 / draw = 0.5, win rate, points as A and as B), head-to-head table,
  per-map points, death reasons per bot, sandbox CPU points (with `--sandbox`) and an
  Errors table if any match crashed, timed out or printed no result line.
- `latest.json` / `latest.md`: copies of the most recent run.

The leaderboard and both paths are also printed to stdout.

## Code layout

Small, engine-free functions so the pieces can be tested without `unswbc`:

- `parse_result(text) -> dict`: winner, rounds, reason, elapsed, deaths, points, events
  from one match's output. Garbage input gives `winner=None`, never an exception.
- `display_names(bot_paths) -> list[str]`: leaderboard names (folder basenames, full paths on a clash).
- `build_schedule(bots, maps, repeats, paths=None) -> list[dict]`: the match list; `paths`
  maps a display name to its directory, stored per match as `pathA`/`pathB`.
- `run_match(match, ...) -> dict`: runs `unswbc run` once; errors become `record["error"]`.
- `summarize(records) -> dict`: leaderboard, by-colour, head-to-head, per-map, deaths,
  sandbox, errors.
- `render_markdown(summary, meta) -> str` / `render_leaderboard(summary) -> str`.

Tests: `tests/test_tournament.py`, run with `./run_tests.sh -k tournament`.
