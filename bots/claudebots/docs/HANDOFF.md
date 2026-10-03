# Handoff: the claudebot series (UNSW Battlecode)

Written 2026-09-23; rewritten 2026-09-29 after the claudebot10-13 / claudeswarm1-3 push. Read this
first, then each bot's `VERSION.md` (they hold every measured change, negative results included).

## The goal and how the user wants it done

- Iterate on the claudebot series only (`bots/claudebots/*`); never change other bots (botv1-3, gptbot,
  starterbot). Target: >= 90% (preferably 95%) wins vs `bots/gptbot` and `bots/ourbot/botv3`, and,
  more importantly, a good rating on the real ladder.
- Claude is the **orchestrator**: write specs, dispatch subagents (worktree isolation) to implement and
  measure, review, merge. Modular code: one concern per module, docstring contracts with edge cases,
  tests per module.
- Git: branch off for every feature, atomic commits, merge with `--no-ff`. Freeze a version once a batch
  of changes lands and move to the next number (`claudebotN+1`), rather than one never-ending version.
  Never touch comments starting with "Human: ". Commit messages end with the Co-Authored-By line.
- Periodically kill finished agents, stale shells and wait loops, and remove finished worktrees.
- Different strategies are welcome as separate bots (e.g. the swarm line); don't shy away from ideas.
- **Local results are only a rough guide to the ladder** (see below). Keep behaviours that are sound by
  design even when a local A/B is neutral; drop what clearly loses.

## Ladder vs local (the most important lesson)

User-reported ladder ratings (2026-09-29): botv3 ~1600, claudebot9 ~1500, gptbot ~1500,
**claudeswarm1 ~1400 (worst)**. claudeswarm2 (submitted as "v9 · claudeswarm2-2026-09-29-1459") then lost
0-5 / 1-4 to twelve teams rated 1770-2100 in ranked scrims and fell 1562 -> 1484. Yet locally the swarm
bots win 90-95% vs gptbot and botv3 on the 97-map bench. So:
- our local opponents (gptbot, botv3, our own versions) and maps are a narrow proxy;
- the ladder uses maps we don't have locally (seen: "Portals", "Slithery Fight"; also Autarky,
  Schooltime, Prisoners Dilemma);
- the swarm style (many short dragons, late-game merge by sonar) does not transfer; botv3's style (few
  long dragons, split only when trapped, sprint-aware defence, portal exploration) does.

**Next step when resuming: analyse ladder replays.** The site: https://game.battlecode.au/battles?mine=1
(team "Kaizen", team id 178). Each battle's visualiser page (`/visualiser?match=<id>`) has "Download
replay" / "Download all replays (.zip)"; the API is `/api/matches/<id>/replay` (binary, starts with
"pZ", embeds the MAP text — a different container from our local `.replay` files; check whether
`tools/replayview` can read it, or write a decoder). Curl from the shell hung; a localhost receiver was
refused by the permission classifier; the user will put replays in `replays/ladder/`. Extract the ladder
maps from the replays into a local map set and evaluate against it.

## Versions (all on main)

| bot | what it is | local results (official = 14 maps x 2 colours x 2 repeats; bench = 97 maps x 2) |
|---|---|---|
| claudebot9 | previous best (ladder ~1500) | bench 65% vs gptbot, 75% vs botv3 |
| claudebot10 | + sprint head-on trades (cb/sprint.py, hunt.sprint_trade), neck/trapped-split fixes, small-map profile, champion unit reserve | official 73% / 66% |
| claudebot11 | + sacrifice-front emergency split (keep 2, bulk walks out), loose trapped child, portal exploration | official ~80% / 64% |
| claudebot12 | + long-dragon sprint defence (cb/threat.py: threat marking + decoy split, >= 20) | official 79% / 75% (1 repeat) |
| claudebot13 | + sonar gossip + late-game champion merge (cb/comms.py, cb/merge.py, start 380) | official 82% / 70%; longest at 500: 45.5 vs 30.7 |
| claudeswarm1 | full swarm: split rush everywhere, spread, sonar gossip, sprint hunts, merge at 400 | bench 93% / 95%; official 93% / 75%; **ladder ~1400** |
| claudeswarm2 | + champion sprint guard + bodyguards, adaptive merge, anti-coil feeding, unification, food-poor rule | bench 90% / 95%; official ~88% / 75%; **ladder falling (1484)** |
| claudeswarm3 | + hot-tile (every-round pearl) farming with exit split, sonar hot-tile claims, portal frontier | official 91% / 79%; 33-23 vs claudeswarm2 |
| claudegiant1 (branch `feat/claudegiant1`, unfinished, NOT on main) | botv3-style giant: no voluntary splits on big maps, champion from round 0, sprint defence/decoy from length 8, short pieces trade/feed | early official: 16-12 vs botv3, 13-15 vs gptbot; 4 bench maps 6-2 / 6-2 |

