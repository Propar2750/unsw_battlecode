# Child-task target memory (2026-10-07)

## Revision 3 (2026-10-08): enemy spawn boxes reverted

What the user said (verbatim):

> we changed our exploration strategy basically what info we pass onto the child in a recent commit , we are removing
> the opposite enemy region ; revert the change regarding the enemy region weightage 0 .

Asked whether to also remove the team-spawn plumbing (a: keep it, b: full revert):

> b)

Removed: §Boxes 3 (the enemy spawn boxes, `childtask::enemy_boxes`), the hp `ENEMY_IGNORE_ROUNDS`, the per-process
`team_spawn` with the revision 2 starter rule (a starter's spawn = its start tile; a child's = the heard block's
centre), `childtask::block_centre`, word()'s spawn tile, and `spawn_known`, `sbx`, `sby` in the TASK word (bits 13..6
are now 0 and unused; the word carries 46 of 54 payload bits). DEBUG: `TASK boxes <n sent> <parent x,y|none> <points
before> <points after>`; `TASK heard <mask> <x,y|none> <birth x,y|none>`.

Kept unchanged: §Boxes 1 (sent targets) and 2 (the parent's birth box), `birth`, `parent_birth`, `sent`, the `born`
bit (bit 14) with ax, ay carrying the birth tile, and fogclusters' excluded-box support. `excluded_boxes()` is now
sent + parent_birth. The text below is the original spec (revisions 1-2) and is kept as history.

## What the user said (verbatim)

> I need to think about a dynamic strategy which somehow goes into all the different sectors of the map and explores
> this is a part of the exploration strategy.

Answers: main problem = "Reach key zones early"; key zone = "Geometry, then pearls"; assignment = "Parent assigns at
split". Then a handwritten note (transcribed; the struck-out part is shown struck out):

> ENEMY_IGNORE_ROUNDS = 75 → K-Means weights an 8 by 8 box around enemy spawn with 0.
> ~~weigh the tiles inversely with distance from the bot. This distance considers the wrap-around effect.~~
> → If symmetry not known. Then consider all 3 possibilities
>
> Also the bot which splits and sends the bot should have memory where it sent it and it marks that area as seen..
>
> And the parent bot will also pass its spawn location which the child will mark its 8 by 8 area as explored.

With it:

> And also analyze the current version of how it is working. I think every time we speak we pass on the explored
> location. This is what we want to do now. Also it does not store it in memory. If it knows that Sonar would not
> reach it, then it knows that it did not go there, actually. That would be a gate on that.

Answers: spawn passed = "Parent's own birth tile"; enemy box for non-queen parents = "Also pass team spawn coarse";
bits = "Reuse tail-attack fields". Then:

> Does parent keeps track of which child he has sent in which area to explore, as we dont want the parent to send all
> the child's to the same block

> Go ahead and implement it.

After the simulation below: memory rule = "Keep 8×8 as approved".

After the first behaviour check (team spawn known in only 118 of 1926 sends: teams start with 2-4 dragons and only
the queen knew a spawn):

> My team spawns. I meant that there are some 4 dragons that initially spawn, right? Each of those dragons will have
> the same dragons of the opponent spawn on a similar symmetric side. Those are the symmetric sides we are targeting
> not the queen-specific tiles. The corresponding dragon of the first parent.

## Why (measured on the current bot, ct34: 14 DEBUG games, main 6cf3213 behaviour)

- Speaking shares no explored area: `last_seen` is written only from a dragon's own 7×7 view; heard words never mark
  tiles explored. The parent keeps no record of the targets it sent.
- 1934 TASK words sent, 1821 splits with no ray (`TASK miss`). 96% of senders are split children, not the queen.
- Of 622 sends by a parent that had sent before: 489 (79%) inside the 8×8 box of one of its earlier targets, 366
  (59%) the exact same tile.
- Targets in the enemy spawn's 8×8 box: 180 (9.3%), only 24 of them before round 75. In our team spawn's box: 111
  (5.7%). In the sender's parent's birth box: 59 (3.0%).
- Simulation (Python re-run of `fogclusters::target`, matches all 1931 logged targets): with 8×8 sent-target boxes
  removed, the exact repeats go to 0 but 295 of 621 repeat sends (47%) still land 1-4 tiles from an earlier target
  (median 6). A 16×16 box (median 14) and a next-biggest-cluster rule (median 20) were offered; the user kept 8×8.

## Behaviour

The parent's target pick is unchanged (`fogclusters::target`: stride-2 unexplored points, k-means k = TASK_K seeded
at the map centre, biggest cluster snapped) except that **points inside any excluded box are dropped before k-means
runs** ("weight 0"). Exclusion affects only the TASK target: `last_seen`, the explorer, probable pearl, routes and the
`TASK map` DEBUG bitmap are unchanged.

