# Spec: targeted distress (one ally, one square) and the queen's three room tiers

Date: 2026-10-07
Branch: `feat/queen-tiers-distress`
Builds on: `2026-10-07-queen-room-allies.md` (v39). Tier 2 below is that change's rule.

## What the user said (verbatim)

> The queen distress signal would also contain information about which square is blocking its way. Then the bot
> would decide if it can move out of there.
>
> For example if it was at stale, it can just simply take one move and it will be out of the way. If it can sprint
> twice then it will move out of the way. Note that it should only use the free sprint steps and not the extra
> sprint steps. If it can't do that it will suicide but the end result should be that the square that the queen
> conveyed should be empty.
>
> You should also consider if it moves and eats a pearl. That should also be taken into consideration.
>
> If you are not sure about your body state, like some children do not know their entire body, then just die.

Answers in chat: "Prefer safe, else any" (the escape path), "No, avoid her sides" (the escape path), and on the
encoding:

> Okay instead of sending three allies today, choose one ally randomly. Send the sonar only for that ally and then
> you will also have space to send the coordinate.
>
> Another change that I will be including in this branch is that the queen should first run a normal check
> considering the friendly bots as walls, but then run a secondary check before confirming, considering them not as
> walls. If that fails than we run a second confirmatory check . In the second confirmatory check what we will do is
> also consider our body as a wall. Then we also have a third confirmatory check in which we consider our bot not as
> a wall but as free space.
>
> So we have a 3 tier priority check where the other only fires if the previous one fails

> 2 a)

> I meant that: Tier 1 is allies walled;self body also walled Tier 2 is allies open self body walled Tier 3 is allies
> open self body open
> - Tier 1: ally is considered wall and itself is also considered wall.
> - Tier 2: ally is considered open and itself is considered wall.
> - Tier 3: both are open.

> Ask me about how each of queens step is planning to use it nd ill decide

Per-step answers (first round): own body "wall" = today's rule; defense: room slot = tier rank; routes: budget per tier; pearls:
"Veto only at tier 3 and only for queen"; explore: blacklist only at tier 3; idle: tier beats spare; fallback: tiers,
then most room at tier 3; least risky: leave it.

On the written spec (this revision applies it):

> Go ahead and implant and dont apply tiers on explore it must pass tier 1 so that the early death nd not needed
> exploration dont happen.. also dont apply it in pearl finding and route finding work on tier 1 blacklist and js
> tier 1 handling only

Revision 3:

> One change idw any change in defense asw so this is only used in fallback

## Part A: targeted distress

### A1. The word (communication.cpp/.hpp)

`encode_distress(int id, int qx, int qy, int side)` replaces the 3-id word. Layout, from the top: type 4 (4 bits),
id (16), queen head x (6), y (6), side (2: 0 N, 1 E, 2 S, 3 W, in `m.nbr` order), then the usual checksum. That's 34
content bits. `DistressMsg` becomes `{int id; int qx, qy, side;}`. The square is the queen head's neighbour on
`side`, which the receiver gets from its own `m.nbr`, so portals and wrap are handled. `MAX_DISTRESS` goes.

### A2. The queen picks one ally (intel.cpp `call_distress`)

The candidates are the head's neighbours, in direction order N, E, S, W, that hold an ally (`occ != 0`,
`last_seen == now`, our team, not her). That's the same test as today, but per side rather than per id. With n
candidates, she names candidate `now % n`, so the choice is random-looking but reproducible in re-plays. The
`distress` member becomes an optional `(id, side)` plus her head. The triggers are unchanged: boxed with no legal
step (queen_turn.cpp), and early distress after her move (`_early_distress`). `Intel::send` sends the word with
`send_all`, so all 4 directions carry the same word, as today.

### A3. The named ally clears the square (intel.cpp receive, normal_turn.cpp)

On hearing a distress word whose id is ours (and we are not the queen), intel stores the order `(qx, qy, side)`.
This replaces `doomed`. At the top of `normal_turn::execute_turn`, where `doomed` is handled today:

1. **Unsure body:** no predicted body, or any -1 tile in it → no action (we die), result `"distress-die"`, as today.
2. Square s = the queen head's `side` neighbour. **s is not one of our tiles** → ignore the order and play a normal
   turn.
