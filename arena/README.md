# arena: local tournament harness

`arena/tournament.py` plays every unordered pair of the listed bots on every selected
map, in **both colour orders** (turn order depends on team colour), `--repeats` times,
in parallel, and writes a leaderboard plus per-match records.

## Run

```
env -u PYTHONPATH .venv/bin/python arena/tournament.py BOT [BOT ...] \
    [--maps all|name,name] [--mapdir DIR] [--repeats N] [--jobs N] [--sandbox] [--replays] \
    [--tag TEXT] [--timeout SECS] [--serve [PORT]] [--host HOST]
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

# watch it in the browser while it runs (http://127.0.0.1:8765/#<stem>)
env -u PYTHONPATH .venv/bin/python arena/tournament.py claudebot2 claudebot1 --serve
```

| option | default | meaning |
|---|---|---|
| `BOT ...` | | bot project directories relative to the repo root (`mybot`, `claudebot1`, `arena/refbots/greedy`, ...). The leaderboard uses the folder name. One bot plays itself. |
| `--maps` | `all` | `all` or comma-separated names from `maps/` (with or without `.map`) |
| `--mapdir` | `maps` | folder the maps are read from (relative to the repo root), e.g. `arena/genmaps` for the generated robustness maps (`arena/genmaps/README.md`) |
| `--repeats` | 1 | times each (map, colour order) pairing is played |
| `--jobs` | 8 | matches run concurrently (each match spawns its own bot processes) |
| `--sandbox` | off | `unswbc run --sandbox -v`: judge's sandbox; collects CPU points per turn. Only for the timeout check (see Sandbox convention) |
| `--replays` | off | keep a `.replay` per match under `arena/results/<stem>-replays/` |
| `--tag` | | suffix for the output files |
| `--timeout` | 600 | seconds per match before it is recorded as an error |
| `--serve [PORT]` | off (8765 when given without a port) | serve the live results page (below) while the run goes, and after it until Ctrl-C |
| `--host` | `127.0.0.1` | address `--serve` listens on; `0.0.0.0` makes it reachable from the network |

The harness sets `UNSWBC_PYTHON` to `<repo>/.venv/bin/python` (CPython 3.13, like the
judge) unless it is already set, and strips `PYTHONPATH`. It also strips `FORCE_COLOR`
and `CLICOLOR_FORCE` from the matches' environment: with them `unswbc` colours its
result line and every match used to be recorded as `no result line`, so there is no
need to `unset FORCE_COLOR` by hand any more. It exits 0 unless the arguments are wrong
(missing bot directory or map) or the run was interrupted (130), so scripts can go on
to read the results even when our bot loses.

## Sandbox convention

Evaluation runs (A/B tests, win rates, map sweeps) are **plain**: no `--sandbox`. Sandboxed
runs are slower, and CPU points say nothing about a behaviour change.

Each bot version gets **a few** sandboxed games, and their one job is to confirm that the bot
never times out: a small set of the heaviest maps (64x64 open and maze maps, `help`,
`big_empty`, `stronghold`, one crowded small map), both colours, against the usual opponents.
The version passes only with **0 turns over 100M points and 0 hidden restarts**.

Hidden restarts: when a dragon's process dies mid-turn (over the CPU limit, or a crash) before
it has printed anything, the local engine silently starts a fresh process and asks the same
turn again; only a second failure is reported as "exceeded CPU limit". So neither a count of
"exceeded" events nor the max points `--sandbox` reports is proof of no timeouts. The check
has to count failed attempts engine-side (or have the bot log its first turn and flag an id
that played before).

## Progress and Ctrl-C

Each finished match prints a line `[done/total] <map>: <A> (A) vs <B> (B) -> <result>`.
On a terminal a status line stays below them and ticks every second:

```
[██████░░░░] 23/36 64% · 4m12s, ETA 2m30s · frontier_new 12–11 explorer_old · 0 errors
```

(two bots: wins each; more: `leader: X 12pts`; self-play: no score). It is cleared
before the leaderboard prints. When stdout is not a terminal (a log file, a pipe) there
is no status line and no escape codes; each match line ends with ` · ETA 2m30s` instead.

Ctrl-C stops the run cleanly: pending matches are cancelled, the running ones are
killed (each match runs in its own process group: SIGTERM, then SIGKILL after 3 s),
their temp copies of the bots are removed, and the results are written with
`status: interrupted` and only the matches that finished. The exit code is 130. A
second Ctrl-C during that cleanup exits at once.

