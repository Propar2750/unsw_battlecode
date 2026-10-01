# Queen strategy (botv5)

Date: 2026-10-01
Status: strategy only, not implemented.

## What the user said (verbatim)

> in my strategy make a strategy doc for how to deal with queen. queen will not take any decisions in which the answer is unsure, like if u r not sure u will get trapped, the decision is not taken, and self traps which were treated lightly wont be treated lightly, since the priority is not dying. it should never die . sometimes it happens that snakes coils into itself - how to avoid that? i am thinking of having a QUEEN tag in the functions to prohibit dangerous behavior or any behavior in which the strat is splitting.. also queen would have a special fallback behavior, it would split its last two if it is not able to find any valid action and ig we hope that it would be able to find it next turn. just a strategy doc for now no changes

## Why the queen matters

- **Who the queens are:** dragons 0 and 1, one per team. Our queen is whichever of them is ours: `ct.get_id() <= 1` on our team. Ids never change, and split children always get new ids of 2 or higher, so a child is never a queen.
- **The first tiebreak at round 500 is the longer queen.** A dead queen counts as length 0. So a team whose queen dies loses to any team whose queen lives, however long its other dragons are.
- **Priority order for the queen:** first, never die. Second, grow. Every rule below trades length or tempo for safety.

## Principles

1. **Never die.** No action that can kill the queen this turn or soon after is taken on purpose.
2. **Unsure means no.** If a check can't confirm that a move is safe, the queen treats it as unsafe. That includes a room search that runs into unseen tiles, an enemy whose length is unknown, and a portal whose exit we haven't seen. The other dragons accept "probably fine"; the queen doesn't.
3. **Self-traps are hard failures.** Moves that botv4 allowed while backing off one step at a time (an `UNKNOWN_NO_PATH` verdict, meaning the room search hit unseen tiles) are refused for the queen.
4. **The queen doesn't split by choice.** The only split is its trapped fallback, below.

## The QUEEN tag

Compute one flag at startup, `QUEEN = ct.get_id() <= 1`. Ids never change, so it never needs updating. Every function that can do something dangerous checks it.

| Behaviour | Non-queen dragon | Queen |
|---|---|---|
| Splitting (`splitting.md` rules 1–3, eat-first) | as the strategy says | **never**, except the trapped fallback |
| Sprint attack / trade into an enemy head | allowed when it pays | **never** |
| `movement.last_resort`: move into an adjacent enemy head when trapped | trade | **never**; use the queen fallback instead |
| Pocket routes with a planned split-out (botv4 `routes.py`) | allowed | **never** (the plan ends in a split) |
| Endgame "merge" suicide next to a longer ally (botv3) | allowed | **never** |
| Room check verdict `UNKNOWN_NO_PATH` | walk in one step at a time | **refused** |
| Unseen tiles in a room search (botv4 `ESCAPE_FOG_TILES`) | count as room after 8 tiles | **don't count as room** |
| Portal with an unseen exit | allowed (not fatal by itself) | **not crossed** |
| Enemy heads to fear (`safety.enemy_check`) | only ones that see us as longer than themselves | **every enemy head that can reach the tile this turn**: trading a cheap dragon for our queen wins them the game |
| Pearls | nearest with room | only pearls whose full path passes the strict checks above |

How the tag reaches the functions (open question 1): either a `queen` argument on each function, or one shared module value set in `main.py` at startup.

## Not coiling into itself

**How it happens:** a dragon chasing pearls in a small area turns the same way again and again. It spirals inward until every exit is its own body, and its body leaves the exit tiles too late.

**The queen's rule:** after the move it is about to make (including a sprint or an eat), there must be a **confirmed escape**. Either of these counts:
- **Room:** the strict room search from the new head reaches at least `QUEEN_ROOM_TILES` tiles. It counts tiles freed by our own tail over time (as `pathfinding.can_enter` does), and doesn't count unseen tiles.
- **Tail chase:** a path exists from the new head to a tile our tail will have left by the time the head arrives. If the head can always follow its own tail, the dragon can never trap itself; other dragons and pearls aside, it can loop forever.