Every frozen version passed the sandbox timeout check (max 48-60M points per turn, 0 hidden restarts).
Negative (measured, not merged; details in the VERSION.md files): giant hunt (enemy length memory),
grower role, dead-end corridor harvest (in claudebot11+ behind a flag, off), big-map split caps, wait cap
+ teammate spacing + density cap, wait cap alone, robust after_path/growth control, sprint defence
before sprint trades (the later long-dragon version is kept).

Suggested direction: finish claudegiant1 (botv3-like, the style that rates well on the ladder), using the
ladder replays and ladder maps to evaluate; keep the swarm bots off the ladder.

## How to run things

```
bots/claudebots/run_tests.sh                   # tests the highest-numbered claudebotN (clean env; never call pytest directly)
CB_BOT=claudeswarm3 bots/claudebots/run_tests.sh # test another bot folder under bots/claudebots
env -u PYTHONPATH .venv/bin/python arena/tournament.py bots/claudebots/claudebot13 bots/gptbot bots/ourbot/botv3 --maps all --repeats 2 --jobs 6
env -u PYTHONPATH .venv/bin/python arena/tournament.py A B --mapdir arena/bench --maps all --jobs 8     # 97-map bench
env -u PYTHONPATH .venv/bin/python arena/variant.py SRC lab/NAME key=value ...                          # config variant copy (lab/ is git-ignored)
env -u PYTHONPATH .venv/bin/python lab/cpucheck/run.py lab/BOTCOPY bots/ourbot/botv3 --maps maps/help.map maps/big_empty.map maps/stronghold.map arena/bench/g06_max_open.map --seeds 1 --jobs 4 --tag NAME
env -u PYTHONPATH .venv/bin/python lab/an.py arena/results/<run>.json BOTNAME                           # W-L per opponent, losses by map/reason
env -u PYTHONPATH .venv/bin/python lab/render.py maps/X.map                                             # ASCII map: kelp, portals, spawn gaps
env -u PYTHONPATH .venv/bin/python -m tools.replayview deaths|show|events <replay>
```

Conventions (see `arena/README.md` "Sandbox convention"):
- Arena runs are plain (no `--sandbox`). Per version, a few sandboxed games only to confirm no timeouts,
  using `lab/cpucheck/run.py`, which counts **hidden restarts** (the local engine silently restarts a
  dragon that dies mid-turn before printing; "exceeded CPU limit" counts are not proof). Pass = 0 hidden
  restarts and 0 turns > 100M.
- Keep total arena jobs modest (<= ~12 across all agents on this 24-core box): our bots budget by wall
  clock locally, so an overloaded machine makes them play worse and skews results.
- `lab/` is git-ignored (variants, cpucheck, helper scripts). Result `.json`/`.md` files in
  `arena/results/` are not committed.
- `debug_log` and `indicator` stay False in anything shipped (stdout costs judge points).
- Python via `env -u PYTHONPATH .venv/bin/python` (3.13; the machine's PYTHONPATH has ROS junk).

## Key rules worth remembering (documentation/official/)

- Sprint: k steps in one MOVE cost k-1 segments; a length-2 dragon cannot pay; collisions per step;
  nothing else moves during a dragon's turn, so a reachable enemy head is a certain head-on (both die).
- Dragons act in ascending id order; every other dragon acts once between two of our turns.
- Split: parent keeps the front, child = rear reversed (head at our old tail), new process, acts later
  this round. Death drops every second segment as pearls (ceil(L/2)).
- Win: elimination, else at round 500 the longest living dragon, then total length.
- 100M points per turn in the judge (first turn includes imports).

Older history (claudebot1-9, lab notes): `docs/lab-notes/`, `docs/claudebot-workflow.md`,
`docs/superpowers/specs/2026-09-23-claudebot-design.md`.
