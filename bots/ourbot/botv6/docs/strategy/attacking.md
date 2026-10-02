# Attacking strategy (botv5)

Date: 2026-10-01 (updated the same day with the follow-up below, and on 2026-10-02)
Status: strategy only, not implemented. Normal dragons only: the queen never attacks (`QUEEN.may_trade` is false, see [queen.md](queen.md)).

## What the user said (verbatim)

> now also make strategy attacking not empty, it remains the same as before, mostly, obviously, the adjustment for sprint attack, sprint being different should be made, and also if it sees enemy queen, then it should, if it can't kill it, it should definitely kill it, and if it can't kill it, it should get as close to it as possible, Also I will add this later but it should also sonar this information.

Follow-up (verbatim):

> no queen doesnt trade, WE DONT CHASE IT IF WE HAVE COMPLETELY LOST SIGHT OF IT , SO THERE IS NO MEMORY CHASE WE CHASE IT IF WE SEE ITS body or head.

Update, 2026-10-02 (verbatim):

> alright update attacking.md that we do not track the queens body or do anything with it - only the head. and then implement the attacking for the normal bots. . Also update the endgame merge behavior so that the queen obviously never merges and queen is treated as first priority and queen sends the max length in her radio message so that other bots would give up their lengths to the queen .

("if it can't kill it, it should definitely kill it" is read as "if it **can** kill it, it should definitely kill it".)

## 1. What stays the same (botv4 `attacking.py`)

An attack is a **head-to-head trade**: moving into another dragon's head kills both dragons (the other head dies first, then ours).

- **When:** an enemy head is in view this turn, and its known minimum length (`enemy_length`) is **more than our length**. The trade is then sure to cost them more than us. Equal lengths and enemies with no length record are skipped.
- **Order:** longest enemy first. The first one we can reach is attacked.
- **Reaching it** (`sprint_attack_viable`):
  - A BFS over **seen edges only**, since an unseen edge could be kelp and a sprint can't back out, at most `SPRINT_ATTACK_MAX_STEPS` (5) steps, with the last step into the head.
  - We try the shortest path to each tile next to the head, shortest first.
  - The first path that `simulate` says we survive up to the last step is sent.
- **Sending:** one step with `actions.move`, or a sprint with `actions.moves`. `movement.step` isn't used, because it refuses to enter a head.
- **Priority in the turn:** the attack comes before pearls and exploring, as in botv4.

## 2. Sprint cost adjustment (unswbc 1.2.3)

botv4's `simulate` charges a segment for every step after the first. The new rule is that the first `ceil(L/4)` steps are free, with `L` our length when the move starts, and each step after them costs one segment.

- **`simulate`:** the step `i` (0-based) costs a segment only when `i >= ceil(L/4)`. The dragon can't pay a step it would need to pay for if it has only 2 segments left.
  ```python
  free = (len(body_tiles) + 3) // 4
  ...
  if i >= free and len(body) <= 2: return False      # can't pay for this step
  drop = (0 if pearl[t] else 1) + (1 if i >= free else 0)
  ```
- **Paid steps are fine in an attack.** We die in the trade anyway, so losing length on the way doesn't matter. We only need to survive and be able to pay up to the last step.
- **`SPRINT_ATTACK_MAX_STEPS`** stays a cap on the search (CPU). With free steps, long dragons reach further for free, so the cap could be raised later.
- **The defensive side** is the same rule seen from the enemy: `safety.enemy_check._can_reach` decides how far an enemy can sprint. The user is reworking `safety.py`.

## 3. Enemy queen

The enemy queen is the enemy dragon with id 0 or 1. Which team holds id 0 varies: locally team A always does, but the ladder gives id 0 to team B in about half the games, so both ids are checked. Killing it sets its length to 0 for the first tiebreak at round 500, which wins us the game unless our own queen also dies. So for a normal dragon, the enemy queen comes first.

**3a. Kill it if we can.** If the enemy queen's head is in view and a sprint can reach it this turn, attack. This needs **no length condition**: any normal dragon of ours is worth trading for their queen.
- It goes first in the turn, before the normal attack, pearls and exploring.
- Reaching it uses the same `sprint_attack_viable` path search, with the new sprint cost.

**3b. Can't reach it: get as close as possible.** If the enemy queen's **head** is in view this turn but we can't reach it, move to make the distance from our head to its head as small as possible.
- **Moves are still checked with our normal safety rules** (NORMAL policy): no kelp, no bodies, keep room. Closing in doesn't mean dying on the way.
- **We use free sprint steps** along the path ([otherchanges.md](otherchanges.md)), so we close in faster without losing length.
- **Being next to its head is good for us.** If the enemy queen moves into our head, both die, and their queen is gone.
- **Its body is still deadly to us.** Moving into any segment of its body kills only us.

**3c. Out of sight: no chase.** The chase runs only while we see the enemy queen's **head** this turn. Her body is never tracked or used: a body in view without the head means no chase. There is no chasing a remembered position.

## Edge cases

- **Only the enemy queen's body is in view:** no chase. Only her head counts (user, 2026-10-02).
- **Our dragon is the queen:** never attacks and never trades, not even with the enemy queen (`may_trade` is false). Settled.
- **Several of our dragons see the enemy queen:** all of them close in. More attackers means more chances of a trade.
- **The enemy queen is next to one of our heads and we can trade this turn:** that's step 3a, a one-step attack.
- **A path to the enemy queen through unseen edges:** the attack sprint uses seen edges only, as in botv4. The approach in 3b uses the normal pathfinding, which assumes unseen edges are open, but its free-step sprints stop before unseen edges (`otherchanges.md`).
- **The enemy queen is dead:** there is no id 0 or 1 on their team any more, so 3a–3c never trigger.

## Hyperparameters

| Name | Default | Meaning |
|---|---|---|
| `SPRINT_ATTACK_MAX_STEPS` | 5 | Longest attack sprint the search looks for |

## Deferred

- **Sonar the enemy queen's position** to teammates when we see it (the user will add this later). The botv3 sonar protocol carries a tag, x, y and length, which would fit: a "queen seen" tag plus its head tile.

## Open questions

None at the moment. Our queen never trades, and the chase lasts only while the enemy queen is in sight.
