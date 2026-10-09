# Spec: ally / enemy "near" = within 3 walking steps of the collision tile

Date: 2026-10-09
Branch: `feat/attack-near-3`

## What the user said (verbatim)

> in find_attack and find_trade ; we calculate if an enemy within 3 walking steps of the place of head death. then it
> is considered as a valid enemy or friend. basically the place of collision should be within 3 walking distance from
> the enemy of friendly for them to be considered instead of just in vision. if our friendly is more than 3 away it
> doesnt count.

Answer to "sonar reports?": **b**: a report counts only if its tile is within 3 walking steps of the collision tile.
Then: "b, go ahead".

## Why

Both drop rules ask who will eat the drops of a head-on hit. Today "near" is "anywhere in our 7x7 view", which counts
an ally (or enemy) 6 steps away, or behind a wall, the same as one next to the hit.

## Scope

In: `attacking::find_attack` (its `_enemy_eats_drops` gate, spec 2026-10-09-attack-enemy-drops §2.1) and
`attacking::find_trade` (#37). Out: `find_tail`, `kill_queen`, `child_sure`, the payoff formulas, callers.

## Design

### 1. `hp::DROP_NEAR_STEPS` (hyperparameters.hpp)

`inline int DROP_NEAR_STEPS = 3;` next to `ATTACK_ENEMY_DROPS`.

### 2. `attacking::near_collision(m, from, target, now)` (public, attacking.hpp)

True when a dragon whose head is at `from` can walk onto the collision tile `target` in at most `DROP_NEAR_STEPS`
steps. The target tile is occupied by the enemy head, so a search can't enter it: the walk is measured to a
neighbour `nb` of `target` (`m.nbr[target*4+d]`, d = 0..3, `nb >= 0`) that has an edge back into `target`
(`m.edge[nb*4+d2] != 0` where `m.nbr[nb*4+d2] == target`, as in `_sprint`), and `nb` must be reached by the plain
search from `from` with `dist <= DROP_NEAR_STEPS - 1`.

The search is the plain one `pearls::plain_dist` uses: `pathfinding::bfs(m, from, now, {}, DROP_NEAR_STEPS - 1)`
(defaults otherwise: portals on, bodies block time-aware). It is the shared per-turn cached search, which may have run
further for another caller, so the `dist <= DROP_NEAR_STEPS - 1` check is explicit.

Edge cases:
- `from < 0` or `target < 0`: false.
- `from` next to `target` (dist 0 to a neighbour): true (1 step).
- `from == target`: false (not a different dragon's head; callers never pass it).
- The dying enemy's body blocks the search like any body, so an ally behind it reads as farther than it will be
  once the body is gone. This errs towards "not near".
- Unseen tiles / unlinked portals: as the plain BFS treats them.

### 3. Heads that count

- **Ally:** each distinct tile in `m.ally_heads` (a map under 7 wide or high can list a head twice: once each). The
  queen counts, as today.
- **Other enemy:** each enemy head in `m.enemy_view` (`occ & 4`) whose id (`occ >> 5`) differs from the target's.
  An enemy with only body tiles in view no longer counts (its head can't be measured).
- **Report:** each tile in `intel::board.reported`, searched from that tile, except a tile equal to `target` or a
  tile seen this round holding the target dragon (`last_seen == now`, `occ >> 5 ==` target id): those are the target
  itself. Replaces `safety::_report_near` in both functions (`_report_near` stays for its other callers).

### 4. `find_attack`

`_enemy_eats_drops(m, head, target, now)` becomes: `ATTACK_ENEMY_DROPS` on, **no ally head near_collision the
target**, and **another enemy head or a report near_collision the target**. Everything else unchanged (order,
`drop_vetoes`, payoff `b - L - ceil(b/2) - ceil(a'/2) >= 0`). The `head` argument is no longer needed by the gate.

### 5. `find_trade`

Unchanged up front: `TRADE_ATTACK` off, `head < 0`, empty body: None.

Candidates: every enemy head in `m.enemy_view` with a length record and `b <= my_length`, sorted (b, tile)
descending (find_attack's order; a head listed twice is tried once). For each, in order, take the first where:
1. an ally head is `near_collision` the target,
2. no other enemy head and no report is `near_collision` the target (§3),
3. `sprint_attack_viable` gives a non-empty sprint, and `hit_length` of its path is set,
4. the payoff holds: `b + ceil(b/2) + ceil(a'/2) - my_length > 0`.
Else None.

Behaviour change: a second enemy anywhere in view no longer blocks the trade; it blocks it only if its head (or a
report) is within 3 steps of the collision tile. An ally in view but 4+ steps away no longer enables it.

### 6. Tests (`tests/pt_attacking.cp`)

Update the find_trade and drops-gate tests whose meaning changed (e.g. `not_with_a_second_enemy_body_in_view`,
`not_with_a_report_in_the_box`, `needs_an_ally_head`). Add: `near_collision` 1/3/4 steps, wall in between, `from <
0`; find_trade with the ally 4 steps away (None) and 3 steps away (fires); find_trade with a second enemy far in view
(fires) and within 3 (None); a report at the target tile is ignored, one 3 away blocks; find_attack's gate with an ally
in view but 4 away (gate on) and 3 away (gate off).
