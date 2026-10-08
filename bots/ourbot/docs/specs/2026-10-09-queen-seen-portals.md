# Spec: the queen crosses a portal whose exit she sees this round

Date: 2026-10-09
Branch: `feat/queen-seen-portals`

## What the user said (verbatim)

> I need to make an change w ehad told queen to not explore portals due to the reason that we would not know what is on the other side - but we shd explore it if we know what is on the other side -i.e. if the portals other side is also in our vision and we can imagine looping around (targetting the map stripes)

Answers to the follow-up questions:

- When does the queen know the other side? **Linked + exit seen now** (both ends linked and the exit tile is in her
  vision this round).
- Which queen behaviour may cross? **All queen pathing.**
- "map stripes" = **the map whose name is stripes**.
- Design (all four parts, defense included): "go ahead with the change".

## Why

On ladder Stripes (24 x 12) six of the eight portal pairs have both ends side by side (pairs 0, 1, 2, 3, 6, 7; e.g.
north of (3,1) <-> north of (4,1)). The queen always sees both ends, but today she treats every portal as a wall, so
these stripe gates are closed to her.

Today two separate rules stop her:

1. `policy::QUEEN.cross_portals == false`: every queen search (`pathfinding::Search` with `portals=false`: explore,
   pearls, routes, ally_closer, room checks), `movement::why_not` and `movement::plan_turn` refuse a portal edge.
2. Enemy level E4 (`safety::portal_side`): a tile with any portal edge counts as dangerous, so she won't end a step on
   the entrance or the exit tile. `defense::flag_ends` uses the same rule, and `defense::end_tiles` never crosses a
   portal.

## Definition

`bool mapping::Map::portal_exit_seen(int slot, int now) const` — true iff

- `0 <= slot < 4n`,
- `edge[slot] == 3` (portal),
- `nbr[slot] >= 0` (linked; -2 unknown exit and -1 are false),
- `last_seen[nbr[slot]] == now` (the exit tile is in our own 7x7 vision this round; only `Map::update`'s vision sets
  `last_seen`, so sonar and symmetry never make it true).

A portal linked by symmetry (`symmetry.cpp` mirror links) counts once its exit tile is in view.

## Change

1. **`mapping`**: add `portal_exit_seen` (declared in `mapping.hpp`, next to the index helpers).
2. **`pathfinding::Search`** (`_expand_start` and the main loop, `pathfinding.cpp`): when `portals == false`, a portal
   edge (code 3) is followed iff `portal_exit_seen(slot, now)`. Everything else about the skip stays: code 0 for
   `known_only`, unlinked portals (`nbr < 0`) never followed, `unseen_skipped` as today. `now` is the Search's own
   `now`. `portals == true` is unchanged.
3. **`movement::why_not`**: `!pol.cross_portals && edge == 3 && !portal_exit_seen(slot, now)` -> "portal".
   **`movement::plan_turn`** stage A: break before a portal edge only when `!portal_exit_seen(slot, now)`.
4. **`safety::portal_side(m, idx, now)`**: gains `now`; a portal edge `s` of `idx` makes it a portal side unless
   `portal_exit_seen(s, now)`. Callers: `enemy_check`, `enemy_check_pre` (E4), `defense::flag_ends`.
   **`defense::end_tiles`**: a portal edge is followed iff `portal_exit_seen(slot, now)` (all its other rules stay:
   tiles seen this round only, etc.).
5. Header comments that say "the queen never crosses a portal" / "never across a portal" are updated to say
   "unless its exit is seen this round".

`portals == true` callers (NORMAL), `astar` (already crosses linked portals), `movement::portal_step` (the trapped
queen's last resort) and `policy::QUEEN`'s fields are unchanged. `cross_unknown_portals` stays false for the queen.

## Behaviour

- **Linked portal, exit in view now, exit tile free** -> the queen may plan through it: explore can target unseen
  tiles behind it, pearl/route searches count pearls behind it, room checks count tiles behind it, and she may end a
  step on the entrance or exit tile (E4 no longer flags it).
- **Linked portal, exit not in view this round** (Stripes' far pairs 4/5: (2,5)<->(20,7)) -> wall, as today; E4 still
  flags the tile.
- **Unlinked portal** (`nbr == -2`) -> wall, as today; E4 still flags it; `cross_unknown_portals` false.
- **A dragon on the exit tile this round** -> blocked by the usual occupied-tile rule (`can_enter`, why_not "dragon").
- **A tile with two portal edges, one exit seen, one not** -> still a portal side (the unseen one flags it).
- **Fog behind the exit** -> the room check's fog rules apply as on any tile (R2/R3 for the queen).
- **NORMAL dragons** -> no change.
- **Caches**: safety caches are cleared every turn and the Search cache resets with the Map, and `now` is fixed within
  a turn, so no result depends on a stale `last_seen`.

### Why E4 may be relaxed

E4 exists because an enemy can step out of a portal next to the queen without being seen. If the exit tile (the tile
an enemy would be standing next to on the other side) is in view this round, any enemy that can come through within a
step is in `enemy_view`, so the normal enemy reach check covers it.

## Tests

- `pt_queen_bubble.cp`, `pt_queen_survival.cp`: existing "queen refuses portals" tests keep passing for unknown exits
  and linked exits not in view (set `last_seen` of the exit to something other than `now` if a test relied on it).
- New tests:
  - `portal_exit_seen`: false for non-portal, unlinked, exit seen last round, out-of-range slot; true when linked and
    exit seen now.
  - Search with `portals=false` crosses a linked portal with a seen exit, not one with an unseen exit.
  - `why_not(QUEEN)` == "" across a seen-exit portal, "portal" across an unseen-exit one; `plan_turn` (QUEEN) goes
    through a seen-exit portal.
  - `portal_side(m, idx, now)`: seen-exit portal -> false; unseen-exit -> true; two portal edges, one seen -> true.
  - `defense::end_tiles` reaches the far side of a seen-exit portal.
- Gate: `bots/ourbot/run_tests.sh`.

## Measurement (after merge)

Ladder re-run bench on Stripes games (CLAUDE.md: ladder replays over local bots): queen portal crossings, queen pearls
per 100 rounds, queen deaths within 3 rounds of a crossing.

## Notes from the implementation (2026-10-09)

- **Queen bubble:** `plan_turn` measures `QUEEN_SPRINT_RADIUS` (1) from her start head to the exit tile, so she only
  steps through a portal whose exit is within Chebyshev 1 of her head (true for every Stripes side-by-side gate).
  A seen exit farther away is planned through by the searches but refused at `plan_turn` (FAIL_NO_STEP; the producer
  falls through to its next option). Left unchanged.
- **`movement::boxed_after`** (early distress) still counts every portal edge as closed; not in this spec.

## Local check (lab/seenportals, 2026-10-09)

Self-play A/B on local `maps/stripes.map` (same walls and portals as the ladder copy; the ladder copy in
`lab/issue21/stripes_ladder.map` has no pearl tiles, so nothing grows on it), branch tip 1734a59 vs main f6847c4,
3 repeats x 2 colours:

| | branch | main |
|---|---|---|
| wins | 5 | 1 |
| queen portal crossings per game | 8-18 | 0 (one at r124, the trapped `portal_step`) |
| queen alive at the end | 2 of 6 | 0 of 6 |
| queen death rounds | 59, 67, 86, 143 | 34, 39, 69, 83, 110, 125 |

She uses gates 2 ((12,1)/(13,0)) and 3 ((10,11)/(11,10)) back and forth, farming the pearl pockets behind them.
Six games of self-play, so only "it fires and doesn't obviously hurt"; the ladder is the real test.
