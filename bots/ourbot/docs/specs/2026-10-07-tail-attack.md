# Tail attack: split off the tail so the child rams an enemy head

## What the user said (verbatim)

> im thinking of implementing a tail attack in attack it will be planned in the normal attack function only considering if you split and then if your tail can attack the enemy head, you will do that. you will try all the possible split possibilities from the smallest to the largest and the smallest that gets accepted is taken . this also makes it more oppoortunistic since now you are only spending the tail at killing it + there is definitely a friendly dragon nearby to pickup the remains. So the smallest that is viable can possibly be longer than the enemy snake itself.

Answers during the design:

- How the child knows to attack: "Parent orders by sonar".
- What the child does with the order: "Re-aim at E (Recommended)".
- The parent's acceptance gate: "Reach + payoff + tail only if after splitting it - it can surely communicate the information to the child, ask information regarding what check is it making for sure communication with child and use the same check - ask sonar capacity check chat".
- Follow-up: "the answer above is enough ; ig if the child would also definitely attack it, based on its vision and estimated length of opp and itself. then it works as well."
- How "definitely attack" is judged: "find_attack in child's view (Recommended)".
- Attack order: "After kill_queen (Recommended)".
- Design approval: "yeah".
- Final review, sure route: "what why ? " then, after the explanation, "Relax it (Recommended)".
- CPU filters: "Add them now (Recommended)".
- Pre-empt log: "Yes (Recommended)".

## Why

A whole-body attack spends the whole dragon. Splitting off only the rear k segments spends k: the child (head on our
old tail) rams the enemy head and both die, and the parent stays next to the drops to eat them. Trying the smallest k
first spends as little as possible. There is no length gate against the enemy: the chosen child can be longer than it.

## Engine facts this rests on (documentation/official/splitting.md, execution-order.md)

- The child is the parent's rear segments reversed: the old tail is the child's head, facing away from the parent.
- The child gets the next id, is appended to the round's list and plays **later this round**, from a new process with
  no memory. Every enemy with an id above the parent's moves between the parent's plan and the child's turn.
- Head into head: both dragons die. A dead dragon of length L drops ceil(L/2) pearls.
- The parent's action on the split turn is the split: it does not move.
- Sonar to the child: see feat/child-task spec §3a (revision 2). The slot opposite the parent's facing leaves the
  parent's tail, the others its head; a ray reaches the child only if the child is the first thing on its straight line.

## Dependency

Needs `childtask::ray_hits_child` and the TASK word (`communication::encode_task`, TYPE_TASK = 8) from
`feat/child-task`, which is not merged yet. Implementation branches from main **after** child-task merges (this branch
holds only the spec until then; rebase it onto that main).

## 1. Where it runs

`normal_turn::execute_turn`, normal dragons only (the queen never tail-attacks). New order:

`kill_queen` > **tail attack** > `find_attack` > `find_trade` > chase.

Switch: `hp::TAIL_ATTACK` (true). Off: the order is as today.

## 2. Parent: `attacking::find_tail`

```
struct TailAttack { int k; int target; int enemy_id; int route_mask; bool sure; };
std::optional<TailAttack> find_tail(const unswbc::Controller& ct, const mapping::Map& m,
                                    const std::vector<int>& tiles, int now);
```

`tiles` is the body tail first (`body.tiles`), L = `tiles.size()`.

Candidates: every enemy head in `m.enemy_view` (`occ & 4`), ordered by the parent's `est_length_min` descending (as
`find_attack`; stable for ties). Heads with no length record are skipped.

Loop: for k = 2 .. L-2 (smallest first), for each candidate E (in that order), accept the first (k, E) that passes all
of:

