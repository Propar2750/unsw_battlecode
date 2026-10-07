---
name: ladder-pull
description: Download every ladder game our newest (or a given) submission has played into ladder_replays/<subid>-<subname>/ in parallel, then optionally summarise them (W/L by map and series, queen deaths, dragon counts, CPU). Use when the user asks to pull, fetch, update or download ladder games/replays, or to review how the latest version is doing on the ladder.
---

# ladder-pull

User (verbatim): "Make a skill to pull in all the latest games of the latest version , put it in ladder_replays and do this fast in parallel. Then optionally analyze."

Run from the repo root with the venv Python (`PYTHONPATH` must be unset):

```bash
env -u PYTHONPATH .venv/bin/python .claude/skills/ladder-pull/pull.py          # download
env -u PYTHONPATH .venv/bin/python .claude/skills/ladder-pull/analyze.py       # optional summary
```

## Steps

1. Run `pull.py` (in the background if a large backlog is expected; ~40 games/min). Report its last line:
   series, games new / already here / failed / not finished.
2. If the user asked to analyse (args contain `analyze`, or they asked how the version is doing), run
   `analyze.py` on the same folder and give the user the headline: overall and ranked W-L, worst maps,
   loss end reasons, queen deaths, the r100 dragon-count gap, CPU exceeded/tle. Otherwise offer it in one line.
3. For deeper questions, the summary rows in `analysis/ladder-pull/summary.json` are the starting point;
   older one-off tools live in `lab/ladder_review/` (git-ignored, expect the old `g<id>.json` naming).

## Per-map ratings (from the API, not the replays)

`GET /api/v1/submissions` returns, for every version, `rating` (overall) and `byMap`:
`{"<map name>": {"wins", "draws", "losses", "rating"}}`. The official rule is in
`documentation/official/elo.md` ("Maps"). Neither script reads it yet. Fetch it directly when the user asks
how a version does per map.

- **Map rating = overall rating + that map's offset.** It is adjusted for opponent strength, so it is a better
  per-map signal than the raw W-L in `analyze.py`.
- **Inherited:** a new submission starts from the previous ranked one's overall rating and map offsets, each
  with an extra ±75 of uncertainty. A map with few or no games mostly shows earlier versions. For example,
  v27b had weakhold at 2042 after 0 games. Comparing `byMap` across versions shows a trend, not a clean A/B.
- **Same code, same numbers:** re-uploading code that already played ranked brings back that code's ratings exactly.
- **Team rating** = the active submission's overall rating plus its offsets averaged over the ranked map pool.
- The API gives no σ, only the means.

## pull.py

`[--sub ID] [--workers 32] [--ranked-only] [--dry-run] [--out DIR]`

- **Which games:** submission = newest `uploadedAt` in `GET /api/v1/submissions` (or `--sub`). Its games are
  the series whose `match.requestedAt` lies between its upload and the next newer upload. This is the
  filing rule in `ladder_replays/README.md`. Ranked and unranked series are both pulled; `--ranked-only` skips unranked.
- **Layout:** `ladder_replays/<subid>-<subname>/series/<battleid>.json`, `games/<gid>.json`,
  `games/<gid>.replay` (gzip as served) and `games/<gid>.raw.replay` (unzipped, what replayview reads).
- **Parallel:** one thread pool (32 workers) fetches the series JSONs, then all games. Each game = game JSON
  + replay redirect + presigned R2 download.

Edge cases:
- **Re-running is cheap:** a game with both `.json` and `.raw.replay` on disk is skipped. Series JSONs are always
  re-fetched, because a series still being played changes.
- **Unfinished games** (not `completed` or no replay) are counted as "not finished yet" and picked up by the next run.
- **Rate limit:** the API answers 429 when hit too fast. One 429 pauses *all* workers (shared cool-down,
  `Retry-After` or 2^attempt s, max 30 s, plus jitter), so the run slows down instead of failing. Other 4xx
  responses fail right away. Timeouts and 5xx are retried. 8 tries per request.
- **Hanging requests:** API calls time out after 8 s (normal is ~1 s; some stall 30 s+) and are retried. R2
  downloads time out after 60 s.
- **Dead Cloudflare IP:** game.battlecode.au resolves to two IPs and 172.67.187.154 never answers from the campus
  network. The stdlib waited the full 8 s on it before trying the other one (most of the old "stalls": ~9 s per
  call). pull.py replaces `socket.create_connection` (process-wide, so ranked.py and compare.py get it too) with one
  that gives each address 3 s to connect: ~1 s per call, ~4 s when the dead IP comes first.
- **No half-written files:** writes go to `<file>.part` and are renamed into place, so a killed run leaves no
  truncated replay that would later be skipped as "already here".
- **Listing cap:** `GET /api/v1/battles` returns at most 200 series (no pagination). If the oldest listed series
  is newer than the upload, the script prints a WARNING: older games of that submission can't be listed this way.
- **Older submission:** with `--sub`, the listing's `at` (first game's completedAt) only gives a lower bound.
  The upper bound is checked on each series' `requestedAt`, so `--dry-run` may list a few series that the real
  run then drops.
- Exit code 1 if any game failed. Re-run to retry just those.

## analyze.py

`[FOLDER] [--workers 4] [--ranked-only]`. FOLDER defaults to the highest submission id in `ladder_replays/`.

Writes `analysis/ladder-pull/summary.json` (one row per game) and `summary.md`, and prints the markdown:
- W-L for all/ranked/unranked;
- by map, worst first, with the end reasons of losses;
- by series, newest first: opponent, their Elo at download time, maps lost;
- wins vs losses: queen deaths, queen max length, dragons at r100 and at peak (us/them);
- our queen's death reasons, dragon deaths per game by reason;
- CPU: exceeded turns, tle, max instructions, max first turn.

Edge cases:
- **Our side:** the team id present in every game of the folder. If that is ambiguous (e.g. a single
  game), it falls back to the team named `Kaizen`.
- **Queen:** the lowest dragon id of each team. The ladder gives id 0 to team B in about half the games, so a
  fixed id would be wrong.
- **CPU:** only our side carries instructions/exceeded/tle in ladder replays. Their CPU is unknown.
- Games without a replay file are left out. Games whose replay fails to decode are printed as `FAIL` and left out.
- If the replay's winner differs from the API's winner, the game ids are listed as a WARNING.
- `--workers` is the number of decode processes. Each holds one decoded replay. Keep it ≤ 4 while games run
  (30 GB box).
