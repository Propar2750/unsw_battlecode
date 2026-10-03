# lab: what gets committed

Request (verbatim):

> in the meanwhile commit or gitignore other changes as well like.claude skills maps ladder_replays and yeah if some of these need a rule that what should be commited js add a claude.md file in the folder with that so it isnt done manually again

- lab/ is scratch: everything in it is git-ignored except this file. Bot copies for A/Bs, measurement
  tools, logs and reports live here.
- One folder per experiment or tool (`lab/<name>/`), with a README.md saying what it is, which bot
  commit it copies, and how to re-run it.
- A tool that turns out to be reused (like cpucheck, ladder_review) should move into `tools/` and be
  committed; ask the user first.
- Results that matter go into the bot's docs or a spec, not only into lab/.
