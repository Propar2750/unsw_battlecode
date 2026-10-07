# Battlecode stats site: spec

User (verbatim, 2026-10-07):

> Make me an Android app which fetches all the data from UNSW Battlecode, like my rating. It also makes many different stat pages about how my rating across maps has changed over different versions and how my performance is against different opponents. It makes all these facts.
>
> I'm not sure if an app is the right format. If you can make a website also that I can locally run, which can fetch all this data, that will also be equally as great. I think an application would be awesome if possible.

Choices made with the user: a local website that also works on the phone (installable as a home-screen app),
reached through Tailscale only; pages = rating over time, maps x versions, opponents (no auto "facts" feed);
claude* submissions hidden.

> Will I be able to open it from my phone?
> Alright ill install tailscale app.. go ahead with the implementation

## Shape

```text
tools/stats/
├── SPEC.md            this file
├── README.md          how to run it, phone setup, behaviour + edge cases
├── run.sh             starts the server (venv python, PYTHONPATH unset)
├── api.py             thin wrapper over .claude/skills/ladder-pull/pull.py fetch (rate limit, retries)
├── store.py           SQLite schema + upserts + reads (stats.db, git-ignored)
├── importer.py        reads ladder_replays/*/series/*.json into the store
├── sync.py            one full sync: API -> store (+ importer); one at a time
├── stats.py           pure aggregation functions: store rows -> JSON payloads below
├── server.py          stdlib ThreadingHTTPServer: static files + JSON API
├── tests/             pytest, fixture JSONs, no network
└── web/               index.html, app.js, style.css, manifest.webmanifest, sw.js, icons
```

Python 3.13 stdlib only on the server (no new packages). Frontend: plain HTML/JS, no build step,
Chart.js from cdnjs.

## Network

- The server binds `127.0.0.1:8787` by default (`--host`, `--port` to change). Never 0.0.0.0 by default:
  the laptop is on a shared campus network.
