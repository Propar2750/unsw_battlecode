# Spec: enemy_check compares our length before the move (#26)

Date: 2026-10-04
Branch: `fix/enemy-check-current-length` (worktree `../unsw_battlecode-enemycheck`), off main 3c3c238.
Issues: #26 fix/enemy_check. Also covers the case in #23 (a dragon skips adjacent pearls next to an equal-length enemy, then circles).
Status: spec approved by the user ("yeah", 2026-10-04); implemented 60365bf + 042c0c6, not merged.

## What the user said (verbatim)

> Lets close this issue- nothing concrete is mentioned. though there is one other issue that im gonna adress now (work on a worktree from main) . so the enemy check should only consider if the current length > enemy_length, and by current length i mean before eating a pearl if we plan to eat one. like we shdnt not eat a pearl because we will get big and the enemy will kill us. this also adresses one of the issues

> Alright so the idea in the enemy check is that we will determnine if it would be attractive for the enemy to attack us or not , it is attractive for the enemy to attack us when our length >= to the enemy length (after eating pearl). and if our actual length before eating the pearl > enemy length and he is likely to attack and kill us after we eat the pearl then we dont eat it. however if our actual length = to the enemy length and he wants to attack us if we eat a pearl, we will still eat the pearl.

> yeah

Issue #26, verbatim: "In the enemy check, we should check against our current length, like if we eat a pearl and get longer, and then  the enemy bot will attack us, that is not a valid threat."

## 1. Today (main 3c3c238)

`safety::enemy_check(m, idx, now, body_tiles, pol, ignore_heads)` (`safety.cpp:349`) flags `idx` if some enemy head `h` seen this round satisfies both:

1. `_seen_length(m, post_set, h) > length`. Here `post_set` is our body *after* the step onto `idx`, including the extra segment if `idx` has a pearl. `_seen_length` counts only the tiles inside `h`'s 7x7 window. `length` is `reach_length(m, h, pol)`, the enemy's estimated minimum length.
2. `_can_reach(m, h, idx, length, post_set, now)`: `h` can sprint onto `idx` within `SPRINT_ATTACK_MAX_STEPS`, paying for the sprint with its length and treating our post-move body as blocked.

`enemy_check_pre` (`safety.cpp:407`) uses the same length test (line 426).

What goes wrong: a pearl adds a segment to `post_set`. A length-3 dragon next to a length-3 enemy is not flagged for an empty step (3 ≤ 3) but is flagged for the step that eats (4 > 3). That is the #23 replay (M871312, dragon #24, round 17).

## 2. The rule

> **Flag `idx` only if `m.my_length > length` and `_can_reach(...)` holds.**

`m.my_length` is our real, full length at the start of this turn (set by `selfbody` before planning). It does not include any pearl eaten on this step or earlier in the same sprint, and it does not depend on how much of us the enemy can see.

The reach test (2) is unchanged. It still uses `post_set`, our body after the step, as blocked tiles.

| Our length at turn start (L) vs enemy (E) | Step | Flagged when the enemy can reach `idx`? |
|---|---|---|
| L > E | eats or not | **yes** (we don't eat; the user's "we dont eat it") |
| L = E | eats a pearl | **no** (we still eat) |
| L = E | no pearl | no (a tie is never a threat, as today) |
| L < E | eats and reaches E, or not | no |

## 3. Code change

- `safety.cpp` `enemy_check`: replace `_seen_length(m, post_set, h) <= *length` with `m.my_length <= *length`.
- `safety.cpp` `enemy_check_pre`: the same at line 426.
- `_seen_length` then has no callers. Delete it from `safety.cpp` / `safety.hpp`, delete its test adapter (`tests/adapters_safety.cp`), and retire its golden cases.
- Comments: update the docstring-style comments on `enemy_check` / `enemy_check_pre` (and `safety.hpp`) to describe the new rule. Leave the `safety.py:<line>` references as they are; they point to the frozen v22 port source.
- No other file changes behaviour. Callers keep passing `body_tiles` (still needed for `post_set` and the cache key).

## 4. Behaviour and edge cases

