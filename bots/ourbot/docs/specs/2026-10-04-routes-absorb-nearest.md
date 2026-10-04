# Spec: routes::plan takes over find_nearest_pearl

Date: 2026-10-04
Branch: `feat/routes-absorb-nearest`

## What the user said (verbatim)

> alright firstly lets increase candidates to 7, and increase the number of checks in routes ::plan and also accept unkown_no_path as a valid answer and we still take the steps that we can. and it should also mark pearls with no_Way_back as vetoed so the remembred pearl search wont send us back for them , and any other behavorial change that should be incorportated into routes::plan from find_nearest_pearl

Answers to the design questions:

- "How far should the route search budget go up?" → **8 checks / 24 walks (Recommended)**
- "How should a fog route be walked?" → "We will sprint while treating unkown as free area but if it says that u will get trapped wherever you will end up after the sprint , then u wont sprint and take less step and if u are trapped even after the less step u wont take it,"
- "What should happen to find_nearest_pearl in this change?" → "Keep it as fallback, nd then do testing and it shdnt be used, then remove it as a part of this change only"
- "When a one-pearl route has no way back, should the planner veto that pearl ...?" → **Always veto**

On which pearl to blame in a multi-pearl route:

> can we blame the multiple pearl route on the end pearl if the end pearls room check failed? or if the first move failed room check failed can we not blame it on that?

After the answer (end pearl: not sound; first pearl: sound, it is the same body as the one-pearl check):

> 1. i think length is less of a factor but alright . and alright doing atleast 2. though a clarifying question when do we do the room check , do we do it on the first pearl as well because as far as im aware in the find _nearest pearl we vetoed the pearl out when the pearl failed the room check right ?

After the measurement (§4 result below), on a two-pass planner that would replace `find_nearest_pearl`:

> think of one good strategy which removes need for two seperate functions.

Then the scope was cut:

> alright lets not remove find_nearest_pearl right now and also hence lets remove the veto from routes::plan . i am keeping find nearrest pearl rn for surity and as a backup and anything in included in the routes just because of that should be removed essentially the changes that i want to keep are that the route_check allows to go into fog and the increased limits to find a better path

## Final scope (2026-10-04)

The branch keeps **§1 (7 candidates, 8 checks, 24 walks)** and **§2 (FOG routes, sprinted with the room check)**.
`find_nearest_pearl` stays unchanged, as the backup after `routes::plan`, and it keeps writing its own vetoes.

Dropped: **§3** (the planner's first-pearl veto; reverted in 50cb1b8) and **§4** (the `PEARL nearest` DEBUG log,
reverted in f5e9565, and the removal of `find_nearest_pearl`). The two-pass planner was not built.

Measurement before the cut, kept for later: on the 60 v23 ladder games re-run with this branch,
`find_nearest_pearl` moved a dragon on 1978 of 267425 dragon-turns (0.74%); 75% of them were on Slithery Fight. In
10 re-run games with diagnostics (1661 hits), the planner returned no route every time. The reasons:
- 84%: the one-pearl route to that pearl was never walked, because failing multi-pearl orderings used up the
  24-walk budget;
- 11%: the planner's body model said `NO_WAY_BACK` and `find_nearest_pearl`'s did not;
- 3%: the walk hit our own body;
- 1%: the pearl was not in the first 7 candidates;
- 0.5%: the FOG gate rejected the route.

The rest of this file is the original spec. Sections 3 and 4, and the Delivery steps for them, are history.

## Why

`find_nearest_pearl` runs only after `routes::plan` found pearl candidates but returned no route. It can still find
a pearl because it differs from the planner in four ways: it has no candidate cap, no check budget, it accepts a
fogged end state (`UNKNOWN_NO_PATH`), and it vetoes `NO_WAY_BACK` pearls for `find_remembered_pearl`. This change
moves those behaviours into the planner, so the planner becomes the one near-pearl search. If testing shows the
nearest-pearl fallback no longer fires, it is removed in the same branch.

Differences that are **not** ported, because the planner already does the same or better:
- First-step avoid (portal / enemy / friendly) and claims: the same in both. The planner drops friendly and claims
  only when already in a pocket, which is intended.
- The room check: `find_nearest_pearl` checks `final_body(body + path, eat)`. The planner checks the body simulated
  by `walk()`, which also counts pearls eaten on the way. That is more accurate.

