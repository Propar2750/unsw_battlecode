# Queen strategy (botv5)

Date: 2026-10-01 (updated the same day with the six follow-ups below; implemented 2026-10-02, see [../specs/2026-10-02-queen.md](../specs/2026-10-02-queen.md))
Status: strategy only, not implemented.

## What the user said (verbatim)

> in my strategy make a strategy doc for how to deal with queen. queen will not take any decisions in which the answer is unsure, like if u r not sure u will get trapped, the decision is not taken, and self traps which were treated lightly wont be treated lightly, since the priority is not dying. it should never die . sometimes it happens that snakes coils into itself - how to avoid that? i am thinking of having a QUEEN tag in the functions to prohibit dangerous behavior or any behavior in which the strat is splitting.. also queen would have a special fallback behavior, it would split its last two if it is not able to find any valid action and ig we hope that it would be able to find it next turn. just a strategy doc for now no changes

Follow-up (verbatim):

> a queen takes an enemy with a length as 2+ it assumes the + to be some 3-4 and then does all its call
> 1. what do u think would be a good engineering or system design decision. 2. yeah but what does it exactly mean ?
> 3. like it shdnt count unseen tiles as room but it can still go near thmem right nd explore till it knows it can curl up and find a way back
> 4. will decide that later how the other bots should treat the queen .

Second follow-up (verbatim):

> 2. okay we will use that and debug how much times do we actually take this least risky legal move. and 1. how exactly would it work can u elaborate ?

Third follow-up (verbatim):

> add 4 to the minimum is right and policy object looks right

Fourth follow-up (verbatim), on the main loop:

> also im thinking that for the queen in the main loop for queen it should js be different since the entire code would be different based on if normal a code will run if queen another code will run since the priorities of enemy check attack and all will be different?

> works

Fifth follow-up (verbatim):

> yeah those are all valid cases that should matter. and yes queen also uses free steps like other dragons note this down . we will be creating a defense.py for the queen so in that also we will use sprint defense

Sixth follow-up (verbatim), on the queen's enemy check:

> in enemy check for the queen we shd also implement that the opp doesnt think about viability while attacking our queen .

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
| Unseen tiles in a room search (botv4 `ESCAPE_FOG_TILES`) | count as room after 8 tiles | **count as room only after `QUEEN_FOG_TILES` (25) known tiles** (decided while implementing: with no fog counted at all, the queen split on every turn at the start) |
| Portal with an unseen exit | allowed (not fatal by itself) | **not crossed** |
| Enemy of unsure length (`enemy_length` says "at least `n`", shown as `n+`) | treated as length `n` | treated as length `n + QUEEN_UNSURE_EXTRA` (2) |
| Enemy heads to fear (`safety.enemy_check`) | only ones that see us as longer than themselves | **every enemy head that can physically reach the tile this turn, whether or not the attack is worth it to them**: trading a cheap dragon for our queen wins them the game |
| Pearls | nearest with room | only pearls whose full path passes the strict checks above |

### How the tag reaches the functions (agreed)

Use one **policy object**, not `if queen:` checks scattered through the code. A policy is a small, frozen record of every setting that differs between the queen and the other dragons.

**1. Where it lives: a new `policy.py`.**

```python
from typing import NamedTuple          # helper.py already imports typing: no extra startup cost
import hyperparameters as hp


class Policy(NamedTuple):
    name: str                          # "QUEEN" / "NORMAL", for logs
    may_split: bool                    # splitting.md rules 1-3 and eat-first
    may_trade: bool                    # sprint attacks, last_resort into an enemy head, endgame merge
    room_tiles: int                    # tiles a room search must reach to count as "room"
    unseen_counts_as_room: bool        # unseen tiles count as room (botv4 ESCAPE_FOG_TILES)
    allow_unknown_no_path: bool        # take UNKNOWN_NO_PATH steps one at a time
    cross_unknown_portals: bool        # step into a portal whose exit we haven't seen
    fear_all_enemy_heads: bool         # fear every enemy head that can physically reach, ignoring whether attacking is worth it to them
    unsure_enemy_extra: int            # added to an unsure enemy's minimum length ("n+")


NORMAL = Policy("NORMAL", True,  True,  hp.ROOM_TILES,       True,  True,  True,  False, 0)
QUEEN  = Policy("QUEEN",  False, False, hp.QUEEN_ROOM_TILES, False, False, False, True,  hp.QUEEN_UNSURE_EXTRA)
```

A `NamedTuple` is immutable, so no function can change the queen's settings by mistake. Reading a field is one cheap attribute lookup.

**2. Choosing it: once, in `main.py` at startup.**

