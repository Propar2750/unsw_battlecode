# ladder_replays

Request (verbatim):

> yeah do 1,2,3,4 and in 6. delete all local replays and results but any downloaded replays of ladder are neatly organized with ladder_replays and submission .  and yeah delete the claudebot-era lab/ folders.

Every ladder game we downloaded, one folder per submission (git-ignored, ~1 GB). Built 2026-10-03
from the old `replays/ladder/*` folders.

```text
ladder_replays/
├── <subid>-<subname>/            e.g. 15578-botv8-2026-10-03-1127 (name = the upload's name on the ladder)
│   ├── games/<gameid>.replay      gzipped replay as downloaded (zcat to get the raw one)
│   ├── games/<gameid>.raw.replay  unzipped replay, where one was made
│   ├── games/<gameid>.json        the game's API record (match, seed, teams, Elo at download time)
│   ├── series/<battleid>.json     the battle/series API record (lists its 5 games)
│   ├── analysis/<old folder>/     outputs earlier sessions wrote next to the replays (summary.json, deep.txt, ...)
│   ├── challenges.json            the ranked challenges push-and-test sent for it (since 19232-v33)
│   └── submission.zip             the uploaded bot zip, where we kept it (14734, 14780)
├── _analysis/pool_v7v8/           analysis over games of 15166 + 15202 together
└── _api/                          API dumps: battles.json, battle_ids.txt, maps*.json, ratings.json
```

Which submission played a game: the newest submission uploaded before the game's battle was requested
(`GET /api/v1/submissions` uploadedAt vs the game's `match.requestedAt`). This matched every old folder
label (botv7_15166*, botv8_15202, botv8_15578; botv8_new was in fact 15166).

Behaviour and edge cases of the reorganisation:
- A game downloaded twice keeps one copy; duplicate game/series JSON from different downloads differed only
  in the live Elo snapshot, and the first download's copy was kept.
- Games that only existed inside battle zips (`battle-M*.zip`, `1.zip`) were unpacked into `games/`; the
  zips were dropped. `pool_v7v8/` (symlinks only) was dropped.
- Games from before botv-numbered uploads are filed under their claudebot/claudeswarm submission.
- Not every game has a `.json` or `.raw.replay`: the 2026-09-29 API downloads have only the gzipped replay,
  with metadata in `series/`.

Download more: see the `ladder-replay-download` notes (`curl -sI .../api/matches/<id>/replay` → presigned
URL → gzip). Put new games under the matching submission folder with the same names.

**Since 2026-10-03:** use the `/ladder-pull` skill (`.claude/skills/ladder-pull/pull.py`, then optionally `analyze.py`):
it fills `<subid>-<subname>/` for the newest submission in parallel; summaries go to `analysis/ladder-pull/`.