Edge cases:
- **Eating stops the tail for one turn.** A tail chase that is exactly as long as the timing allows fails right after eating. Require one step of slack after any eat.
- **A sprint is several separate moves.** Each step is checked against the body as the previous step left it (`execution-order.md`), so the check walks the steps in order.
- **Unknown body tiles** (`body.tiles` has `-1` entries, for example on the first turn) are treated as blocked for the queen, not as free.
- **Other dragons can close an escape the check thought was open.** The room search only counts other dragons' segments seen this round; the queen's margin (`QUEEN_ROOM_TILES` above the minimum) is there for this.

## Threats from other dragons

- **Only the queen's head is at risk.** A dragon that moves into the queen's body dies alone; one that moves into the queen's head kills both. So the danger tiles are the ones an enemy head can reach this turn, including with free sprint steps (`ceil(L/4)` since unswbc 1.2.3).
- **Turn order:** dragon 0 moves first in every round, and dragon 1 second.
  - Our queen as dragon 0 (team A): every other dragon moves after it, so any tile an enemy head can reach is a threat.
  - Our queen as dragon 1 (team B): the enemy queen has already moved this round, but all the other enemies move after us.
- **Unknown enemy length:** if we don't know how far an enemy can sprint, assume the furthest reach (`SPRINT_ATTACK_MAX_STEPS`). Unsure means no.
- **Our own teammates** can kill the queen too, by moving into its head. Non-queen dragons should never step onto a tile next to the queen's head, which they can tell by its id (0 or 1) in view. See open question 4.

## Queen fallback (no valid action)

The queen is in trouble when no move passes its checks. In order:

1. **A move that passes every queen check.** This is the normal case.
2. **Split off the last two.** If `L >= 4` and `ct.can_split(2)`, split 2 tail segments off as a new dragon. The queen keeps `L - 2` and doesn't move this turn; it hopes to find a valid move next turn.
   - What this frees: the child (old tail plus the segment before it) moves later this round, which frees the tile next to the queen's new tail. Next turn, the queen's own tail also moves as it walks.
   - The queen's head stays put this turn, so it is still exposed to any enemy head that can reach it.
   - Repeated every turn the queen stays stuck, it shrinks 2 per turn, down to length 2 or 3.
3. **No split possible** (`L <= 3`, or the team already has 64 dragons): take the least risky legal move. That is a move that doesn't die this step (no kelp, own body, or other body), preferring tiles no enemy head can reach, then the largest room. This is a proposal; see open question 2.
4. **No legal move at all:** send nothing. The queen dies alone, and never trades its head into an enemy's or a teammate's.

`splitting.md` rule 0 ("queen never splits") has exactly one exception: step 2 here.

## CPU

On the judge, a turn that runs out of points delivers nothing, and the dragon dies. Stricter checks cost more points, so the queen's checks need a hard budget, as all botv4 safety searches do.

Locally the engine silently restarts such a process instead. The fresh process loses its map and body memory, so the queen falls back to the "unsure" rules for a while.

## Hyperparameters

| Name | Default | Meaning |
|---|---|---|
| `QUEEN_ROOM_TILES` | (to choose; above botv4's `ROOM_TILES` = 50) | Tiles the queen's strict room search must reach |
| `QUEEN_FALLBACK_SPLIT` | 2 | Segments the queen splits off when trapped |

## Open questions

1. **Tag mechanism:** a `queen` argument on each function, or one shared value set at startup?
2. **Fallback step 3:** when the queen can't split, take the least risky legal move? Or is there a better order?
3. **How strict about unseen tiles?** The strict rule (unseen never counts as room) may leave the queen with no valid move in open but unexplored areas, and then it splits needlessly. Should there be a narrow exception?
4. **Should non-queen dragons actively protect the queen** (keep clear of its head, block enemies near it), or only avoid hitting it?
