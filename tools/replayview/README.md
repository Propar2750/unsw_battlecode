# replayview

Turns a `.replay` file into plain text, so an agent can see what happened in a match. Its main job is
debugging botv1 deaths. Standard library only. Run it from the repo root:

```
python -m tools.replayview deaths <replay> [--team botv1] [--before 5] [--radius 6]
python -m tools.replayview show   <replay> --round N [--to M] [--dragon ID] [--radius R] [--team T]
python -m tools.replayview events <replay> [--team T]
```

Replays live in `replays/` and `arena/results/*-replays/`. `--team` matches a substring of the bot
path (`bots/botv1`, `bots/claudebots/claudebot9`); botv1 can be team A or B. Bad input (unreadable
replay, a `--team` that matches neither side or both, a round the replay does not have) prints one
`replayview: error: ...` line to stderr and exits 2.

## Commands

- **`deaths`**: a summary line (teams, map, rounds, winner and end reason, final stats per team,
  number of deaths). Then for each death of `--team`, in round order:
  - `DEATH botv1 #7 round R reason <reason> len L at (x,y)` and where the dragon came from.
    Reasons are the ones the replay records: `hit_wall` (kelp), `hit_self`, `hit_other_body`,
    `hit_head_to_head`, `no_valid_action`.
  - frames for rounds R-before .. R-1, each the board **after** that round, cropped around the head;
  - a **DEATH FRAME**: the board **before** round R with `X` on the tile the dragon moved or tried to
    move into, then a `death move:` line (the head's route, the steps asked for, and what was on the
    target tile: kelp, its own body, another dragon's body or head), then any other deaths in round R.
- **`show`**: the board after round N (or each round N..M). With `--dragon` the frame is cropped around
  that dragon and focused on it; without it the full board is shown.
- **`events`**: one greppable line per spawn, split, pearl eaten, death, bot log and indicator.

Bot logs and indicators (`log (botv1 #7, round 142): ...`) are printed under the frames when the replay
has them. Rounds are numbered as in the replay, from 0.

## Reading a frame

```
round 16 (after)  focus: botv1 #0 (len 10) head=(4,3) heading=E   vision x 1..7 y 0..6
      1 2 3 4 5 6 7         <- real x coordinates (wrapped); a tens row appears above when x >= 10
      * * * * * * *         <- '*' = column inside the focus dragon's 7x7 vision
      - - - - - - -         <- kelp on the N edge of the row below
 0 *  . . . . . . .
 3 *  o a a A X . o         <- row label, '*' if inside vision, then the tiles
legend: ...
```

- Tiles are separated by an edge column: `|` is kelp between two tiles, a digit or letter is a portal
  (its label; the two ends share it). Rows with no horizontal kelp or portal are left out.
- `.` empty, `o` pearl. A dragon's head is an uppercase letter and its body the same letter lowercase.
  The focus dragon is always `A`; its team gets `A`-`M`, the other team `N`-`Z`. Past 13 dragons a side
  falls back to `#` (head) and `+` (body). The legend lists each letter with team, id, length, head and
  facing.
- The board is a torus: crops wrap, and the rulers always show real coordinates.
- Vision is the 7x7 square around the head. It does not reach through portals.

## Modules

`decode.py` (file format, see `FORMAT.md`), `model.py` (types), `geom.py` (torus wrap, edges, portal
steps), `vision.py`, `state.py` (boards before/after a round, lifespans, death analysis), `ascii.py`
(rendering), `cli.py`. Tests: `python -m pytest tools/replayview/tests`.
