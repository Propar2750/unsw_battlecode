# Spec: ENOPTL without the crowd term, and ENOPTL as the nearest-pearl check

Date: 2026-10-09
Branches: `feat/enoptl-no-crowd` (part 1, off main ca4150d), then `feat/pearl-enoptl` (part 2, off part 1)

## What the user said (verbatim)

> where else in our code can enoptl be implemented without it being too complicated ? defense or some pearl reanking ?

> ok lets think about pearl reranking, we shd have a threshold cutoff and maybe we can change enoptl formula to remove
> the recovered length of our snake by allies. so that we get a better number and it doesnt get clamped.
> So basically, we calculate the pearl ranking and tune a parameter. and then if this is overall less than a certain
> value (which is equivalent to it being a dead end ig ) then we dont go with this .. or basically if it is <2 ? maybe

> a) firstly ive already removed heruexplore right ? . and no im think fallback should also remove it. yes normal
> dragons only. yes it replaces the veto

> no plan_turn as well.. this value is the entire check

> i)

> go ahead

Answers given in the conversation:
- (a): nearest pearl first, ENOPTL as a cutoff filter (no gain-vs-risk rerank, no distance weight).
- T5 is removed from ENOPTL itself, so the fallback loses it too. Heurexplore is off (`HEXPLORE = false` since v56)
  but its code calls the same module, so it would see the change if it were switched back on.
- Normal dragons only. The queen keeps today's pearl rules.
- ENOPTL replaces the room vetoes and the full checks in `plan_turn`: it is the entire safety check.
- (i): the value is the worse of this turn's stop and the path's end.
- Refusal: veto 20 rounds when the path's end fails; skip this turn (no veto) when only this turn's stop fails.
- `find_remembered_pearl` (beyond the radius) is unchanged.

## Why

T5 (`-ENOPTL_RECOVERY * ceil(L/2)` when ally heads outnumber enemy heads) makes the total negative in crowded areas,
and `value()` clamps it to 0, so every end state there ties at 0. Without it, every term is >= 0 and the number never
clamps. The nearest-pearl search today judges a pearl by room only (first-step room rule, whole-path room code, fog
fallback, then E1 F1 R1 sprint checks). ENOPTL also prices enemies that can reach the end, allies we box in, certain
traps and portals, in one number.

## Part 1: ENOPTL loses T5 (`feat/enoptl-no-crowd`)

- `enoptl.cpp`: `crowd_term` is deleted. `Terms` loses `crowd`; `total() = trap + enemy + room + friends + portal`.
  The kelp branch no longer sets a crowd term. The `boxed` set T4 fills only for T5 goes (`friend_term` keeps its
  sum; the out-parameter is dropped).
- `enoptl.hpp`: the T5 text and the "allies left out" rule (spec 2026-10-09-enoptl-fallback §2b) are removed.
- `hp::ENOPTL_RECOVERY` stays: `friend_loss` (T4) uses it.
- `fallback.hpp` comment at line 44 (T5 brings steps to 0) is updated.
- `value()` still clamps (`max(0, total())`); with every term >= 0 the clamp never changes the number.

Behaviour change in the normal-dragon fallback: with more allies than enemies in view, steps no longer all score 0,
so the lowest real ENOPTL wins instead of the room order, and the L-2 split can fire (it needs a step score > 0 and a
strictly lower split value). The known case "splits 2+2 instead of boxing an ally when crowd credit zeroes the split"
goes away: boxing an ally now pays T4 with no crowd credit against it.

Tests: `pt_enoptl.cp`, `pt_fallback.cp`, `pt_friendly_check.cp`, `pt_routes.cp` cases that assert T5 values or the
allies-left-out rule are updated to the new totals; a test that only existed for T5 is deleted.

## Part 2: the pearl check (`feat/pearl-enoptl`)

`pearls::find_nearest_pearl`, normal dragons only (`&pol != &policy::QUEEN`). Candidates as today (the shared BFS,
`PEARL_RADIUS`, probable-pearl and claim filters), judged in BFS order (nearest first). Per candidate `idx`:

1. `ally_closer`: skip and record in `ally_rejected`, as today.
2. The candidate filter is unchanged: this search does not read `veto` (today it doesn't either; only
   `find_remembered_pearl` and `_remembered_in_reach` do), so a vetoed pearl in the radius is judged again each turn.
3. Stage A: `plan = movement::plan_turn(m, body_tiles, head, dirs, now, {idx}, checks::none(), pol)` on the path's
   directions. `plan.steps` empty (no legal first step, or pacing on an unspawned target): skip this turn, no veto.
