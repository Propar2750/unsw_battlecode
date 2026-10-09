# Spec: no room check on the last round

Date: 2026-10-09
Branch: `feat/last-round-room`

## What the user said (verbatim)

> In last round we pass all the checks regardless because yeah its the last round.

> alright yeah turn room check off for every dragon in the last turn

## Why

The room check asks whether a dragon can keep moving after this turn. On the last round there is no next turn, so
the check can only turn down good moves, for example a pearl step into a dead end. That pearl would add one length
for the round-500 tiebreaks (queen length, then longest living dragon, then total length).

The other checks stay on. A dragon that dies on the last round counts as dead in the tiebreaks:

- enemy: a head-on collision still kills;
- friendly: an ally that moves after us in the same round can still be boxed in;
- portal: an unknown portal exit can still kill.

## Last round

`now` is the 0-based round number (`game.get_round_num()`). It was checked on 2026-10-09 with a probe bot, which logs
0 on its first turn, and ladder replays end at round 499. So the last round is
`now == unswbc::Constants::MAX_ROUNDS - 1` (499).

## Design

The change goes in `safety::_raw` only. A new helper, `bool safety::last_round(int now)`, returns
`now >= unswbc::Constants::MAX_ROUNDS - 1`. On the last round `_raw` returns `{ROOM, need}` straight away, where
`need = max(room_tiles(level), L + hp::ROOM_LENGTH_MARGIN)` and `L = final.size()`. That is the goal a real ROOM
search reaches, so a caller that reads the tile count sees a full count. The search does not run, and the cache is
neither read nor written. The guard comes first, before the empty body and negative head returns.

Every move-time room search goes through `_raw`, so this one guard turns the room check off everywhere:

| Site | What it does on the last round |
|---|---|
| `checks::checks` (`plan_turn` re-ranking, merge walk avoid set) | `FAIL_ROOM` never set, at R1, R2 and R3 |
| `fallback::_pick_at` | the first legal dir in order is ROOM: it wins |
| `enoptl::room_term` (T3) | `min(need, T) / T = 1`: the term is 0 |
| `pearls` veto / first-step checks, `routes` (282) | ROOM: no veto, no pocket flag |
| `queen_turn` (155, 223) | ROOM |
| `defense::choose` (`trap_class`) | every end is ROOM: ranked by flagged, then distance from the enemy, then path length |
| `merge` final step (80) | never DEAD_END |
| `normal_turn` pocket-trapped test (272) | ROOM: no POCKET split on the last round |

## Behaviour and edge cases

- **Before the last round** (`now <= 498`): no change at all.
- **Kelp or an unlinked portal end** (a negative head): normally DEAD_END. On the last round it is ROOM. The step is
  still illegal, and the legality checks are separate from the room check, so it is never taken.
- **Empty body**: normally `{DEAD_END, 0}`. On the last round it is `{ROOM, need}` with `L = 0`. `_safety` still
  returns `{DEAD_END, 0}` for an empty body before it calls `_raw`, so that path is unchanged.
- **Queen tiers** (`tier`, `allies_open`): not read on the last round.
- **Not changed**: `escape_check` and `split_trapped`. They call `_room_search` directly, are split gates rather than
  move checks, and splits stop at `SPLIT_UNTIL_ROUND`. `certain_death` is not a room check and is unchanged.
- **The enemy, friendly and portal checks** run as before.

## Tests (pt_safety / pt_checks)

1. `_raw` on a body boxed into a dead end: DEAD_END at `now = 498`, `{ROOM, need}` at `now = 499`.
2. `checks::checks` on a step into a dead end at 499: no `FAIL_ROOM`, and `room_code == ROOM`.
3. `checks::checks` at 499 on a step next to a longer enemy head: `FAIL_ENEMY` is still set.
4. `last_round`: 498 false, 499 true, 500 true.
