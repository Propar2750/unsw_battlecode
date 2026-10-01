# Other changes for normal dragons (botv5)

Date: 2026-10-01 (updated the same day with the follow-up below)
Status: implemented in the modules (spec: [../specs/2026-10-01-free-step-sprint.md](../specs/2026-10-01-free-step-sprint.md)); not wired into a turn yet. Applies to every dragon, the queen included; see [queen.md](queen.md) for the queen's stricter checks.

## What the user said (verbatim)

> We can add a document called otherchanges.md. Basically, if a normal bot, basically these are changes that a normal bot will go through. In exploring, if there are some sequence of moves that we are trying to explore, we will now sprint those moves. if in finding a sequence of pulse we will also sprint through those sequence of turns as long as we can sprint without you know losing our snake length so we will know that and we will use sprint for that and yeah so basically it should return the entire list now instead of just the final final turn and and yeah simply that write it down.

Follow-up (verbatim):

> yeah those are all valid cases that should matter. and yes queen also uses free steps like other dragons note this down . we will be creating a defense.py for the queen so in that also we will use sprint defense

("sequence of pulse" is read as "sequence of pearls": the pearl search and pearl routes.)

## 1. Use the free sprint steps when walking a path

Since unswbc 1.2.3, a dragon of length `L` takes its first `ceil(L/4)` steps of a turn for free, with `L` fixed when the move starts. Every planner that walks a path should use them: in one turn, take up to `ceil(L/4)` steps of the path instead of one.

- **Never pay for a step.** These sprints never go past the free steps, so they never cost length. (Paid sprints stay with attacks.)
- **Which planners use it:**
  - **Exploring:** the path towards unexplored territory.
  - **Pearls:** the path to the nearest pearl, a remembered pearl, or a route through several pearls.
- **We still replan every turn.** A planner returns the whole path, we take its first `ceil(L/4)` steps this turn, and next turn the planner runs again on the new board.

| Length `L` | Free steps per turn |
|---|---|
| 2–4 | 1 (no change from today) |
| 5–8 | 2 |
| 9–12 | 3 |
| 13–16 | 4 |

## 2. Planners return the whole path, not just the first step

Today the planners return only the first step: `pearls.find_nearest_pearl` and `find_remembered_pearl` return `(idx, dist, first_dir)`, botv4's `explorer.explore_dir` returns one direction, and botv4's `routes.plan` returns the first step of the route. They change to return the **whole list of directions**. The BFS they already run has it: `pathfinding.Search.path(idx)` gives the list of directions to a reached tile, so this needs no extra search.

The caller then takes `path[:ceil(L/4)]`:
- one step: `actions.move`;
- more than one: `actions.moves`, which records the sprint so `SelfBody.predict` replays it correctly.

## The queen too

The queen also takes free sprint steps along its paths, exactly as above. The only difference is the checks on where the sprint ends: they use the queen's policy (strict room, no unseen tiles as room, every enemy head feared), not the normal one. The queen will also sprint to defend itself, in the planned `defense.py` (see [queen.md](queen.md)).

## Edge cases

- **Path shorter than the free steps:** take the whole path and stop there. Don't add steps the planner didn't choose.
- **Eating a pearl partway through:** the tail stays put on that step, so the dragon grows. The number of free steps doesn't change, since `L` is fixed when the move starts. The safety check must use the body as it will be after the eat.
- **Safety is checked on where the sprint ends.** Nobody else moves during our turn, so other dragons only have to be off each tile we step on *now*. What matters for room and for enemy heads is the position after the last step: `safe_check` and `enemy_check` run on the final tile and body, not on the first step. If the full sprint fails the check, try fewer steps (the longest prefix that passes) before giving up on the path.
- **Our own body:** each step is checked against the body as the previous step left it, which is how the engine does it (`execution-order.md`). `pathfinding.can_enter` already times our segments per step, so a path it returns is valid step by step.
- **Stay inside this turn's view** (decided while implementing): a sprint stops before any tile not seen this round. Out of view we don't know where dragons are, and in test games every collision death came from sprints that ran out of view.
- **Unknown edges and portals:** `Map.nbr` assumes unseen edges are open. A sprint stops before the first step that crosses an **unseen edge** (`m.edge[slot] == 0`) or a portal whose exit we haven't seen. With 1 step per turn we'd see the edge before crossing it, but a sprint could run into kelp blind. This matters for `L >= 13` (4+ free steps), where the steps can leave the 7x7 view.
- **Pearl timing changes.** With sprints we arrive earlier than walking timing assumes. Decided: **pace**. A pearl still counts if it spawns by the time we'd walk there, and a sprint never ends its turn on a target tile whose pearl hasn't spawned yet; it stops one step short, so it doesn't block the spawn.
- **`movement.step` only checks single steps.** The sprint needs its own safety net: check every step of `path[:free]` the same way `why_not` does (no kelp, no own body, no dragon seen this round), and cut the sprint at the first bad step.
- **Turn timing elsewhere:** `pathfinding`'s "step `t` happens in round `now + t - 1`" is now a step count, not a round. Anything that turns path length into rounds (spawn timing, `MEMORY_PEARL_BUDGET`, route scoring) must convert with `ceil(t / ceil(L/4))`.
- **Length 2–4:** 1 free step, so behaviour is exactly as before.
- **CPU:** no extra searches, because the path comes from the BFS we already run. The only added cost is checking up to `ceil(L/4)` steps instead of 1.

## Open questions

None at the moment. The edge cases above are confirmed as the ones that matter, and the queen uses free steps too.
