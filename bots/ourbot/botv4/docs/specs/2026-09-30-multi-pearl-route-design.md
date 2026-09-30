# Multi-pearl routes, and trap pockets with a planned split-out

## What was asked (verbatim)

> i want to think about how i can implement the planning of a bot to take more than one pearl effeciently basically it shd plan a path through multiple pearls and the path should allow for more pearls to be taken

> u a It must keep the existing room checks, so it never walks into a trap. i am thinking of changing this that if the number of pearls it is able to get before it gets trapped is >=3 then it can still go ahead and do it and split and get out. A primarily

> 1. i agree alright , 2. will be generally true, lmk what exact behavior r u proposing , 3. dont worry about that . 4. this is a very important one need to think about it . and  A.

> you must measure and let me know when the escape check fails it should ideally never fail. like never means 0 % times. design it but if it ever fails in your testing i wanna know.
> Yeah A. basically a tag telling that it planned this this turn and is going for this . also since this will be replanned every turn there would js be a memory that it did this and it should handle recalculation everytime perfectly like imagine it ate a lot of pearls inside and now one pearl is left it should replan and the replan should make it eat that and then it would be split .  and ig this tag will get reset to 3 or 4 or 5 or how many pearls you pla n toe at and decrease 1 each turn if not reset and till non 0 u eat . so that u can get that last bite in and split as normal while the normal splitting doesnt happen

> alright approach 1. i need the debug outcomes. and no bugs and perfect behvaior. do it on a branch . And ask me if u need any other behavorial question.

Answers to the two questions asked afterwards:
- Trap route vs room route: **net value** (a trap route with k pearls counts as k − 2).
- Ranking routes: **pearls per step**; on a tie, more pearls.