## 1. Hyperparameters (`hyperparameters.hpp`)

| Name | Old | New |
|---|---|---|
| `ROUTE_CANDIDATES` | 5 | 7 |
| `ROUTE_CHECKS` | 4 | 8 |
| `ROUTE_WALKS` | 12 | 24 |

With 7 candidates, `ranked()` builds 7 + 42 + 210 + 840 = 1099 orderings (205 today).

## 2. Fog routes (`routes.hpp` / `routes.cpp`)

New route kind `routes::FOG = 2`, next to `ROOM` and `POCKET`.

In `plan()`, the end-state check becomes, in this order:

1. `safe_check(final) == ROOM` → `ROOM` route, score `k / steps` (unchanged).
2. Pocket branch, unchanged: if `k >= need`, `can_split_later` and `escape_check` passes → `POCKET` route. Fogged end
   states could already become pockets today, and they still do.
3. **New:** the end state is `UNKNOWN_NO_PATH` and was not taken as a pocket → a `FOG` candidate, score `k / steps`,
   **only if** `movement::sprint_steps(m, body_tiles, head, path, now, set(seq), /*room_check*/ true, pol, {},
   friendly)` is non-empty. `friendly = !in_pocket`, the same as the caller's `_send_route`.
4. Anything else → skipped (as today), after the veto in §3.

`sprint_steps` with `room_check = true` is the user's "take fewer steps" rule. It sprints as far as the visible path
allows, treating fog as room. If the end of the sprint has no way back, it tries shorter sprints. If even one step
ends with no way back, the route is rejected.

**Choosing the best route.** Compare by `(kind != FOG, score, pearls)`, highest wins. Any `ROOM` or `POCKET` route
beats any `FOG` route, which mirrors `find_nearest_pearl` preferring a pearl with room over a fogged one.

**Early stop.** The loop's `est < best->score` break applies only when `best` is not `FOG`. With a `FOG` best, the
planner keeps looking for a route with room until the check or walk budget runs out.

**Callers.** When `r->kind == FOG`, the route sprint passes `room_check = true`, so it takes the same steps `plan`
verified. This applies in `normal_turn::_send_route` and in `queen_turn::execute_turn`; the queen never gets one, see
the edge cases. `_send_route` sets `pocket_left = 0` for `FOG`, the same as for `ROOM`.

## 3. Vetoes (`routes.cpp`)

Today `plan()` runs one room check per walked sequence, on the body after the **last** pearl. For a one-pearl
sequence `[c]` that body is the body after eating `c`, which is the same check `find_nearest_pearl` vetoes on. For a
multi-pearl sequence, the body after its first pearl is never checked.

**The rule: blame the first pearl.** For every candidate `c` that is the first pearl of a sequence `plan()` walks,
check the body right after the first leg once per `plan()` call. That body is exactly the final body of `[c]`: the
first leg is always the head BFS path `s.path_tiles(c)`, advanced from our body. If
`safe_check(that body, {}, now, false, pol) == NO_WAY_BACK`, then `pearls::veto.set(c, now + hp::PEARL_VETO_ROUNDS)`.

- The check runs once per first pearl per plan: keep a set of first pearls already checked.
- It is outside the budget: it adds to neither `checks` nor `walks`. The room check is cached by body, so when `[c]`
  was walked as well it costs no new search.
- It only writes vetoes. Which route is chosen does not change, and the sequence is still walked and judged as
  before.
- It always vetoes, even if `c` then goes into a pocket route, and both in pockets and outside them.
- The body after the first leg comes from `_advance` on our body copy, exactly as in `walk()`. Factor it into a
  helper that `walk()` uses too, so the two can't drift apart. If `_advance` hits our own body (`-1`), there is no
  check and no veto.
- `routes.cpp` already includes `pearls.hpp`.

**Not blamed: the end pearl** of a multi-pearl route. Earlier pearls make the body longer and change the approach
path, so the route can fail where the end pearl on its own would not. The end pearl's own `[c]` check covers the
real trap case.

## 4. Measure, then remove `find_nearest_pearl`

1. Add a DEBUG-only log line `PEARL nearest <round> <idx>` in `normal_turn` and `queen_turn` when the
   `find_nearest_pearl` target is the one that moves us.
