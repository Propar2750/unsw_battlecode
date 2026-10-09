# Spec: the queen's stay (split 2 to wait a turn)

Date: 2026-10-09
Branch: `feat/queen-stay` (one branch, atomic commits, one merge)
Evidence: ladder 1508108 (Portals, ran v55), re-run `lab/rerun1508108` (500/500 identical). Memory: queen-tier2-gamble-1508108.

## What the user said (verbatim)

> implement one new thing in queen logic,
> if queen current length greater then equal to 4, then the current head position is also a possible end tile for the queen, this can be implemented in defense as well as in other position such as the current one, the queen could have made a split of 2 so that she could have waited one turn and the distress signal this turn would have made sure that she didnt have to split herself, or enter a certain death area
> Think about this properly and then implement it

Context (the question before it): "in round 385 she should have sent a distress signal, as above was certain dead end
for her, why did she move north?"

## The case

1508108 r385, queen len 36 at (21,11). E kelp, S (21,12) an ally's body, W her own body. Only N was legal, and N was a
DEAD_END at both fallback tiers (2 tiles). Staying put at (21,11) with allies open (tier 2) is ROOM: the room south of
her is behind the ally on (21,12). Today she can't stay (there is no "pass"; a move or a split is the only action),
so she stepped N, then W, then had no legal step at r388 and split 31.

## The mechanism

**Stay** = `SPLIT 2`. A split is the queen's whole action: her head does not move. She keeps `L - 2` (the child is her
last 2 segments, reversed, and takes its own turn later this round). So her current head tile is an end tile, reached
in 0 steps, with the body `tiles[2:]` (tail first: the first 2 tiles leave with the child).

Turn order (documentation/official/execution-order.md): dragons act in ascending id order; the queen (id 0 or 1) acts
first. A sonar she casts after her action reaches higher ids this round. So on a stay turn the named ally hears the
distress order and acts on it in the same round, and by her next turn its square is clear (or it died there).

### S1. New module `stay.cpp / stay.hpp` (namespace `stay`)

```cpp
inline constexpr int K = 2;                       // the stay's split size (MIN_SIZE)
// ct.get_length() >= 4, every tile of tiles known (>= 0), tiles non-empty, and actions::may_split(ct, K, false):
// the last slot below the unit limit stays the trapped split's (queen-slot reserve), never the stay's.
bool can(const unswbc::Controller& ct, const std::vector<int>& tiles);
// tiles[K:] (tail first, head last): her body after the stay. tiles.size() <= K: empty.
std::vector<int> body(const std::vector<int>& tiles);
// actions::split(ct, K); with call_distress, intel::board.call_distress(ct, m, head, now) (one adjacent ally, or no
// call when none is next to her). DEBUG: "QUEEN stay <round> <where> <L> <distress id|none|->", where = "fallback" or
// "defense", L = ct.get_length() at turn start, the last field "-" when call_distress is false.
void act(unswbc::Controller& ct, const mapping::Map& m, int head, int now, const char* where, bool call_distress);
```

### S2. Fallback (fallback.cpp, queen policy only)

`fallback::STAY = -3` joins `SPLIT = -2`. `fallback_dir`, `_decide` and `_pick` get a trailing `bool can_stay = false`
(normal dragons never pass it; their `_normal` path is untouched).

