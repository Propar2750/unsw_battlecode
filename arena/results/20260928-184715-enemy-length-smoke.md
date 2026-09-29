# Tournament 20260928-184715 enemy-length-smoke

- status: done
- bots: botv3, botv2
- maps: Colosseum, arena, autarky, big_empty, default, default_small, devil, dilemma, help, queen_of_spades, schooltime, stronghold, trauma, trophy
- repeats: 1
- matches: 28
- errors: 1
- sandbox: yes
- wall time: 841.6s

## Leaderboard

win = 1, draw = 0.5. Points as A/B show colour dependence.

| # | bot | played | wins | draws | losses | points | win rate | 95% CI | pts as A | pts as B | max CPU pts/turn | mean CPU pts/turn |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | botv2 | 27 | 16 | 0 | 11 | 16 | 59.3% | 41–76% | 9 | 7 | 99872519 | 20802144.9 |
| 2 | botv3 | 27 | 11 | 0 | 16 | 11 | 40.7% | 24–59% | 7 | 4 | 98715590 | 21373749.7 |

## Head to head

row vs column: wins-draws-losses (points).

| bot \ vs | botv2 | botv3 |
|---|---|---|
| botv2 | - | 16-0-11 (16) |
| botv3 | 11-0-16 (11) | - |

## Per map

points / games played.

| map | botv2 | botv3 |
|---|---|---|
| Colosseum | 1/2 | 1/2 |
| arena | 1/2 | 1/2 |
| autarky | 1/2 | 1/2 |
| big_empty | 1/2 | 1/2 |
| default | 2/2 | 0/2 |
| default_small | 2/2 | 0/2 |
| devil | 1/2 | 1/2 |
| dilemma | 1/2 | 1/2 |
| help | 0/1 | 1/1 |
| queen_of_spades | 2/2 | 0/2 |
| schooltime | 1/2 | 1/2 |
| stronghold | 0/2 | 2/2 |
| trauma | 2/2 | 0/2 |
| trophy | 1/2 | 1/2 |

## Deaths by reason

| bot | hit a wall | hit another dragon | hit itself | lost a head-to-head | total |
|---|---|---|---|---|---|
| botv2 | 1272 | 1371 | 1 | 622 | 3266 |
| botv3 | 1260 | 1186 | 1 | 514 | 2961 |

## Dragons

dragons fielded (split children included) and "hit itself" deaths per dragon.

| bot | dragons | hit itself | self-hits per dragon |
|---|---|---|---|
| botv2 | 3436 | 1 | 0.000 |
| botv3 | 3140 | 1 | 0.000 |

## Sandbox CPU points

| bot | max/turn | mean/turn | turns sampled |
|---|---|---|---|
| botv2 | 99872519 | 20802144.9 | 59825 |
| botv3 | 98715590 | 21373749.7 | 60328 |

## Games

lengths at the end as longest/total/alive/peak (peak: the longest any dragon of that side was at any round).

| map | A | B | winner | rounds | reason | A lengths | B lengths |
|---|---|---|---|---|---|---|---|
| Colosseum | botv3 | botv2 | botv2 | 137 | by elimination | 67/67/1/68 | 75/75/1/75 |
| Colosseum | botv2 | botv3 | botv3 | 98 | by elimination | 54/56/2/56 | 46/46/1/46 |
| arena | botv3 | botv2 | botv3 | 500 | on length) (5m25s | 20/57/8/49 | 11/22/5/34 |
| arena | botv2 | botv3 | botv2 | 500 | on length) (5m06s | 10/21/3/58 | 10/62/9/58 |
| autarky | botv3 | botv2 | botv3 | 500 | on length) (5m47s | 57/151/12/57 | 44/134/10/44 |
| autarky | botv2 | botv3 | botv2 | 500 | on length) (5m47s | 79/137/8/79 | 48/157/12/48 |
| big_empty | botv3 | botv2 | botv2 | 500 | on length | 266/748/3/266 | 287/778/3/287 |
| big_empty | botv2 | botv3 | botv3 | 500 | on length | 262/734/3/262 | 268/753/3/268 |
| default | botv3 | botv2 | botv2 | 500 | on length | 80/222/5/81 | 94/94/1/94 |
| default | botv2 | botv3 | botv2 | 500 | on length | 100/198/3/100 | 65/124/3/65 |
| default_small | botv3 | botv2 | botv2 | 500 | on length) (1m50s | 9/60/11/34 | 23/73/13/43 |
| default_small | botv2 | botv3 | botv2 | 500 | on length) (2m16s | 17/81/15/29 | 7/45/11/25 |
| devil | botv3 | botv2 | botv3 | 500 | on length) (2m38s | 45/114/6/51 | 23/65/9/28 |
| devil | botv2 | botv3 | botv2 | 500 | on length) (3m35s | 35/108/11/40 | 27/118/14/27 |
| dilemma | botv3 | botv2 | botv3 | 500 | on length) (5m03s | 16/53/4/16 | 14/50/4/14 |
| dilemma | botv2 | botv3 | botv2 | 500 | on length) (4m51s | 19/58/4/20 | 19/53/4/19 |
| help | botv3 | botv2 | botv3 | 500 | on length) (9m34s | 503/1632/49/503 | 409/1553/49/412 |
| help | botv2 | botv3 | - | - | - | - | - |
| queen_of_spades | botv3 | botv2 | botv2 | 500 | on length | 33/93/8/36 | 37/89/5/40 |
| queen_of_spades | botv2 | botv3 | botv2 | 500 | on length | 91/91/1/93 | 55/55/1/55 |
| schooltime | botv3 | botv2 | botv3 | 500 | on length | 127/297/5/127 | 90/209/4/94 |
| schooltime | botv2 | botv3 | botv2 | 500 | on length | 122/122/1/122 | 89/129/2/139 |
| stronghold | botv3 | botv2 | botv3 | 500 | on length | 105/158/3/105 | 59/127/4/65 |
| stronghold | botv2 | botv3 | botv3 | 500 | on length | 36/49/3/51 | 146/266/2/146 |
| trauma | botv3 | botv2 | botv2 | 500 | on length | 26/46/2/28 | 27/46/2/27 |
| trauma | botv2 | botv3 | botv2 | 500 | on length | 37/37/1/37 | 21/21/1/24 |
| trophy | botv3 | botv2 | botv2 | 500 | on length) (1m11s | 12/68/11/45 | 60/184/17/60 |
| trophy | botv2 | botv3 | botv3 | 500 | on length | 103/103/1/104 | 112/287/3/112 |

## Errors

| # | map | A | B | rep | error |
|---|---|---|---|---|---|
| 17 | help | botv2 | botv3 | 1 | timeout after 600s |
