# Spec: queen survival — portal-side tiles, portals as a last resort, a clear ring round her head, defense never hides in a trap (botv5)

Date: 2026-10-02
Branches (stacked, one per fix, each off the previous): `feat/botv5-queen-portals` (§1, §2) off `feat/botv5-queen-split` (58797eb) → `feat/botv5-queen-ring` (§3) → `feat/botv5-defense-traps` (§4). Worktree `../unsw_battlecode-surv` (the branches are created in turn there).
Status: approved by the user (the four changes and the answers below); implementing.

## What the user said (verbatim)

> 3 changes that i can see, firstly never stand on a portal adjacent tile
> secondly tell friendly dragons to avoid going near queens head maybe consider those tiles blocked in the map itself so that all the functions are able to follow this - basically never go adjacent to queens head
> 3. defense should also run safety_check and not just go the farther tile from enemy, safety check if definitely trapped that tile should never be chosen. 4. avoid going into portal at all costs but if u have no remaining option than u shd go into portal. rather than no action , like its below splitting asw and yeah. take any valid move if u can bruh

Answers to the questions asked:
- **Portal-side tiles when every option is one:** "Allowed when nothing else (Recommended)".
- **A normal dragon whose only legal move is next to the queen's head:** "Step next to her". (Superseded by the §3 amendment: "an normal bot shd rather die then go to our queen adjacent tile".)
- **Defense when no checked tile passes "not definitely trapped":** "then if some tiles had returned maybe trapped prioritize those tiles. and yeah we generally wont be able to ensure safety so just take the best possible decision to maximize living chances."