3. **Escape search.** L = our length at turn start, f = max(1, ceil(L/4)) (free sprint steps, as in
   `attacking::hit_length`). Paths come from a BFS from our head up to f steps:
   - **Movement:** our own body frees as we move (VirtualBody). A dragon seen this round blocks. Kelp and unknown
     portal exits block.
   - **Forbidden tiles:** the queen's head and every neighbour of it (her sides, s included). Our current head may
     itself be on a side; only entering another side is forbidden.
   - **Pearls:** every step is walked with growth. A step's tile must not be in the body as it stands before the
     step (tail included, the rule `hit_length` uses). After the step, the body is
     `safety::body_after(m, body, path_so_far, now)`, so each probable pearl eaten keeps the tail where it is.
   - **A freeing path:** s is not in the body after the whole path.
4. **Pick:**
   - First, freeing paths whose end passes the E1 enemy check (`checks::checks` with `Spec{E1}`), shortest first,
     then BFS order.
   - If none passes, freeing paths that fail it, in the same order.
   - Move along the pick (`actions::move` for 1 step, `actions::moves` for a sprint). Result `"distress-clear"`.
5. **No freeing path** → no action (we die), result `"distress-die"`.

DEBUG: `DISTRESS clear <round> <steps> <safe 0/1>` or `DISTRESS die <round> <reason: unsure|no-path>`.

### A4. Edge cases

- **s is our head, or near it:** f < L, so a head tile never frees → no-path → die.
- **s is our tail:** one step, with no pearl, clears it, unless that step is blocked or forbidden.
- **A pearl on the path:** it keeps the tail in place, so a longer path may be needed. The BFS covers up to f steps.
- **Turn order:** the queen moves first in a round (id 0 or 1), so the ally acts later in the same round and s is
  empty by her next turn.
- **Other allies who hear the word:** they ignore it (wrong id).
- **A queen named in a distress:** she ignores it (`is_queen`, as today).

## Part B: the queen's three room tiers

### B1. Tiers

| tier | allies (dragons of ours seen this round) | her own body |
|---|---|---|
| 1 | wall | today's rule: frees as she moves, tail-chasing (trail) counts as room |
| 2 | open | today's rule |
| 3 | open | open: every own tile is free from step 1, no trail rule |

Tier 1 is v38's queen check, tier 2 is v39's. A tier pass applies the site's existing level rule (R1/R2/R3 fog
handling unchanged) to that tier's search. Tiers are queen only. Normal dragons are unchanged everywhere.

Tier 3 is not a superset of tier 2. With trail off, a short queen in a small loop can pass tier 2 by tail-chasing and
fail tier 3 because she has too few tiles. The ladder only reaches tier 3 after tier 2 has failed, so this doesn't
matter there.

### B2. Mechanism