2. Re-run the v23 ladder games (`lab/ladder_review/rerun_all.py ladder_replays/16414-v23 ...`) and a self-play set
   on the ladder maps with the branch bot. Count `PEARL nearest` lines per dragon-turn.
3. **If the count is 0:** remove the `find_nearest_pearl` calls from both turns and the `routes::no_pearl` skip
   around them, and delete `pearls::find_nearest_pearl` and its tests. Tests that use it only as a fixture are
   rewritten to call `routes::plan`.
4. **If the count is not 0:** stop before removing anything and report the counts and example turns to the user.
   The user decides.

## Behaviour and edge cases

- **Queen.** `policy::QUEEN.allow_unknown_no_path` is false, so `_safety` turns fog into `ROOM` (at least
  `QUEEN_FOG_TILES` reached) or `NO_WAY_BACK`. Her plans never contain `FOG` routes. She still gets 7 candidates, the
  8/24 budget and the vetoes.
- **"Fewer steps" is not every length.** `_shorter` tries the full sprint, then the 2 next shorter ones
  (`SPRINT_MAX_CHECKS = 3`), then 1 step. For a 6-step sprint that is 6, 5, 4, then 1. The sprint is also capped at
  `free_steps(length)` and at tiles in view this round.
- **What a step must pass.** Each tried sprint end must pass `enemy_check` and `friendly_check` (when friendly) as
  well as the room check. A `FOG` route can therefore also be rejected because of an enemy or an ally, not only for
  having no room.
- **Unknown portal on the first step.** `sprint_steps` returns that one step without checking it, so the gate passes.
  The BFS that builds route paths does not walk through unlinked portals, so this should not occur.
- **Vetoes depend on the budget.** A candidate that starts no walked sequence (budget out, or every sequence
  starting with it skipped as non-disjoint) is never checked and never vetoed. `find_nearest_pearl` checks every
  pearl in radius, so it can veto more.
- **What a veto changes.** A veto lasts `PEARL_VETO_ROUNDS` (20) and is read only by `find_remembered_pearl` /
  `_remembered_in_reach`, for pearls more than `PEARL_RADIUS` away. Routes and the nearest-pearl search ignore it.
  In a pocket the planner may veto the pearl it is about to eat, which is harmless.
- **`no_pearl` is unchanged.** It is set only by "no candidates", not by "candidates but no route".
- **CPU.** More orderings and walks per turn. CPU in C++ has been far below the limit; check it with a few sandboxed
  runs before merging.

## Tests

- `tests/pt_routes.cp`: update `test_candidates_in_bfs_order_up_to_the_cap` for 7. New tests:
  - a fogged one-pearl end state gives a `FOG` route;
  - a `ROOM` route beats a better-scoring `FOG` route;
  - a `FOG` route whose 1-step sprint has no way back is rejected;
  - the queen gets no `FOG` route;
  - a first pearl whose body after the first leg has no way back is vetoed, also when only multi-pearl sequences
    start with it;
  - the end pearl of a failing multi-pearl route is not vetoed when its own `[c]` check has room;
  - the first-pearl check does not change `checks`, `walks` or the chosen route.
- Any `pt_*` test that changes because of the new defaults is updated in the commit that changes the behaviour.
- Gate: `bots/ourbot/run_tests.sh`.

## Delivery

One branch `feat/routes-absorb-nearest`, atomic commits:

1. `spec: routes::plan takes over find_nearest_pearl` (this file)
2. `hyperparameters: 7 route candidates, 8 checks, 24 walks` (+ test updates)
3. `routes: veto a first pearl whose body after the first leg has no way back` (+ tests)
4. `routes: FOG routes for fogged end states, gated by a room-checked sprint` (+ tests)
5. `turns: sprint FOG routes with the room check` (normal_turn, queen_turn)
6. `turns: DEBUG log when find_nearest_pearl moves us`
7. Measurement (no commit). Then, only if the count is 0: `turns: drop find_nearest_pearl` and
   `pearls: delete find_nearest_pearl` (+ tests)
8. Merge into main after `run_tests.sh` passes and the user agrees.

## Out of scope

- Changing `find_remembered_pearl`, or letting routes use remembered pearls.
- Using vetoes inside the planner's own candidate list.
- Changing `SPRINT_MAX_CHECKS` or `PEARL_RADIUS`.