The queen's `_pick`, after the tiers as today:
1. tier 1: a ROOM dir wins (unchanged);
2. tier 2: a ROOM dir wins (unchanged);
3. **new:** if `can_stay` and the stay end is ROOM at tier 2 → `{STAY, ROOM}`. The stay end's code is
   `checks::level_code(R2, safety::_raw(m, stay::body(tiles), now, R2, pol, 2))` (R2's fog rule, as for the dirs);
4. else tier 2's pick as today (first fog dir, else the DEAD_END dir with the most tiles).

The stay never wins on a tile count: if staying is not ROOM even with allies open, waiting a turn does not open
anything, so it is not worth 2 segments. A step that is ROOM at either tier always beats the stay (it costs nothing).

`_decide` (avoid_heads):
- some dirs enemy-flagged, some clear: `_pick(clear, can_stay)` as today. A `{STAY, ROOM}` result is returned (it is
  not DEAD_END), before the unknown-portal / SPLIT rule.
- every dir flagged (clear empty): **new:** if `can_stay` and the stay end is ROOM at tier 2 → `{STAY, ROOM}`; else
  SPLIT as today.

`fallback_dir` returns STAY as it returns SPLIT. No legal dir at all: -1 as today (trapped handles it; the stay is not
asked).

### S3. Queen fallback (queen_turn::_fallback)

`can_stay = stay::can(ct, tiles) && _split_safe(m, tiles, head, stay::K, now)` (the E4 enemy check on her head with the
stay body, the step-1b split's check). It is passed to `fallback_dir`. `d == STAY` → `stay::act(ct, m, head, now,
"fallback", true)` and return `"stay"`. Everything else is unchanged (escape split on a certain-death step, risky,
trapped).

### S4. Defense (defense.cpp)

The trigger is unchanged: `end_tiles` (moving ends only) and `flag_ends` on them decide whether defense fires.
Then, after the R0.5 dead drop, **new:** if `stay::can(ct, tiles)` and her head tile is not a `certaintrap::tiles`
tile, the stay end joins the candidates, last in order: key `head`, `End{path = {}, before = tiles, after =
stay::body(tiles)}`. Its flag and dist come from `flag_ends` on a one-entry `Ends` holding it (same rules: 7x7 box,
`reach_steps` past its after-body, reported danger, portal side). If every moving end was dead, defense still passes
(as today) — the stay alone never makes defense fire or act.

`choose`'s key becomes `(flagged, code, code == ROOM ? 0 : -reached, -dist, is_stay, len(path), order)`, `is_stay =
path.empty()`. So the stay wins only when it is strictly better on flag, room code, tiles reached or distance; on a tie
a move wins (it keeps her length). For the existing ends `is_stay` is false, so their order is unchanged.

`defend` with an empty path: `stay::act(ct, m, head, now, "defense", false)`. **No distress in defense**: an ally next
to her may be what keeps the enemy off her, and defense's room check (R3) already treats allies as walls. DEBUG
`DEFENSE ... steps=0` as today plus the stay line.

## Behaviour and edge cases

- Length 4 or 5: she can stay (keeps 2 or 3). Length 2-3: never.
- Stay is chosen only in fallback (no route / pearl / explore / idle step) and in defense. Routes, pearls, explore,
  idle, the step-1b split, escape split, `_least_risky` and `trapped` are unchanged.
- Repeated stays: each costs 2 segments; each fallback stay names one adjacent ally (`now % n`), which clears its
  square or dies on it, so the squares around her empty one by one. Bounded by length >= 4.
- Fallback stay with no ally next to her: the split happens, no distress is sent (`call_distress` names nobody). The
  stay's tier-2 ROOM then depends on allies further away moving on their own. Not filtered out (minimal rule).
- Unit count at `unit_limit - 1` (63): no stay (the last slot is the queen's trapped / escape split's).
- An unsure body (any -1 tile, possible for a pseudo queen): no stay.
- Pseudo queens run the same chain, so they stay too, with the same slot rule; their distress is tagged as today.
- The child (len 2, her old tail) may be boxed and die; it leaves pearls. No split_trapped check for it.
- Early distress (`_early_distress`) skips split turns, so a stay turn makes exactly one distress call (fallback) or
  none (defense).
- CPU: fallback runs one more room search, only when no dir is ROOM at either tier; defense one more `flag_ends` entry
  and one `trap_class`.

## Out of scope

- Choosing which adjacent ally the distress names (still `now % n`).
- A stay in idle, routes, pearls or explore.
- Changing when defense fires.

## Delivery

One branch `feat/queen-stay`, commits:
1. `stay` module + its tests (pt or test_ file per the suite's convention).
2. fallback: STAY, `can_stay` through `_pick` / `_decide` / `fallback_dir` + tests.
3. queen_turn::_fallback uses it + tests.
4. defense: stay end, key, act + tests.
Gate: `bots/ourbot/run_tests.sh` green. Diagnostic only (not evidence): re-run 1508108 with the branch and check r385.