- `checks::Spec` gets `int tier = 0`. `checks::checks` passes it to the room search.
- `_safety`, `_raw`, `safe_check` and `trap_class` get a trailing `int tier = 0`.
- `_raw`, for `&pol == &policy::QUEEN`:
  - tier 0 or 1 → allies wall, own frees (v38's rule; the queen's default, so every room check that passes no
    tier, routes, pearls and explore among them, is tier 1)
  - tier 2 → allies open, own frees (v39's rule)
  - tier 3 → allies open, own open
  - Other policies ignore the tier.
- `_room_search(..., portals, allies_open, own_open = false)`. With own_open it searches with a copy of the
  VirtualBody whose `seg` is cleared and whose `length` is kept, since `need` reads it.
- `SafetyKey` gets `bool own_open`, in `==` and the hash.
- `escape_check`, `split_trapped` and `_least_risky` (NORMAL policy) don't change.

### B3. Each step of the queen's turn (only when `&pol == &policy::QUEEN`)

"Try tiers 1, 2, 3" means: run the step's own candidate loop with every room check at tier 1. If the step found
nothing, run it again at tier 2, then at tier 3. Tier-independent work (BFS, candidate lists, sorting, route
permutations, route walks) is computed once and reused.

1. **defense::choose:** the key becomes `(flagged, rank, rank <= 3 ? 0 : -reached, -dist, len(path), order)`.
   - rank = the first t in 1..3 with `trap_class(..., R3, tier t)` == ROOM.
   - Otherwise rank is 4 for fog at tier 3 and 5 for DEAD_END at tier 3; `reached` comes from tier 3.
   - The returned code and reached are the winning end's tier-3 values when rank > 3. The DEBUG trap line adds the
     rank.
2. **split (round < 75):** unchanged (the child's room).
3. **routes::plan, pearls (nearest and remembered), explore_dir: tier 1 only, no ladder.** No code change: they
   pass no tier, so they get the queen's default (tier 1). Their vetoes and the dead-end blacklist are written on
   tier-1 failures, as in v38. This reverts v39's allies-open rule for these steps.
4. (removed)
5. (removed)
6. **_idle:** tier 1: the first ROOM dir that is not an unspawned-pearl tile, else the spare (a pearl-tile ROOM dir).
   Then the same at tier 2, then at tier 3. A tier-1 spare beats a tier-2 normal dir.
7. **fallback `_pick`:**
   - The first ROOM dir at tier 1, else at tier 2, else at tier 3. R2's fog rule applies at each tier, as today.
   - If none, the DEAD_END dir with the most tiles counted at tier 3.
   - `_decide`'s SPLIT branch fires only after all three tiers fail.
8. **_least_risky, trapped / trapped_split, early distress:** unchanged.
9. **`movement::plan_turn`:** no loop of its own. It checks with the spec it is given, so the caller's tier.

### B4. Edge cases

- **The queen in open space** passes tier 1 at the first candidate, so behaviour and CPU match v38.
- **The queen among our own dragons:** routes, pearls and explore see allies as walls (tier 1), as in v38. Only
  defense (hiding tiles), idle and fallback can use tier 2 or 3, so allies count as room only once those steps are
  reached.
- **A coiled queen** with little free space: tiers 1 and 2 pass through the trail rule as today. Tier 3 is reached
  only when the trail doesn't help, and there her own tiles count toward `need = max(40, L+10)`.
- **CPU:** extra searches happen only when tier 1 fails. Worst case is about 3x the queen's room-search share; her
  max is ~40M of 100M today. Check with `lab/cpucheck/run.py` before shipping.
- **Vetoes and blacklists** follow tier 1 (v38): written more often than in v39, which had allies open.

## Tests (run_tests.sh is the gate)

- **Distress:**
  - Encode/decode round trip.
  - `call_distress` picks candidate `now % n` in N, E, S, W order.
  - Ally: tail square → 1-step clear; a square 2 from the tail with f >= 2 → 2-step sprint; a pearl on the path
    needs one more step; head square → die; a -1 tile → die; a square not ours → normal turn; a path through a
    queen side is refused; a longer safe path beats a shorter unsafe one; with no safe path, the shortest unsafe one
    is taken.
- **Tiers:**
  - `_raw` per tier on an ally-plugged pocket: tier 1 DEAD_END, tier 2 ROOM.
  - A coil where only tier 3 passes.
  - Cache keys keep the tiers apart.
  - The defense key ranks by tier.
  - The queen's default (no tier) equals tier 1: an ally-plugged pocket is DEAD_END (the v39 tests flip).
  - Idle: a spare beats a tier-2 dir.
  - Fallback tier ladder.
- The existing tests listed by the inventory (defense cache seeding, queen counts, RERANK and blacklist logs) follow
  the new behaviour.

## Revision 3 (2026-10-07): tiers only in fallback

The tier ladder is used only by fallback's `_pick`. defense::choose and `_idle` go back to one room check at the
queen's default (tier 1: allies wall, own body frees: v38's rule). B3 items 1 (defense) and 6 (_idle) no longer apply.

Known behaviour of tier 3, found during implementation: "own body open" also opens the tile her head stands on, so
after a step the search can run back through her own head and tail to wherever she came from. With open space behind
her, almost every legal step is ROOM at tier 3, so fallback's tier-3 pick is close to "the first legal direction"
whenever tiers 1 and 2 fail.

## Revision 4 (2026-10-07): no tier 3

The user's answer, verbatim, to "(c) drop tier 3: go straight from tier 2 to the most-room pick": "C)"

Tier 3 is removed: no own_open in `_room_search` or `SafetyKey`; a tier >= 3 room check is tier 2 (allies open, own
body frees). Fallback's `_pick` for the queen = the first ROOM dir at tier 1, else tier 2's whole pick (its first ROOM
dir, else its first fog dir, else the DEAD_END dir with the most tiles counted at tier 2). B1's tier 3, B2's
own_open, B3.7's tier-3 step and the tier-3 test cases no longer apply.
