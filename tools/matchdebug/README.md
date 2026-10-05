# tools/matchdebug: step through a ladder game inside our bot

Request (verbatim):

> would it be practical to create a debbugger for the matches which allows us to load matches from the ladder and then we can see exactly what is going on in a given snake i.e which functions get fired what are the variables and how does each and every move come to play .

> yeah go for it there is already a script on how you can pull the bot for each of out submissions from the commits
> also make the optional viewer that is required for us

## What it does

A ladder replay has the whole board each turn, but none of our bot's thinking. matchdebug rebuilds the **exact
stdin** the engine sent each of our dragons, feeds it to **the binary built from the submission that played**
(`tools/getbot.sh <tag>`; the submission name is the git tag), and records what the bot does: its move, its
`LOG` lines (DEBUG on), its sonar, and **every function that ran** (a call tree per turn). Each move is checked
against the move in the replay, so you know when the run is exactly what happened on the ladder.

```bash
/ladder-pull                                                   # get the games (skill)
python3.13 -m tools.matchdebug run 1125951 --open              # replay our side, open the enriched replay in VS Code
python3.13 -m tools.matchdebug lldb 1125951 --dragon 3 --round 2   # lldb command stopping at that turn
python3.13 -m tools.matchdebug selftest                        # re-prove the stdin rebuild (engine 1.2.9)
python3.13 -m pytest -q tools/matchdebug/tests                 # unit tests
```

Python 3.11+ (the repo's system `python3` is 3.9; use `python3.13`), clang++ (Xcode tools), Chrome/Safari.

## Where things go

| what | where |
|---|---|
| viewer | `ladder_replays/<subid>-<subname>/analysis/matchdebug/<game>/index.html` (+ `data/`) |
| per-dragon processes | `lab/matchdebug/runs/<game>/procs/d<id>-<n>/` with `stdin.txt` (for lldb), `stderr.txt`, `trace.jsonl` |
| builds | `lab/matchdebug/bots/<tag>/` (`src/` from getbot, `bot`, `bot-trace`, `bot-debug`) |
| ladder maps | `ladder_replays/_api/maps.json` (`GET /api/v1/maps`, fetched when a map is missing) |
| our submissions | `ladder_replays/_api/submissions.json` (`GET /api/v1/submissions`: id -> name = tag) |
| engine for selftest | `lab/matchdebug/venv` (unswbc 1.2.9, installed once; the global `unswbc` is left alone) |

## In the official viewer (default)

Request (verbatim):

> ok so why do we not just use the the built in visualiser that is given cause the current one is a bit messy and diffcult to read at the same time we would also need the output of all the function called to be shown along them

> run on the game against horse that was created a report

`run` writes `<game>.debug.replay`: the ladder replay plus, at every turn of ours, the events a local game
would have (`augment.py`), so the official VS Code viewer shows them:
- label on the dragon: the planner and what it did (`QUEEN split`, `NORMAL route`), `DIFF ...` when the bot
  now moves differently from the ladder;
- log lines ("dragon N: ..."; the viewer's *hide unselected logs* keeps the selected dragon's): `DIFF bot now
  X, ladder did Y`, the bot's DEBUG LOG lines, and `calls: <planner> > f1, f2, ...` (what the planner called);
- the whole call tree, one indented line per function with count and µs, for `--full-dragon ID` (repeatable)
  and/or `--full-rounds A-B`. A tree is ~100 lines a turn, so give a dragon or a range on big games;
- the bot's DOT/LINE drawings.

Every original event is kept byte for byte (they are referenced from a new event list through far pointers,
not re-encoded); checked by decoding the result: same events, map, result and board state each round.

```bash
python3.13 -m tools.matchdebug run 1100647 --full-dragon 1 --full-rounds 185-191 --open
```

## The HTML viewer (`--html`)

Board on the left (pearls, kelp, portals with ids, dragons, the focused dragon's 7x7 vision, its sonar rays
and its own DOT/LINE drawings), a round slider, and a strip of the focused dragon's turns coloured
match / diff / TLE. On the right: our dragons alive this round, then tabs:

- **Turn**: what the bot does now vs what the ladder did, length, head, instructions used on the ladder, its
  DEBUG log, sonar sent / heard / echoes, and the `lldb` command for that turn (copy button).
- **Calls**: the call tree of that turn, in first-call order with call counts and microseconds; a search box
  opens the path to any function (`safe_check`, `route`, ...).
- **Diffs**: every turn where the bot moved differently, with how many guessed pearl timers it had in view.

Keys: ←/→ turn of the focused dragon, shift+←/→ 10 rounds, ↑/↓ our next dragon, `n`/`p` next/previous diff,
`a` board before/after the turn, Esc unfocus. The URL keeps `#r=<round>&d=<dragon>&tab=<tab>`, so a link
opens the same spot. It opens from disk (no server): traces load per dragon with `<script>` tags.

## Behaviour and edge cases

**Which bot, which side.** The replay names each side by the submission id that played it (the opponent's is
empty). Ours is looked up in our submissions list; its name is the tag to build. This beats the folder name:
games played right after an upload, while the new submission was still "processing", were played by the
previous one but filed under the new one (1113636 sits in `17421-v26` but was played by 16871 = v25).

**stdin rebuild (`world.py`).** Walks the replay's events; at each `turn_start` of our team it writes the init
block (first turn of a process), `ROUND` (0-based, as the engine), `DIR`, `LENGTH`, `UNIT_COUNT`, the sonar
inbox, `ECHOES`, 49 tiles, `DRAGON_BODIES`, and the edge rows. Checked byte for byte against what the engine
really sent (the tee bot records it): 663/663 processes on two local games, portals and splits included.
- Sonar inbox and echoes come from the replay's `sonar_ping` events, which ladder replays keep for both teams
  (enemy pings that hit us are delivered too).
- `ECHOES` is missing only on a map dragon's first turn; split children inherit it (found by the tee check).
- Body segments face the way to their head, kept per segment so it stays right across portals; a split child's
  segments are re-faced towards its new head.
- A TLE turn on the ladder restarts the process (fresh init block, as the engine does). That turn is marked
  `tle` and not compared: the ladder applied suicide there.
- `UNIT_LIMIT` is the map's, else 64 (no ladder map sets one).

**Pearl timers (`pearls.py`).** The one thing a ladder replay hides: `TILE` windows are zeroed and countdown
events dropped, and the ladder engine draws other timers than a local run with the same seed. Local replays
have them exactly. For ladder games they are inferred from the pearls that spawn: gaps between spawns give
the countdown in between, mirror tiles share one countdown, windows come from the ladder's own maps (the
ladder edits maps in place; on 2026-10-05 four maps had other windows than `maps/` and two another layout).
Each reading is tagged exact / likely / guess. On a local game with timers hidden, inference kept 9900/9913
moves identical; every reading tagged exact was right. A game on a map version we don't have falls back to
"spawn tiles = tiles that spawned" (header chip says *rough*).

