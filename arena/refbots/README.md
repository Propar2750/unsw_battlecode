# Reference sparring bots

Three small, deterministic bots to test our bots against something other than
`mybot` (the random walker). Each is a normal bot project (`bot.toml`, `main.py`
and a copy of the official `helper.py`) with one readable strategy in `main.py`. They
share the same safety rules: never step onto kelp, a portal edge, any dragon part, or a
tile next to another head; prefer first steps whose free region (flood fill inside the
7x7 window) holds at least twice our length. They do not model tails moving away,
portals or sprints, so they still coil into themselves when they get long.

**greedy**: never splits. Each turn it takes the first step of the shortest visible
path to the nearest pearl (a neighbouring pearl is eaten at once). If it sees no pearl it
keeps its heading. It is a pure eater that grows fast, so it tests whether a bot keeps
up on length and wins timeouts on length.

**hunter**: when it sees an enemy head it paths to the tile two steps ahead of that
head along its facing, so its body lies across the enemy's path. It never steps next to
an enemy head itself, so it cannot trade head-on. With no enemy in sight it eats like
greedy. It splits once (a 3-segment child) at length 8 while the team has fewer than 4
dragons. It tests whether a bot sees a body appearing in front of it and steers around
it.

**swarm**: eats like greedy but splits off a 2-segment child whenever it is at least
4 long, up to the unit limit (64 dragons, see `documentation/official/splitting.md`).
The board fills with many short dragons, which tests collision avoidance in crowds,
teammate and enemy turn order, and the per-turn CPU cost of a bot facing many heads.

## Using them in a tournament

`arena/tournament.py` accepts bot directories as paths relative to the repo root. The
leaderboard shows the folder name (`greedy`, `hunter`, `swarm`). If two paths share a
folder name, the full paths are shown instead.

```
env -u PYTHONPATH .venv/bin/python arena/tournament.py claudebot1 \
    arena/refbots/greedy arena/refbots/hunter arena/refbots/swarm mybot \
    --maps all --jobs 8 --tag refbots
```

A single match:

```
UNSWBC_PYTHON=.venv/bin/python unswbc run maps/arena.map arena/refbots/hunter claudebot1 --no-replay
```