```python
pol = policy.QUEEN if ct.get_id() <= 1 else policy.NORMAL
```

Ids 0 and 1 are the two queens, and the other one belongs to the enemy team. So a dragon of ours with id 0 or 1 is our queen.
- **A split child** is a new process with an id of 2 or higher, so it gets `NORMAL` automatically. The parent can't pass anything to it.
- **A restarted queen process** (after a CPU overrun) still has id 0 or 1, so it gets `QUEEN` again.

**3. Passing it down: explicitly, only to functions that make a risky choice.**

```python
d = pearls.find_nearest_pearl(m, head, now, body.tiles, pol=pol)
#   -> safety.safe_check(m, body_tiles, path, now, pol=pol)      reads pol.room_tiles, pol.unseen_counts_as_room
#   -> safety.enemy_check(m, idx, now, body_tiles, pol=pol)      reads pol.fear_all_enemy_heads, pol.unsure_enemy_extra
movement.step(ct, m, head, d, now, pol=pol)                      # why_not reads pol.cross_unknown_portals;
                                                                 # last_resort returns -1 if not pol.may_trade
if pol.may_split and splitting.should_split(...):                # queen never enters the split rules
```

- **Which functions take it:** those that decide something risky: `safety.*`, `pearls.*`, `movement.step` / `why_not` / `last_resort`, the split rules, and future attack, route and merge code.
- **Which don't:** plain helpers (`Map`, `SelfBody`, `pathfinding.bfs` / `astar`). They describe the board and don't decide anything. `pathfinding` already refuses unknown portals for everyone, so `cross_unknown_portals` only matters in `movement.why_not`, which allows them for non-queens.
- **The argument is keyword-only and has no default** in the risky functions (`def safe_check(m, body_tiles, path, now, *, pol)`). If a call site forgets it, Python raises an error the first time it runs, in a test or a local game. It can't silently run the queen with `NORMAL` settings.

**4. Inside a function: read the fields once.**

```python
def safe_check(m, body_tiles, path, now, *, pol):
    need, fog_ok = pol.room_tiles, pol.unseen_counts_as_room   # read once, outside the hot loop
    ...
    if code == UNKNOWN_NO_PATH and not pol.allow_unknown_no_path:
        return NO_WAY_BACK
```

The function body is the same for both dragons; only the numbers and switches differ. A new queen rule is then one new field and one place that reads it.

**5. Logging and tests.**
- Debug log lines include `pol.name`, so a replay shows which rules a dragon played by.
- Tests call each risky function with both `NORMAL` and `QUEEN` and check that the answers differ only where the table above says they should. One test also checks that the two instances differ in exactly the table's rows, so the doc and the code can't drift apart.

**Why this design over a `queen: bool` argument:**
- Every queen rule is listed side by side in one place, matching the table above.
- A function never needs to know *why* the numbers differ, only to read them.
- Adding a third mode later (for example a stricter policy for the last 50 rounds) is just another instance, not another branch in every function.

A `queen: bool` argument plus `QUEEN_*` constants also works, but every function would grow its own `if queen` branches, and the table above already has more than ten rows.

## Main loop (agreed)

The queen and the other dragons differ in two ways, and each gets its own tool:

| Kind of difference | Example | Tool |
|---|---|---|
| **Different order and priorities** | Normal: split → attack → pearl → explore → fallback. Queen: confirmed-safe pearl → safe explore → split-2 fallback → least risky move, with no attack step. | **Separate turn functions** |
| **Same step, different strictness** | room tiles needed, whether unseen tiles count, which enemies to fear | **Policy object** (above) |

```python
# main.py: the loop is shared, only the decision step is chosen
pol = policy.QUEEN if ct.get_id() <= 1 else policy.NORMAL
if pol is policy.QUEEN:
    import queen_turn as planner      # only the queen process imports this
else:
    import normal_turn as planner

while unswbc.update(ct, game):
    m.update(ct, game.get_round_num())   # shared: map, body, enemy lengths
    body.update(ct, m)
    enemies.update(ct, m)
    planner.execute_turn(ct, m, body, pol)   # different: priorities and order
    body.predict(ct, m)                      # shared: must run for both
    unswbc.end_turn()
```

- **`queen_turn.py` / `normal_turn.py`:** each holds only the priority order for its role, written plainly with no `if queen` inside it.
- **Building blocks are single copies:** `safety`, `pearls`, `pathfinding`, `movement` and `enemy_length` are used by both, with `pol` passed in. Two copies would drift apart, and every fix would have to be made twice.
- **The updates are shared:** map, body and enemy updates, plus `body.predict`, run for every dragon, so neither role can miss a fix to body tracking.
- **Import only the planner a process needs.** Every split child is a new process, and its first turn already costs about 60M of the 100M point budget, mostly in imports. Normal dragons never import the queen's code, so they never pay for it. A process's id, and so its role, never changes, so choosing once at startup is safe.