4. `end_v = enoptl::value(m, safety::body_after(m, body_tiles, path, now), crossed(path), now, pol)`: the whole path's
   end body (every probable pearl on the path grows us, #45); `crossed(path)` = some step of the path uses a portal
   edge (`m.edge` 3).
5. `now_v`: if `plan.steps.size() == path.size()`, `now_v = end_v` (the pearl is reached this turn: one state).
   Else `now_v = enoptl::value(m, body_after(m, body_tiles, path[:steps], now), crossed(path[:steps]), now, pol)`.
6. `max(now_v, end_v) < hp::PEARL_ENOPTL_MAX`: take it: `*turn = plan`, return `(idx, dist, dirs)` (the caller sends
   and claims, as today).
7. Else refuse it: `end_v >= PEARL_ENOPTL_MAX`: `veto[idx] = now + PEARL_VETO_ROUNDS`. Only `now_v` failed: skip this
   turn, no veto.

No candidate taken: `nullopt` (the caller goes on to `find_remembered_pearl`, then child task, explore, ...).

Removed for normal dragons: the first-step room rule (`first_step`), the whole-path `safety::_safety` code check, the
fog fallback (`unknown`), and the full checks (E1 F1 R1) in this search's `plan_turn`. The queen's branch is today's
code unchanged. `find_remembered_pearl` and `_remembered_in_reach` are unchanged for both.

New knob: `hp::PEARL_ENOPTL_MAX = 2.0` (refuse at >=).

DEBUG: one line per candidate judged at steps 4-7: `PEARL enoptl <now> <x,y> now=<v> end=<v> <take|skip|veto>`
(values with `py_fixed3`), pushed to `checks::log` so the caller's `flush_log` prints it as the RERANK lines are.

### Behaviour and edge cases

- What it refuses at 2.0 (see the table in the conversation): every certain trap (T1 = L >= 2); a shorter enemy that
  can reach the end with add 0 for L >= 4, add 1 for L >= 5; room shortages by length (room 0 refuses from L = 6; a
  length-30 dragon needs about 17 of the 20 ENOPTL room tiles). Small dragons (L 2-3) are refused only by traps,
  boxed allies or large portal/room sums.
- Fog at the end: T3 counts the tiles the room search reached, so a small foggy pocket pays by its size; fog sides are
  never a certain trap. There is no separate fog fallback any more.
- Unknown portal exits: the search does not walk `-2` edges, so neither end body has a `-2` head. Stage A's blind
  probe step can only be the first step of a path the search already gave, so it can't be one either.
- A probable pearl on the path that isn't there: both bodies are grown as if eaten (as today's whole-path check).
- No enemy in view: T2 = 0 at both ends; only trap, room, boxed allies and portal terms count.
- Stage A stops early (a tile not seen this round, the bubble, a portal for the queen): `now_v` is scored on the
  shorter stop, `end_v` on the whole path.
- Our own body in the path: the shared search already opens our segments as they vacate, so paths are unchanged.
- A veto is what today's DEAD_END veto is: `find_remembered_pearl` skips the pearl for `PEARL_VETO_ROUNDS` (20)
  once it is out of the radius. Inside the radius it is re-judged every turn (unchanged: this search never read `veto`).

### Cost

Per candidate judged: one stage-A plan (today: a full-check plan), one or two ENOPTL calls (a timed trap search, the
enemy reach per head in view, the room search, which today's whole-path check already paid for the end). Vetoed and
skipped candidates cost the same. `lab/cpucheck` on the result before any upload.

## Measurement before fixing the threshold

Before choosing `PEARL_ENOPTL_MAX`, the ladder re-run bench runs part 2 with `PEARL_ENOPTL_MAX = 1e9` (nothing
refused) and DEBUG on. For every `PEARL enoptl` line: `now_v`, `end_v`, `L`, and whether that dragon died within 10
rounds. The threshold is picked from the death rate by `max(now_v, end_v)` bucket, then the bench is run again at that
value against main for the target metrics: deaths within 10 rounds of a pearl walk, no-legal-move boxes, pearls eaten
per 100 rounds (normal dragons).

## Tests

- Part 1: updated T5 cases (above).
- Part 2 (`pt_pearls.cp`, `pt_pearl_veto.cp`): a pearl at the end of a kelp dead end is vetoed (T1); a
  pearl in the open with no enemy is taken; a pearl whose end a shorter enemy reaches is vetoed; a multi-turn path whose
  stop this turn is next to a shorter enemy but whose end is safe is skipped with no veto; a path reached this turn
  computes one value; the queen's search is unchanged (an existing queen pearl test still passes); an empty stage-A
  plan skips with no veto; the threshold is `>=` (a value exactly 2.0 is refused).