- **Who is affected:** normal dragons only. The queen's policy has `fear_all_enemy_heads = true`, which skips the length test, so her moves (`queen_turn`) and `defense` (`enemy_check_pre`, queen only) do not change.
- **Pearls next to an equal or longer enemy:** eaten, if the planner wanted them. This fixes #23's case: N and E (pearls) are no longer flagged, so the route takes them directly instead of circling via W.
- **Sprints:** `_end_ok` checks the sprint's end tile with `before` = the body after k-1 steps. The length used is still the turn-start `m.my_length`, so a pearl eaten earlier in the sprint never makes the end tile riskier.
- **Long dragons with little of the body in view:** now flagged when longer than a reachable enemy. Today a length-10 dragon with only 2 segments in a length-3 enemy's 7x7 view is not flagged (2 ≤ 3); after this change it is (10 > 3). This is intended ("actual length").
- **Unknown enemy length:** for NORMAL, `reach_length` returns nullopt for an id not in the enemy table, and the head is skipped (unchanged). Unsure lengths still add `pol.unsure_enemy_extra` (0 for NORMAL).
- **`m.my_length == 0`** (a Map with no self layer, only in tests): never flagged.
- **Cache:** `_enemy_cache` is keyed per (Map, round) and by `(idx, body_tiles, pol.name, ignore)`. `m.my_length` is fixed for that Map and round, so no key change is needed.
- **Unchanged:** `reported_danger` / `portal_side` (queen-only extras), `ignore_heads`, `find_attack` (still trades only into strictly longer enemies), and `defendqueen::threats` (uses `_can_reach` directly).

## 5. Tests

- Hand tests (`tests/test_safety.cp`):
  - (a) The #23 shape: L = 3, enemy E = 3 able to reach a pearl tile next to us. The pearl step is not flagged.
  - (b) The same with L = 4: flagged.
  - (c) L = E with no pearl: not flagged.
  - (d) A long dragon with only its head in the enemy's window, L > E: flagged.
  - (e) The queen policy is unchanged (flagged by fear_all).
  - (f) `enemy_check_pre` agrees with `enemy_check` on (a) and (b).
- Golden cases: the full sweep (`tests --cases ""`) is no longer a gate (user, via session unsw-battlecode-1e, 2026-10-04); `run_tests.sh` runs the hand tests only. A partial sweep (stopped after ~31 min, functions up to `fallback.fallback_dir`) found exactly three mismatches, all v22 pytests written for the old rule ("a long dragon mostly out of view is not a threat"): `explorer.explore_dir` (`test_explore.py::test_enemy_head_not_shorter_than_what_it_sees_is_ignored`), `fallback._decide` and `fallback.fallback_dir` (`test_fallback.py::test_enemy_heads_not_shorter_than_what_they_see_are_ignored`). They are §4's intended change. Nothing was retired, and 8f9957a was not cherry-picked.
- The C++ port of the v22 pytests (branch feat/port-pytests, session unsw-battlecode-1e) marks tests pinning `_seen_length` or the old rule with `// #26: changes when fix/enemy-check-current-length merges`. Once that port is on main, update those tests on this branch before merging.
- The 35 ported pytests marked for #26 follow the new rule (one commit per pt file); the 3 pure `_seen_length` tests are removed. Rebased onto main f37c394 (golden harness deleted there, so the `adapters_safety.cp` edit is dropped).
- `bots/ourbot/run_tests.sh` passes: `866 tests, 0 failed checks`.

## 6. Delivery

One branch, atomic commits:
1. `spec: enemy_check uses our length before the move (#26)` (this file)
2. `fix: enemy_check compares our turn-start length (#26)` (60365bf): the rule, plus deleting `_seen_length` and its adapter
3. `tests: enemy_check length rule hand tests (#26)` (042c0c6)
4. (after the pytest port reaches main) the marked `pt_safety` / caller tests updated to the new rule

Then a review, then a short arena sanity run: no crashes and no timeouts versus main. Local win rates don't predict the ladder, so the real comparison is on ladder replays after an upload, which the user decides. Merge into main and close #26 (and #23 if the user agrees) only after the user says so.

## Out of scope

- Whether the enemy really trades at equal length, or equal-for-equal trades by us (`find_attack`).
- Checking a route's later steps (from #23).
- The enemy-length table dropping an estimate (#23 side observation).
