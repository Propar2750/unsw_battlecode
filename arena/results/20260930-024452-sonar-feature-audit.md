# Tournament 20260930-024452 sonar-feature-audit

- status: done
- bots: sonar-static, sonar-child-portal, sonar-attacker, sonar-merge
- maps: default_small, arena
- repeats: 1
- matches: 24
- errors: 0
- sandbox: yes
- wall time: 494.1s

## Leaderboard

win = 1, draw = 0.5. Points as A/B show colour dependence.

| # | bot | played | wins | draws | losses | points | win rate | 95% CI | pts as A | pts as B | max CPU pts/turn | mean CPU pts/turn |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | sonar-static | 12 | 6 | 3 | 3 | 7.5 | 50.0% | 25–75% | 5.5 | 2 | 87798844 | 29648187.1 |
| 2 | sonar-child-portal | 12 | 5 | 2 | 5 | 6 | 41.7% | 19–68% | 4 | 2 | 89237109 | 29842125.9 |
| 3 | sonar-merge | 12 | 5 | 2 | 5 | 6 | 41.7% | 19–68% | 5 | 1 | 89800210 | 30215490.8 |
| 4 | sonar-attacker | 12 | 3 | 3 | 6 | 4.5 | 25.0% | 9–53% | 3 | 1.5 | 90046729 | 30041816.0 |

## Head to head

row vs column: wins-draws-losses (points).

| bot \ vs | sonar-static | sonar-child-portal | sonar-merge | sonar-attacker |
|---|---|---|---|---|
| sonar-static | - | 3-0-1 (3) | 2-1-1 (2.5) | 1-2-1 (2) |
| sonar-child-portal | 1-0-3 (1) | - | 2-1-1 (2.5) | 2-1-1 (2.5) |
| sonar-merge | 1-1-2 (1.5) | 1-1-2 (1.5) | - | 3-0-1 (3) |
| sonar-attacker | 1-2-1 (2) | 1-1-2 (1.5) | 1-0-3 (1) | - |

## Per map

points / games played.

| map | sonar-static | sonar-child-portal | sonar-merge | sonar-attacker |
|---|---|---|---|---|
| default_small | 4/6 | 2/6 | 4/6 | 2/6 |
| arena | 3.5/6 | 4/6 | 2/6 | 2.5/6 |

## Deaths by reason

| bot | lost a head-to-head | no valid action | total |
|---|---|---|---|
| sonar-static | 136 | 112 | 248 |
| sonar-child-portal | 168 | 102 | 270 |
| sonar-merge | 156 | 112 | 268 |
| sonar-attacker | 160 | 77 | 237 |

## Dragons

dragons fielded (split children included) and "hit itself" deaths per dragon.

| bot | dragons | hit itself | self-hits per dragon |
|---|---|---|---|
| sonar-static | 346 | 0 | 0.000 |
| sonar-child-portal | 341 | 0 | 0.000 |
| sonar-merge | 365 | 0 | 0.000 |
| sonar-attacker | 271 | 0 | 0.000 |

## Sandbox CPU points

| bot | max/turn | mean/turn | turns sampled |
|---|---|---|---|
| sonar-static | 87798844 | 29648187.1 | 8916 |
| sonar-child-portal | 89237109 | 29842125.9 | 5354 |
| sonar-merge | 89800210 | 30215490.8 | 9112 |
| sonar-attacker | 90046729 | 30041816.0 | 5121 |
