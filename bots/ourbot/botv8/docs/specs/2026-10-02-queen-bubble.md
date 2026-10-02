# Spec: the queen's 3×3 bubble, and no portals for the queen (botv5)

Date: 2026-10-02
Branch: `feat/botv5-queen-bubble` (worktree `../unsw_battlecode-bubble`), branched off `feat/botv5-distress` (a9a8229), which sits on `feat/botv5-sonar`. Stacked so the three branches merge in order without conflicts in `movement.py`.
Status: approved by the user ("yeah go ahead. no going through portals, queen should never go through a portal. known exit or unkown ."); implementing.

## What the user said (verbatim)

> And also another change which ig is a major source of deaths, the queen is not allowed to move outside the 3*3 bubble around her head,  for pearl or exploring(for defense she can). like normal snakes are allowed to move till their vision radius 7*7 it will be smaller for queen so she doesnt keep going into unfamiliar territory.

> yeah go ahead. no going through portals, queen should never go through a portal. known exit or unkown .

## 1. The bubble

**Rule:** a queen sprint sent through `movement.sprint_steps` (and so `movement.sprint`) never enters a tile farther than `pol.sprint_radius` from the tile her head started the turn on, measured as wrapped Chebyshev distance. New `Policy` field `sprint_radius`: NORMAL = `Constants.VISION_RADIUS` (3: the 7×7 view, which the "seen this round" rule already enforces, so normal dragons don't change), QUEEN = `hyperparameters.QUEEN_SPRINT_RADIUS` = 1 (the 3×3 bubble).

In `sprint_steps`'s per-step loop: stop before a tile outside the bubble (like the other "stop before it" rules). The end-of-turn checks then run on the prefix as before.

Covered (every queen sprint goes through `sprint_steps`): routes, nearest / remembered pearl, explore, patrol.
Not covered, by design:
- **defense** (`defense.end_tiles`, its own up-to-`DEFENSE_MAX_STEPS` sprint): the user's "for defense she can";
- idle, first turn, fallback, `_least_risky`, `trapped`: single steps, always inside the bubble.

What this means in play: she moves 1 step per turn along a straight path, 2 when the path turns inside the 3×3; she still plans towards targets anywhere (planning radii unchanged) and walks there a bubble at a time. Her turn always ends ≥ 2 tiles inside her 7×7 view.

Edge cases:
- a pearl 2 tiles away in a straight line takes 2 turns; pacing (never end on an unspawned target tile) is unchanged;
- a path whose first step is outside the bubble cannot exist without a portal, and the queen never crosses portals (§2), so the first step is always inside.

## 2. The queen never goes through a portal

**Rule:** the queen never steps across an edge that is a portal (`m.edge[slot] == 3`), whether its exit is linked (`nbr >= 0`) or unknown (`nbr == -2`), in any move, defense included. New `Policy` field `cross_portals`: NORMAL True, QUEEN False. (`cross_unknown_portals` stays; for the queen both are False.)

Where it applies:
1. **`movement.why_not`**: a portal edge and `not pol.cross_portals` → `"portal"`. This covers `can_move`, `first_safe`, `step`, first turn, idle, fallback (`fallback_dir` uses `can_move`), `_least_risky` (uses `why_not`), `trapped`/`last_resort` (the queen never trades anyway).
2. **`movement.sprint_steps`**: a portal edge with `not pol.cross_portals` → stop before it (at step 1: `[]`).
3. **Path searches**, so she never *plans* through a portal (else she would walk up to the portal and stall): `pathfinding.Search` and `pathfinding.bfs` get a keyword `portals: bool = True`; with False, an edge with `m.edge[slot] == 3` is not followed. `bfs`'s turn-cache key gains it (`(start, max_age, portals)`), so queen and normal searches never share a Search (only one policy runs per process anyway). Queen callers pass `portals=pol.cross_portals`: `pearls.find_nearest_pearl`, `pearls.find_remembered_pearl`, `routes.plan` (head search and every leg search), `explorer.explore_dir`, `patrol.target`. Normal dragons' searches are unchanged (`portals=True`).
4. **Her room check** (`safety._room_search` via `safe_check` / `_safety`, and `escape_check` if the queen calls it): with `not pol.cross_portals` the room search does not cross portals either, so "room" counts only space she can actually use. The safety cache key must distinguish it (it is per policy already if it includes `pol.name`; check).
5. **`defense.end_tiles`**: skip portal edges (it is queen-only; her hiding sprint never crosses a portal).

Not changed: enemy reach (`safety._can_reach`, `reach_set`, `enemy_check`): enemies still cross portals. `merge.walk_dir` / `astar_toward`: normal dragons only.

Edge cases:
- the explorer's targets include unlinked portals (exploring their exit): the queen already never targets them (`cross_unknown_portals` False); linked portals were never targets;
- a pearl reachable only through a portal: unreachable for the queen, so she ignores it;
- standing next to a portal is fine; only crossing it is refused;
- a map where her only way out is a portal: no legal step → `trapped` (split, then nothing).

## 3. Files

| file | change |
|---|---|
| `policy.py` | `sprint_radius`, `cross_portals` |
| `hyperparameters.py` | `QUEEN_SPRINT_RADIUS = 1` |
| `movement.py` | `why_not` (portal), `sprint_steps` (bubble + portal) |
| `pathfinding.py` | `Search` / `bfs` `portals` keyword |
| `pearls.py`, `routes.py`, `explorer.py`, `patrol.py` | pass `portals=pol.cross_portals` |
| `safety.py` | room search without portals for the queen |
| `defense.py` | `end_tiles` skips portal edges |
| `tests/` | bubble: queen sprint cut at Chebyshev 1 (straight and L-shaped paths), normal unchanged; portals: queen `why_not` refuses linked and unknown portals, sprint stops before a portal, BFS with portals=False doesn't cross, queen pearl search ignores a pearl behind a portal, defense end tiles skip portals, queen room search doesn't count tiles behind a portal; normal dragons still cross |

## 4. Measuring

The stacked branch against `feat/botv5-distress` (same arena setup as the sonar A/B: 13 maps × both colours, plus botv4), counting wins, the queen's death round and reason, and her fallback rate (she moves less per turn, so idle/fallback may rise).