Reference sparring bots (`greedy`, `hunter`, `swarm`) live in `arena/refbots/`; see
`arena/refbots/README.md`.

## Output

Written to `arena/results/` when the run starts, again as each match starts and
finishes, and at the end, so they can be read while the run is going. Every write goes
to a temp file first and is renamed into place, so a reader never sees half a file.
(A write is put off, and caught up within a second, while the last one is too recent
for its cost: a 200-match run is a ~70 MB JSON that takes seconds to write.)

- `<timestamp>[-tag].json`: `meta` (arguments, wall time, status below), `summary` (below) and
  `records`, one per match: `map`, `botA`, `botB`, `repeat`, `winner` (`A`/`B`/`draw`),
  `winner_bot`, `rounds`, `reason`, `deaths` (round, bot index, team, bot name, reason),
  `events` (other notices, e.g. `exceeded CPU limit`; also `stderr output` once per bot
  stderr block and `LOG ERROR <exception>` for our bots' caught exceptions, with the
  line in `detail`), `points` (sandbox CPU points
  max/mean/turns per bot), `duration`, `elapsed`, `error`, `command`, `replay`,
  `started` and `finished` (local ISO times). The top-level keys are always in the order
  `meta`, `summary`, `records`. While the run is going `records` holds the finished
  matches only and `summary` is computed from them.
- `<timestamp>[-tag].md`: a `status: running (23/36)` line while the run goes, then the
  leaderboard (played, wins, draws, losses, points with win = 1 / draw = 0.5, win rate,
  its Wilson 95% confidence interval (`95% CI`, e.g. `37–68%`; also in the JSON as
  `summary.leaderboard[bot].win_rate_ci`, `[lo, hi]` fractions), points as A and as B), head-to-head table,
  per-map points, death reasons per bot, sandbox CPU points (with `--sandbox`) and an
  Errors table if any match crashed, timed out or printed no result line.
- `latest.json` / `latest.md`: copies of the most recent run.

The leaderboard and both paths are also printed to stdout.

Run status keys in `meta` (runs from before these were added lack them):

| key | meaning |
|---|---|
| `status` | `running`, `done` or `interrupted` |
| `done` / `total` | matches finished / scheduled |
| `running` | matches in progress: `index`, `map`, `botA`, `botB`, `repeat`, `started` |
| `started` / `updated` | when the run started / when this file was written (local ISO time) |
| `elapsed_seconds` / `wall_seconds` | seconds since the start (final: the whole run) |
| `eta_seconds` | seconds left at the pace so far; `null` before the first match ends and once the run is over |

## Live results page

`arena/live.py` serves a page that lists every run in `arena/results/` and shows one
run's progress, leaderboard and game feed, polling while it is still `running`. Either let the
tournament serve it (`--serve`, prints `live results: http://127.0.0.1:8765/#<stem>`),
or run it on its own to browse past runs, or watch a tournament started without
`--serve`:

```
env -u PYTHONPATH .venv/bin/python arena/live.py [--host H] [--port P] [--results-dir DIR]
# then open http://127.0.0.1:8765
```

If the port is taken, `--serve` prints a warning and the tournament runs anyway.

## Code layout

Small, engine-free functions so the pieces can be tested without `unswbc`:

- `parse_result(text) -> dict`: winner, rounds, reason, elapsed, deaths, points, events
  from one match's output. Garbage input gives `winner=None`, never an exception.
- `display_names(bot_paths) -> list[str]`: leaderboard names (folder basenames, full paths on a clash).
- `build_schedule(bots, maps, repeats, paths=None) -> list[dict]`: the match list; `paths`
  maps a display name to its directory, stored per match as `pathA`/`pathB`.
- `run_match(match, ...) -> dict`: runs `unswbc run` once; errors become `record["error"]`.
- `summarize(records) -> dict`: leaderboard, by-colour, head-to-head, per-map, deaths,
  sandbox, errors. `wilson_interval(successes, n)` gives each bot's `win_rate_ci`.
- `RunState`: the run so far (finished and running matches); writes the results files
  (`write_outputs`, atomic) as matches start and finish.
- `eta_seconds`, `format_duration`, `format_tally`, `format_status` and `Progress`: the
  terminal progress bar.
- `render_markdown(summary, meta) -> str` / `render_leaderboard(summary) -> str`.

Tests: `arena/tests/test_tournament.py` and `arena/tests/test_live.py`, run with `.venv/bin/python -m pytest arena/tests` (root `./run_tests.sh` runs them plus botv8's tests).
