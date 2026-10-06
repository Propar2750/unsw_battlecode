# Child task: the parent tells its split child the symmetry and an unexplored target

Branch `feat/child-task` (worktree `../unsw_battlecode-child-task`), off main 2857048.

## What the user said (verbatim)

> okay increase the bits for the task since im gonna add a task of passing information . i am gonna use this for passing information to the child. . the information that will be passed to the child would be the symmetry of the map and (x,y) which will be found by using k-means using k=3 (or finding out k with a small elbow method . these x,y will be its exploration targets i will set these targets in the previous push version which was once reverted. that push version used to have targets as midpoints and symmetric endpoints now i will reuse that code for this  E . and the x,y most number by centroid.  .

Answers to the questions asked before this spec:
- k-means runs on: "Unexplored tiles".
- How the child uses the targets: "Biggest centroid only".
- How k is picked: "Elbow over k = 1..5".
- When the child stops: "Push rules + N-round cap", N: "depdent on map size , ig max(w,h) ".
- Wrap: "Plain coords (Recommended)".
- Approval: "yeah take the 4 bit type and go ahead and implement".

Revision 2 (after the first real-game check: the TASK word reached only 40.8% of children, split turns cost
60-90M with 2 hidden restarts on help). Asked "how should bent-cut splits get the word?", the user said:

> wont sending it through tail *definitively* reach the other dragon?

(Answer given: no. Only the slot opposite the facing leaves the tail, and it goes straight in that direction. A cut
where the body bends leaves the child beside the parent's tail, off that line: 766/766 straight cuts hit,
4/927 bent.) Then:

> dont do uncondintional splitting till you are able to send it by any simulated ray. other splits are alright even if we miss sometimes. . check this everytime before doing unconditional splitting.

CPU: "Fixed k=3 + stride-2 + 10 iters" (replaces the elbow).

Follow-up (verbatim):

> and only sure simulations - through fog doesnt count. yeah find out targets that are actually reachable but theres fog on the way. figure out the bug. also give me 10 map examples of what target was given and what explored, basically create pngs with explored in one color not explore in one color, current locatoin and target given as a red dot

## Why

Split children start with an empty map. Each process resolves the symmetry on its own, so only about 30% of
dragon-turns know it (memory: symmetry module), and a child explores from scratch. The parent already knows both.

## Engine facts this rests on (documentation/official/execution-order.md, splitting.md)

- A sonar word is a u64; one word per direction per turn; a later `SONAR` in the same direction overwrites.
- The child is the parent's rear segments reversed (the old tail is the child's head), gets the next id and plays
  later the same round from a new process with no memory.
- Rays (seen in the revision-1 replays, not as the docs word it): the slot opposite the facing leaves the **tail**
  and goes straight in that direction; the other slots leave the head. A ray stops at the first living dragon. It hits
  the child only when the child's tail lies on that straight line (straight cuts: 766/766; bent: 4/927), hence the
  simulated rays and the rule-1 gate in §3.

## 1. Packet format: 4-bit type (`communication`)

```
 63    60 59                                    6 5       0
+--------+---------------------------------------+---------+
| type 4 |              payload 54               | check 6 |
+--------+---------------------------------------+---------+
check = popcount(bits 63..6), unchanged
```

- `_seal` starts at bit 60 (type << 60). Every decode offset moves down by 1; `typ = word >> 60`.
- Every existing type keeps its fields and order. ENEMIES is 54 bits: it fits exactly (it had 1 spare bit).
  QUEEN_CLAIM 52, DISTRESS 50, PEARL_CLAIM 50, PORTAL_PROBE 24, STATUS 22, QUEEN_POS 14.
- Types 9..15 decode to nothing (like 0 today).
- New `TYPE_TASK = 8`: `mask` (3 bits, symmetry candidates, bit c = symmetry id c), `has` (1 bit), `x` (6), `y` (6).
  `has = 0` means no target: x and y are 0 and ignored. `TaskMsg { int mask; bool has; int x, y; }` is added to
  `Decoded`.
