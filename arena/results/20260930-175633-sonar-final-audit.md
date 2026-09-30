# Tournament 20260930-175633 sonar-final-audit

- status: done
- bots: sonar-final, botv4-newsonar-baseline, starterbot
- maps: help, stronghold, schooltime, autarky, default, trauma, big_empty, Colosseum, arena, default_small, devil, dilemma, queen_of_spades, trophy
- repeats: 1
- matches: 84
- errors: 0
- sandbox: yes
- wall time: 1052.1s

## Leaderboard

win = 1, draw = 0.5. Points as A/B show colour dependence.

| # | bot | played | wins | draws | losses | points | win rate | 95% CI | pts as A | pts as B | max CPU pts/turn | mean CPU pts/turn |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | sonar-final | 56 | 44 | 1 | 11 | 44.5 | 78.6% | 66–87% | 23 | 21.5 | 86475616 | 34796806.8 |
| 2 | botv4-newsonar-baseline | 56 | 30 | 2 | 24 | 31 | 53.6% | 41–66% | 16 | 15 | 99965610 | 25070934.7 |
| 3 | starterbot | 56 | 8 | 1 | 47 | 8.5 | 14.3% | 7–26% | 4 | 4.5 | 18067036 | 5189180.7 |

## Head to head

row vs column: wins-draws-losses (points).

| bot \ vs | sonar-final | botv4-newsonar-baseline | starterbot |
|---|---|---|---|
| sonar-final | - | 16-1-11 (16.5) | 28-0-0 (28) |
| botv4-newsonar-baseline | 11-1-16 (11.5) | - | 19-1-8 (19.5) |
| starterbot | 0-0-28 (0) | 8-1-19 (8.5) | - |

## Per map

points / games played.

| map | sonar-final | botv4-newsonar-baseline | starterbot |
|---|---|---|---|
| help | 4/4 | 0/4 | 2/4 |
| stronghold | 2/4 | 4/4 | 0/4 |
| schooltime | 4/4 | 0/4 | 2/4 |
| autarky | 2/4 | 4/4 | 0/4 |
| default | 4/4 | 2/4 | 0/4 |
| trauma | 3/4 | 3/4 | 0/4 |
| big_empty | 4/4 | 0/4 | 2/4 |
| Colosseum | 2/4 | 4/4 | 0/4 |
| arena | 2.5/4 | 3.5/4 | 0/4 |
| default_small | 3/4 | 3/4 | 0/4 |
| devil | 3/4 | 3/4 | 0/4 |
| dilemma | 4/4 | 2/4 | 0/4 |
| queen_of_spades | 3/4 | 2.5/4 | 0.5/4 |
| trophy | 4/4 | 0/4 | 2/4 |

## Deaths by reason

| bot | hit a wall | hit another dragon | hit itself | lost a head-to-head | no valid action | total |
|---|---|---|---|---|---|---|
| sonar-final | 0 | 25 | 1 | 580 | 2188 | 2794 |
| botv4-newsonar-baseline | 0 | 6 | 23 | 394 | 1511 | 1934 |
| starterbot | 8 | 3 | 37 | 86 | 0 | 134 |

## Dragons

dragons fielded (split children included) and "hit itself" deaths per dragon.

| bot | dragons | hit itself | self-hits per dragon |
|---|---|---|---|
| sonar-final | 3768 | 1 | 0.000 |
| botv4-newsonar-baseline | 2368 | 23 | 0.010 |
| starterbot | 160 | 37 | 0.231 |

## Other notices

engine lines such as `exceeded CPU limit`, counted per bot.

| bot | exceeded CPU limit | exited with code 0 |
|---|---|---|
| sonar-final | 0 | 0 |
| botv4-newsonar-baseline | 161 | 1 |
| starterbot | 0 | 0 |

## Sandbox CPU points

| bot | max/turn | mean/turn | turns sampled |
|---|---|---|---|
| sonar-final | 86475616 | 34796806.8 | 136149 |
| botv4-newsonar-baseline | 99965610 | 25070934.7 | 83100 |
| starterbot | 18067036 | 5189180.7 | 8810 |
