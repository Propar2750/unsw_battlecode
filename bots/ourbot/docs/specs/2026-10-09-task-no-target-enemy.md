# Spec: no child target when an enemy is in view

Date: 2026-10-09
Branch: `feat/task-no-target-enemy`

## What the user said (verbatim)

> Dont give target if any enemy is in view (the area is contested and ud rather have the child nearby you so you wont
> give any push target) .

## Why

On a split turn the parent sends its child a TASK word with a fog target (fogclusters k-means), and the child walks
there for up to `TASK_TIME_FACTOR * max(w, h)` rounds. When an enemy is in the parent's view, the area is contested.
The user would rather keep the child nearby than send it away.

## Design

`childtask::send` only. When `m.enemy_view` is non-empty, `fogclusters::target` is not run. The word goes out with
`has = 0`. Everything else in the word is unchanged:

- the symmetry mask,
- the birth tile (`born`),
- a tail-attack order (`atk`; a tail-attack split always has an enemy in view, and the order still goes).

The word is still sent on every slot whose ray hits the child, and `send` still returns true.

"Enemy in view" means `m.enemy_view` is non-empty. That is any enemy segment, head or body, in this turn's 7x7
view (`Map::update` refills it every turn). Sonar reports don't count, and neither do enemies remembered from
earlier rounds.

DEBUG: the `TASK boxes` and `TASK map` lines are replaced by `TASK contested <n enemy tiles in view>`.

## Behaviour and edge cases

- **Child.** It hears `has = 0`, so `childtask::target` stays -1 and `act` returns false every turn. The turn falls
  through to the normal order (explore, then idle and fallback), the same as a child that heard no target today
  (fog all boxed, or no fog left). The child still adopts the symmetry and keeps the parent's birth tile.
- **Memory.** No target is sent, so nothing is appended to `sent` and no box is added for later sends.
- **Every split path.** The rule is the same for rule 1, pocket, POCKET, HEAD, queen fallback and the tail attack:
  it sits in `send`, which handles them all.
- **`hp::CHILD_TASK` off.** No change: no target was computed anyway, and an order or birth tile still goes.
- **No ray hits.** No change: nothing is sent (`TASK miss`).
- **Allies only in view.** Allies are not in `enemy_view`, so the target is sent as today.
- **CPU.** A contested split skips k-means, so it costs less.

## Tests (tests/pt_childtask.cp)

- An enemy segment in view with fog present: the word is sent on the same slots with `has = 0` and the symmetry mask
  kept, nothing is recorded in `sent`, and DEBUG logs `TASK sent ... none <mask>` then `TASK contested 1`.
- The same board with no enemy: the target is sent (control).
- An enemy in view with a tail-attack order: `atk = 1` with the order's tile and id, and `has = 0`.
- An enemy in view with a birth tile: `born = 1` is still carried.
