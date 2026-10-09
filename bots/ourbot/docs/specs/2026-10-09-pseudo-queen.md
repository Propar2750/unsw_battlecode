# Spec: endgame pseudo queens

Date: 2026-10-09
Branch: `feat/pseudo-queen`

**Status: REVERTED 2026-10-09** (branch `revert/pseudo-queen`). It was on the ladder as v57 (sub 21491) and in v58.
User: "turn it off and revert the code change asw." Why: the review (lab/pq57/README.md) found no protection (long
dragons rammed 8% vs 7% before), wins on the longest-dragon tiebreak 40% -> 29% vs the same opponents (n.s.), and in
exact ladder re-runs pseudo queens ate 56 vs 73 pearls per 100 turns. They also lost length to queen-fallback
2-splits, pocket splits and ally distress suicides. The code is in tag v57 and merge ca5fcf7.

## What the user said (verbatim)

> in the endgame, i want that longer snakes start acting like pseudo queens, not going into portals, not spinting out
> of 5*5 blocks etc, completely queen like behaviour for long dragons in endgame
> They use the complete same behaviour tree as queen,
> Similar to queen they can send distress signal out as well, but in their distress signal one important change then
> queen's distress signal, it should be tagged as pseudo queen signal, and the pseudo queens length should be passed
> down as well (you can use 7 ~8 bits for length passing), why is this, assume that a snake of length 70 recieves a
> distress signal of a pseudo queen of length 60, then the 70 length snake can safely ignore him, as he himself is
> greater priority
> How snakes treat the queen should not change at all, only the behaviour with each other, pseudo queen should change
> This pseudo queen effect starts after round 440, and only snakes of length greater then 30 do this

> Pseudo queen is of lesser priority then queen, so when merge order comes they should die, manuavering is what we
> want the longer snake to work with

Answers to the follow-up questions:

- Merge: **suicide + walk** (a pseudo queen still merge-suicides next to a longer ally and walks to one it heard).
- Equal length: **smaller id wins**.
- Length bits: **8 bits**.
- Last split slot: "yes keep that slot for real queens only".
- Pockets: "the pocket check could be valid for pseudo queens" → option **b**: a pseudo queen may start new POCKET
  routes (the real queen may not), with the pocket follow-through.
- "start implemtation and push a new bot on unsw".
- Sprint: "for pseudo queens, unlike queens, allow them to sprint like normal snakes".
- Merge walk through portals (asked after implementation): "yes in merge walk allow it, as even if he dies, the sender
  of merge walk would eat him". `merge::walk` keeps `policy::NORMAL`, so a pseudo queen's merge walk may cross portals.
- Submission: "also after submitting the bot, dont send ranked/unranked battles for this version".

## 1. Who is a pseudo queen

`pseudoqueen::is_pseudo(id, now, length)` = `hp::PSEUDO_QUEEN && id > 1 && now > hp::PSEUDO_QUEEN_ROUND &&
length > hp::PSEUDO_QUEEN_LENGTH`. New knobs (hyperparameters.hpp): `PSEUDO_QUEEN = true`, `PSEUDO_QUEEN_ROUND = 440`,
`PSEUDO_QUEEN_LENGTH = 30`. `length` is `ct.get_length()` at turn start.

