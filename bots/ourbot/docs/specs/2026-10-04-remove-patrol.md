# Spec: the queen no longer patrols

Date: 2026-10-04
Status: implemented on branch `feat/remove-patrol`
Supersedes: [2026-10-02-queen-patrol.md](2026-10-02-queen-patrol.md), §2a of [2026-10-02-queen-cpu.md](2026-10-02-queen-cpu.md)

## What the user said (verbatim)

> What does our patrolling in queen do ?

> what changes if i remove patrol from its entireity

> remove patrol.

## Behaviour

The queen's turn chain is now:

> defense → split → route → nearest / remembered pearl → explore → **idle** → fallback

When explore gives her no move, she goes straight to `_idle`: one step, the first of heading, turn right, turn left, that is legal, passes her enemy check and passes her room check. Idle avoids an empty pearl spawn tile unless it is her only option. If idle finds nothing, the fallback runs as before.

What she loses:
- **Respawn timers no longer steer her.** Patrol was the only movement code that read `m.next_spawn`. She no longer heads for the spawn tile she could eat soonest, or hovers next to it. Pearls already on the board are still taken by routes and `find_nearest_pearl` / `find_remembered_pearl`.
- **No multi-step moves on these turns.** Patrol could sprint up to `free_steps(length)` steps; idle always takes 1.

## Edge cases

- **Patrol's step failing its checks:** this already went to idle, so nothing changes there.
- **A turn where patrol had a safe multi-step move but none of idle's 3 single steps passes:** this now goes to the fallback. This should be rare.
- **Normal dragons:** they never patrolled, so they are unchanged.
- **CPU:** one fewer BFS (radius 15) on the queen turns that reach this point.

## Code removed

- `patrol.cpp`, `patrol.hpp`, `queen_turn::_patrol` and its call.
- `hp::PATROL_RADIUS` and its entry in `tests/pt_fake.hh`.
- Tests: `tests/pt_patrol.cp` (6), `queen_turn__test_patrol_when_nothing_to_explore`, `queen_bubble__test_queen_patrol_ignores_a_pearl_tile_behind_a_portal`. The `hp::PATROL_RADIUS = 0` lines in the idle tests are gone too, since idle is now reached without them.

## Verification

`bots/ourbot/run_tests.sh`: 872 tests, 0 failed checks. There has been no ladder or arena comparison yet.
