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

## Why

Split children start with an empty map. Each process resolves the symmetry on its own, so only about 30% of
dragon-turns know it (memory: symmetry module), and a child explores from scratch. The parent already knows both.

## Engine facts this rests on (documentation/official/execution-order.md, splitting.md)

- A sonar word is a u64; one word per direction per turn; a later `SONAR` in the same direction overwrites.
- The child is the parent's rear segments reversed (the old tail is the child's head), gets the next id and plays
  later the same round from a new process with no memory.
- A ray in the direction opposite the dragon's facing leaves its **tail**, pointing away from the body, and stops at
  the first living dragon. On the split turn the first thing past the parent's tail is the child's tail, so that
  word is in the child's inbox on its first turn (higher id: read this round).
- Must be confirmed in a real game (§8): `sonar.md` says rays leave the head; `execution-order.md` says the
  opposite ray leaves the tail. If the child never hears it, stop and report; do not guess another direction.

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

- **Points:** tiles i with `last_seen[i] == -1`; once the symmetry is resolved, also `last_seen[mirror(i)] == -1`.
  Coordinates are plain (x, y): no wrap.
- **k-means(points, k, start):** deterministic.
  - Init by farthest point: centre 1 = the point nearest `start` (squared distance, ties lowest tile index); each
    next centre = the point with the largest squared distance to its nearest chosen centre (ties lowest index).
  - Lloyd: assign each point to the nearest centre (ties lowest cluster index), centres = means (doubles); stop when
    no assignment changes or after `hp::TASK_KMEANS_ITERS` (20) passes. An empty cluster keeps its old centre.
  - Returns the centres, the sizes and SSE (sum of squared distances to the assigned centre).
- **Elbow:** kmax = min(`hp::TASK_KMAX` (5), number of points). Run k = 1..kmax. If kmax <= 2 or
  SSE(1) == SSE(kmax): k = 1. Else for each k: x' = (k-1)/(kmax-1), y' = (SSE(1)-SSE(k))/(SSE(1)-SSE(kmax)); pick the
  k with the largest y' - x' (ties: smaller k); if that maximum is <= 0, k = 1.
- **Target:** in the chosen run, the biggest cluster (most points; ties lowest cluster index), snapped to its member
  nearest the centroid (squared distance, ties lowest tile index). The target is always an unexplored tile.
- **No points:** no target.
- `start` = the parent's head after the split.

## 3. Sending (parent, split turn; new module `childtask`)

- The split is detected from the action actually sent this turn (the actions/selfbody record), not the turn's
  result string: several paths split (normal, pocket, queen fallback).
- After `body.predict` and the normal sonar send in `main.cpp`: build the word = (sym.candidates, target) and send it
  in exactly one direction: opposite the parent's facing after the split. Facing = the d with
  `nbr[neck*4 + d] == head` on the predicted body (portal links included). No such d: send nothing (DEBUG log).
- Written last, so it beats the intel word and a portal probe in that one direction; the other three directions are
  unchanged. The queen sends one too.
- `sym.candidates == 0` (symmetry off): sent as 0b111 (no information).
- `hp::CHILD_TASK` (true) turns sending and walking off.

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

`CHILD_TASK = true`, `TASK_KMAX = 5`, `TASK_KMEANS_ITERS = 20`, `TASK_BLOCKED_TURNS = 5`, `TASK_PORTAL_FACTOR = 2`.

## 7. DEBUG logs

`TASK sent <k> <x,y|none> <mask>` (parent), `TASK heard <mask> <x,y|none>` (child, first turn),
`TASK none` (child, no word on its first turn), `TASK end <reached|time|wall|late|blocked>`.

## 8. Tests and checks

- `pt_communication`: every encoder/decoder round-trip at the new offsets; ENEMIES with 3 tiles and max fields uses
  all 54 bits; TASK round-trip with has = 0 / 1; types 9..15 rejected; checksum unchanged.
- `pt_fogclusters`: no points; 1 point; 2 points (kmax 2 -> k 1); two far blobs -> k 2, target in the bigger blob;
  three blobs -> k 3; tie rules; snap lands on a member; mirror-seen tiles excluded once resolved.
- `pt_childtask`: facing / opposite direction (straight, bent, length 2, portal neck); mask AND (0 result keeps own);
  first-turn-only receive; walker ends (reached, time, wall, late, blocked x5).
- Gate: `run_tests.sh`.
- **Real game check (required before merge):** a few DEBUG arena games on arena/ladder maps: every `TASK sent` has a
  matching `TASK heard` by the new child (report the rate; < 95% = stop and report), children resolve the symmetry on
  turn 1 when the parent had it, and a sandboxed cpucheck run shows no timeouts / hidden restarts.

## Behaviour and edge cases (summary)

- Every split sends one TASK word backwards from the parent; the child, on its first turn, adopts the parent's
  symmetry candidates and walks to the centre of the largest unexplored area the parent knew of, for at most
  max(w, h) rounds, unless pearls come first (routes / nearest / remembered still win).
- Nothing unexplored: the child still gets the symmetry. Word lost: the child plays as today.
- Symmetry off in the parent: no symmetry information is passed (0b111).
- The target can be fog the child sees on the way: it is reached once in view, even if it turned out to be kelp.
- Plain coordinates: a fog area split by the map edge counts as two areas.
