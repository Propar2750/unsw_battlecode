# Queen traps herself, then splits instead of taking the portal (match 1072691)

User's requests (verbatim):

> in match id 1072691 track the behaviour of queen from round 266, why did she take that route and die , explain the strategy

> for all the matches we analysed alst night create a reports based on issue if they are the same create one or multiple if they are different .

Related reports: [match 1061224, unit cap traps](2026-10-04-match-1061224-traps.md) (normal dragons), [match 1074028, queen boxed by enemy heads](2026-10-05-queen-enemy-box-1074028.md) (a different cause; the escape-split proposal is there).

## The game

| | |
|---|---|
| Game | 1072691 (Maze, 48 x 24, symmetry xy, portals) |
| Teams | A = Sabotage-d vs B = Kaizen (us, replay label `16871`). **Our queen is #0** |
| Result | **A won.** End `round_limit`. Our queen died in round 284, so our queen length was 0. Their queen #1 finished at 42. We had the longer dragon (80 vs 42) and more total length (175 vs 75), but tiebreak 1 is queen length |
| At the key turn | Round 273: our queen 33, their queen 12 |

Source: the ladder replay. It has **no bot logs**, so planner choices are worked out from the board and the code. Inferred points are marked **(inferred)**.

## Summary

1. **Round 266:** the queen sprinted 3 steps (S,E,N) into a corridor that her own 32-segment body then sealed. Its only other exit was a portal on the south edge of (14,7), and the queen never crosses portals. She had never seen (14,7) or (14,8).
2. **Rounds 267-272:** she had one live option each turn and ended in the one-tile stub (14,7).
3. **Round 273:** `certain_death` counts the portal edge as a wall, so `trapped_split` took the **maximum split: child 31, queen keeps 2**. The portal step in `_trapped` is tried only when the split fails.
4. **Round 274:** at length 2 she stepped through that same portal.
5. **Round 284:** she died at length 2 in a head-on collision with enemy #413. Even had she lived, length 2 against their 42 loses tiebreak 1.

**The length was lost at round 273.** Stepping through the portal at length 33 would have kept it.

## Round by round

"Room" is a flood fill that knows when each body tile frees up, with the portal treated as a wall (as the queen does) and other dragons treated as walls.

| Round (before) | Length | Head | Her choices | Sent |
|---|---|---|---|---|
| 266 | 32 | (10,6) | S or W, both room 200+ | **S,E,N**: 3 steps to (11,6); room then 7 (181 if the portal counted) |
| 267 | 32 | (11,6) | only E | E |
| 268 | 32 | (12,6) | only N | N |
| 269 | 32 | (12,5) | E to the pearl at (13,5), room 4; W to (11,5), room 0 | E, eats it, length 33 |
| 270 | 33 | (13,5) | only S | S |
| 271 | 33 | (13,6) | only S | S |
| 272 | 33 | (13,7) | E to the stub (14,7), or W to the dead pocket (12,7) | E |
| **273** | 33 | (14,7) | N kelp, E kelp, W own body, **S portal to (33,2)** | **split 31, keeps 2** (child #520) |
| 274 | 2 | (14,7) | | **S through the portal** to (33,2) |
| 284 | 2 | (27,10) | only N free | N; enemy #413 (length 2) moved in the same tile, both died |

The trap: the tiles (11,6), (12,6), (12,5), (13,5), (13,6), (13,7) and (12,7) form a ring with kelp on the outside. Her own body at (11,7) closed its entrance. (14,7) hangs off the ring: kelp N and E, and a portal on its S edge.

```text
(14,7) NK EK SP->(33,2) W.      (13,7) N. E. SK W.     (12,7) NK E. SK W.
(13,6) N. EK S. WK              (13,5) NK EK S. W.     (12,5) NK E. S. W.
```

## Why she went in (round 266)

- **She had never seen the exit.** No 7x7 view before round 266 included (14,7) or (14,8), and no view included their mirror tiles under xy symmetry. So she didn't know (14,7) was a dead end whose only way out is a portal.
- **Her move cap cuts the path, and the shorter path is not checked.** The queen's `sprint_radius = 1` keeps every step within one tile of where she starts, so a longer planned path is cut to (10,7), (11,7), (11,6). Route and pearl paths are sent with `room_check = false` (`movement::sprint_steps` / `_shorter`), so no one checks the room at the end of those 3 steps. The planner checked the full path's end, not the shortened path she actually walked.
- **Not confirmed: which planner chose it.** By my reconstruction, even the full path to the pearl at (13,5) ends with fewer than 25 seen tiles of room, which her `safe_check` should reject. It may have been the nearest-pearl or route planner: their path searches go through edges she hasn't seen (`known_only = false`), while the room check skips those edges. **Rerunning this state with DEBUG on is needed** to know for sure.

## Why she split instead of stepping through (round 273), confirmed from the code

- **The queen's policy forbids portals:** `QUEEN.cross_portals = false`, so `movement::why_not(S)` returns `"portal"`.
- **"Certain death" counts that as a wall:** `movement::certain_death` (`movement.cpp:105`) is false only if some direction's reason is empty or `"dragon"`. A portal is neither, so it returned true.
- **So she took the maximum split:** `movement::trapped_split` chose `length - MIN_SIZE` = 31. `_trapped` splits first, and tries the queen's portal step only if the split can't happen (`movement.cpp:128-146`).
- **Next turn the split no longer applied:** at length 2 she can't split, so `_trapped` took the portal. That is exactly the move that would have kept her at length 33.

## Fix options (none implemented)

| # | Change | Behaviour and edge cases |
|---|---|---|
| 1 | **A portal counts as a way out for a trapped queen:** in `certain_death`, treat `"portal"` as survivable, and in `_trapped` try `portal_step` **before** the split | A trapped queen next to a portal crosses with her full length. Risks: an unseen enemy at the exit, or a portal-probe wall (`probe.wall_dirs`; `portal_step` should still respect it). If the portal is walled, it falls back to today's behaviour. Would have kept her at 33 here |
| 2 | **Check room at the end of the shortened path:** when the queen's move cap cuts a path, run `safe_check` on the end state she'll actually reach, even for route and pearl paths | Fewer first steps into corridors that are only safe if the whole path is walked. Costs one `safe_check` per cut path (queen only) |
| 3 | **Don't rely on edges she hasn't seen:** the queen's planners don't plan through unseen edges, or her room check treats them as kelp | More cautious in places she hasn't explored; may skip some pearls next to fog |
| 4 | **Escape split** (see the [1074028 report](2026-10-05-queen-enemy-box-1074028.md#proposal-escape-split)) | In this game, at round 267 a 2-segment queen could have turned back out through (12,5) and (11,5). Lower priority than fix 1, which keeps her length |

Recommended: **fix 1 first.** It alone changes this game's result.

## Reproduce

```bash
python3 -c "import sys; sys.path.insert(0,'.claude/skills/ladder-pull'); import pull; pull.get_game('<dir>','1072691')"
python3 -m tools.replayview show <dir>/1072691.raw.replay --round 265 --to 274 --dragon 0 --radius 6
python3 -m tools.replayview deaths <dir>/1072691.raw.replay --team 16871 --before 2   # the #0 entry, round 284
```
