# Spec: remembered pearls skip tiles turned down because an ally was closer

Date: 2026-10-09
Branch: `feat/ally-rejected-memory` (worktree `../unsw_battlecode-ally-rejected`)

## What the user said (verbatim)

> If we dont target a pearl due to our ally being closer and then pass through a portal - we come back for that same
> pearl through a portal because it is a remembered pearl. if a pearl was not taken due to you were close - store that
> list, and last rejected times; then those pearls wont be targeted in remembered pearls. . this is independet of
> portals and a general rule. dont target remembered pearls that were earlier rejected due to an ally being closer. no
> such blacklist for pearls in view rn .

Answers:
- Duration: "Until seen again (Recommended)". A tile stays skipped while `rejected round >= last_seen[tile]`.
- Sources: "Nearest + route first pearl (Recommended)".
- Probable: "Yes, both". probable.cpp also skips listed tiles.

## Problem

`pearls::ally_closer` (spec 2026-10-08-ally-closer-pearl) turns a pearl down in two places:
`find_nearest_pearl` (pearls.cpp, the candidate loop) and the route rule (routes.cpp, `seq[0]` when the route eats 2
or fewer pearls this turn and we are not in a pocket). Neither place leaves a trace. When the tile leaves our view
(for example we walk through a portal), `find_remembered_pearl` sees a remembered pearl with no veto and no claim.
We then walk back for the pearl the ally was going to eat. `probable::pick` can do the same.

## 1. State (`pearls`)

```cpp
inline PyDict<int, int> ally_rejected;   // tile idx -> last round an ally_closer test turned it down (spec 2026-10-09)
```

It is per dragon, like `veto`. Nothing ever deletes an entry. Entries go stale by the rule below.

```cpp
// Spec 2026-10-09-ally-rejected-memory §1. True if idx was turned down for an ally (ally_rejected) no earlier than
// the last round we saw it (m.last_seen[idx]): the rejection holds for the memory it was made on. False if idx was
// never turned down (also when last_seen is -1: a never-seen tile is listed only if it was rejected).
bool rejected_for_ally(const mapping::Map& m, int idx);
```

`contains(idx) && ally_rejected.get(idx) >= m.last_seen[idx]`. Use `contains`, not `get(idx, -1)`, because
-1 >= -1 would list every never-seen tile.

## 2. Writers

Both writers set `ally_rejected.set(tile, now)` at the exact place where `ally_closer` already returns true and the
candidate is skipped:

- `find_nearest_pearl`: `if (ally_closer(...)) { ally_rejected.set(idx, now); continue; }`.
- `routes` (the ally rule): `ally_rejected.set(seq[0], now)` before the `continue`. The call order stays the same
  (`!in_pocket && now_pearls <= 2 && ally_closer(...)`), so a pearl is only recorded when the rule actually skipped
  the route.

`ally_closer` itself does not write anything (it stays a pure test).

## 3. Readers

- `find_remembered_pearl`: `is_candidate` adds `&& !rejected_for_ally(m, idx)`.
- `_remembered_in_reach`: adds the same filter next to veto and claimed, so the pre-check agrees with the search.
  No candidate means no BFS.
- `probable`: `excluded` gains a reason `"ally"` (after `"claim"`). It needs the Map, so the signature becomes
  `excluded(const mapping::Map& m, int i, int now)`. `pick` then skips listed tiles. `act` drops a sticky target
  that gets listed (DEBUG `PROBABLE drop ally`).
- Not read: `find_nearest_pearl` and routes ("no such blacklist for pearls in view rn"). They still judge
  `ally_closer` fresh every turn.

## 4. Behaviour and edge cases

- r10: an ally is closer, nearest skips P. `ally_rejected[P] = 10`, `last_seen[P] = 10`. From r11 on, out of view,
  remembered and probable skip P.
- Seen again: vision moves `last_seen[P]` past the rejection round, and P is no longer listed. If the same turn's
  nearest / route rule turns P down again, the rejection becomes `now` again and P stays listed (vision runs before
  the turn's searches, so `rejected == last_seen == now`).
- Seen but not re-judged: P comes into view on a turn whose nearest search and route rule never get to P (for
  example defense took the turn, or a route was chosen before nearest ran). P is lifted anyway. That is the "until
  seen again" rule taken literally.
- Rejected out of view: a nearest candidate within `PEARL_RADIUS` may sit outside the 7x7 view (`probable_pearl` by
  timer). Then `rejected = now > last_seen`, and P is listed until it is seen.
- A never-seen tile (symmetry timer copy, `last_seen = -1`) that gets rejected stays listed until we first see it.
- Probable rule (ii) (stale for 50 rounds) and rule (i) (spawn timer) can't bring a listed tile back. Only seeing it
  lifts it.
- Same turn: remembered runs after nearest, so a pearl nearest turned down this turn is already skipped by
  remembered (its avoid-set BFS can put the pearl past `PEARL_RADIUS`).
- Nearest and routes ignore the list. A listed tile whose ally has left is still taken by nearest once it is in
  range.
- The queen follows the rule like every other dragon (ally_closer applies to her).

## 5. Tests (pt_pearls / pt_routes / pt_probable)

Each test clears `pearls::ally_rejected` wherever the fixtures clear `pearls::veto`.

1. Nearest skipping an ally-closer pearl records `ally_rejected[p] == now`. A pearl that wasn't skipped is not
   recorded.
2. The route rule records `seq[0]` when it skips. It records nothing when `now_pearls >= 3` or in a pocket.
3. `rejected_for_ally`: listed when rejected >= last_seen; not listed when last_seen > rejected; not listed when
   never rejected, including when `last_seen == -1`.
4. `find_remembered_pearl` skips a listed remembered pearl and returns the next one. It takes the pearl once
   `last_seen` is past the rejection.
5. `_remembered_in_reach` is false when the only remembered pearl is listed.
6. `probable::pick` skips a listed tile. `act` drops a listed sticky target (`excluded` returns `"ally"`).
7. `find_nearest_pearl` still takes a listed pearl in range when no ally is closer now.

`bots/ourbot/run_tests.sh` must pass.
