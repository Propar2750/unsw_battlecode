# Tournament 20260930-024749 sonar-release-audit

- status: done
- bots: sonar-release, botv4-newsonar-baseline, starterbot
- maps: Colosseum, arena, autarky, big_empty, default, default_small, devil, dilemma, help, queen_of_spades, schooltime, stronghold, trauma, trophy
- repeats: 2
- matches: 168
- errors: 0
- sandbox: yes
- wall time: 2104.8s

## Leaderboard

win = 1, draw = 0.5. Points as A/B show colour dependence.

| # | bot | played | wins | draws | losses | points | win rate | 95% CI | pts as A | pts as B | max CPU pts/turn | mean CPU pts/turn |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | sonar-release | 112 | 93 | 0 | 19 | 93 | 83.0% | 75–89% | 46 | 47 | 99949017 | 32654921.1 |
| 2 | botv4-newsonar-baseline | 112 | 61 | 0 | 51 | 61 | 54.5% | 45–63% | 31 | 30 | 99928836 | 25112250.7 |
| 3 | starterbot | 112 | 14 | 0 | 98 | 14 | 12.5% | 8–20% | 8 | 6 | 18067251 | 5182591.8 |

## Head to head

row vs column: wins-draws-losses (points).

| bot \ vs | sonar-release | botv4-newsonar-baseline | starterbot |
|---|---|---|---|
| sonar-release | - | 37-0-19 (37) | 56-0-0 (56) |
| botv4-newsonar-baseline | 19-0-37 (19) | - | 42-0-14 (42) |
| starterbot | 0-0-56 (0) | 14-0-42 (14) | - |

## Per map

points / games played.

| map | sonar-release | botv4-newsonar-baseline | starterbot |
|---|---|---|---|
| Colosseum | 4/8 | 8/8 | 0/8 |
| arena | 6/8 | 6/8 | 0/8 |
| autarky | 7/8 | 5/8 | 0/8 |
| big_empty | 8/8 | 0/8 | 4/8 |
| default | 8/8 | 4/8 | 0/8 |
| default_small | 5/8 | 7/8 | 0/8 |
| devil | 5/8 | 7/8 | 0/8 |
| dilemma | 8/8 | 4/8 | 0/8 |
| help | 8/8 | 0/8 | 4/8 |
| queen_of_spades | 8/8 | 4/8 | 0/8 |
| schooltime | 8/8 | 0/8 | 4/8 |
| stronghold | 4/8 | 8/8 | 0/8 |
| trauma | 6/8 | 6/8 | 0/8 |
| trophy | 8/8 | 2/8 | 2/8 |

## Deaths by reason

| bot | hit a wall | hit another dragon | hit itself | lost a head-to-head | no valid action | total |
|---|---|---|---|---|---|---|
| sonar-release | 0 | 44 | 7 | 1114 | 6060 | 7225 |
| botv4-newsonar-baseline | 0 | 28 | 69 | 784 | 3398 | 4279 |
| starterbot | 16 | 4 | 76 | 176 | 0 | 272 |

## Dragons

dragons fielded (split children included) and "hit itself" deaths per dragon.

| bot | dragons | hit itself | self-hits per dragon |
|---|---|---|---|
| sonar-release | 9263 | 7 | 0.001 |
| botv4-newsonar-baseline | 5303 | 69 | 0.013 |
| starterbot | 320 | 76 | 0.237 |

## Other notices

engine lines such as `exceeded CPU limit`, counted per bot.

| bot | exceeded CPU limit |
|---|---|
| sonar-release | 1869 |
| botv4-newsonar-baseline | 289 |
| starterbot | 0 |

## Sandbox CPU points

| bot | max/turn | mean/turn | turns sampled |
|---|---|---|---|
| sonar-release | 99949017 | 32654921.1 | 263668 |
| botv4-newsonar-baseline | 99928836 | 25112250.7 | 168762 |
| starterbot | 18067251 | 5182591.8 | 18392 |