1. **Legal:** `actions::may_split(ct, k, false)` (the last slot stays the queen's). `split_trapped` (#28) is **not**
   checked: the child is meant to die.
2. **Reach:** child body, tail first, = `reversed(tiles[0..k))` = `tiles[k-1], ..., tiles[0]`; child head =
   `tiles[0]`. `sprint_attack_viable(m, child_body, tiles[0],
   E, now)` returns a sprint, **and no tile of that sprint is a parent tile** (`tiles[k..L)`). Our own tiles have occ 0
   on the map, so the parent tiles must be blocked explicitly (pass them as blocked to the BFS, or reject a sprint that
   enters one; the implementer picks whichever keeps `sprint_attack_viable`'s other callers unchanged).
3. **Payoff:** with b = E's `est_length_min` (parent's table) and a' = `hit_length(m, child_body, sprint tiles)`:
   `b + ceil(b/2) + ceil(a'/2) - k > 0` (the #37 formula with the child's k as the cost).
4. **The child will act**, either:
   - **ray:** `mask = childtask::ray_hits_child(m, tiles, k, now)`, mask != 0; or
   - **sure:** the child's own `find_attack` fires on its first turn. Judged on the parent's map, counting only the
     tiles of the 7x7 window round `tiles[0]` (wrapped, each tile once) that have `last_seen == now`: E's head is
     among them, and the number of E's segments (`occ >> 5 == id`) seen there is **> k**. Tiles not seen this turn
     are not counted and do not make it false. Why: the parent only sees the 7x7 box round its own head, so a
     "whole window seen" rule never held on a map >= 8 wide (measured 0/48); the child sees at least the counted
     tiles, so its `est_length_min` for E is > k and `find_attack` (enemies with `len_min > my_length`) fires; unseen
     tiles can only add E segments or show a longer enemy / the queen, which it attacks first.
   Both may hold; `route_mask` = the ray mask (0 if only sure), `sure` = the sure test.

Returns the first accepted (k, E), or nothing.

CPU (two filters, neither changes a result):
- Reach prefilter, once per call: one BFS from `tiles[0]` with an empty virtual body, `SPRINT_ATTACK_MAX_STEPS - 1`
  steps, known edges only. A candidate E none of whose head neighbours is reached is dropped (the child's own search
  can only be blocked more, and a sprint needs a reached neighbour of the head); no candidates left: nothing.
- Payoff cap on k: with bmax the largest `est_length_min` among the remaining candidates, a' <= k +
  `SPRINT_ATTACK_MAX_STEPS` - 1, so the payoff is at most `bmax + ceil(bmax/2) + (k + MAX)/2 - k`, which only shrinks
  as k grows; once it is <= 0 the k loop stops.

Edge cases:
- L < 4: no k exists (child >= 2, parent >= 2): nothing.
- Head < 0 or empty body: nothing.
- A length-2 child has one free step (ceil(2/4) = 1) and cannot pay a second: only an enemy head next to `tiles[0]`
  (across a known, open edge) is reachable.
- E seen this turn but its head out of the child's window: only the ray route can accept it.
- `tiles[i] < 0` (unknown own tile) anywhere in the child: skip that k (child body unknown).
- Fog in the child's window is simply not counted by the sure route. Fog, an unknown edge or any dragon on a ray: that slot misses.

## 3. Parent: the turn

If `find_tail` returns T: `actions::split(ct, T.k)`, result string `"attack-tail"`, DEBUG
`ATTACK tail <now> <k> <E id> <x>,<y> <ray mask> <sure 0/1>`, and just before it (DEBUG only, nothing computed
otherwise) `TAIL preempt <now> <fa> <ft> <hi>`: fa = 1 if `find_attack` would have fired this turn, ft = same for
`find_trade`, hi = 1 if E's id > our id (E moves before the child). The parent's own safety on the split turn is not checked
(it stands still, as on every split today).

## 4. The order word (extends TASK, `communication`)

TASK payload (child-task §1) gains, after `mask 3, has 1, x 6, y 6`:

| field | bits |
|---|---|
| `atk` (attack order present) | 1 |
| `ax`, `ay` (E's head at plan time) | 6, 6 |
| `aid` (E's id, as DISTRESS ids) | 16 |

16 + 29 = 45 of 54 payload bits. `atk = 0` sends ax = ay = aid = 0.

Sending (child-task §3c, main.cpp): on the split turn the TASK word goes on every slot in `ray_hits_child`. When this
turn's split came from `find_tail`, the word carries `atk = 1` and T's fields. Sure-only (mask 0): nothing is sent
(child-task's behaviour for a miss), the child acts on its own.

## 5. Child: first turn only

The heard TASK word with `atk = 1` is stored for this turn (`childtask` state, first turn of the process only, as the
rest of TASK). In `normal_turn`, after the child's own `kill_queen` and before its own tail attack:

- Find E by `aid` among this turn's enemy heads (wherever it is now, not only at ax, ay).
- If found and `sprint_attack_viable(m, tiles, head, E's head, now)` gives a sprint: sprint it. **No** length, ally,
  payoff or lone-enemy gates. Result `"attack-tail-order"`, DEBUG `TAIL order <now> <aid> hit-try`.
- Else: DEBUG `TAIL order <now> <aid> lost|unreachable`, and the normal turn goes on (its own attacks included).
- The order is never carried to a later turn.

Edge: the child is the queen? Never (the queen is never a child). `atk = 1` with `has = 0` is valid (no explore
target).

## 6. Hyperparameters

`hp::TAIL_ATTACK = true`. No other knobs (k range and gates are fixed above).

## 7. Tests (`pt_*`, run_tests.sh is the gate)

- `find_tail`: smallest k wins over a larger one; within a k the longer E first; the parent-tile block (a sprint
  through the parent is rejected); payoff rejects a k about 3x b; `may_split` false skips; L < 4 nothing.
- Routes: straight cut with clear line = ray; bent cut with the child window in view and E's visible segments > k =
  sure; bent cut with unseen window tiles = still sure when E's seen tiles > k (only the parent's head box seen); segments == k = not sure.
- Length-2 child: adjacent E accepted, E two steps away rejected.
- Word: TASK round trip with atk 0 / 1, aid up to 16 bits, unchanged child-task fields.
- Child: E moved one tile and reachable = attacks; E not in view = normal turn; order on turn 2 ignored.

## 8. Game check and measurement

- DEBUG arena games on arena/ladder maps: count `ATTACK tail` (ray / sure), `TAIL order` outcomes, and whether E died
  that round, and the `TAIL preempt` lines split by hi (what the split took the place of, and how often E moves
  before the child). Sandboxed cpucheck: no timeouts or hidden restarts on tail-attack turns.
- Judge on ladder replays (not local): tail attacks per game, E killed rate, k spent vs b killed, drops eaten by us.

## Behaviour and edge cases (summary)

- A normal dragon of length >= 4 that sees an enemy head checks splits k = 2..L-2, smallest first, longest enemy
  first within a k. It splits when the child can reach the head without crossing the parent, the trade gains lead if
  we eat the drops, and either a sure sonar ray reaches the child or the child surely sees the enemy as longer than
  itself.
- It runs right after `kill_queen`, before the whole-body attacks.
- The child obeys the order on its first turn by enemy id, re-aiming if the enemy moved; if it can't reach, it plays
  normally. Without an order it relies on its own `find_attack`.
- Enemies with a higher id than the parent move before the child: plans can go stale; a stale tail split leaves a
  normal small child.
- The parent stands still on the split turn and nothing checks its safety.
- The queen never tail-attacks; the queen's last slot is never used for it.
