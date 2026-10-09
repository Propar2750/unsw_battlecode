# Spec: the queen's stay (split 2 to wait a turn)

Date: 2026-10-09
Branch: `feat/queen-stay` (one branch, atomic commits, one merge)
Evidence: ladder 1508108 (Portals, ran v55), re-run `lab/rerun1508108` (500/500 identical). Memory: queen-tier2-gamble-1508108.

## What the user said (verbatim)

> implement one new thing in queen logic,
> if queen current length greater then equal to 4, then the current head position is also a possible end tile for the queen, this can be implemented in defense as well as in other position such as the current one, the queen could have made a split of 2 so that she could have waited one turn and the distress signal this turn would have made sure that she didnt have to split herself, or enter a certain death area
> Think about this properly and then implement it

Revision 2 (after another session found the same gap in 1515248 r173, memory queen-corridor-death-1515248):

> this is another case which another claude code session detected, it is similar to what happened, and our current fix is similar to their current fix
> Note: This splitting is only worth it if you know that there is not ceratin death for queen (assuming ally recieves distress signal and dies, the special room check conditions), implement properly

Revision 3 (the stay never reached main, so v59-v61 shipped without it; the v61 trapped 2-split was found to be the
same action with a later trigger):

> that means the stay check we were implementing was useless, it is already considered in this fallback you mentioned

(answer: no, the trapped 2-split fires only with no legal step; both real deaths had a legal dead-end step)

> implement the stay check in the queen properly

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
// The adjacent allies a distress call can name, in N, E, S, W order: (side, dragon id) for each side d of head with
// nbr >= 0 holding a dragon seen this round (last_seen == now) of our team that is not us (ct.get_id()) -- exactly
// Intel::call_distress's candidate test. head < 0: empty.
std::vector<std::pair<int, int>> allies_next_to(const unswbc::Controller& ct, const mapping::Map& m, int head, int now);
// The stay's room check (revision 2): the code of the stay end stay::body(tiles) on a copy of m where every tile
// holding dragon `id` seen this round is cleared (occ 0) -- the named ally is assumed to obey the distress order by
// dying, its whole body gone. Everything else as tier 1 (other allies and enemies seen this round are walls, her own
// body timed): safety::_room_search(copy, VirtualBody(stay body), head, now, 0, checks::room_tiles(R2),
// pol.cross_portals, false), uncached (it is a different board), then checks::level_code(R2, ...). Returns the
// level code (ROOM / DEAD_END).
int room_without(const mapping::Map& m, const std::vector<int>& tiles, int head, int id, int now,
                 const policy::Policy& pol);