What the numbered answers above refer to:
- "A primarily": the route order must never cut off the next pearl (rather than ending near more pearls).
- 1: the escape split must be legal (fewer than 64 dragons; k ≥ 3 makes both halves at least 2).
- 2: the child must have room to walk out. Its exact behaviour is below.
- 3: no stop rule against walking into the same pocket again (change 8's caution in `next_changes.md`).
- 4: the idle split before round 350 and routes. Answer A: the idle split waits only while in a pocket.
- The final "A": routes use only pearls within `PEARL_RADIUS` (5) steps, at most about 4 per route.
- "Approach 1": score routes on a distance estimate, then verify the best few with the real body.

This covers change 8 of `next_changes.md` ("Take a trapped pearl when it pays, then split out").

---

## Summary

Today `pearls.find_nearest_pearl` is greedy. It takes the nearest pearl whose end state has room,
and never looks past it. This change plans a **route**: an order of up to `ROUTE_MAX_PEARLS` pearls,
all within `PEARL_RADIUS` steps of the head. It takes the route's first step, and re-plans every
turn.

A route may also end in a certain trap (a **pocket**). This is allowed only when:
- it eats at least 3 pearls;
- the team is below the unit limit;
- the **escape check** passes: the tail half, split off after the last bite, can walk out.

Once in a pocket:
- a **pocket tag** keeps the dragon eating;
- the idle split is suppressed;
- after the last bite, it splits off all but 2 segments, so the tail half walks out.

---

## Behaviour

### 1. Candidates

- The existing head BFS (`pathfinding.bfs`, first steps flagged by `safety.enemy_check` left out,
  exactly as today) lists the probable pearl tiles within `PEARL_RADIUS` steps. A tile at distance t
  counts if `m.probable_pearl(idx, now + t − 1)`, as today.
- The nearest `ROUTE_CANDIDATES` of them (BFS order) are the candidates.

### 2. Enumerating and estimating routes (no searches)

- **Routes.** Every ordered sequence of 1 to `ROUTE_MAX_PEARLS` distinct candidates is a route.
- **Estimated steps.** BFS distance to the first pearl, plus the torus Manhattan distance between
  consecutive pearls (`pathfinding.torus_dist`).
  - This is exact in open water.
  - Kelp can make the real distance longer.
  - A portal can make it shorter.
- **Estimated score** = pearls ÷ estimated steps.
- Routes are sorted by estimated score, highest first. Ties go to more pearls, then BFS order of the
  first pearl.
- This part is plain arithmetic.

### 3. Checking a route (the real body, step by step)

Routes are walked in sorted order, at most `ROUTE_WALKS` per turn. At most `ROUTE_CHECKS` *distinct*
end states are room-checked; another ordering that ends in the same body re-uses the cached check for
free. A walk moves a simulated body along the route.

**Legs.**
- Leg 1 is the head BFS path to pearl 1.
- Leg i+1 is a BFS from pearl i to pearl i+1 that ignores our body, cached for the turn and capped
  at torus distance + `ROUTE_LEG_SLACK` steps and at `ROUTE_LEG_MAX_TILES` (40) tiles reached. If
  walking it hits our body, the leg is searched again round the body we'd have then (`VirtualBody`).
  If the leg that ignores our body doesn't exist, there is no retry: our body only blocks more.

> go ahead with A and B only.

  (CPU, 2026-09-30: on the heaviest turns, leg searches to pearls out of reach were ~80% of the
  turn; each searched every tile within the step cap, and was then repeated round our body.)
- A leg that can't be found rejects the route.

**Walking each step in round r** (step 1 is round `now`):
1. **Self-collision.** The head's new tile must not hold any segment of the simulated body,
   including the tail. The engine checks collisions before anything moves. If it does, the route
   is rejected.
2. **Eating.** If the tile has a probable pearl in round r, the dragon eats it and the tail stays;
   otherwise the tail moves on. This counts pearls we pass over that are not in the route; they
   add to k. A planned pearl eaten earlier on the way rejects the route (it duplicates a shorter
   one).
3. **Checks on steps.** Other dragons and kelp are handled by the leg BFS, as today: dragons seen
   this round block their tile.

**Result.** k = pearls eaten, steps = total steps, and the final body.

**End state.**
- Room check (`safety` room search) on the final body, the same rule as today.
- **ROOM**: a *room route*, score k ÷ steps.
- **NO_WAY_BACK** or **UNKNOWN_NO_PATH**: a *pocket route*, allowed only if all of these hold:
  - k ≥ 3 (k ≥ 1 once already in a pocket, see §5);
  - `ct.get_unit_count() < game.get_unit_limit()`;
  - the escape check (§4) passes.
  - Its score is (k − 2) ÷ (steps + 1): net of the 2 segments left behind, plus a turn for the split.
  - UNKNOWN_NO_PATH is treated as a pocket because it may be one. If the fog opens up, a later
    re-plan finds a room route and the tag clears (§5).
- Otherwise the route is rejected.

**Picking.**
- The best checked route by real score wins. Ties go to more pearls.
- Checking stops early when the next estimated score is below the best real score found.
- Early stop is a heuristic: a portal can make a real route shorter than its estimate.
- If no route passes:
  - outside a pocket, today's code runs unchanged: `find_nearest_pearl`'s single-pearl
    UNKNOWN_NO_PATH approach, then `find_remembered_pearl`, the explorer, then `fallback_dir`;
  - in a pocket, the planned split (§5).

### 4. The escape check

It models exactly what happens at the planned split: the turn after the last bite, the dragon splits
off all but 2 segments.

1. Take the final body F (tail first, length L').
   - The child is F[0 : L' − 2], reversed: its head is F[0], the old tail.
   - The parent keeps F[L' − 2 :], 2 tiles.
2. **Child's first turn.** Model what `fallback.first_turn_dir` will do:
   - the child faces away from the parent, from F[1] to F[0];
   - it tries heading, right, left, back;
   - it takes the first step that isn't kelp, its own body or the parent's 2 tiles (an unlinked
     portal counts as a step, and fails the check: it can't be followed).
3. **Room after that step.** The same room search as `safety` (ROOM_TILES tiles or the trail rule,
   seen edges only), starting from the child's body after the step, with the parent's 2 tiles
   always blocked.
4. **Pass** on ROOM, or on UNKNOWN_NO_PATH once the search has reached `ESCAPE_FOG_TILES` (8)
   tiles: the child walks out over tiles we have seen, and fog that far out is taken as a way on.

**Other dragons are ignored** everywhere in the check, teammates and enemies alike: they don't
block the first step, `enemy_check` isn't asked, and they aren't walls in the room search. The
split comes turns after the plan, and by then they have moved.

> teammates will generally move out which is why that is actually behavior that shdnt happen. and probably pop up later but their presence or no presence rn confirms less.

> case b the teammate is not even near its future head why does it block? it shdnt

(Measured before this change, in 16 games with no escape check: of the children this check would
pass, 13.6% failed; of those it rejects, which are geometry only, 63% failed. Dragons seen at plan
time vetoed 19% of all rejections, and teammates 2-4 tiles away did it by walling in the room search.)

**Fails if:**
- F[0] is unknown (−1);
- the child has no first step past kelp, its own body and the parent.

**Cost.** One room search, cached for the turn by final body. It only runs for routes that failed
the normal room check and have enough pearls, so most turns pay nothing.

**Not modelled.** Any other dragon, before or at the split. The real outcome is measured instead
(§7).

### 5. The pocket tag (per dragon, lives in the process)

- **`pocket_left`**: 0 outside a pocket.
  - Taking a pocket route sets it to that route's steps + 1: the turns until the last bite, plus
    the split turn.
  - A new process (spawn, or split child) starts at 0.
- **At the start of every turn:** `in_pocket = pocket_left > 0`, then `pocket_left −= 1` (never
  below 0). A turn that doesn't re-plan (attack, merge suicide) still counts down.
- **While `in_pocket`:**
  - The **idle split is skipped**.
  - Re-plan with the same routes, but a pocket route needs only k ≥ 1.
  - A **room route** wins if it scores higher, and clears the tag: we weren't really trapped.
  - A **pocket route** resets the tag to its steps + 1.
  - Any pocket route that passes beats splitting now: eating then splitting leaves the child
    k segments longer than splitting straight away. So the dragon takes the last bite, as asked,
    even though its score, (1 − 2) ÷ 2, is negative.
  - **No route passes** → the **planned split**: split off length − 2 segments if
    `ct.can_split` allows, and set the tag to 0.
  - **The split is illegal** (unit limit reached meanwhile) → logged as an escape failure. The turn
    falls through to the normal flow (explorer, fallback, and the TRAPPED split when no step is left).

**Worked example.** Length 2 enters a pocket with 3 pearls, 1 step apart.
- Turn T: route steps 3, tag 4.
- T+1, T+2: eat pearls 2 and 3; the re-plans reset the tag to 3, then 2.
- T+3: nothing left, planned split. The child is length 3 and walks out; the parent, length 2,
  stays in the pocket.

### 6. `main.execute_turn` order (changes only)

The merge-suicide check, attack and a fresh child's first turn stay first, unchanged.

In the planning branch:
1. If `in_pocket`: route plan (§5). A route → step; none → planned split. The merge walk and idle
   split don't run this turn.
2. Otherwise the merge walk, then the idle split, as today.
3. Then the route plan (§3) replaces the `find_nearest_pearl` call.
   - A pocket route sets the tag.
   - No route → `find_nearest_pearl` (only its UNKNOWN single-pearl approach can still answer; its
     ROOM checks are cache hits), then `find_remembered_pearl`, the explorer, `fallback_dir`, as
     today.

### 7. Edge cases

- **Body.** Head unknown or no body: no route. A −1 inside the body never matches a tile (it can't
  collide); a −1 at F[0] fails the escape check.
- **Idle split before 350.** It runs before the plan, so a dragon of length ≥ 4 still splits first.
  Pocket routes therefore start from length 2–3 before round 350. Outside a pocket, the idle split
  still fires mid-route, and the parent carries on along the route next turn.
- **Spawn tiles.** A pearl is expected at exactly the round the route arrives. A spawn that fails
  (tile occupied) makes the body one shorter than modelled. That only frees tiles earlier, so the
  checks stay safe.
- **Other dragons move.** Only this round's sightings block, as everywhere else. Re-planning every
  turn corrects for movement.
- **A teammate blocks the pocket exit mid-pocket.** The escape check fails for every remaining
  route, so the dragon splits early with fewer pearls, and the escape failure is logged.
- **The 2-segment parent** is not forced to die. It keeps playing, from a fresh plan, with its tag
  at 0.

### 8. Hyperparameters (new, `hyperparameters.py`)

| Name | Start value | Meaning |
|---|---|---|
| `ROUTES` | True | the route planner on; False = today's greedy search |
| `ROUTE_MAX_PEARLS` | 4 | pearls per route at most |
| `ROUTE_CANDIDATES` | 5 | nearest pearls a route is built from |
| `ROUTE_CHECKS` | 4 | distinct end states room-checked per turn |
| `ROUTE_WALKS` | 12 | routes walked with the simulated body per turn |
| `ROUTE_LEG_SLACK` | 4 | extra steps a leg BFS may take over its estimate |
| `ROUTE_LEG_MAX_TILES` | 40 | tiles a leg search may reach before it gives up |
| `POCKET_MIN_PEARLS` | 3 | pearls a pocket route needs, outside a pocket |
| `ESCAPE_FOG_TILES` | 8 | tiles an escape room search must reach before fog counts as room |

---

## Where

- **New `routes.py`**: candidates, enumeration, the body walk, scoring and picking. Returns a
  `Route` (first_dir, kind, k, steps, final body) or None.
- **`safety.py`**: `escape_check`. The room search inside `_safety` is shared, not copied. Parent
  tiles are blocked by giving them a large negative segment index in the `VirtualBody`, so the hot
  BFS loop is untouched.
- **`main.py`**: the pocket tag, the planned split, the idle split skip, and calling routes.
- **`pearls.py`**: unchanged.

## CPU

- **Enumeration.** 5 candidates, up to 4 pearls gives 205 routes of arithmetic, about 1–2M.
- **Checks.** A check costs up to two short leg BFSs plus one room search, and one escape search for
  pocket routes: roughly 5–12M. `ROUTE_CHECKS` = 4 and `ROUTE_WALKS` = 12 cap the added cost at about 30M on the worst turn.
- **Target** (cpucheck, sandboxed, DEBUG off, ladder maps):
  - warm-turn p99 no more than 10M above main's;
  - no turn over 90M;
  - 0 hidden restarts.
- If the target isn't met, lower `ROUTE_WALKS`, `ROUTE_CHECKS` or `ROUTE_CANDIDATES`, and say so.

## Debug outcomes (DEBUG on, all counted and reported)

**Log lines:**
- `ROUTE kind k steps score checks`: every turn a route with k ≥ 2, or a pocket route, is taken.
- `ESCAPE fail plan`: a pocket route with enough pearls, rejected only by the escape check.
- `ESCAPE fail pocket`: in a pocket, pearls were reachable but every route failed the escape check,
  so the dragon split early.
- `POCKET split eaten=N`: the planned split, with pearls eaten since entering.
- `POCKET split blocked`: the planned split was illegal.

**Real outcome.** From the replays: for every planned split, did the child die, or TRAPPED-split,
within 5 rounds of its birth?

**Target: 0 escape failures of each kind.** Every failure is reported with its replay and round,
whatever the count.

**Also reported:**
- routes by kind and k;
- pearls eaten per dragon-round vs main;
- the arena result vs main botv4 and gptbot on the ladder maps (3 games at a time, see RAM limit).

## Tests

**Unit tests** (`tests/test_routes.py`, `tests/test_safety.py`, `tests/test_main.py`):
- **Enumeration:** order and estimates.
- **The body walk:**
  - the tail stays on each eat;
  - a pearl passed over is counted;
  - a spawn tile is eaten only if due by arrival;
  - self-collision after growth rejects the route.
- **Scoring:**
  - net pocket score vs room score;
  - the tie-break;
  - early stop.
- **Escape check:**
  - the parent's tiles are blocked;
  - the child's first step follows first_turn_dir's order;
  - a −1 child head fails;
  - no legal step fails.
- **Pocket tag:**
  - the tag is set on entry;
  - re-plans reset it;
  - the last-bite-then-split sequence (the worked example);
  - the idle split is skipped in a pocket;
  - a room route clears the tag;
  - a blocked split falls through.
- **`ROUTES = False`:** gives today's moves exactly.

**Regression.** The #1171 pocket (`replays/ladder/1/M608645.replay`, round 415): the dragon now
takes the pocket's 4 pearls and splits out.

## Out of scope

- A dynamic split window (#6).
- Change 1's rejected-tile memory. This change removes #1171's cause only when the pocket passes.
- Teammate-aware pearl sharing (change 7).
- Routes that end near spawn tiles about to refill.
