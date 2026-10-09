# Spec: attack-near-3, enemy side back to "in view"

Date: 2026-10-09
Branch: `feat/near3-enemy-view`
Amends: `2026-10-09-attack-near-3.md` §3-§5 (enemy side only).

## What the user said (verbatim)

> 1. yeah go ahead with that. and tell the current session  who is pushing tell them to push this and then send the ladder tests.

"1." refers to the recommendation after v61 (report `ladder_replays/21683-v61/analysis/push-and-test/report.md`):
"Keep the 3-step rule for allies, but for enemies go back to the old 'any other enemy head in view, or a sonar
report in the 7x7 box'".

## Why

In v61 the enemy side of attack-near-3 cost about 5 length per game. With no ally near, rams next to an enemy 4-6
steps from the hit rose about 4x, and the enemy ate most of their drops (376 of 589). The ally side was neutral and
stays as it is.

## Design

`_other_enemy_near` goes back to v60's test. `near_collision` is still used for allies only.

- **Other enemy near** = any tile in `m.enemy_view` whose dragon id (`occ >> 5`) differs from the target's. A body
  alone counts, as in v60. Or a sonar report in the 7x7 box round our head (`safety::_report_near(m, head)`). The
  report may be of the target: `_report_near` can't tell, as in v60.
- **find_attack:** the drops gate is `ATTACK_ENEMY_DROPS` on, no ally head `near_collision` the target (unchanged
  from v61), and the other-enemy test above. The gate needs `head` again.
- **find_trade:** the candidate loop is unchanged. Condition 2 becomes "no other enemy near" by the test above. With
  two enemy dragons in view every candidate is blocked, which matches v60 (only one dragon in view may be traded).
  Condition 1, an ally `near_collision` the target, is unchanged.
- **Reports:** no longer searched from their tile, and there is no skip of the target's own report tile.

Edge cases:
- **The target dragon's own body tiles** have the target's id, so they never count.
- **A map under 7 wide or high** can list a tile twice. That changes nothing: any one tile counts.
- **`head < 0`:** `_report_near` returns false. find_trade already returns None.

## Tests

`pt_attacking.cp` (and the `pt_normal_turn.cp` drop-veto log test if affected): the v61 tests of the enemy side go
back to the v60 meaning:
- a second enemy body in view blocks or vetoes,
- a far enemy head in view blocks or vetoes,
- a report in the box blocks or vetoes.

The ally-side tests and the near_collision tests stay.
