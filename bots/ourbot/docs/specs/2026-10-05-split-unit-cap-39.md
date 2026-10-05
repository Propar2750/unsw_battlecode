# Spec: stop the unconditional split near the unit limit (issue #39)

Date: 2026-10-05
Issue: #39 (Dragon splitting based on number of dragons remaining)
Branch: `feat/split-cap-39`
Status: **REVERTED** on main (a194daf). The code lives only on the pushed branch `feat/split-cap-39`. Local tuning
(`lab/splitcap/RESULTS.md`, the #39 issue comment): every cap lost to the uncapped bot. User: "the results clearly
show that it is not good to push this bot ; so we wont push it". To bring it back, revert a194daf, don't re-merge
the branch: git sees it as already merged.

## What the user said (verbatim)

> #39 stop uncondintional splitting after you have 55 dragons and also try to tune this hyperparameter to be the best to prevent unexpected deaths, i think 55 is alr but 60 could be alright too. Actually start with 58. The conditional and benefitial splitting . if on a turn there are 63snakes and the snakes length is 2 it suicides.

On the design:

> actually remove the dying at of length 2 at round 63 , that is not needed complexity.

So the length-2 suicide at 63 dragons is **not** part of this change.

## Why

`splitting::decide` rule 1 splits off 2 segments whenever `L >= SPLIT_MIN_LEN` (4) before `SPLIT_UNTIL_ROUND` (350),
whatever the team size. In match 1061224 (`docs/analysis/2026-10-04-match-1061224-traps.md`) this held the team at
63 of 64 units from about round 100 to 350. `actions::may_split` keeps the last slot for the queen, so every escape
split (pocket exit, head split, trapped split) was refused. Two long dragons (length 15 and 27) sent no action and
died, and we lost 64 vs 65 on longest dragon.

## Change

1. `hyperparameters.hpp`: `inline int SPLIT_UNIT_CAP = 58;` next to the other `SPLIT_*` values. The value is the
   team size (`ct.get_unit_count()`, living dragons on our team at the start of this dragon's turn) at which rule 1
   stops.
2. `splitting::decide`: after the round/length check, `if (ct.get_unit_count() >= hp::SPLIT_UNIT_CAP) return 0;`
   Under DEBUG it logs `SPLIT cap <unit_count>` first. The gate is placed before the eat-first search, so the turn
   at the cap also skips that search.

Nothing else changes.

## Behaviour

- **Below the cap** (unit count < 58): rule 1 is exactly as before.
- **At or above the cap** (58+): `decide` returns 0, and the dragon goes on to routes / pearls / explore as if
  rule 1 had not matched.
- **The queen**: her early split (`queen_turn.cpp`, before `QUEEN_SPLIT_UNTIL_ROUND` 75) calls the same `decide`,
  so she is capped too. In practice the team is far below 58 before round 75.
- **Conditional splits are not capped.** They still go through `actions::may_split` (team < 63, or < 64 for the
  queen's own last-slot splits), so they can take the team from 58 up to 63:
  - pocket early split (#36, `_pocket_early_split`)
  - pocket exit split (`_in_pocket`)
  - head split (`_fallback` on `fallback::SPLIT`)
  - trapped split (`movement::_trapped`, including the queen's escape and certain-death splits)
- **Pocket routes** are still planned only while the team is below 63 (`_below_limit`), as before.
- **Edge: the count within a round.** `UNIT_COUNT` is read per dragon's turn and a split adds the child at once, so
  dragons later in the same round see the higher count. Several dragons cannot all split past the cap in one round.
  The last one to split below 58 can take the team to exactly 58.
- **Edge: the count drops.** When deaths take the team back below 58, rule 1 starts again on the next dragon's turn.
- **Edge: cap >= 63.** Then the cap never fires before `may_split` does. That is the old behaviour.

## Tests (`tests/pt_splitting.cp`)

- At `unit_count = SPLIT_UNIT_CAP - 1`, a length-4 dragon in round < 350 splits off 2 (rule 1 still fires).
- At `unit_count = SPLIT_UNIT_CAP` (and above), the same dragon returns 0.
- The queen at the cap returns 0 from `decide`.
- Existing tests keep `unit_limit = 10` in the fake controller. If any of them now sit at or above the cap, the
  test must make that explicit, not by changing the cap.

## Tuning (after the merge)

- Caps 55 / 58 / 60, local arena, real ladder maps (`arena/ladder`), at least 3 repeats per map and colour, no
  sandbox, at most 3 games at once.
- Metric, "unexpected deaths": our dragons that die by `no_valid_action` while the team is at 63+. Also report
  queen deaths and wins.
- Local wins don't predict the ladder. The local run only picks the cap. The real check is the same metric on
  ladder replays: v26 vs the version with the cap.
