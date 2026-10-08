# Spec: room check 20 tiles (queen and normal), queen sprint radius 2

Date: 2026-10-08
Branch: `feat/room20-queen-sprint2`
Follows: `2026-10-05-room-40.md`

## What the user said (verbatim)

> Two hyperparameter changes queen and normal room tiles = 20 ; and queen sprint radius = 2 .

## Change

1. `hyperparameters.hpp`: `ROOM_TILES = 20`, `QUEEN_ROOM_TILES = 20` (both were 40). `ROOM_LENGTH_MARGIN` stays 10.
2. `hyperparameters.hpp`: `QUEEN_SPRINT_RADIUS = 2` (was 1).
3. Tests that pin the defaults (`pt_policy.cp`, `pt_queen_bubble.cp`) follow the new values.

No code paths change; only the numbers the existing checks read.

## Behaviour

### Room tiles 20

The room check's tile goal is `need = max(room, L + ROOM_LENGTH_MARGIN)` (`safety::_room_search`), where `room` is
`ROOM_TILES` at levels R0/R1 and `QUEEN_ROOM_TILES` at R2/R3. With 20:

- `L <= 10`: need = 20 tiles (was 40). A move into a region with 20..39 reachable tiles now passes where it used to be
  flagged as a dead end.
- `L >= 10`: need = `L + 10` — unchanged from before for `L >= 30`, lower for `10 <= L < 30`.
- So the change only matters for dragons shorter than 30, and the most for short dragons (children, an early queen).

Edge cases, same as before since nothing in the code moves:
- R2's fog rule (`QUEEN_FOG_TILES = 25`, unchanged): an uncertain dead end counts as room when the search counted
  >= 25 tiles. The search stops (ROOM) as soon as it counts `need` tiles, so for a queen with `L < 15` (`need < 25`)
  the fog rule can no longer fire: any search that would count 25 already passed at `need`. For `L >= 15` it works
  as before.
- Everything that reads `checks::room_tiles(level)` follows: `escape_check`, `split_trapped`, routes, pearls, fallback
  tiers, merge, the queen's room tier logic.

### Queen sprint radius 2

`movement::plan_turn` stage A stops a multi-step sprint before any step whose tile is more than `r` wrapped Chebyshev
tiles from the turn's start head (`bubble` is on whenever `r < VISION_RADIUS = 3`). With `r = 2` the queen may sprint
up to 2 tiles away from where she started (a 5x5 bubble, was 3x3), so a turn can now hold 2 straight steps, or 3+ steps
that bend back inside the 5x5. Steps are still capped by `free_steps(L)` and every other stage-A/stage-B check (fog,
dragons, kelp, room, enemy, portals — the queen still never crosses one).

Edge cases:
- A queen with `free_steps(L) == 1` sees no difference: the cap stops her first.
- The bubble is around the start head, not the previous step, so a path that goes 2 out then turns sideways stays
  allowed as long as each tile is within 2 of the start.
- Wrapping: the distance is taken mod the map width/height, so on maps narrower than 5 the bubble covers the whole axis.
- Normal dragons are unaffected (their radius is `VISION_RADIUS = 3`, no bubble).

## Reverted: queen sprint radius back to 1 (2026-10-08)

The user (verbatim):

> yeah revert queen split radius to 1

"split radius" here means the sprint radius; this spec has no split radius.

Why: in v52's ladder games (sub 21048, report `ladder_replays/21048-v52/analysis/push-and-test/report.md`), the
queen did sprint 2 tiles on 29% of her eligible turns. But she ate no faster: 0.067 vs 0.070 pearls per round alive
(p .81). Her length was unchanged at every checkpoint. In 3-5 of 55 games she sprinted toward an enemy just outside
her vision and died within 3 rounds. The queen is back to the 3x3 bubble (`QUEEN_SPRINT_RADIUS = 1`) and its tests.
Room tiles 20 stays.
