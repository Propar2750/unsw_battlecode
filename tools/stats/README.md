# Kaizen Stats (local Battlecode stats site)

User (verbatim, 2026-10-07):

> Make me an Android app which fetches all the data from UNSW Battlecode, like my rating. It also makes many different stat pages about how my rating across maps has changed over different versions and how my performance is against different opponents. It makes all these facts.
>
> I'm not sure if an app is the right format. If you can make a website also that I can locally run, which can fetch all this data, that will also be equally as great. I think an application would be awesome if possible.

> Will I be able to open it from my phone?
> Alright ill install tailscale app.. go ahead with the implementation

The contract (tables, sync, JSON API, pages) is [SPEC.md](SPEC.md).

## Run

```bash
tools/stats/run.sh                 # http://127.0.0.1:8787, syncs once at start
tools/stats/run.sh --port 8788 --no-sync --db /tmp/x.db --replays /path/to/ladder_replays
```

Options: `--host` (default 127.0.0.1, never 0.0.0.0 by default: shared campus network), `--port` (8787),
`--db` (`tools/stats/stats.db`, git-ignored), `--replays` (`<repo root>/ladder_replays`), `--no-sync`
(skip the startup sync). The API key is `BC_API_KEY` from the environment or `<repo root>/.env`, read the
same way as `.claude/skills/ladder-pull/pull.py`; it never leaves the server and is never logged.

Tests (no network):

```bash
env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest tools/stats/tests -q
```

## Phone setup (Tailscale)

1. Install the Tailscale app on the phone and sign in with the same account as the laptop.
2. On the laptop, with the server running: `tailscale serve --bg 8787`
   (once, if it asks for root: `sudo tailscale set --operator=$USER`; the first time it may also print a
   link to turn on HTTPS certificates for the tailnet: open it and enable, then run the command again).
3. On the phone open `https://<machine>.<tailnet>.ts.net` (shown by `tailscale serve status`), then
   browser menu -> "Install app" / "Add to Home screen".
4. If it does not load and ufw is on: `sudo ufw allow in on tailscale0`.

Only devices on your tailnet can reach it; HTTPS from `tailscale serve` is what lets Android install it.

## Behaviour and edge cases

**Sync** (`sync.py`): runs once at server start (background thread) and on `POST /api/sync` (the refresh
button). Order: importer (local `ladder_replays/*/series/*.json`, first so the pages fill at once) ->
`/submissions` -> `/leaderboard` (teams + every team's Elo history) -> `/battles?limit=200` -> details of
every listed series not already stored complete (8 threads, pull.py's retries and shared 429 cool-down) -> recompute each series' version.
- One sync at a time: a refresh while one runs answers `{started: false, reason: "already syncing"}` and
  does nothing.
- A failing step is recorded and the remaining steps still run on what is stored; stored data is never
  deleted and is still served. A failed series detail is skipped and retried next sync (it is still not
  complete).
- `last_error` is one line (all failed steps joined, cut at 400 chars), cleared by a clean sync.
  `last_sync` moves only on a sync with no failed step, so "last synced X ago" means the last fully
  successful sync.
- Incomplete series (any game not finished, or no games yet) are re-fetched by every sync until complete.
- Importer: a local file is stored only if the store has no complete row for that series; bad JSON (or a
  series without our team) is skipped and counted (in the sync log). Folders starting with `_` (`_api`,
  `_analysis`) are not read.

**Version of a series**: the newest submission with `uploaded_at <= requestedAt` (a series requested at
exactly the upload instant belongs to the new upload); none before our first upload. Recomputed after
every sync. A build that failed (status `failed`, e.g. v27) is not a version: the ladder kept playing the
previous active bot, so its series go to that one, and it has no row/column on the pages.

**Coverage limit**: `/battles` lists only our newest 200 series. Anything older is in the site only if it
was pulled into `ladder_replays/` (by `/ladder-pull`). The opponents page shows the covered date range.

**Hidden versions**: submissions named `claude*` (any case) are left out of the version table, the maps
heatmap, the version filter and the opponents tables (their series are dropped from "all versions").
They stay in the Elo curve because they moved the real rating. Asking for a hidden version id gives 400.

**Map ratings**: a cell exists only where the API reports that map for that version. The API carries a
version's map rating over even when it played 0 games there (rating inherited); the page dims those
cells. `offset` = map rating - that version's overall rating; null when either is unknown (old versions
have no rating).

**Key missing**: the server still starts and serves what is stored; every sync sets
`last_error = "BC_API_KEY not set (...)"`, skips the API steps and still imports local series files.

**Opponents**: counts are games, pending games excluded; `win_pct` is null with no finished game. The name
and Elo are the current leaderboard ones (null Elo when the team is not on the leaderboard). Opponent
detail lists that team's series newest first with the version name.
