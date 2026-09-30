# botv4: next changes

## What was asked (verbatim)

> Make a file of changes to do in bot four, the first change is the above mentioned change, the second change is that the amount of time till we split in the starting, can that be dynamic, and we need to increase the hyperparameter anyways, so that is change number two, change number three is that after splitting, we are giving some leeway right now, one turn is not properly thought of, that should also be properly thought of it will lead to way better decisions it is not just my new problem it is a major problem so that is chain number three and change number four is The enemy check can be improved . implementation right now to merge in the end can be improved.

> and also add that the portals, how to deal with them is change number six, we need to figure out how to deal with portals exactly, when to not go in a portal, when is it too risky, yeah, so that is change number, whatever the change number is.

> Another change I think we need to focus on is that the movement with a lot of friendly snakes present has not been given a lot of thought. That should also be given a thought.

> https://game.battlecode.au/visualiser?match=614026 A big number of portal related debts, evidence to view when working on it

> Another change to do is that when even if our bot is getting trapped and it can earn more pearls than it will lose, it should go ahead and get trapped and it can always split and escape, like that is a valid strategy.

> Also another thing is that we should hint toward, this is in addition to the emerging strategy improvement, that when our bot detects that there is a bigger snake, but it is far away from us, then we should head towards that bot's head

("The emerging strategy" is the endgame merge, change 5. "A bigger snake" is read as a longer ally,
since this is part of the merge.)