- Every dragon runs the same build, so no old-format words exist. Python `communication.py` line refs in comments
  stay; the header comment's bit layout is updated.
- `intel` ignores TASK words (only the child's first turn reads them, §4).

## 2. The target: k-means on unexplored tiles (new module `fogclusters`, pure functions on the Map)

- **Points:** tiles i with **even x and even y** (stride 2: a quarter of the tiles) and `last_seen[i] == -1`; once
  the symmetry is resolved, also `last_seen[mirror(i)] == -1`. Coordinates are plain (x, y): no wrap.
- **k-means(points, k, start):** deterministic.
  - Init by farthest point: centre 1 = the point nearest `start` (squared distance, ties lowest tile index); each
    next centre = the point with the largest squared distance to its nearest chosen centre (ties lowest index).
  - Lloyd: assign each point to the nearest centre (ties lowest cluster index), centres = means (doubles); stop when
    no assignment changes or after `hp::TASK_KMEANS_ITERS` (10) passes. An empty cluster keeps its old centre.
  - Returns the centres, the sizes and SSE (sum of squared distances to the assigned centre).
- **k:** fixed, k = min(`hp::TASK_K` (3), number of points); one k-means run. (Revision 2: the elbow over k = 1..5
  is removed; it picked k = 2 in 2217 of 2320 targets and cost 60-90M on 64x64 split turns.)
- **Target:** in that run, the biggest cluster (most points; ties lowest cluster index), snapped to its member
  nearest the centroid (squared distance, ties lowest tile index). The target is always an unexplored tile.
- **No points:** no target.
- `start` = the parent's head after the split.

## 3. Rays, the split gate and sending (new module `childtask`)

### 3a. Simulated rays (`childtask::ray_hits_child`)

Engine behaviour as seen in the revision-1 replays (2320 sends): each slot's ray starts at the head and goes straight
in that slot's direction, except the slot opposite the facing, which starts at the tail and goes straight in that
same (opposite) direction. Facing = the d with `nbr[neck*4 + d] == head` on the post-split body (portal links
included; lowest d if several; none: no ray hits).

For the parent's body after a split of k (post-split parent = all but the rear k tiles; child = the rear k tiles),
simulate each of the 4 slots on the parent's map:
- Step tile to tile with `nbr[t*4 + d]` (wrap and linked portals included). Stop with **miss** on a kelp edge, a
  blocked edge (-1), an unknown portal exit (-2), or after w + h steps.
- **Only sure rays count** (user: "through fog doesnt count"): every tile the ray enters before the hit must be in
  this turn's view (`last_seen == now`), and every edge it crosses must be known (`edge != 0`, `nbr >= 0`). A ray
  that enters a tile out of view (fog, or seen earlier, or only mirror-filled) or crosses an unknown edge is a
  **miss**, even if the child lies beyond it.
- The first tile that holds a dragon decides: a child tile = **hit**; the parent's own post-split tiles or any other
  dragon in `occ` = **miss**.
- Returns the bit mask of hitting slots (bit d = direction d).

### 3b. The gate on unconditional splits (`splitting::decide`)

`splitting::decide` (rule 1, "Yes, unconditionally" in docs/strategy/splitting.md) is the unconditional split. With
`hp::CHILD_TASK` on, its last check before returning k is: `ray_hits_child(m, tiles, k) == 0` -> no split this turn
(return 0, DEBUG `SPLIT noray <now> <k>`). It is checked again every turn the rule wants to split: the body moves, so a
later cut may line up. There is no time limit (user: "dont do uncondintional splitting till you are able to send it").

Not gated (they may miss, user: "other splits are alright even if we miss sometimes"): the pocket early split,
the POCKET (trapped) split, the HEAD split in fallback, and the queen's fallback split.

### 3c. Sending (parent, split turn)

- The split is detected from the action actually sent this turn (`body.last_action`), not the turn's result string.
- After `body.predict` and the normal sonar send in `main.cpp`: build the word = (sym.candidates, target) and send it
  on **every slot in `ray_hits_child`** for that split. The word is written last, so on those slots it replaces the
  intel word or a portal probe (that ray would have hit the child anyway). Other slots are unchanged.
- No slot hits (only possible for the ungated splits): nothing is sent (DEBUG `TASK miss <now>`).
- `sym.candidates == 0` (symmetry off): sent as 0b111 (no information). The queen sends one too.
- `hp::CHILD_TASK` (true) turns the gate, sending and walking off.

## 4. Receiving (child, first turn of the process only)

- In `main.cpp` between `m.update` and `symmetry::sym.update`, on the process's first turn only: the first TASK
  word in the inbox (if any) is taken.
- Symmetry: `sym.candidates &= mask`; if that gives 0, keep the child's own mask. A single-bit mask makes
  `sym.update` resolve this same turn and mirror-fill straight away (no change to `symmetry`).
- `has = 1`: the target tile `m.idx(x, y)` and `birth_round = now` are stored for the walker.
- No TASK word, or a later turn: nothing. TASK words on later turns are ignored. The queen never is a child.

## 5. Walking to the target (normal dragons, `childtask::act`)

Port of the reverted v29 push walker (tag v29, `push.cpp` `act`), cut down to one goal: no M/E legs, no candidates.
Written on the current movement API (#41: `movement::plan_turn` + `checks`), as `probable::act` does today.

- Off when: `!hp::CHILD_TASK`, no target, done, head < 0, empty body.
- **Time:** `now > birth_round + max(w, h)`: done ("time").
- **Reached:** target in the 7x7 view (`probable::in_view`): done ("reached").
- **Plan:** A* to the target (`pol.cross_portals`); W = path length. Not found: re-run with ignore_dragons; found
  then = dragon-blocked (W = that length), else walled (W = infinity).
- **Portal rule** (as v29, `TASK_PORTAL_FACTOR` = 2, 0 = off): the nearest unlinked portal crossing d steps away with
  factor * d < W and ceil(d / f) <= rounds left; sprint to it with the walk's checks plus the portal crossing
  allowed. v29's `nearest_crossing` / `crossing_bound` are reused.
- **Can't get there:** walled, late (ceil(W / f) > rounds left), or dragon-blocked `TASK_BLOCKED_TURNS` (5) runs in a
  row: done. Dragon-blocked fewer times: return false (the turn falls through), blocked += 1.
- **Walk:** `plan_turn(..., {target}, checks::full(POL), POL)`; a non-empty plan is sprinted (blocked = 0, return
  true, the turn is "task"); an empty plan counts as blocked (as probable).
- **Turn order (normal_turn):** routes -> nearest pearl -> remembered pearl -> **task** -> explore -> probable.
  The queen has no walker (she is never a child).
- A done walker never restarts.

## 6. Hyperparameters

`CHILD_TASK = true`, `TASK_K = 3`, `TASK_KMEANS_ITERS = 10`, `TASK_BLOCKED_TURNS = 5`, `TASK_PORTAL_FACTOR = 2`.

## 7. DEBUG logs

`TASK sent <slots> <x,y|none> <mask>` (parent), `TASK miss <now>`, `SPLIT noray <now> <k>`, `TASK heard <mask> <x,y|none>` (child, first turn),
`TASK none` (child, no word on its first turn), `TASK end <reached|time|wall|late|blocked>`.

## 8. Tests and checks

- `pt_communication`: every encoder/decoder round-trip at the new offsets; ENEMIES with 3 tiles and max fields uses
  all 54 bits; TASK round-trip with has = 0 / 1; types 9..15 rejected; checksum unchanged.
- `pt_fogclusters`: no points; 1 and 2 points (k capped); three blobs -> target in the biggest; odd x / odd y tiles
  never used; tie rules; snap lands on a member; mirror-seen tiles excluded once resolved.
- `pt_childtask`: `ray_hits_child` on straight cut (tail slot hits), bent cut (no tail hit; a head ray that curls
  back to the child hits), length-2 parent, portal neck, kelp / other dragon / own body in the way, unknown portal
  exit; `splitting::decide` returns 0 when no slot hits and k when one does; send uses every hitting slot; mask AND (0 result keeps own);
  first-turn-only receive; walker ends (reached, time, wall, late, blocked x5).
- Gate: `run_tests.sh`.
- **Real game check (required before merge):** a few DEBUG arena games on arena/ladder maps: every `TASK sent` has a
  matching `TASK heard` by the new child, split by gated (rule 1) and ungated splits (rule 1 must be >= 99%; report
  the rate), how many turns `SPLIT noray` delays rule-1 splits (per split: mean, max; and dragons that never split
  again because of it), the change in dragon count by round 50 / 100 vs main, children resolve the symmetry on
  turn 1 when the parent had it, and a sandboxed cpucheck run shows no timeouts / hidden restarts.

## Behaviour and edge cases (summary)

- Rule-1 (unconditional) splits wait until some simulated ray of the parent would hit the child; other splits do
  not wait. Every split sends the TASK word on each slot whose simulated ray hits the child; the child, on its first turn, adopts the parent's
  symmetry candidates and walks to the centre of the largest unexplored area the parent knew of, for at most
  max(w, h) rounds, unless pearls come first (routes / nearest / remembered still win).
- Nothing unexplored: the child still gets the symmetry. Word lost: the child plays as today.
- Symmetry off in the parent: no symmetry information is passed (0b111).
- The target can be fog the child sees on the way: it is reached once in view, even if it turned out to be kelp.
- Plain coordinates: a fog area split by the map edge counts as two areas.

## Revision 3 (branch `feat/child-task-r3`, off main 0966f73)

### What the user said (verbatim)

> 1. then just adjust it a little in the surrounding era. 2. alright  3. alright yeah that check should run before splitting if you are surely trapped after splitting dont split for the unconditional splitting ... also the kmeans points arent exactly what i hoped they would be they are very nearby and not generally deep into enemy territory whys that ? shd i add negative weights to the explored area to help ?

Answers to the follow-up questions: wall fix 1 = "Retarget nearby"; k-means: "initialize at the center of the map. that shd help ".

Context (revision-2 game check, 14 games): walk ends were blocked 1054, wall 857, late 783, reached 365, time 36. The
wall ends were not a map bug. In each one the target was reachable on the child's own map once one thing was lifted:
our own body (621, of which 159 were 2-tile children born facing into a pocket), an unknown portal exit with no
crossing found (229), or the queen's ring (7).

### R3.1 Walled: classify, then retarget nearby or count as blocked (`childtask::act`)

This replaces the current "walled -> done (wall)" step. When A* to the target fails and the ignore-dragons re-run
also fails:
1. **Wide BFS:** from the head on the child's map, with fog and unknown edges open, linked portals crossed, and
   **no** dragon blocking (own body included) and **no** ring. Kelp, -1 links and -2 (unknown portal exit) links
   stop it.
2. If the wide BFS reaches the target, the wall is only our body or the ring: **retarget** (R3.2).
3. Else, if any tile the wide BFS reached has a side with `nbr == -2` (an unknown portal exit on the region's edge),
   the turn counts as **blocked**: `blocked += 1`, and the walk ends "blocked" at `TASK_BLOCKED_TURNS`. The portal
   rule still runs first each turn, as today.
4. Else: done "wall", as today.

### R3.2 Retarget nearby

- **Candidates:** tiles within plain Chebyshev distance `TASK_RETARGET_RADIUS` (5) of the original target (no wrap)
  that the head reaches in a BFS with A*'s normal blocking: own body time-aware, other dragons, ring, fog open.
- **Pick:** the candidate nearest the original target (plain squared distance; ties lowest tile index). It becomes
  the target, `blocked = 0`, and the walk goes on this same run.
- **No candidate:** done "wall".
- **At most `TASK_RETARGETS` (1) retarget per walk.** After that, a wall of this kind ends the walk "wall".
- The time cap (birth + max(w, h)) and the "reached" check are unchanged; "reached" uses the current target.

### R3.3 Split trap before rule-1 splits (`splitting::decide` / `safety::split_trapped`, issue #28)

The user's rule: "if you are surely trapped after splitting dont split for the unconditional splitting".
`split_trapped` already runs in `splitting::decide` before the ray gate. First find out why it let through the 159
length-2 children born facing into a pocket whose other exit is behind them.
- If they really were surely trapped and `split_trapped` returned false (a bug or a gap against its contract), fix
  it so it returns true for them. Add a regression test built from a real case.
- If they were not surely trapped (room >= the goal, fog, or an unknown portal exit), change nothing in
  `split_trapped`. Report the cause with real cases; R3.1 / R3.2 then handle their walk.

### R3.4 k-means first centre at the map centre (`fogclusters`)

- Centre 1 = the point nearest the map centre `((w-1)/2, (h-1)/2)` (plain squared distance; ties lowest tile index),
  instead of the point nearest the parent's head.
- Centres 2..k are unchanged: farthest-point from the chosen centres. Lloyd, k, stride, the biggest cluster and the
  snap are unchanged.
- The `start` argument is no longer used for the seed. Drop it if nothing else needs it.

### R3 hyperparameters

`TASK_RETARGET_RADIUS = 5`, `TASK_RETARGETS = 1`.

### R3 DEBUG logs

`TASK retarget <old x,y> <new x,y>`, `TASK wallblocked <x,y> <n>` (the unknown-portal case),
`TASK end <reached|time|wall|late|blocked>`, unchanged.

### R3 checks

- Tests:
  - `pt_childtask`: wide BFS classification (own body only; ring only; unknown portal on the region edge; a true
    wall); the retarget pick and its ties; no candidate; only one retarget per walk.
  - `pt_fogclusters`: the seed at the map centre and its ties.
  - `pt_splitting`: per R3.3.
- **Before/after PNGs:** run the new `fogclusters` offline on the same 10 dumped parent bitmaps used for the
  revision-2 PNGs. Render each case side by side: old target and new target, each as a red dot on the same
  explored/unexplored map with the parent's head. Also report, over all dumped sends, the median distance from the
  parent's head to the target, old vs new.
- **Real games:** same setup as revision 2. Report walk ends (reached / blocked / wall / late / time), the number of
  retargets and wallblocked turns, rule-1 delivery (must stay >= 99%), and a sandboxed cpucheck with 0 hidden
  restarts.

### R3 behaviour and edge cases (summary)

- A child whose path to its target is cut only by its own body or the queen's ring now takes the nearest reachable
  tile within 5 of the target, once.
- A child whose region is closed except through a portal it hasn't seen the exit of now waits (blocked), up to 5
  turns, instead of giving up.
- k-means is seeded at the map centre, so one cluster starts in the middle of the map rather than next to the parent.

## Revision 4: time cap 2 x max(w, h) (branch `feat/task-cap-2x`)

The user said (verbatim), answering "far targets end late; raise the cap?":

> make it 2*max(2,h)

Read as 2 * max(w, h); max(2, h) is h on every map, so it was taken as a typo. The walk's deadline is now
`birth_round + TASK_TIME_FACTOR * max(w, h)` with `TASK_TIME_FACTOR = 2`. This one deadline drives the "time" end, the
"late" check (ceil(W / f) > rounds left) and the portal rule's time bound. Nothing else changes. The open question on
own-body walls with no retarget candidate is left as it is.

## Revision 5: rule 1 is unconditional again (branch `feat/split-ungate`)

The user said (verbatim):

> And change that the splitting should still happen unconditionally and it tries to share the info if possible (ik it wont be able to share in60% of turns) . but yeah splitting should be unconditional . as before (still keep the check to make sure the newborn wont be trapped as i think thats harmless

- The §3b ray gate is removed from `splitting::decide`, so rule 1 no longer waits for a sure ray (no `SPLIT noray`).
- The split-trap check (issue #28, `safety::split_trapped`) stays.
- Sending is unchanged (§3c): the TASK word goes on every slot whose sure ray reaches the child. If none does, nothing
  is sent (`TASK miss`) and the child plays as before the child task. In revision 1 about 41% of children heard the
  word without the gate.
- The walker's own-body pocket walls are tracked in issue #61.