Why (replay study of 23 queen deaths vs botv4, 2026-10-02): defense picked room=0 tiles (safe class always beat the flagged one, the fallback pick was the tile farthest from threats, usually a kelp dead end) in 8 deaths; with the queen splitting, she is often length 2-3 and got boxed in by our own small dragons (stronghold r233: friendlies on 3 sides, can't split, distress needs a split).

## §1. The queen avoids portal-side tiles (branch `feat/botv5-queen-portals`)

**Portal-side tile:** a tile with at least one portal edge (`m.edge[t*4 + d] == 3` for some d): an enemy can come out of the portal next to her without ever being in her view.

**Rule:** the queen ends a turn on a portal-side tile only when nothing else is possible. Implemented the same way as the sonar reported-danger rule (sonar spec §6), so every planner gets it for free:
- new `Policy` field `avoid_portal_tiles` (NORMAL False, QUEEN True);
- `safety.portal_side(m, idx) -> bool` (False for idx < 0);
- `safety.enemy_check` / `enemy_check_pre` flag idx when `pol.avoid_portal_tiles and portal_side(m, idx)`, evaluated **outside** the turn cache and before the no-enemy-in-view early exit, exactly like `reported_danger`; `enemy_check_pre(..., reported=False)` leaves it out too (rename the keyword's meaning in the docstring: "extra non-sighting dangers": reported enemies and portal sides);
- defense: trigger unchanged (enemies in view only); its `flagged` set for choosing adds portal-side end tiles, as it does reported-danger tiles.

Result: routes / pearls / explore / patrol (first-step avoid sets and sprint end checks), idle, first turn, fallback (`fallback_dir` leaves flagged steps out, then SPLIT → her `_least_risky` ranks flagged last) all avoid portal-side tiles and take one only when nothing else passes.

Edge cases: the tile she stands on now being portal-side does not matter (only where she ends the turn); unknown edges (edge 0) are not treated as portals; normal dragons unchanged.

## §2. Portals as the queen's last resort (same branch)

`movement.trapped` for the queen becomes (user: "below splitting"; "take any valid move if u can"):
1. split `QUEEN_FALLBACK_SPLIT` if legal (+ distress, unchanged);
2. **portal step**: a step from her head across a portal edge (`m.edge[head*4+d] == 3`), linked or unknown exit, whose landing tile (if linked: `m.nbr[slot] >= 0`) is not kelp, not our body and not a dragon seen this round (`pathfinding.can_enter`); linked exits first, then unknown (`nbr == -2`), N, E, S, W order. Sent with `actions.move`. Returns `"portal"`;
3. nothing.

Normal dragons' `trapped` is unchanged here (they may cross portals anyway).

Edge cases: a linked portal whose exit tile holds a dragon: skipped; head unknown: no portal step; `queen_turn` returns `"portal"` from the paths that call `trapped` (first turn, fallback 4.3), and DEBUG logs `QUEEN portal <round> <d>`.

## §3. A clear ring round the queen's head (branch `feat/botv5-queen-ring`)

**Ring:** the 4 tiles next to the queen's head (`m.nbr[q*4+d] >= 0`), using her position **as of this round** only: seen in our own view this round, or heard by sonar with age 0 (she moves before all our other dragons, so that is exact). Older positions do not make a ring (a dragon close enough to block her sees her).

**Rule:** normal dragons treat ring tiles as blocked "in the map itself" (user), so every function follows it:
- new `Map` attribute `reserved` (a set, empty by default), filled once per turn for normal dragons by `intel.board` right after its update (cleared each turn; never filled in the queen's process);
- `pathfinding.can_enter` returns False for a tile in `m.reserved` (so `movement.why_not` → `"queen"`, BFS/A*, room searches all treat it as a wall);
- `movement.sprint_steps` stops before a reserved tile (it reads occ directly);
- `defense` is queen-only and unaffected.

**Last resort (user: "Step next to her"):** `movement.trapped` for a normal dragon becomes:
1. **ring step**: a step onto a reserved tile that is otherwise legal (not kelp, not our body, no dragon seen this round, not an unknown portal... i.e. `why_not` with the reservation ignored); `actions.move`; returns `"ring"`;
2. split all but 2 if legal (unchanged);
3. trade into an adjacent enemy head (unchanged);
4. nothing.

Edge cases:
- a normal dragon already standing next to her: it simply can't step onto another ring tile; moving away is allowed;
- the queen's own split child born next to her head (coiled): it is a normal dragon and avoids the ring from its first turn (first_turn uses can_move);
- the queen dead / unknown this round: no ring;
- the enemy queen: no ring (ours only).

### Amendment (2026-10-02): no ring step, not even as a last resort

The user changed their mind (verbatim):

> an normal bot shd rather die then go to our queen adjacent tile

This supersedes the earlier answer "Step next to her" and the **Last resort** list above. A normal dragon never steps onto a ring tile (`m.reserved`), not even when trapped. `movement.trapped` for a normal dragon is now:
1. split all but 2 if legal (unchanged);
2. trade into an adjacent enemy head seen this round (unchanged; it trades even when that enemy head stands on a ring tile, since that tile holds the enemy head, not a free ring tile);
3. send nothing (the engine kills it).

`movement.ring_step` and `why_not`'s `ring=` keyword are removed (nothing else used them); `trapped` no longer returns `"ring"`, and neither does `normal_turn.execute_turn`.

Edge cases: a dragon boxed in by kelp/bodies whose only otherwise-legal step is a ring tile, too short to split and with no enemy head next to it, sends nothing and dies; one that can split splits; a friendly head on the ring tile is never a trade target (unchanged).

## §4. Defense never knowingly hides in a trap (branch `feat/botv5-defense-traps`)

`defense.choose` is replaced. Candidates = defense's end tiles. Each checked candidate gets a **trap class** from a raw room search of the body she'd have there (`ends[e][2]`), with her policy's room threshold and portal rule but **without** mapping unknowns to ROOM/NO_WAY_BACK:
- `ROOM`: room found (trail tile or `room_tiles` reached);
- `MAYBE`: no room found, but an unseen edge was left out (`UNKNOWN_NO_PATH`): maybe trapped;
- `TRAPPED`: no room, nothing unseen: definitely trapped.
Expose it as `safety.trap_class(m, body_tiles, now, *, pol) -> (code, tiles reached)` (cached like the other room searches).

Order of room checks: candidates pre-sorted by (flagged, −dist, steps, path order) — unflagged first, farthest from threats first; check them in that order, at most `DEFENSE_ROOM_CHECKS` (raise to 8), stopping early at the first unflagged `ROOM` (nothing can beat it).

Pick, among the checked candidates, the best by:
1. trap class: ROOM < MAYBE < TRAPPED (user: never definitely trapped when anything else exists; "maybe trapped" before trapped);
2. unflagged before flagged;
3. more tiles reached by the room search;
4. larger dist, then fewer steps, then path order.
Defense always sends its pick (user: "just take the best possible decision to maximize living chances"); it never returns False once triggered with end tiles.

The DEBUG line becomes `DEFENSE <round> <tile> safe=<0/1> trap=<ROOM|MAYBE|TRAPPED> reached=<n> dist=<d> steps=<n> checked=<n>`.

Edge cases: all checked candidates TRAPPED: the one whose search reached the most tiles; no candidate unflagged: the flagged one with the best class; CPU: at most 8 room searches (each ~1-5M points) per defense turn.

## Tests (per branch)

- §1: portal_side; queen enemy_check flags a portal-side tile with no enemy in view, NORMAL doesn't; enemy_check_pre == enemy_check with it; defense not triggered by a portal side alone but avoids it when triggered; idle/fallback take a portal-side step only when it is the only one.
- §2: trapped queen: split first; can't split → portal step (linked before unknown; occupied exit skipped); no portal → nothing.
- §3: ring from sight and from age-0 sonar, none from age 1; can_enter/why_not/sprint_steps/BFS treat ring tiles as walls for normals; the queen's process never fills it; trapped normal steps onto a ring tile before splitting.
- §4: trap_class codes; a ROOM flagged tile beats an unflagged TRAPPED one; MAYBE beats TRAPPED; among TRAPPED the most-reached wins; checks capped and early stop; existing defense tests updated to the new order (say which).

## Measuring

Combined with `feat/botv5-enemies-queen` like the earlier A/Bs, vs botv4, 13 maps × both colours: wins, queen deaths by reason, defense picks by trap class.