("The above mentioned change" is the dragon #1171 pearl-radius loop, change 1 below.)

---

Eight changes, in order. Each one is its own branch and merge. None of them is implemented yet.
Unfinished ideas from before this list are still in `changestodo.md`.

---

## 1. Stop the pearl-radius loop (remembered pearls vs trapped pearls)

**Problem.** A dragon can loop forever at the edge of `PEARL_RADIUS`.

- `find_nearest_pearl` rejects a pearl within 5 steps when eating it gives `NO_WAY_BACK`.
- `find_remembered_pearl` only looks at pearls more than 5 steps away, and only checks that the
  first step is safe.
- So a pearl rejected at 5 steps becomes a target again at 6 steps. The dragon walks back towards
  it until it is inside the radius, gets rejected, and switches to the next pearl.
- The remembered pearls stay in or near view, so they never go past `MEMORY_PEARL_BUDGET`. A
  remembered target always exists, so the explorer and fallback never run.

**Evidence.** Ladder replay `replays/ladder/1/M608645.replay` (Slithery Fight), dragon #1171,
length 3.

- From round 415 to 499 it circles (37,22) → (38,22) → (38,23) → (37,23).
- The pocket pearls at (37,25), (38,25), (37,26) and (38,26) are all `NO_WAY_BACK`: kelp closes
  the pocket in and teammates are packed around it.
- Each turn the remembered target moves on: (38,25) at 6 steps, then (38,26) at 6, then (40,19) at
  12, then (40,19) at 11.
- Replaying botv3's planner on #1171's views gave the same move as the replay on all 69 rounds from
  372 to 440.

Similar loops showed up in the older ladder batch, with unknown cause: Portals had 3 dragons each
looping for 230–420 rounds.

**Where.** `pearls.py`: `find_nearest_pearl` and `find_remembered_pearl`.

**Direction (cheapest first).**
- When `find_nearest_pearl` gets `NO_WAY_BACK` for a pearl, mark that tile as rejected until round
  `now + K`. `find_remembered_pearl` skips marked tiles. This costs one array on `Map` and no extra
  searches.
- If that is not enough, add a loop detector: the last N head tiles cover 4 or fewer tiles, so skip
  remembered pearls this turn and let the explorer or fallback decide.

**Open questions.**
- What should K be? It only needs to cover the loop.
- Do the Portals loops have the same cause? Check with the re-run script before relying on this fix
  for those.

**Test.**
- Unit test: a pocket pearl rejected at distance 5 is not taken by `find_remembered_pearl` at
  distance 6.
- Re-run the #1171 replay and confirm the loop is gone.

---

## 2. Idle split window: raise it and make it dynamic

**Problem.** The idle split only happens before `SPLIT_BEFORE_ROUND` = 75, a fixed number for every
map. It needs to be higher anyway, and the right value probably depends on the map.

**Where.** `hyperparameters.py` (`SPLIT_BEFORE_ROUND`, `SPLIT_MIN_LENGTH`) and the idle split
branch in `main.execute_turn`.

**Direction.** Replace the fixed round with a small function of things the dragon knows. Candidates:
- map area;
- how many dragons we have compared with the unit limit;
- pearls seen per tile explored.

Start with the one input that explains the most, not all of them.

**Caveat.** `botv3_split150` beat every local arena but did worse on the ladder. Local wins from
earlier or longer splitting are not proof here. Confirm on the ladder before building on it.

**Open questions.**
- Which input? How much higher should the base value be?
- Should the minimum split length (4) also scale?

---

## 3. A split child's first turn needs real thought

**Problem.** A split child's first turn uses `fallback.first_turn_dir`: the first legal step, in the
order heading, right, left, back, that is not next to an enemy head. It runs no safety search and no
pearl search.
- This was done because the first turn also pays for the imports (CPU).
- Children often spawn in tight spots next to enemies, so this blind step causes bad moves and
  deaths.
- This is a major problem across games, not a one-off.
- `changestodo.md` already notes this as temporary.

**Where.** The `fresh` branch in `main.execute_turn` and `fallback.first_turn_dir`.

**Direction.**
- Measure what a child's first turn actually costs with the normal planner, using
  `lab/cpucheck/run.py`, sandboxed so hidden restarts show.
- If it fits the budget, run the normal planner on the first turn too.
- If it doesn't fit, use a cheaper middle step: `fallback_dir`, which runs one `safe_check` per legal
  direction, plus the enemy-head check. Leave pearls until the second turn.

**Test.**
- Zero timeouts and zero hidden restarts in cpucheck.
- Fewer child deaths in the first ~3 rounds after a split, counted from `replayview deaths`.

---

## 4. Improve the enemy check (`safety.enemy_check`)

Known limits today (from its docstring):
- It is off below `HEAD_SPLIT_MIN_LENGTH` (7). Short dragons ignore enemy heads entirely.
- It only uses heads seen this round. A head just out of view is ignored.
- A 2-step sprint threat only counts if we have a length record for that enemy
  (`enemy_length.enemies`). An enemy with no record doesn't count.
- Our own tail tile counts as blocking, although it moves away this turn, so a sprint route
  through our tail is missed.

**To decide with you:** which of these to fix first, and what a short dragon should do instead of
splitting when an enemy head is close.

---

## 5. Improve the endgame merge

Current behaviour (`communication.should_suicide`, `main.merging`):
- In the last `MERGE_ROUNDS` (75) rounds, every dragon sends its head and length by sonar.
- A dragon with a strictly longer ally within vision range sends no action. The engine kills it,
  and the ally's normal pearl search eats the dropped pearls.

Weak points seen so far:
- It only fires when a longer ally happens to be within vision range. Nobody moves towards anyone,
  so #1171 (length 3) never merged.
- The longer ally is not told a corpse is coming. It may walk away, or a teammate or enemy may eat
  the pearls.
- Pearls drop on every second segment only, so short dragons give little.
- Several short dragons may pick the same ally, or no ally at all.

**Addition: head towards a far-away bigger ally.** When a dragon hears that a longer ally exists
but its head is out of vision range, it walks towards that head. Once it is within vision range,
the existing suicide rule takes over.
- **What we can hear.** A sonar is a straight ray from the sender's head. It wraps around the map,
  passes through portals, and stops at the first kelp or dragon part it hits. So we only hear an
  ally whose row or column reaches some part of our body with nothing in between. A far-away ally
  may be heard only now and then, so keep the last heard (x, y, length, round) and walk towards it
  while it is recent.
- **Where to go.** The target is a tile, not a pearl. It could go in as another target type before
  the explorer (`main.execute_turn`), with the usual first-step safety checks.
- **Priority.** Should a pearl in range come before walking towards the ally? Probably yes: eating
  on the way still adds to the ally once we die.
- **When to start.** Only during the merge window (last `MERGE_ROUNDS`), or earlier so there is
  time to walk? A walk across the map can take longer than 75 rounds, so sonars may need to start
  earlier than the suicide window.

**To decide with you:** whether the fix is to move towards the merge target (small dragons head for
the longest ally's sonar position), or to change the suicide rule, or both.

---

## 6. Portals: when to go through, and when it is too risky

**Problem.** We have no real policy for portals.
- A portal whose exit we haven't seen is allowed: `movement.py` treats it as not fatal.
- The explorer actively heads for portals it hasn't crossed yet (`explore_dir`).
- `fallback_dir` takes one if nothing else can be checked.
- We can't simulate where we land (`safety` can't check it), and `enemy_check` never flags such a
  step.

**Evidence.**
- In the older ladder batch, the Portals map had 3 of our dragons looping for 230–420 rounds in each
  of 2 games. The cause isn't known yet.
- Ladder match 614026 has a large number of portal-related deaths. Watch it first when working on
  this: https://game.battlecode.au/visualiser?match=614026
- Portal maps are also where A* cost blows up (see `pathfinding.astar`).

**To figure out with you.**
- When do we refuse a portal with an unknown exit? Candidates:
  - we are long, so being trapped on the other side costs more;
  - an enemy head was seen near where the exit probably is;
  - a known-safe step exists anyway.
- Once an exit is known, does crossing count as risky? Exits can land next to enemies or in a dead
  end we haven't seen.
- Does a body stretched across a portal make us easier to trap?
- First step: re-run the Portals replays with the re-run script, to see what the looping dragons
  were thinking.

---

## 7. Moving when many teammates are around

**Problem.** Movement treats a teammate like any other dragon: a snapshot of what we saw this round.
- A segment seen this round blocks its tile (`pathfinding.can_enter`, `m.blocked_by_dragon`), and
  that's all.
- We don't predict where a teammate's head goes next, so two of our heads can step onto the same
  tile.
- A teammate's tail moving away this turn still counts as blocking, so crowded areas look more
  trapped than they are.
- Nothing is shared between dragons outside the endgame merge, so allies go after the same pearls
  and box each other in.
- Since the idle split now runs until round 175, crowds of our own small dragons will be much more
  common.

**Evidence.** Ladder batch `replays/ladder/1`: 15 of our deaths came from hitting our own team's
heads or bodies. 12 of them were on Slithery Fight, 3 on Queen Of Spades. For comparison, 86 deaths
came from hitting enemies. That count is a rough one from the death lines. It misses
`no_valid_action` deaths where teammates boxed a dragon in, and there were 841 of those on Slithery
Fight alone. #1171's loop (change 1) also started because teammates packed the pearl pocket.

**Where.** `pathfinding.can_enter`, `safety` (room search), `movement.can_move`, and
`mapping.is_friend` / `blocked_by_dragon`.

**To figure out with you.**
- Should a teammate's head count as a danger, like the enemy check but without the trade, so we
  don't step next to it when there is another way?
- Should a teammate's tail count as free this turn, the way our own tail does?
- Should we split up the targets: yield a pearl a teammate head is closer to, possibly using sonar
  outside the endgame?
- First step: count our teammate-caused deaths and teammate-boxed traps properly across both ladder
  batches, to see how big this is next to changes 1–6.

---

## 8. Take a trapped pearl when it pays, then split out

**Idea.** Today any pearl that `safe_check` calls `NO_WAY_BACK` is never taken. But a trapped
dragon can already escape: main's TRAPPED split keeps 2 segments at the head, which die, and the
tail lives on as a new dragon. So walking into a trap is fine when the pearls eaten are worth more
than what the split loses.

**Rough accounting.**
- Enter at length L, eat k pearls, reach length L + k.
- Once trapped, split off L + k − 2 segments. The 2-segment head part dies.
- Net gain is about k − 2, plus whatever the dead head drops (every second segment) where we can
  get it back.
- So it pays when k ≥ 3, or when the pocket's pearls respawn and we can come back.

**Only if the escape is real.**
- The split must be legal when we get there: unit count below the limit, and the child at least 2
  long, so L + k ≥ 4.
- The child, the tail left outside or in the corridor, must itself have room (`safe_check` from its
  side).
- No enemy head should be close enough to turn the pocket into a kill.

**Evidence.** Dragon #1171 (change 1) ignored a pocket of 4 pearls, (37,25), (38,25), (37,26) and
(38,26), because each was `NO_WAY_BACK`. With this rule it would have eaten them and split out,
instead of looping for 85 rounds.

**Caution.** Early in `M608645`, our dragons died again and again in the same pearl pockets, at
(31,21) and (29,26), every 2 rounds from round 6 to about round 18. Each one walked in, got trapped,
split, and the child repeated it. Doing this on purpose needs a stop rule, for example no repeat
until the pocket has refilled, or the "pays" test fails.

**Where.** `pearls.find_nearest_pearl`, the `NO_WAY_BACK` branch. `safety` would need to count the
pearls along the path and whether a split escape exists. The exit is main's TRAPPED split, which
already exists.

**Interaction.** This changes which pearls count as "rejected" in change 1. Design the two together.

**To figure out with you.**
- The threshold: k ≥ 3, or a real count of pearls in the pocket, including ones that respawn soon?
- Should it apply only while the team is below the unit limit?
- Should it be off when the pocket is next to an enemy?