`main` decides it every turn, before `intel::board.update`, and stores it in `pseudoqueen::active` (a global bool,
false in the queen's process). A dragon that splits down to 30 or less is a normal dragon again from its next turn; a
split child born after r440 longer than 30 is a pseudo queen from its first turn.

## 2. A pseudo queen's turn

`pseudoqueen::execute_turn(ct, m, body, now)`, in this order:

1. **Distress order**: `intel::board.distress_order` set (it is already filtered by §3's table) → `distress::obey`,
   unchanged. Non-empty result → return it.
2. **Merge suicide**: `merge::merging(now) && merge::suicide_now(ct, m, now)` → `"merge-suicide"`.
3. **Queen chain** = `queen_turn::_chain` with a new `bool pseudo` argument (default false: the real queen's chain,
   byte-for-byte unchanged), then `queen_turn::_early_distress`. With `pseudo = true` the chain is:
   1. `defense::defend` → `"defense"`.
   2. **Pocket continuation** (new, pseudo only): `normal_turn::pocket_left > 0` → decrement it (as normal_turn does
      at its top), then `normal_turn::_in_pocket(..., policy::QUEEN, /*allow_pocket*/ true)`; non-empty → return it.
   3. **Merge walk** (new, pseudo only): `merge::merging(now) && head >= 0 && merge::walk(...)` → `"merge-walk"`.
   4. Step 1b split (`now < QUEEN_SPLIT_UNTIL_ROUND`): never fires after r440; left as is.
   5. **Route**: pseudo → `routes::plan(m, head, now, tiles, false, can_split_later, policy::QUEEN,
      /*allow_pocket*/ true)` with `can_split_later = hp::POCKET_ROUTES && normal_turn::_below_limit(ct) &&
      ct.get_unit_count() <= hp::POCKET_MAX_UNITS` (normal_turn's rule), sent with `normal_turn::_send_route` (sprint,
      claims, pocket tag). The real queen: unchanged.
   6. Pearl / remembered / explore / idle / fallback: the queen's code under `policy::QUEEN`. Pseudo only: after a
      pearl sprint, `normal_turn::_claim(target)` (claims are normal sonar identity, §4).

Everything a normal dragon does that is not listed (portal yield, kill-queen, tail attack, attack, trade, chase,
defendqueen, splitting::decide, child task, probable, ENOPTL fallback) does not run for a pseudo queen.

`main` picks the planner per turn: real queen → `queen_turn::execute_turn`; `pseudoqueen::active` →
`pseudoqueen::execute_turn`; else `normal_turn::execute_turn`. DEBUG `TURN` role is `"PSEUDO"` on a pseudo turn.

## 3. Distress word and who obeys

`communication::encode_distress(id, qx, qy, side, pseudo = false, length = 0, sender = 0)`. From bit 59 down:

| field | bits | position |
|---|---|---|
| named id | 16 | 59..44 (unchanged) |
| qx | 6 | 43..38 (unchanged) |
| qy | 6 | 37..32 (unchanged) |
| side | 2 | 31..30 (unchanged) |
| pseudo | 1 | 29 (new) |
| sender length | 8 | 28..21 (new): `min(length, 255)`, **capped, not masked** (256 must not wrap to 0) |
| sender id | 15 | 20..6 (new): masked to 15 bits |

The real queen sends `pseudo = 0`, length 0, sender 0: her word is bit-for-bit today's. `DistressMsg` gains `pseudo,
length, sender`; `DistressCall` and `DistressOrder` gain `pseudo, length, sender` too.

**Sending.** `Intel::send`'s normal branch, first: if `distress` is set (only a pseudo queen's queen chain sets it in
a non-queen process) → `send_all(encode_distress(id, qx, qy, side, true, len, ct.get_id()))` with `len` = the predicted
body size when known, else `ct.get_length()`; return. Otherwise the normal word as today (STATUS during merge, enemy
reports, claims, QUEEN_POS relays). The queen branch is unchanged.

**Receiving** (`Intel::update`), for a word naming us (`dm.id == ct.get_id()`, on-map):

| receiver ↓ / caller → | real queen (pseudo = 0) | pseudo queen (pseudo = 1) |
|---|---|---|
| real queen | ignore (as today) | ignore |
| pseudo queen (`pseudoqueen::active`) | keep | keep only if lower priority: `mine < dm.length` or (`mine == dm.length` and `ct.get_id() > dm.sender`), with `mine = min(ct.get_length(), 255)` |
| normal dragon | keep (as today) | keep |

Several words naming us in one turn: a real-queen order beats any pseudo order; within one kind the first kept wins.
DEBUG for a dropped pseudo order: `DISTRESS ignore <round> <sender> <sender length> <my length>`.

A normal dragon obeys a pseudo order exactly like a queen order (`distress::plan` with the caller's head and side).
`distress::plan` forbids the caller's head and its four neighbours, and `m.reserved` is still only the real queen's
ring.

## 4. What stays the real queen's

- **The last split slot.** `queen_turn::_fallback`'s escape split: `actions::may_split(ct, k, !pseudoqueen::active)`.
  `movement::_trapped`: `last_slot = queen && !pseudoqueen::active` (`queen` = `&pol == &policy::QUEEN`; the
  distress call after a trapped split stays for both). `_in_pocket` / `_pocket_early_split` already pass false.
- **Sonar identity.** `intel::board.update` / `send` keep `policy::NORMAL` for a pseudo queen: it never sends
  QUEEN_POS, keeps the real queen's ring (`m.reserved`), hears pearl claims, relays enemy reports near the real queen,
  sends STATUS during merge (shorter dragons still merge into it). Only §3's distress word is new.
- **Portal probes.** A pseudo queen neither reads nor sends them, as the queen: `main` passes `policy::QUEEN` to
  `portalprobe::probe.read` / `send` on a pseudo turn. (It never crosses portals, and a probe would replace its
  distress word.)
- How other dragons treat the real queen: unchanged.

## 4b. Sprint bubble

A pseudo queen sprints like a normal dragon: in `movement::plan_turn` (the only reader of `Policy::sprint_radius`),
`r = (pseudoqueen::active && &pol == &policy::QUEEN) ? policy::NORMAL.sprint_radius : pol.sprint_radius`, so its
sprint has no bubble (`r` = VISION_RADIUS), as a normal dragon's. Everything else in its sprints stays the queen's: no
portals (`cross_portals` false, the seen-exit rule), the queen's check levels at stage B (E4 F0 R3 / `no_room`), and the
`free_steps` cap. No third Policy object (every `&pol == &policy::QUEEN` identity check relies on there being two).

Edge cases: the real queen's process never has `active` set, so her bubble (QUEEN_SPRINT_RADIUS) is unchanged. A pseudo
queen that drops to 30 or less is a normal dragon from its next turn anyway (NORMAL policy, no bubble).

## 5. Routes: `allow_pocket`

`routes::plan(..., const policy::Policy& pol, bool allow_pocket = false)`. Only the `code != ROOM` branch changes:

- `full.room == R3 && !allow_pocket` → skip (today's queen rule, unchanged).
- `full.room == R3 && allow_pocket` → the pocket test as a normal dragon's (`k >= need && can_split_later &&
  safety::escape_check(m, final, now, full.room, pol)`); pocket → POCKET kind with today's score; not a pocket → skip
  (no FOG route under R3).
- `full.room != R3`: unchanged.

A POCKET route's sprint gets `checks::no_room(pol)` (E4 F0 for the queen policy), as today. ROOM routes keep the
queen's R3 end and full E4 F0 R3 sprint check.

`normal_turn::_in_pocket` and `_pocket_early_split` gain `const policy::Policy& pol = POL` and (`_in_pocket` only)
`bool allow_pocket = false`, forwarded to `routes::plan` and used in place of `POL` inside (normal callers pass
nothing: unchanged). Explicit room levels inside (`safe_check(..., R1, ...)`) stay as written; `checks::fog_ok(pol)`
follows `pol`.

## 6. Edge cases

- Merge walk (§2.3.3) steps with `policy::NORMAL`: the one part of a pseudo queen's turn that may cross a portal
  (user's choice, see the answers above).

- r440 exactly, or length exactly 30: not a pseudo queen (both strict).
- Real queen (id 0 or 1): never a pseudo queen, whatever her length or round.
- A pseudo queen with no ally next to its head when it calls distress: nothing is sent (as the queen); its normal word
  goes out instead.
- Two pseudo queens naming each other in one round: only the lower-priority one keeps the order.
- Both lengths >= 255: they compare as 255, the id rule decides.
- Sender ids >= 32768 wrap at 15 bits (ids are global and sequential; they stay in the low thousands in practice).
- A pocket early or exit split leaves the parent at length 2: next turn it is normal and finishes the pocket as a
  normal dragon (the tag is shared state). The child (L - 2) is a pseudo queen if longer than 30.
- A normal dragon that becomes a pseudo queen while tagged keeps its tag and finishes the pocket at step 3.2 (queen
  policy, no portals).
- A pseudo queen boxed at the 63-dragon cap: its trapped/escape split is refused (last slot), as a normal dragon's.
- `pseudoqueen::active` is false in the queen's process, so every real-queen path is unchanged.

## 7. Tests (`run_tests.sh` is the gate)

- `pt_communication`: distress round trip with the new fields; the queen word equals the old encoding; length 256+
  capped at 255; sender masked to 15 bits.
- `pt_intel`: §3's receive table, including the tie (smaller id wins), the real-queen-beats-pseudo rule, and the
  normal send path sending the pseudo distress word.
- `pt_pseudoqueen` (new): `is_pseudo` boundaries (round 440/441, length 30/31, id 0/1/2, knob off); turn order
  (distress → suicide → defense → pocket → walk → route...).
- `pt_routes`: `allow_pocket` with the queen policy returns a POCKET route where the queen gets none; never a FOG route.
- `pt_movement` / `pt_queen_turn`: last slot refused when `pseudoqueen::active`, allowed for the queen.

## 8. Measurement

Target metric: survival and length at r500 of our dragons longer than 30 after r440, and r500 tiebreak outcomes, on
ladder re-plays (DEBUG `TURN ... PSEUDO`, `DISTRESS ignore`). Overall W-L is not the measure.