Edge cases:
- A queen process restarted after a CPU overrun still has id 0 or 1, so it picks `queen_turn` again.
- `body.predict` must run after either planner; without it, body tracking breaks.
- The child from the queen's fallback split runs `normal_turn`. That's correct, since it's a normal dragon.

## Free sprint steps and defense.py (planned)

- **The queen takes free sprint steps** (`ceil(L/4)` per turn, never paid) along its paths, like every dragon; see [otherchanges.md](otherchanges.md). The checks on where the sprint ends use the `QUEEN` policy.
- **`defense.py` (to be created)** holds the queen's defence, and it will use **sprint defense**: free steps to get the queen's head out of reach of enemy heads in one turn, where a single step wouldn't be enough. The details are still to be designed. The rules above already fix the limits:
  - only free steps, so defending never costs length;
  - each step is checked against the body as the previous step left it;
  - the end position must pass the queen's checks (confirmed escape, not reachable by any enemy head, with an unsure enemy taken as its minimum + 4).

## Not coiling into itself

**How it happens:** a dragon chasing pearls in a small area turns the same way again and again. It spirals inward until every exit is its own body, and its body leaves the exit tiles too late.

**The queen's rule:** after the move it is about to make (including a sprint or an eat), there must be a **confirmed escape**. Either of these counts:
- **Room:** the strict room search from the new head reaches at least `QUEEN_ROOM_TILES` tiles. It counts tiles freed by our own tail over time (as `pathfinding.can_enter` does), and doesn't count unseen tiles.
- **Tail chase:** a path exists from the new head to a tile our tail will have left by the time the head arrives. If the head can always follow its own tail, the dragon can never trap itself; other dragons and pearls aside, it can loop forever.

**Exploring next to unseen tiles is allowed.** Unseen tiles never count as room, but the queen may still walk up to them and into them. The only rule is that *after each step* it has a confirmed escape through tiles it has already seen: room, or a path back to its own tail. As it walks, unseen tiles become seen, the known room grows, and it keeps going.

The one thing it won't do is take a step whose only way out runs through tiles it hasn't seen yet. For example, it won't enter a 1-wide corridor whose far end is out of view: it can't turn round inside it, and it doesn't know whether the corridor is open at the other end.

Edge cases:
- **Eating stops the tail for one turn.** A tail chase that is exactly as long as the timing allows fails right after eating. Require one step of slack after any eat.
- **A sprint is several separate moves.** Each step is checked against the body as the previous step left it (`execution-order.md`), so the check walks the steps in order.
- **Unknown body tiles** (`body.tiles` has `-1` entries, for example on the first turn) are treated as blocked for the queen, not as free.
- **Other dragons can close an escape the check thought was open.** The room search only counts other dragons' segments seen this round; the queen's margin (`QUEEN_ROOM_TILES` above the minimum) is there for this.

## Threats from other dragons

- **Only the queen's head is at risk.** A dragon that moves into the queen's body dies alone; one that moves into the queen's head kills both. So the danger tiles are the ones an enemy head can reach this turn, including with free sprint steps (`ceil(L/4)` since unswbc 1.2.3).
- **The enemy doesn't weigh whether the attack is worth it.** For the queen, `enemy_check` assumes any enemy that *can* reach the queen's head *will*. Nothing about whether the attack pays off for them is considered:
  - no length comparison (botv4 only feared enemies that see us as longer than themselves);
  - no thought of what the trade costs them;
  - paid sprint steps count: an enemy may spend length on the way, since it dies in the trade anyway.

  The only limits left are physical ones: kelp and portals (followed through `m.nbr`), dragon segments seen this round on the way, how many steps it can pay for (with an unsure length taken as minimum + `QUEEN_UNSURE_EXTRA` (2) and pearls on the way paying for steps), and `SPRINT_ATTACK_MAX_STEPS`. In the policy object this is `fear_all_enemy_heads` (QUEEN: true).
- **Turn order:** dragon 0 moves first in every round, and dragon 1 second.
  - Our queen as dragon 0 (team A locally; on the ladder either team can hold id 0): every other dragon moves after it, so any tile an enemy head can reach is a threat.
  - Our queen as dragon 1 (the other team): the enemy queen has already moved this round, but all the other enemies move after us.
