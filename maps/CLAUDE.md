# maps: what gets committed

Request (verbatim):

> in the meanwhile commit or gitignore other changes as well like.claude skills maps ladder_replays and yeah if some of these need a rule that what should be commited js add a claude.md file in the folder with that so it isnt done manually again

- maps/ holds the official maps exactly as unswbc ships them (`unswbc maps`). Commit every `.map` here,
  unchanged; when unswbc ships a new or changed map, commit it here as is.
- Ladder versions of maps (from the API `/maps`, which can differ from these) go in `arena/ladder/`.
- Generated or hand-made test maps go in `arena/genmaps/` or `arena/bench/`, never here.
- No copies of maps anywhere else (bot folders, bots/ourbot/maps): point tools at these folders.
