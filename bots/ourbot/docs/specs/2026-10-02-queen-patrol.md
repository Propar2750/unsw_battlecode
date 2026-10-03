# Spec: the queen patrols for pearls (botv5)

Date: 2026-10-02
Status: implemented on branch `feat/botv5-queen-patrol`

> **Revamped by [2026-10-02-queen-cpu.md](2026-10-02-queen-cpu.md) §2:** `PATROL_RADIUS` is now 15, there are pearl tiles only (no oldest-seen target), and with nothing to patrol to the queen idles: one step that passes her enemy and room checks.

## What the user said (verbatim)

> for the queen dont consider portals as validate candidates so that they are not chosen and hence it doesnt fallback and just chooses an unexplored edge.

Unlinked portals were already excluded for the queen (`explore_dir` skips them under `QUEEN`). A diagnosis on `stronghold` and `trauma` (4 games against botv4) showed why she still fell back. On those turns, her whole reachable area (about 262 of 1,152 tiles) was fully seen: no never-seen tile and no unseen edge she could walk to, at any distance. The only ways out were 1–2 portals with unseen exits. So there was no unexplored edge to choose.

Answer to the question asked:

> Patrol for pearls

## Behaviour

New step **3b** in `queen_turn.execute_turn`, after exploring and before the fallback:

> defense → pearls → explore → **patrol** → fallback

`patrol.target(m, tiles, head, now, length) -> (tile, path) | None` picks where to go:

1. **The area she can reach:** this turn's head BFS (normal movement rules), at most `PATROL_RADIUS` (40) steps.
2. **Pearl tiles she knows** (`m.pearl_tiles`) in that area, each given the round she'd eat there:
   - `arrive = now + ceil(d / free_steps(length)) - 1`, from her walking distance `d`;
   - `spawn = now` if a pearl is on it (`m.pearl`), else `m.next_spawn` if it's above 0, else the tile is skipped (it never spawns, or its countdown is unknown);
   - `eat = max(arrive, spawn)`.

   The target is the tile with the smallest `eat`; ties go to the smaller `d`, then BFS order.
3. **No known pearl tile in the area:** the tile she saw longest ago (smallest `m.last_seen`, at least 0), to refresh it; ties go to the nearer tile.
4. **Nothing at all** (no other tile reachable): `None`.

**Sending:** `movement.sprint_steps(..., room_check=True, pol=QUEEN)` on the BFS path.
- For a pearl tile it's paced (`targets={tile}`): she doesn't stand on the tile before its pearl spawns. The oldest-seen tile isn't paced; pacing would stop her ever stepping on it.
- The end of her move must pass her enemy check and her room check.
- If the prefix is non-empty she moves (1 step through `movement.step`, more through `actions.moves`) and the turn returns `"patrol"`. Otherwise she goes to the fallback.

Under DEBUG it logs `PATROL <round> <tile> eat=<round>|oldest=<round> d=<steps>`.

## Hyperparameters

| Name | Default | Meaning |
|---|---|---|
| `PATROL_RADIUS` | 40 | Walking steps the patrol looks within |

## Edge cases

- **A pearl tile she'd reach before it spawns:** she walks towards it, and pacing stops her one step short of standing on it.
- **A remembered pearl that's gone:** when she sees the tile empty, `Map.update` clears it, and the next turn picks again.
- **Normal dragons don't patrol.** Their "nothing to do" fallback is still open (fallback spec).
- **The head unknown, or no body:** patrol is skipped.
- **CPU:** one BFS up to 40 steps, shared with this turn's other searches, plus at most `SPRINT_MAX_CHECKS` end checks.

## Results against botv4 (scratch, nothing committed)

12 games: stronghold, trauma, default, schooltime, big_empty and trophy × both colours, unswbc 1.2.3. The queen played 2,513 turns:

| Outcome | Turns |
|---|---|
| patrol | 777 |
| route | 519 |
| explore | 409 |
| defense | 302 |
| pearl | 258 |
| **fallback step** | **150 (6.0%)** |
| **split** (no legal step, the last fallback rung) | **95 (3.8%)** |
| sent nothing | 3 |

- **Her fallback in total:** 248 turns (9.9%), down from 37% on the same maps before the patrol.
- **On `trauma`:** her fallback share fell from 72–75% to about 10%.
- No tracebacks.
- **Still above the 1% target:**
  - the 150 fallback steps are turns where the patrol's step failed her enemy or room check;
  - the 95 splits are turns with no legal step at all.

## Tests

- The earliest eat round wins over a nearer pearl that spawns later.
- A pearl on the board wins over a spawn tile due later.
- With no known pearl tile, the oldest-seen tile is chosen.
- `execute_turn` returns `"patrol"` when there's nothing to explore and a pearl tile is in reach, and `"fallback"` when the patrol step fails her checks.