- The phone reaches it through Tailscale: `tailscale serve --bg 8787` publishes it on the tailnet over HTTPS
  (only the user's own devices). HTTPS is what lets Android install it as an app.
- The API key (`BC_API_KEY`, env or repo-root `.env`) never leaves the server. The server only makes GET calls
  to the Battlecode API.

## Data

Our team id = `teamId` of our submissions (178).

SQLite tables (one row per thing, upsert by id):

| table | key | fields |
|---|---|---|
| submissions | id | name, version, uploaded_at, status, description, rating, wins, draws, losses |
| submission_maps | (sub_id, map) | rating, wins, draws, losses |
| teams | id | name, elo, rank (from /leaderboard) |
| elo_history | (team_id, date) | elo (from /leaderboard `history`, every team) |
| series | id | ranked, requested_at, completed_at, opp_id, opp_name, our_elo, opp_elo, our_elo_change, our_side ('a'/'b'), complete (bool), sub_id |
| games | id | series_id, idx, map, result ('win'/'loss'/'draw'/'pending') |
| meta | key | value (last_sync, last_error) |

Series record (detail `GET /battles/{id}` and the on-disk `series/<id>.json` have the same shape):
- `our_side` = 'a' if `match.teamAId == 178` else 'b'. Opponent = the other side's id/name/Elo
  (`teamAName`/`teamBName`, `teamAElo`/`teamBElo`). `our_elo_change` = `match.eloChangeA/B` of our side (null when unranked).
- Each entry of `games[]`: result = 'pending' unless status is 'completed'; then 'win' if winner == our side,
  'loss' if it is the other side, 'draw' otherwise (winner null/other).
- `complete` = every game completed. Incomplete series are re-fetched by every sync until complete.
- `sub_id` (version) = the newest non-failed submission (status != 'failed') whose `uploaded_at <= match.requestedAt`.
  None if before the first upload. Failed builds are not shown anywhere. Recomputed after every submissions sync.

Hidden versions: submission names starting with `claude` (case-insensitive). They are left out of every version
table, the heatmap, the version filter, and the opponents totals; they stay in the Elo curve (they moved the
real rating).

## Sync (sync.py)

Order: importer (local series JSONs, first so the pages fill at once) -> `/submissions` -> `/leaderboard` -> `/battles?limit=200` -> detail of
every listed series that is not in the store or not complete (8 worker threads) -> recompute sub_id -> write
`last_sync` (UTC ISO) and clear `last_error`.

Edge cases:
- One sync at a time (a lock). A sync request while one runs returns "already syncing" and does nothing.
- Key missing or API failing: the step fails, `last_error` gets a one-line message, data already in the store
  stays and is still served. A failed series detail is skipped (logged in last_error) and retried next sync.
- Importer: a local series file is stored only if the store has no complete row for that id. Bad JSON files are
  skipped and counted.
- `/battles` lists only the newest 200 series. Older series exist only if they are in `ladder_replays/`.
- Runs once at server start (background thread) and on `POST /api/sync`.

## JSON API (server.py)

All GET unless noted. Dates are ISO strings. `version` query = submission id or `all` (default). `ranked=1`
(default) = ranked series only, `ranked=0` = all.

- `GET /api/status` -> `{syncing, last_sync, last_error, counts:{submissions, series, games}, team:{id, name, elo, rank}}`
- `POST /api/sync` -> 202 `{started: true}`, or 200 `{started: false, reason: "already syncing"}`
- `GET /api/rating?top=5` -> `{team:{id, name, elo, rank, history:[{date, elo}]}, others:[{id, name, elo, rank, history}],
  versions:[{id, name, uploaded_at, rating, wins, draws, losses, delta}]}`
  - others = top `top` teams by rank, excluding us. `delta` = rating minus the previous shown version's rating
    (null for the first).
- `GET /api/teams` -> `[{id, name, elo, rank}]` (for picking extra teams to overlay); `GET /api/team/<id>/history` -> `{id, name, history}`
- `GET /api/maps` -> `{versions:[{id, name}], maps:[name], cells:{<map>:{<sub_id>:{rating, offset, wins, draws, losses}}}}`
  - versions oldest -> newest; maps sorted by name; `offset` = map rating - that version's overall rating.
  - A cell exists only where the API gave that map for that version.
- `GET /api/opponents?version=&ranked=` -> `{coverage:{series, first, last}, rows:[{team_id, name, elo, series, wins, draws, losses, win_pct, last_met}]}`
  - Counts are games (not series), pending games excluded. `elo` = current leaderboard Elo (null if unknown).
    `win_pct` = wins / (wins+draws+losses) * 100, one decimal. Sorted by games played desc.
- `GET /api/opponents/<team_id>?version=&ranked=` -> `{team:{id, name, elo, rank}, series:[{id, requested_at, version, ranked,
  opp_elo, our_elo, our_elo_change, games:[{id, map, result}]}]}` newest first.
- Unknown route -> 404 JSON `{error}`. Bad query value -> 400 JSON `{error}`.
- Static files from `web/`; `/` -> `web/index.html`. Paths outside `web/` -> 404.

## Pages (web/)

Single page, hash routes, a top bar with the team name, Elo, rank, "last synced X ago", an error badge when
`last_error` is set, and a refresh button (POST /api/sync, then poll /api/status every 2 s until not syncing,
then reload the page's data).

1. `#rating`: Elo line chart (our team bold, top-5 thin; a team picker adds any team). A vertical dashed marker
   at each shown version's upload time, labelled with its name. Below: version table newest first
   (name, uploaded, rating, delta coloured, W-D-L).
2. `#maps`: heatmap table, rows = maps, columns = versions (scroll horizontally on phones, first column sticky).
   Cell shows rating; colour = offset (red below overall, green above). Toggle: rating / offset.
   Cells where the version played 0 games on the map are dimmed (rating inherited). Tap a map -> line chart of that
   map's rating across versions, with the overall rating as a second line.
3. `#opponents`: filters (version, ranked only), coverage line, sortable table (name, games, W-D-L, win %, their
   Elo, last met). Tap a row -> `#opponent/<id>`: list of series, each with date, version, Elo change and the five
   map results as W/L/D chips.

Phone: responsive down to 360 px, dark/light from the system. `manifest.webmanifest` (name "Kaizen Stats",
display standalone, 192/512 PNG icons) + `sw.js` that caches the app shell only; `/api/*` always goes to the network.
