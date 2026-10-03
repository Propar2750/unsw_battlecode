# arena/results: what gets committed

Request (verbatim):

> in the meanwhile commit or gitignore other changes as well like.claude skills maps ladder_replays and yeah if some of these need a rule that what should be commited js add a claude.md file in the folder with that so it isnt done manually again

- Nothing here is committed except `.gitkeep` and this file (`arena/results/*` is git-ignored).
  `tournament.py` writes `<timestamp>-<tag>.json/.md`, `latest.*` and `<timestamp>-<tag>-replays/` here.
- Results here are disposable: the user cleans this folder. Anything worth keeping (numbers, conclusions)
  goes into the bot's docs (`bots/ourbot/<botvN>/docs/`) or a spec, quoting the numbers, not a path here.
- Before deleting anything here, check `pgrep -af tournament.py`: a running tournament rewrites its
  results files and needs its replay folder.