// actions::split(ct, K); side >= 0: intel::board.call_distress(ct, m, head, now, side) names the ally on that side;
// side < 0: no distress call. DEBUG: "QUEEN stay <round> <where> <L> <side|->", where = "fallback" or "defense",
// L = ct.get_length() at turn start.
void act(unswbc::Controller& ct, const mapping::Map& m, int head, int now, const char* where, int side);
```

`Intel::call_distress` gets a trailing `int side = -1`: -1 is today's `now % n` pick; side >= 0 names the candidate on
that side (no candidate there: no call, as when there are none).

### S2. Fallback (fallback.cpp, queen policy only)

`fallback::STAY = -3` joins `SPLIT = -2`. `fallback_dir`, `_decide` and `_pick` get two trailing parameters,
`const std::vector<std::pair<int, int>>* stay_allies = nullptr` (the stay's candidates from `stay::allies_next_to`;
null or empty = no stay) and `int* stay_side = nullptr` (set to the chosen side when STAY is returned). Normal dragons
never pass them; their `_normal` path is untouched. fallback.cpp has no Controller, which is why the caller builds the
candidate list.

The queen's `_pick`, after the tiers as today:
1. tier 1: a ROOM dir wins (unchanged);
2. tier 2: a ROOM dir wins (unchanged);
3. **new:** for each `(side, id)` of `*stay_allies` in order (N, E, S, W), the first with
   `stay::room_without(m, tiles, head, id, now, pol) == ROOM` → `{STAY, ROOM}`, `*stay_side = side`;
4. else tier 2's pick as today (first fog dir, else the DEAD_END dir with the most tiles).

Why this check (revision 2): the stay costs 2 segments and is only worth it if staying is not certain death once the
ally obeys. The distress order guarantees the ally empties its square (it moves away or dies on it); the check
assumes the worst-for-the-ally, best-for-the-board case the user named -- it dies and its whole body is gone -- and
keeps every other dragon as a wall. So the stay needs real room behind that one ally, not just "some ally somewhere
might move" (tier 2). No adjacent ally, or none whose removal gives ROOM: no stay (today's behaviour). The stay never
wins on a tile count.

`_decide` (avoid_heads):
- some dirs enemy-flagged, some clear: `_pick(clear, ...)` as today. A `{STAY, ROOM}` result is returned (it is
  not DEAD_END), before the unknown-portal / SPLIT rule.
- every dir flagged (clear empty): **new:** the same step-3 stay check; ROOM → `{STAY, ROOM}`; else SPLIT as today.

`fallback_dir` returns STAY as it returns SPLIT. No legal dir at all: -1 as today (trapped handles it; the stay is not
asked).

### S3. Queen fallback (queen_turn::_fallback)

`stay_allies = stay::can(ct, tiles) && _split_safe(m, tiles, head, stay::K, now) ? stay::allies_next_to(ct, m, head,
now) : {}` (`_split_safe` is the E4 enemy check on her head with the stay body, the step-1b split's check). It and
`&stay_side` are passed to `fallback_dir`.

Revision 3, the escape split first (the user's 2026-10-08 mechanism is kept as it was: "split only when the step is
certain death AND a k exists"). When `fallback_dir` answers STAY, `_fallback` asks `fallback_dir` again without the
stay (the same room searches, served from the turn cache) for the step she would otherwise take, `d0`:
1. `d0 >= 0`, its tile is a `certaintrap::tiles` tile, `movement::escape_split` gives `k > 0` and `may_split(ct, k,
   true)`: the escape split exactly as today (split k, call_distress with today's pick, DEBUG "QUEEN fallback <r>
   escape <k> <L>"), return "split";
2. else `stay::act(ct, m, head, now, "fallback", stay_side)` and return `"stay"`.
When `fallback_dir` does not answer STAY, everything is unchanged (escape split on a certain-death step, risky,
trapped).

Relation to the trapped split (movement::_trapped, unchanged): with no legal step at all `fallback_dir` returns -1
before any stay check, and `_trapped` runs as today (escape k, else L - 2 when boxed for sure, else QUEEN_FALLBACK_SPLIT
= 2, with the `now % n` distress). The stay is the same SPLIT 2 + distress one step earlier: while she still has a
legal dead-end step, only behind a named adjacent ally, and only if staying is ROOM once that ally is gone.

### S4. Defense (defense.cpp)

The trigger is unchanged: `end_tiles` (moving ends only) and `flag_ends` on them decide whether defense fires.
Then, after the R0.5 dead drop, **new:** if `stay::can(ct, tiles)`, her head tile is not a `certaintrap::tiles`
tile, and the stay end's own R3 room check (`safety::trap_class(m, stay::body(tiles), now, R3, POL)`, allies walls)
is ROOM (revision 2: the stay must not be a dead end; defense sends no distress, so no ally is assumed to leave), the
stay end joins the candidates, last in order: key `head`, `End{path = {}, before = tiles, after =
stay::body(tiles)}`. Its flag and dist come from `flag_ends` on a one-entry `Ends` holding it (same rules: 7x7 box,
`reach_steps` past its after-body, reported danger, portal side). If every moving end was dead, defense still passes
(as today) — the stay alone never makes defense fire or act.

`choose`'s key becomes `(flagged, code, code == ROOM ? 0 : -reached, -dist, is_stay, len(path), order)`, `is_stay =
path.empty()`. So the stay wins only when it is strictly better on flag, room code, tiles reached or distance; on a tie
a move wins (it keeps her length). For the existing ends `is_stay` is false, so their order is unchanged.

`defend` with an empty path: `stay::act(ct, m, head, now, "defense", -1)`. **No distress in defense**: an ally next
to her may be what keeps the enemy off her, and defense's room check (R3) already treats allies as walls. DEBUG
`DEFENSE ... steps=0` as today plus the stay line.

## Behaviour and edge cases

- Length 4 or 5: she can stay (keeps 2 or 3). Length 2-3: never.
- Stay is chosen only in fallback (no route / pearl / explore / idle step) and in defense. Routes, pearls, explore,
  idle, the step-1b split, escape split, `_least_risky` and `trapped` are unchanged.
- Repeated stays: each costs 2 segments; each fallback stay names the ally whose removal gives her room, and that
  ally clears its square or dies on it. If it clears by moving (not dying) and its body still walls her in, the next
  turn's check may stay again, naming whoever then blocks. Bounded by length >= 4.
- Fallback with no ally next to her: no stay (nothing the distress could clear).
- The ally assumed dead may in fact move away, leaving part of its body: the check is optimistic there by the user's
  definition; the guaranteed part (its square next to her) is always empty by her next turn.
- 1508108 r385: S (21,12) is #945's body; with #945 removed, staying at (21,11) should reach room south. 1515248 r173:
  W (13,0) is #299's tail; with #299 removed the pocket's west exit is open. Both are checked on the bench after.
- Unit count at `unit_limit - 1` (63): no stay (the last slot is the queen's trapped / escape split's).
- An unsure body (any -1 tile, possible for a pseudo queen): no stay.
- Pseudo queens: REVERTED on main (e87d1a1) before this branch merged, so revision 3 drops every pseudo-queen part
  (their tests and the tagged-distress case). Revision 2's text about them is history only.
- Last round (main's last-round-room, `_raw` returns ROOM at now == 499): every step passes tier 1, so the fallback
  stay never fires on r499; `room_without` calls `_room_search` directly (no last-round shortcut) but is only reached
  when no step is ROOM. The defense stay still competes on r499 (it wins only when strictly better, e.g. unflagged).
- The child (len 2, her old tail) may be boxed and die; it leaves pearls. No split_trapped check for it.
- Early distress (`_early_distress`) skips split turns, so a stay turn makes exactly one distress call (fallback) or
  none (defense).
- CPU: fallback, only when no dir is ROOM at either tier: one Map copy and one room search per adjacent ally (<= 4);
  defense: one more `trap_class` and one `flag_ends` entry.

## Out of scope

- Choosing the distress target outside the stay (still `now % n`).
- A stay in idle, routes, pearls or explore.
- Changing when defense fires.

## Delivery

One branch `feat/queen-stay`, commits:
1. `stay` module + its tests (pt or test_ file per the suite's convention).
2. fallback: STAY, `can_stay` through `_pick` / `_decide` / `fallback_dir` + tests.
3. queen_turn::_fallback uses it + tests.
4. defense: stay end, key, act + tests.
Gate: `bots/ourbot/run_tests.sh` green. Diagnostic only (not evidence): re-run 1508108 (r385) and 1515248 (r173) with
the branch.

Revision 3 delivery (same branch): merge main into feat/queen-stay (conflicts from the pseudo-queen revert: take main's
side, keep the stay's additions, drop the pseudo-queen stay tests), then one commit for S3's escape-split-first order
+ its tests, then merge into main.
