# Spec: no new pocket routes when our team has more than 60 dragons

Date: 2026-10-07
Branch: `feat/pocket-unit-cap`
Follows: `2026-10-02-pocket-routes.md` (pocket routes), `2026-10-04-queen-slot.md` (the last slot is the queen's)

## What the user said (verbatim)

> In route planning dont go into pocket if there are greater than 60 dragons(a hyperparameter)

On whether a dragon already on a pocket route is capped too:

> Yeah only when planning a route not during it

"Dragons" means our team's living dragons: `ct.get_unit_count()` (the engine's `UNIT_COUNT`, read at the start of
this dragon's turn). "Go into pocket" means a normal dragon starting a POCKET route: pearls in a dead end, eaten,
then the planned split-out (L − 2 walks out, 2 segments stay). The queen never plans pocket routes
(`queen_turn` passes `can_split_later = false`), so she is not affected.

## Context

A pocket route ends in a split. `actions::may_split` keeps the last slot for the queen, so that split is refused
once the team has 63 dragons. Until now pocket routes were planned while the team was below 63 (`_below_limit`), so a
route planned at 62 was stuck if one more dragon was born while the planner was inside. In the v26 ladder re-run
bench, 388 pocket episodes ended in "POCKET split blocked", and 35 of them were this case: 62 at plan time, 63 inside.
With a cap of 60, two more dragons can be born while the planner is inside before its exit split is
refused (60 → 62 still splits; 63 is refused).

## Change

1. `hyperparameters.hpp`: `inline int POCKET_MAX_UNITS = 60;` next to `POCKET_ROUTES` / `POCKET_MIN_PEARLS`. A normal
   dragon starts a pocket route only while our team has at most this many dragons.
2. `normal_turn::execute_turn`, the route plan of a dragon that is not on a pocket route (not tagged): its
   `can_split_later` becomes
   `hp::POCKET_ROUTES && _below_limit(ct) && ct.get_unit_count() <= hp::POCKET_MAX_UNITS`.
3. `tests/pt_fake.hh`: `POCKET_MAX_UNITS` joins `PT_HP_FIELDS` (the list `pt_fake__hp_list_matches_hyperparameters`
   checks), so tests save and restore it like every other `hp::` value.

Not changed: `_in_pocket`'s re-plan for a tagged dragon (it keeps `_below_limit(ct)`), `routes::plan`,
`_below_limit`, `actions::may_split`, every split rule, and the queen.

## Behaviour and edge cases

- **Team ≤ 60:** as before.
- **Team ≥ 61, dragon not on a pocket route:** `routes::plan` gets `can_split_later = false`, so it never returns a
  POCKET route. ROOM and FOG routes are planned as before. A group of dead-end pearls is not taken: the route planner
  drops the dead-end end state, and `find_nearest_pearl` refuses dead-end pearls as it always has. The dragon goes on
  to other pearls, explores, and so on. No escape check runs, so this plan is no slower than before.
- **Fogged pockets:** an end state in fog (`UNCERTAIN_DEAD_END`) that the escape check would have made a POCKET route
  is now a FOG route (score k / steps, no pocket tag), like every fogged end state the escape check rejects today.
  Its sprint this turn has the room check (R1), and it is re-planned every turn, so the dragon does not commit to a
  dead end it can see.
- **A dragon already on a pocket route** (tag set while the team was at most 60) is not capped. Its re-plan keeps
  `_below_limit`, so at 61 or 62 it keeps its POCKET route and finishes, also when it is still on its way in. Its exit
  split is unchanged: it goes through `may_split` and is blocked only at 63 ("POCKET split blocked").
- **When the tag ends** (a ROOM or FOG route sent, the split sent, no route), the dragon is untagged again, and its
  next plan is capped.
- **The #36 early split** runs only in `_in_pocket` (tagged dragons), so it is unchanged. So are the head split and
  the trapped split.
- **Within a round:** the count is read per dragon turn, and a split adds the child at once. Dragons later in the
  same round see the higher count. If deaths take the team back to 60 or fewer, pocket routes come back from that
  dragon's next turn.
- **Settings:** with `POCKET_MAX_UNITS >= unit_limit - 2` (62 with the usual limit of 64) the cap never fires before
  `_below_limit`, which is the old behaviour. With `unit_limit` unset (0), `_below_limit` is false and there are no
  pocket routes, as before. With `POCKET_ROUTES = false` there are no pocket routes, as before. The cap is an
  absolute dragon count; it does not scale with `unit_limit`.

## Tests

`bots/ourbot/run_tests.sh` is the gate. New tests in `tests/pt_normal_turn.cp`, next to
`normal_turn__test_no_pocket_route_at_the_unit_limit`. Each sets `normal_turn::unit_limit = 64` and
`ct.unit_limit = 64`, and uses `hp::POCKET_MAX_UNITS` rather than the literal 60:

- **At the cap:** `pocket_setup(AT_MOUTH, DEAD_END)` with `ct.unit_count = hp::POCKET_MAX_UNITS` gives
  `"route"`, `MOVE N`, `pocket_left == 4`, the same as `..._pocket_of_three_from_the_mouth_is_a_route_and_tags`.
- **One over the cap:** the same board with `ct.unit_count = hp::POCKET_MAX_UNITS + 1` gives no `"route"`, a first
  move that isn't `MOVE N`, and `pocket_left == 0`.
- **Tagged, over the cap:** `pocket_left = 2`, `pocket_setup(IN_4, {{10, 7}})` with
  `ct.unit_count = hp::POCKET_MAX_UNITS + 1` still gives `"route"`, `MOVE N`, `pocket_left == 2`, so the re-plan is
  still a POCKET route. This is the same as the tagged half of `..._tagged_takes_the_last_pearl_without_asking_splitting`.
