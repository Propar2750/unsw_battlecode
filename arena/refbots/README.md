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

## Stronger styles: trader, grower, blocker

Three more sparring bots, each built to punish one habit. They share `core.py` (a copy
sits in each folder, like `helper.py`; grower's and blocker's copies use a flood-fill
tail margin one step larger than trader's), which is a lot more careful
than the simple bots above:

- remembers kelp and portal edges it has seen (portals count as walls), pearls, and
  pearl spawn countdowns for the whole map;
- tracks its own head path, so it knows its whole body even outside the 7x7 window;
- survival check: a timed flood fill over the remembered map. Our own segments free
  up as the tail moves away, a visible enemy tail frees up after a delay, and a tile
  an enemy head could reach first (BFS from enemy heads, depth 8) counts as taken.
  It prefers steps with at least two exits (liberties);
- never steps next to an enemy head unless the style wants that trade;
- wraps each turn in try/except and falls back to a free neighbour. Set `_DEBUG` in
  `core.py` to a file path to log exceptions and trapped turns.

CPU (`--sandbox`, default and Colosseum maps): mean 25-35M points per turn, max
58-70M. The Python helper's round parse accounts for about 10M of that.

**trader**: aggressive head hunter. It splits into 2-segment dragons at length 4,
up to `min(24, map_tiles / 24)` dragons, until round 400. A short dragon (length 4 or
less, team of 2+) steps onto any adjacent enemy head whose visible length is greater
than its own. That head-on kills both, so the trade costs it a 2-segment dragon. With
a longer enemy head in sight it paths to the tiles around that head and around the tile
ahead of it. Otherwise it eats. Once the team is at the cap, or late in the game,
dragons grow and avoid heads. It is the strongest of the three: in its first 40-game
run it went 27-13 (67.5%), level with swarm (4-4), 7-1 against grower, 8-0 against
blocker and 8-0 against greedy. Against claudebot6 it went 0-8 in that run and 2-2 in
a later sandboxed run on default and Colosseum, winning both on length. Its longest
dragon is short, so it loses on the length tiebreak when the opponent survives
(big_empty). Weaknesses: many deaths from being boxed in by crowds, and a visible
length is only a lower bound.

**grower**: length maximiser. It splits off at most two 4-segment insurance children
(at length 10, before round 250). Otherwise it only eats, keeps at least 3 tiles from
enemy heads when it can, and routes its pearl paths around the reach of enemy heads.
It beats greedy (4-2 in the last run, 7-1 before) but is weak against splitting bots:
0-8 against claudebot6 and 1-7 against swarm. With only 1-3 dragons it is eliminated
when it gets boxed in, and it still grows slower than greedy on open maps. Weaknesses:
losing by elimination, and self-trapping in the kelp corridors on default (about 0.3
"hit itself" deaths per dragon).

**blocker**: territorial. It grows to length 7 as grower does and splits an
8-segment child at length 18 (at most 3 dragons). Once long, with an enemy head
within 5 tiles, it scores each safe step by how much it shrinks the two nearest
enemy heads' free regions (flood fill capped at 24; a region smaller than the enemy's
visible length counts as a trap), then by closeness to the tile 2 ahead of the enemy
head. It beats greedy (7-1) and is level with grower (4-4), but goes 0-8 against
claudebot6 and swarm. Its walls do kill: many enemy deaths in its games are "hit another
dragon". But with few dragons it loses on elimination or length. Weaknesses: the same
elimination risk as grower, and the region score is flat on open maps, so it plays
like hunter there.

```
env -u PYTHONPATH .venv/bin/python arena/tournament.py claudebot7 \
    arena/refbots/trader arena/refbots/grower arena/refbots/blocker \
    --maps arena,default,big_empty,Colosseum --jobs 6 --tag refbots-strong
```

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
