# replayview — a text renderer of replays for AI agents

## Goal

The only way to see a match now is the VS Code replay viewer, which only a human can use. `replayview`
turns a `.replay` file into plain text that an agent (Claude or a subagent) can read. The main
job it serves is **debugging botv1 deaths**: find every botv1 death, then show the board around the
dying dragon for the rounds before it, with what that dragon could see marked on it.

Success means: given a replay from `replays/` or `arena/results/*-replays/`, one command prints
every botv1 death with enough board context that an agent can say what killed the dragon and whether the
danger was in its vision when it chose the move.

## Constraints

- Pure Python 3.11+ at run time, standard library only. Node is used once, at development time only, to make golden fixtures.
- Read-only on replays. No change to how matches run, and nothing in `bots/` changes.
- Lives in `tools/replayview/`, with tests in `tools/replayview/tests/`
  (run with `python -m pytest tools/replayview/tests`).
- Deterministic output with no ANSI colour, so agents can grep and diff it.

## Replay format and where the decoder comes from

A `.replay` file is a binary header, then the map in the `.map` text format (`MAP`, `TILE`, `EDGE`, `DRAGON`),
then team names, then a compact binary stream of the events in each round. The official decoder is minified JS inside
`~/.local/share/uv/tools/unswbc/lib/python3*/site-packages/unswbc/replay-viewer.vsix`
(`extension/dist/webview/webview.js`; search for `DRAGON_COUNT` and `decode`). We **port it to Python**. The JS
decoder is run once under Node to dump golden JSON for real replays, and the Python port must reproduce those
dumps exactly.

The board is a torus: coordinates wrap, per `documentation/official/map-info.md` and `movement.md`.

## Units

Each unit is its own file, has one job, documents its edge cases in docstrings, and has its own test file.

| File | Job | Depends on |
|---|---|---|
| `decode.py` | `decode(bytes) -> Match`. The only code that knows the file format. Raises `ReplayError` with a byte offset on bad input. | — |
| `model.py` | Frozen dataclasses: `Match`, `MapInfo`, `Round`, `DragonState`, `Event`. Types only. | — |
| `state.py` | `board_at(match, round) -> Board` (tiles, kelp/portal edges, pearls, each dragon's body head-first with owner team). `lifespans(match)` gives each dragon's first round, last round, death round, death reason and length at death. Uses the replay's recorded reason when there is one, otherwise infers it from the head's next square (kelp / self / other body / head-to-head / no valid action). | model |
| `vision.py` | `visible(map, head) -> set[(x,y)]`: the 7x7 square (Chebyshev distance ≤ 3) around the head, wrapped on the torus. Per `vision.md`, it does not see through portals. | model |
| `ascii.py` | `render(board, *, focus=None, crop=None) -> str`. Layout below. | state, vision |
| `cli.py` / `__main__.py` | Commands (below). | all |

`model.py` fields come from what the decoder actually finds. The decoder task writes that down in
`tools/replayview/FORMAT.md`: every record type, its fields, and how it maps to `model.py`. That includes bot
logs and indicators if the replay has them. Local matches keep them, and they are very useful: show them.

## ASCII layout

```
round 142/500  focus: botv1 dragon 7 (len 9) head=(12,5) heading=E   vision x 9..15 y 2..8
        9 1 1 1 1 1 1
          0 1 2 3 4 5
          * * * * * *            <- '*' marks columns inside the focus dragon's vision
 2 *   . . o . . . .
 3 *   . . o . .|. .             <- '|' kelp edge between two tiles, '-' in the in-between row
 4 *   . a a a A . .
 5 *   . . . . n N n
         - -
legend: A = botv1 #7 len 9 head (12,5)   N = claudebot9 #31 len 4 head (14,5)
        o pearl   | - kelp   1-9/a-z on an edge = portal id   * inside focus vision
logs (botv1 #7, round 142): <the bot's log lines for this round, if the replay has them>
```

- Tiles sit on a doubled grid. Tile (x,y) is drawn at char column 2x and row 2y. The in-between columns and
  rows carry edges: `|` or `-` for kelp, the portal id for portals, space for empty.
- Tile characters: `.` empty, `o` pearl, `,` a tile whose pearl will respawn (optional, only if the data is cheap to get).
  Dragons: head is an uppercase letter, body the same letter lowercase. Letters are given out per frame: botv1
  dragons get `A`–`M` (focus is always `A`), enemies get `N`–`Z`. When a frame runs out of letters, heads fall back to `#` and bodies to `+`.
  The legend lists every letter used.
- Row and column rulers use real (wrapped) coordinates, so a crop that crosses the wrap still shows the right numbers.
  A `*` in the ruler marks rows and columns inside the focus dragon's vision.
- With a crop of radius r around (cx,cy), the frame shows tiles cx-r..cx+r by cy-r..cy+r, wrapped.

## CLI

```
python -m tools.replayview deaths <replay> [--team botv1] [--before 5] [--radius 6]
python -m tools.replayview show   <replay> --round N [--to M] [--dragon ID] [--radius R]
python -m tools.replayview events <replay> [--team botv1]
```

- `--team` matches as a substring of the team names in the replay. botv1 may be on either side. Error if it
  matches neither side, or both.
- `deaths`: a summary line first (match, map, rounds, the winner if the replay records one, number of botv1
  deaths). Then for each botv1 death, in round order: a header
  `DEATH botv1 #id round R reason <reason> len L at (x,y)`, then frames R-before .. R (the death round shows
  the move that killed it), cropped around the dragon's head in each frame.
- `show`: render round N (or N..M). With `--dragon`, crop around that dragon and focus on it. Without it, show the full board.
- `events`: one line per event (spawn, split, death, pearl eaten if recorded), so an agent can grep.
- Bad replay file: one-line error to stderr, exit code 2.

## Testing

- **Golden decode:** `tools/replayview/tests/golden/` holds `<name>.replay` and `<name>.json` made by the Node
  dump of the official decoder, one for each of the 4 replays in `replays/`. (The two autarky ones are ~400 KB,
  so gzip the JSON.) `decode()` turned into the same JSON structure must match exactly.
- `vision`: wrap at every corner and edge, and portals don't extend vision.
- `state`: body order, dragons created by splits, recorded death reasons, and the inferred death reason for each cause (small
  hand-built `Match` objects).
- `ascii`: small hand-built boards compared against expected strings (kelp edges, portal ids, letters running out,
  a crop that wraps).
- `cli`: `deaths` on a real golden replay runs and prints at least one DEATH block per botv1 death recorded in the
  decode. Error paths give exit code 2.

## Delivery

One branch, `feat/replay-renderer` (worktree `../unsw_battlecode-replayview`), atomic commits, one merge into main:

1. spec (this file)
2. Node dump script (`tools/replayview/dev/dump_golden.mjs`) + golden fixtures + `FORMAT.md`
3. `model.py` + `decode.py` + golden test
4. `vision.py` + tests
5. `state.py` + tests
6. `ascii.py` + tests
7. `cli.py`/`__main__.py` + tests, plus a short usage section in `tools/replayview/README.md`

## Out of scope

PNG output, whole-match stats and summaries, comparing bots across matches, changes to the arena harness
(it can pass replay paths to this tool later), and live rendering during a match.
