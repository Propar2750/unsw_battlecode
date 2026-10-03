# ladder_replays: what gets committed

Request (verbatim):

> in the meanwhile commit or gitignore other changes as well like.claude skills maps ladder_replays and yeah if some of these need a rule that what should be commited js add a claude.md file in the folder with that so it isnt done manually again

- Commit ONLY `README.md` and this file. Replays, game/series JSON, analysis outputs and submission zips stay
  local (~1 GB, git-ignored via `ladder_replays/*`).
- File every downloaded ladder game under `<subid>-<subname>/`: the newest submission uploaded before the
  game's battle `requestedAt`. Names: `games/<gameid>.replay` (gzip as served), `games/<gameid>.raw.replay`,
  `games/<gameid>.json`, `series/<battleid>.json`. Layout details: README.md.
- Analysis scripts write their outputs to `<subid>-<subname>/analysis/<tool>/` (or `_analysis/<name>/`
  when they span several submissions), never next to the replays.
- A submission's uploaded zip goes in its folder as `submission.zip`; never at the repo root.
- Never delete anything here without the user's say-so: these are the only copies of ladder games.