### Boxes

`box(c)` for a centre tile c = (cx, cy): the tiles with cx-4 <= x <= cx+3 and cy-4 <= y <= cy+3, plain coordinates,
clipped at the map edges (no wrap, like the k-means). Size 8 is a constant (`TASK_BOX = 8`, half = 4).

Excluded boxes at a send (round `now`):
1. **Sent targets.** Every target this dragon process has sent, recorded at the send only when `send()` actually sent
   a TASK word with a target (some slot's simulated ray hits the child: the user's sonar gate). `TASK miss` records
   nothing; `has = 0` records nothing. Kept for the process's whole life.
2. **Parent's birth box.** The birth tile heard in this dragon's own TASK word (none if it heard none, or the word had
   atk = 1, or born = 0).
3. **Enemy spawn boxes**, only while `now < ENEMY_IGNORE_ROUNDS` (new hp, 75) and the team spawn is known: for every
   symmetry c in `sym.candidates` (0 = off → all three, 0..2), `box(mirror_idx(m, c, team_spawn))`. Resolved = one
   bit = one box; unresolved = up to 3.

### Per-process state (childtask, cleared by `reset()`)

- `birth`: this process's head on its first turn (the queen: her start tile).
- `team_spawn` (revision 2: the lineage's **root spawn**, not the queen's): a **starter** (first turn at round 0 and
  no TASK word heard) uses its own start tile (exact), so each of our 2-4 starting dragons' lineages excludes the
  mirror of its own root, the matching enemy starter's start. A child: the centre tile of the heard block,
  (min(8·bx+4, w-1), min(8·by+4, h-1)), so box(centre) is the block itself; -1 if no TASK heard or spawn_known = 0.
- `parent_birth`: heard birth tile, -1 none.
- `sent`: list of target tiles sent.

Revision 2 drops the queen special case: the queen is one of the starters. Edge cases: a child born at round 0 whose
ray missed (no TASK) counts as a starter and uses its birth tile, which is within a body length of its root's start;
a starter that does hear a TASK word at round 0 takes the word's spawn like a child.

### TASK word (45 → 53 of 54 payload bits)

Existing fields unchanged in meaning and position: mask 3, has 1, x 6, y 6, atk 1, ax 6, ay 6, aid 16. Appended after
aid: **born 1, spawn_known 1, sbx 3, sby 3**.
- atk = 0: born = 1 and ax, ay = the sender's `birth` (born = 0 and ax = ay = 0 when birth < 0).
- atk = 1: ax, ay, aid are the tail-attack order as today; born = 0 (no birth tile on a tail-attack split).
- spawn_known = 1 with sbx = team_spawn.x / 8, sby = team_spawn.y / 8 when team_spawn >= 0; else 0, 0, 0.
- Decode: born read only when atk = 0. Out-of-map birth tile → none. sbx/sby give a centre off the map only on maps
  wider/taller than 64 (cannot happen: coordinates are 6 bits), clipped as above.

Every split that sends a TASK word carries birth + spawn, also with `hp::CHILD_TASK` off (then has = 0, nothing
recorded in `sent`).

### Edge cases

- All points dropped by boxes → no target, has = 0, the child explores normally (no fallback to unfiltered fog).
- A child that heard no TASK: no parent box, no team spawn → no enemy boxes, and it sends spawn_known = 0.
- `sent` is per process: siblings' targets are not shared; a child does not inherit its parent's `sent`.
- A child that dies on the way leaves its box excluded in the parent for good.
- An enemy box overlapping our own area (spawn near a mirror line) just drops those points.
- Sent-target boxes can leave the next target just outside the box edge (~47% within 4 tiles in simulation): known,
  accepted.

### DEBUG

- `TASK boxes <n sent> <parent x,y|none> <spawn x,y|none> <enemy box centres a;b|-> <points before> <points after>`
  printed with `TASK sent` (only when hp::CHILD_TASK).
- `TASK heard` gains `<birth x,y|none> <spawn x,y|none>`.

## Checks

- run_tests.sh passes; pt_communication, pt_fogclusters, pt_childtask updated/extended for the new fields, boxes and
  state.
- Behaviour check: re-run the ct34 set (7 maps × 2 colours, DEBUG, vs v34-style opponent) and recompute: repeat sends
  within 0 tiles of an earlier target 366 → 0; sends in the enemy box before r75 24 → 0; sends in the parent's birth
  box 59 → 0; TASK heard rate unchanged (≥ 95%).
- cpucheck: no hidden restarts, max CPU about as before.
- Win/loss judged on ladder replays, not locally.