**Move check (`sim.py`).** One process per dragon. The board always comes from the replay, so one divergence
never snowballs; but after a divergence the bot's own memory can differ from the ladder's, so the **first**
divergence is the one to read. Sonar: every ping in the replay must equal what the bot sent; the reverse is
not checked, the engine leaves some rays out of the replay (often the tail ray). A crash is recorded as
suicide and the process restarted.

**Call trees (`trace_rt.cpp`, `bot-trace`).** Built with `-finstrument-functions-after-inlining`; no bot code
changes. Inlined functions count as part of their caller; `std::` frames are folded so a lambda passed
through `std::function` shows under the code that called it; `unswbc::update` is shown as "reads input"
(its time is waiting for the next turn). Times are from the traced build (slower than the ladder's).
A turn of the traced build plays the same moves as the plain `-O2` build (checked on 9913 turns).

**DEBUG.** `run` puts `debug.flag` above the process folders, so the bot's DEBUG logs are on (config.cpp).
DEBUG only adds logs: same 9913/9913 moves with it on. `--no-debug` turns it off.

**Limits.**
- C++ submissions only (v23 and later). Older tags were Python bots; `run` refuses them.
- Only our side is replayed: the opponent's code is not ours to run, its moves come from the replay.
- Ladder fidelity is bounded by the pearl-timer inference: see the numbers in the commit that added this, and
  the Diffs tab of a game. A diff turn with guessed timers in view is most likely the timers, not a bug.
- `lldb` needs a `run` of that game first (it uses the recorded stdin). It stops in `mapping::Map::update`
  of the chosen round; `bot-debug` is `-O0 -g`, so every local is visible.