- **Unsure enemy length:** `enemy_length` keeps, per enemy, either an exact length or a minimum (`sure=False`, "at least `n`", written `n+`). The queen reads `n+` as `n + QUEEN_UNSURE_EXTRA` (2 since spec 2026-10-08-queen-realistic-length; was 4, the top of the "+3 to 4" guess), then makes every call with that length. A longer enemy has more free sprint steps (`ceil(L/4)`) and can pay for more steps, so this assumes the furthest reach.
  - Example: a `2+` enemy is treated as length 4: 1 free step, and it can pay for up to 2 more steps after it.
  - An enemy never seen before has no record. Assume `SPRINT_ATTACK_MAX_STEPS` reach for it.
- **Our own teammates** can kill the queen too, by moving into its head. One option is that non-queen dragons never step onto a tile next to the queen's head, which they can tell by its id (0 or 1) in view. How they should treat the queen is deferred (see Deferred).

## Queen fallback (no valid action)

The queen is in trouble when no move passes its checks. In order:

1. **A move that passes every queen check.** This is the normal case.
2. **Split off the last two.** If `L >= 4` and `ct.can_split(2)`, split 2 tail segments off as a new dragon. The queen keeps `L - 2` and doesn't move this turn; it hopes to find a valid move next turn.
   - What this frees: the child (old tail plus the segment before it) moves later this round, which frees the tile next to the queen's new tail. Next turn, the queen's own tail also moves as it walks.
   - The queen's head stays put this turn, so it is still exposed to any enemy head that can reach it.
   - Repeated every turn the queen stays stuck, it shrinks 2 per turn, down to length 2 or 3.
   - Decided while implementing: there is **no** "only if it frees a step" limit. Tried, it cut queen survival in test games from 10/12 to 4/12, and was reverted.
3. **No split possible** (`L <= 3`, or the team already has 64 dragons): take the **least risky legal move**. Accepted, and we count how often it happens (see Debug count below).
   - **Legal:** the step itself doesn't kill us this turn. Not kelp, not our own body, not another dragon's body or head.
   - **Ranking among legal steps, best first:**
     1. tiles no enemy head can reach this turn (so we survive this round);
     2. then the biggest room after the step. Here unseen tiles do count, because every option is already a gamble;
     3. then steps that keep a path to our own tail.
   - **What it means in practice:** we can't confirm any way out, so we take the step most likely to still be alive next turn. Then all the checks run again, and the room may have opened up by then.
   - **Example:** a length-3 queen in a corridor. West leads to a 5-tile dead end that no enemy can reach. East is open, but an enemy head 2 tiles away can reach it. The queen goes west: it survives this round for certain, and its tail may free a way out.
4. **No legal move at all:** send nothing. The queen dies alone, and never trades its head into an enemy's or a teammate's.

**Debug count.** Every time the queen takes step 2 (fallback split) or step 3 (least risky move), it logs one line under DEBUG: `QUEEN fallback <round> split|risky <dir> <length>`. A lab script (like `lab/probcheck`) then counts these lines over arena games, per map and per round band. That shows how often the queen is ever this cornered, and whether step 3 actually saves it: did the queen survive the next 5 rounds after a `risky` move?

`splitting.md` rule 0 ("queen never splits") has exactly one exception: step 2 here.

## CPU

**Known problem (deferred, 2026-10-02):** the queen's first turn can run out of CPU on the judge. It's 66M before planning, and full planning pushes it past 100M; she died in round 0 on `default`. Details and the proposed cheap first turn are in [../specs/2026-10-02-queen.md](../specs/2026-10-02-queen.md).

On the judge, a turn that runs out of points delivers nothing, and the dragon dies. Stricter checks cost more points, so the queen's checks need a hard budget, as all botv4 safety searches do.

Locally the engine silently restarts such a process instead. The fresh process loses its map and body memory, so the queen falls back to the "unsure" rules for a while.

## Hyperparameters

| Name | Default | Meaning |
|---|---|---|
| `QUEEN_ROOM_TILES` | (to choose; above botv4's `ROOM_TILES` = 50) | Tiles the queen's strict room search must reach |
| `QUEEN_FALLBACK_SPLIT` | 2 | Segments the queen splits off when trapped |
| `QUEEN_UNSURE_EXTRA` | 2 | Added to an unsure enemy's minimum length (`n+` is treated as `n + 2`; 4 before spec 2026-10-08-queen-realistic-length) |

## Open questions

None at the moment. Both earlier questions are settled: an unsure enemy's length is its minimum + `QUEEN_UNSURE_EXTRA` (2; was 4), and the tag is the policy object.

## Deferred

- **How non-queen dragons treat the queen** (keep clear of its head, protect it): to be decided later. Until then, they only follow the normal rule of never moving into another dragon's head.
