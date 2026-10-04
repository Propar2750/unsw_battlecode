# Spec: find_nearest_probable_pearl, and PEARL_RADIUS 8

Date: 2026-10-04
Branch: `feat/probable-pearl` (off main afdab65), worktree `../unsw_battlecode-probable-pearl`

## What the user said (verbatim)

> im thinking before exploring i have a target_abt_to_spawn_pearl , which is basically targetting a pearl that is either a) far away that it remembers is about to spawn by the time it reaches there or b) it does not know the path to reach a pearl that it sees . these two cases are not being handled anywhere we need to think about handling of these cases

> okay i am gonna make find_nearest_probable_pearl as a second priority after find_remembered_pearl . find_nearest_probable pearl will create the target of a pearl which is not in blacklist and it thinks will spawn by the time it gets there(so in practicality it must spawn with 30-35 rounds), or it was last seen a lot of rounds ago (twice the limit of the find_remembered_pearl) . this pearl will be the nearest pearl but it can be far away it will count it as the target and go till that tile is in its vision (after which it forgets that it was a target and the turns fall through normally, and ig also in between if any high priority thing comes up it will forget that it will stop chasing that target for a moment. and yeah. this shall be after exploring so when u dont have any good explore target you will go through with this behavior. you will use a* to find the path and if u rnt able to complete a* i think u will be able to given the c++ switch then just walk towards there , is this scope and behavior clear? ask any questions . not in scope :- pearl we can see but have no path to

Answers to the design questions:

- Placement → **After explore (Recommended)**
- Blacklist → **veto + claims + own list (Recommended)**
- Give up → **A\* UNREACHABLE → blacklist (Recommended)**
- Movement → **Sprint with room check (Recommended)**

> what is your definition of unreachable why are their 3 possible a* tries with different tiles
> 2. update with the recent branch, queen patrol is removed and routes shd be looking more than 5 steps out.
> 3. dont blacklist the tile if a dragon is in the way, wait it out and take some fallback moves for 5 turns if it is still blocked during all those 5 turns in one strectch then blacklist it. blacklist it after that.

- Routes radius → **In this branch**; tries per turn → **One try per turn (Recommended)**
- Radius → "Route_radius = 8 ; Pearl_Radius increase as well"

> yes just raise pearl_radius to 8, go ahead

Out of scope (user): a pearl we can see but have no path to.

## Part A: PEARL_RADIUS 5 → 8

`hp::PEARL_RADIUS` (steps along the BFS path, fog counted as open) goes from 5 to 8. No new constant. Effects:

- `routes::candidates` (routes.cpp:63): pearl candidates up to 8 steps (the 7-candidate cap is unchanged).
- `pearls::find_nearest_pearl` (pearls.cpp:58): up to 8 steps.
- `pearls::find_remembered_pearl` (pearls.cpp:86) and `_remembered_in_reach` (pearls.cpp:122): the lower bound
  moves, so remembered pearls are only taken at 9..12 steps (`MEMORY_PEARL_RADIUS` stays 12).

pt_* tests that pin 5 follow the new value.

## Part B: find_nearest_probable_pearl (module `probable`)

New files `probable.hpp` / `probable.cpp`, namespace `probable`. Normal dragons only (the queen does not call it).

### Turn order (normal_turn::execute_turn)

`routes → find_nearest_pearl → find_remembered_pearl → explore → probable → _fallback`

It runs inside the existing `if (head >= 0 && !tiles.empty())` block, after the explore block, gated by
`hp::PROBABLE_PEARL`. If it sends a move the turn returns `"probable"`; otherwise the turn goes on to `_fallback`.
Any earlier step that acts (attack, defense, split, routes, nearest, remembered, explore, ...) takes the turn and
leaves the probable state untouched.

### State (per dragon process, `inline` globals like `normal_turn::pocket_left`)

- `int target = -1;` the current target tile, -1 none.
- `int blocked = 0;` consecutive runs of this step where the target was cut off only by dragons.
- `PyDict<int, int> blacklist;` tile → last round it is skipped (the `pearls::veto` convention:
  a tile is blacklisted while `blacklist.get(i, -1) >= now`).

`pt::reset()` (tests/pt_fake.hh) resets all three.

### Candidates

Tile `i` is a candidate when all of these hold:

1. `i` is in `m.pearl_tiles`;
2. `i` is not in the 7×7 view: torus `|dx| > 3 or |dy| > 3` from the head (what "in its vision" means);
3. not blacklisted by us, not vetoed (`pearls::veto.get(i, -1) < now`), not claimed
   (`pearls::claimed.get(i, -1) < now`);
4. one of:
   - **(i) spawns in time:** with `d = torus_dist(head, i)`, `free = free_steps(length)`,
     `eat = now - 1 + ceil(d / free)` (the round we'd step on it, same convention as routes / pearls),
     `0 < m.next_spawn[i] <= min(eat, now + PROBABLE_SPAWN_HORIZON)`.
     A countdown that already fired while nobody watched (`next_spawn <= now`) passes too.
   - **(ii) stale:** `now - m.last_seen[i] >= PROBABLE_STALE_ROUNDS`.
     Since symmetry (docs/specs/2026-10-04-symmetry.md): only for a tile we have seen (`last_seen >= 0`). A never-seen
     pearl tile is a mirror tile with a copied timer, and counts by rule (i) only (user: "it should go for a probable
     pearl in the symmetric area , due to the pearl counter only").

`length` is `body_tiles.size()`.

Pick: smallest `torus_dist(head, i)`, ties to the lower tile index.

### One run (`bool act(ct, m, body_tiles, head, now)`, true iff a move was sent)

1. `head < 0` or empty body: return false, state untouched.
2. If `target >= 0`:
   - in view → `target = -1, blocked = 0`, return false (this turn falls through to `_fallback`; the near-pearl
     steps own the tile from now on);
   - blacklisted / vetoed / claimed since it was picked → `target = -1, blocked = 0` and go on to step 3.
3. If `target < 0`: `target = pick()`, `blocked = 0`. No candidate → return false.
4. `astar(m, head, target, now, 0, max_nodes = m.w * m.h)` (A\* can then always finish, so TOO_COSTLY should not
   happen):
   - **FOUND:** `blocked = 0`; `movement::sprint(ct, m, body_tiles, head, path, now, {target}, true, POL)`
     (room-checked, like explore). Non-empty → return true. Empty (no safe prefix) → return false, target kept.
   - **UNREACHABLE:** run A\* again with `ignore_dragons = true`.
     - still UNREACHABLE (walls / unseen portal exits cut it off) → blacklist `target` until
       `now + PROBABLE_BLACKLIST_ROUNDS`, `target = -1`, `blocked = 0`, return false.
     - otherwise (only dragons cut it off) → `blocked += 1`; if `blocked >= PROBABLE_BLOCKED_TURNS` blacklist it
       the same way and clear `target` and `blocked`. Return false (fallback move this turn).
   - **TOO_COSTLY:** one greedy step: among d = 0..3 with `n = m.nbr[head*4+d] >= 0`,
     `torus_dist(n, target) < torus_dist(head, target)`, `movement::can_move(m, head, d, now, POL)`,
     `!safety::portal_check(d)`, `!enemy_check`, `!friendly_check`, and
     `safe_check(m, body_tiles, {n}, now, false, POL) != NO_WAY_BACK`: the one with the smallest torus distance
     (ties to lower d) → `movement::step`, return true. None → return false. `blocked` unchanged.

One A\* target per turn: a walled-off tile costs one fallback turn, and the next run picks the next tile.

### pathfinding::astar: `ignore_dragons`

New trailing parameter `bool ignore_dragons = false`. When true, no other dragon blocks any step (the first
step's "seen this round" rule included); our own body (time-aware) and `m.reserved` still block. Existing callers
are unchanged.

### Hyperparameters (hyperparameters.hpp, and pt_fake.hh's hp list)

| name | value | meaning |
|---|---|---|
| `PEARL_RADIUS` | 8 (was 5) | Part A |
| `PROBABLE_PEARL` | true | the step on/off |
| `PROBABLE_SPAWN_HORIZON` | 35 | rule (i): spawn at most this many rounds from now |
| `PROBABLE_STALE_ROUNDS` | 50 | rule (ii): 2 × `MEMORY_PEARL_BUDGET` |
| `PROBABLE_BLACKLIST_ROUNDS` | 20 | blacklist length (same as `PEARL_VETO_ROUNDS`) |
| `PROBABLE_BLOCKED_TURNS` | 5 | dragon-blocked runs in a row before blacklisting |

### DEBUG logs (`config::DEBUG` only)

- `PROBABLE target <idx> <rule i|ii> <torus dist>` when a target is picked;
- `PROBABLE drop <view|veto|claim|black>` when a held target is dropped;
- `PROBABLE wall <idx>` / `PROBABLE blocked <idx> <count>` / `PROBABLE blacklist <idx>`;
- `PROBABLE greedy <idx> <d>` on the TOO_COSTLY step.

## Behaviour and edge cases

- Fires only on turns explore returned nothing: no never-seen tile and no unknown portal exit within 20 steps, or
  every first step unsafe. So mostly mid/late game, once the neighbourhood is mapped.
- The target sticks: no re-pick for a nearer tile while one is held. Turns taken by higher-priority steps don't
  change `target` or `blocked`.
- In-view drop: that turn returns false. Next run, the dropped tile is fresh (`last_seen == now`), so it fails
  (ii) and only comes back through (i).
- An unseen-spawn target (`next_spawn <= now`, not seen since) is a real pearl only ~60% of the time
  (splitting.md); a miss costs the walk until the tile is in view.
- Never-seen spawn tiles (`last_seen == -1`, e.g. mirror tiles once `feat/symmetry` lands) pass (ii) from round 49.
- A\* treats fog as open and doesn't cross unseen portal exits (`nbr == -2`): a tile reachable only that way is
  "walled off" and blacklisted.
- `ignore_dragons` also ignores a dragon right next to our head, so a target cut off only by an adjacent dragon
  counts as dragon-blocked, not walled.
- `blocked` counts runs of this step, not rounds: a FOUND run resets it, turns taken by other steps don't touch it.
- A tile that is a pearl remembered present (`pearl[i] == 1`) only qualifies through (ii) (strictly the two rules).
- The step does not claim its target.
- No candidate at all → returns false and `_fallback` runs as before.

## Delivery (atomic commits on feat/probable-pearl)

1. `hyperparameters: PEARL_RADIUS 8` + the pt_* tests that pin the radius.
2. `pathfinding: astar ignore_dragons` + pt_pathfinding tests.
3. `probable: find_nearest_probable_pearl` (module, hyperparameters, pt_fake.hh reset/hp list) + tests/pt_probable.cp.
4. `normal_turn: probable step after explore` + pt_normal_turn tests.

Gate: `bots/ourbot/run_tests.sh` passes after every commit. Then measure on the v23 ladder re-run bench: how often
the step fires, fallback rate, how often a target turns out to be a real pearl, pearls eaten per dragon, and how
many more turns routes / nearest take with radius 8 (the bench is biased for win counts; judge those by the ladder).
