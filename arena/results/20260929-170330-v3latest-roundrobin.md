# Tournament 20260929-170330 v3latest-roundrobin

- status: done
- bots: botv3, gptbot, claudebot13, claudeswarm3, botv2
- maps: Colosseum, arena, autarky, big_empty, default, default_small, devil, dilemma, help, queen_of_spades, schooltime, stronghold, trauma, trophy
- repeats: 3
- matches: 840
- errors: 0
- wall time: 1436.9s

## Leaderboard

win = 1, draw = 0.5. Points as A/B show colour dependence.

| # | bot | played | wins | draws | losses | points | win rate | 95% CI | pts as A | pts as B |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | claudeswarm3 | 336 | 263 | 0 | 73 | 263 | 78.3% | 74–82% | 133 | 130 |
| 2 | claudebot13 | 336 | 216 | 0 | 120 | 216 | 64.3% | 59–69% | 113 | 103 |
| 3 | gptbot | 336 | 131 | 0 | 205 | 131 | 39.0% | 34–44% | 64 | 67 |
| 4 | botv3 | 336 | 125 | 0 | 211 | 125 | 37.2% | 32–42% | 62 | 63 |
| 5 | botv2 | 336 | 105 | 0 | 231 | 105 | 31.2% | 26–36% | 54 | 51 |

## Head to head

row vs column: wins-draws-losses (points).

| bot \ vs | claudeswarm3 | claudebot13 | gptbot | botv3 | botv2 |
|---|---|---|---|---|---|
| claudeswarm3 | - | 55-0-29 (55) | 79-0-5 (79) | 63-0-21 (63) | 66-0-18 (66) |
| claudebot13 | 29-0-55 (29) | - | 67-0-17 (67) | 57-0-27 (57) | 63-0-21 (63) |
| gptbot | 5-0-79 (5) | 17-0-67 (17) | - | 52-0-32 (52) | 57-0-27 (57) |
| botv3 | 21-0-63 (21) | 27-0-57 (27) | 32-0-52 (32) | - | 45-0-39 (45) |
| botv2 | 18-0-66 (18) | 21-0-63 (21) | 27-0-57 (27) | 39-0-45 (39) | - |

## Per map

points / games played.

| map | claudeswarm3 | claudebot13 | gptbot | botv3 | botv2 |
|---|---|---|---|---|---|
| Colosseum | 20/24 | 21/24 | 13/24 | 5/24 | 1/24 |
| arena | 22/24 | 20/24 | 12/24 | 2/24 | 4/24 |
| autarky | 11/24 | 13/24 | 2/24 | 18/24 | 16/24 |
| big_empty | 24/24 | 17/24 | 5/24 | 9/24 | 5/24 |
| default | 21/24 | 18/24 | 14/24 | 7/24 | 0/24 |
| default_small | 19/24 | 21/24 | 14/24 | 2/24 | 4/24 |
| devil | 21/24 | 17/24 | 16/24 | 3/24 | 3/24 |
| dilemma | 14/24 | 2/24 | 9/24 | 21/24 | 14/24 |
| help | 17/24 | 19/24 | 1/24 | 14/24 | 9/24 |
| queen_of_spades | 21/24 | 19/24 | 13/24 | 3/24 | 4/24 |
| schooltime | 23/24 | 16/24 | 8/24 | 6/24 | 7/24 |
| stronghold | 13/24 | 10/24 | 5/24 | 18/24 | 14/24 |
| trauma | 14/24 | 6/24 | 5/24 | 14/24 | 21/24 |
| trophy | 23/24 | 17/24 | 14/24 | 3/24 | 3/24 |

## Deaths by reason

| bot | hit a wall | hit another dragon | hit itself | lost a head-to-head | no valid action | total |
|---|---|---|---|---|---|---|
| claudeswarm3 | 8509 | 26065 | 12167 | 7700 | 0 | 54441 |
| claudebot13 | 11220 | 23596 | 9543 | 5736 | 0 | 50095 |
| gptbot | 4513 | 26762 | 17419 | 6116 | 0 | 54810 |
| botv3 | 12335 | 20202 | 233 | 6140 | 3047 | 41957 |
| botv2 | 13038 | 8635 | 13 | 2700 | 0 | 24386 |

## Dragons

dragons fielded (split children included) and "hit itself" deaths per dragon.

| bot | dragons | hit itself | self-hits per dragon |
|---|---|---|---|
| claudeswarm3 | 62109 | 12167 | 0.196 |
| claudebot13 | 54899 | 9543 | 0.174 |
| gptbot | 60082 | 17419 | 0.290 |
| botv3 | 42624 | 233 | 0.005 |
| botv2 | 25216 | 13 | 0.001 |

## Games

lengths at the end as longest/total/alive/peak (peak: the longest any dragon of that side was at any round).

| map | A | B | winner | rounds | reason | A lengths | B lengths |
|---|---|---|---|---|---|---|---|
| Colosseum | botv3 | gptbot | gptbot | 60 | by elimination | 23/23/1/23 | 8/60/16/8 |
| Colosseum | gptbot | botv3 | gptbot | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| Colosseum | botv3 | claudebot13 | claudebot13 | 10 | by elimination | 5/5/1/5 | 3/5/2/4 |
| Colosseum | claudebot13 | botv3 | claudebot13 | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| Colosseum | botv3 | claudeswarm3 | claudeswarm3 | 11 | by elimination | 6/6/1/6 | 2/8/4/4 |
| Colosseum | claudeswarm3 | botv3 | claudeswarm3 | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| Colosseum | botv3 | botv2 | botv3 | 29 | by elimination | 10/10/1/10 | 11/11/1/11 |
| Colosseum | botv2 | botv3 | botv2 | 174 | by elimination | 54/56/2/59 | 89/89/1/89 |
| Colosseum | gptbot | claudebot13 | claudebot13 | 132 | by elimination | 6/6/1/7 | 10/119/22/10 |
| Colosseum | claudebot13 | gptbot | claudebot13 | 154 | by elimination | 13/115/20/13 | 6/6/1/6 |
| Colosseum | gptbot | claudeswarm3 | claudeswarm3 | 142 | by elimination | 3/3/1/5 | 10/110/22/11 |
| Colosseum | claudeswarm3 | gptbot | claudeswarm3 | 75 | by elimination | 4/68/24/5 | 4/6/2/4 |
| Colosseum | gptbot | botv2 | gptbot | 4 | by elimination | 3/5/2/4 | 0/0/0/4 |
| Colosseum | botv2 | gptbot | gptbot | 6 | by elimination | 5/5/1/5 | 2/4/2/4 |
| Colosseum | claudebot13 | claudeswarm3 | claudebot13 | 112 | by elimination | 10/127/30/13 | 3/3/1/4 |
| Colosseum | claudeswarm3 | claudebot13 | claudeswarm3 | 144 | by elimination | 8/125/25/10 | 3/3/1/5 |
| Colosseum | claudebot13 | botv2 | claudebot13 | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| Colosseum | botv2 | claudebot13 | claudebot13 | 27 | by elimination | 10/10/1/10 | 4/22/8/4 |
| Colosseum | claudeswarm3 | botv2 | claudeswarm3 | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| Colosseum | botv2 | claudeswarm3 | claudeswarm3 | 24 | by elimination | 11/11/1/11 | 4/25/10/4 |
| arena | botv3 | gptbot | gptbot | 12 | by elimination | 5/5/1/5 | 3/5/2/4 |
| arena | gptbot | botv3 | gptbot | 18 | by elimination | 4/15/6/4 | 11/11/1/11 |
| arena | botv3 | claudebot13 | claudebot13 | 9 | by elimination | 4/4/1/4 | 4/6/2/4 |
| arena | claudebot13 | botv3 | claudebot13 | 12 | by elimination | 2/4/2/4 | 6/6/1/6 |
| arena | botv3 | claudeswarm3 | claudeswarm3 | 20 | by elimination | 8/8/1/8 | 4/23/8/4 |
| arena | claudeswarm3 | botv3 | claudeswarm3 | 22 | by elimination | 6/48/13/6 | 9/9/1/9 |
| arena | botv3 | botv2 | botv3 | 500 | on length | 13/25/3/37 | 12/52/6/33 |
| arena | botv2 | botv3 | botv2 | 498 | by elimination | 14/72/12/37 | 0/0/0/39 |
| arena | gptbot | claudebot13 | claudebot13 | 65 | by elimination | 3/3/1/6 | 11/76/19/11 |
| arena | claudebot13 | gptbot | claudebot13 | 48 | by elimination | 7/72/20/10 | 3/3/1/5 |
| arena | gptbot | claudeswarm3 | claudeswarm3 | 90 | by elimination | 5/5/1/9 | 7/59/17/8 |
| arena | claudeswarm3 | gptbot | claudeswarm3 | 19 | by elimination | 5/31/11/5 | 3/6/2/4 |
| arena | gptbot | botv2 | gptbot | 12 | by elimination | 3/5/2/4 | 0/0/0/4 |
| arena | botv2 | gptbot | gptbot | 14 | by elimination | 5/5/1/5 | 2/4/2/4 |
| arena | claudebot13 | claudeswarm3 | claudeswarm3 | 56 | by elimination | 0/0/0/6 | 7/61/16/11 |
| arena | claudeswarm3 | claudebot13 | claudeswarm3 | 87 | by elimination | 9/77/18/11 | 3/3/1/7 |
| arena | claudebot13 | botv2 | claudebot13 | 18 | by elimination | 3/14/5/4 | 9/9/1/9 |
| arena | botv2 | claudebot13 | claudebot13 | 12 | by elimination | 5/5/1/5 | 3/6/2/4 |
| arena | claudeswarm3 | botv2 | claudeswarm3 | 10 | by elimination | 4/6/2/4 | 5/5/1/5 |
| arena | botv2 | claudeswarm3 | claudeswarm3 | 16 | by elimination | 8/8/1/8 | 3/5/2/4 |
| autarky | botv3 | gptbot | botv3 | 500 | on length | 82/82/1/82 | 26/107/9/26 |
| autarky | gptbot | botv3 | botv3 | 500 | on length | 18/125/19/27 | 39/119/4/41 |
| autarky | botv3 | claudebot13 | botv3 | 500 | on length | 40/68/4/40 | 38/93/7/38 |
| autarky | claudebot13 | botv3 | botv3 | 500 | on length | 42/96/6/42 | 76/95/3/76 |
| autarky | botv3 | claudeswarm3 | botv3 | 500 | on length | 67/67/1/67 | 33/93/10/33 |
| autarky | claudeswarm3 | botv3 | claudeswarm3 | 449 | by elimination | 28/123/16/28 | 64/64/1/64 |
| autarky | botv3 | botv2 | botv2 | 500 | on length | 47/85/5/47 | 68/132/10/68 |
| autarky | botv2 | botv3 | botv3 | 500 | on length | 23/93/9/32 | 57/71/3/58 |
| autarky | gptbot | claudebot13 | claudebot13 | 500 | on length | 21/102/8/39 | 31/77/8/31 |
| autarky | claudebot13 | gptbot | claudebot13 | 500 | on length | 46/77/7/46 | 17/103/17/17 |
| autarky | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length | 11/38/6/15 | 47/122/11/47 |
| autarky | claudeswarm3 | gptbot | claudeswarm3 | 500 | on length | 46/155/14/46 | 8/8/1/15 |
| autarky | gptbot | botv2 | botv2 | 500 | on length | 16/121/12/16 | 54/109/4/54 |
| autarky | botv2 | gptbot | botv2 | 500 | on length | 73/92/3/73 | 16/121/13/27 |
| autarky | claudebot13 | claudeswarm3 | claudebot13 | 500 | on length | 41/68/5/41 | 31/88/8/31 |
| autarky | claudeswarm3 | claudebot13 | claudeswarm3 | 366 | by elimination | 7/153/53/16 | 0/0/0/16 |
| autarky | claudebot13 | botv2 | claudebot13 | 500 | on length | 29/70/5/37 | 17/19/2/21 |
| autarky | botv2 | claudebot13 | botv2 | 500 | on length | 63/82/3/63 | 40/90/5/40 |
| autarky | claudeswarm3 | botv2 | botv2 | 500 | on length | 48/74/4/48 | 56/102/4/56 |
| autarky | botv2 | claudeswarm3 | botv2 | 500 | on length | 65/84/3/65 | 47/72/5/47 |
| big_empty | botv3 | gptbot | botv3 | 500 | on length | 84/124/4/95 | 52/1100/64/117 |
| big_empty | gptbot | botv3 | botv3 | 500 | on length | 39/836/61/83 | 199/285/4/199 |
| big_empty | botv3 | claudebot13 | claudebot13 | 152 | by elimination | 59/59/1/59 | 44/408/17/44 |
| big_empty | claudebot13 | botv3 | claudebot13 | 483 | by elimination | 87/1453/53/99 | 0/0/0/125 |
| big_empty | botv3 | claudeswarm3 | claudeswarm3 | 446 | by elimination | 19/19/1/44 | 67/1341/50/74 |
| big_empty | claudeswarm3 | botv3 | claudeswarm3 | 98 | by elimination | 18/422/53/18 | 0/0/0/23 |
| big_empty | botv3 | botv2 | botv3 | 500 | on length | 269/732/3/269 | 239/670/3/239 |
| big_empty | botv2 | botv3 | botv2 | 500 | on length | 264/697/4/264 | 256/615/5/256 |
| big_empty | gptbot | claudebot13 | claudebot13 | 500 | on length | 72/374/48/72 | 93/1016/48/93 |
| big_empty | claudebot13 | gptbot | claudebot13 | 500 | on length | 94/1148/52/136 | 26/315/43/49 |
| big_empty | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length) (1m10s | 15/148/23/20 | 75/1279/52/86 |
| big_empty | claudeswarm3 | gptbot | claudeswarm3 | 500 | on length) (1m11s | 111/1161/52/111 | 26/223/30/26 |
| big_empty | gptbot | botv2 | botv2 | 500 | on length | 47/1185/66/82 | 94/94/1/96 |
| big_empty | botv2 | gptbot | gptbot | 329 | by elimination | 106/106/1/106 | 106/1191/65/106 |
| big_empty | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length) (1m26s | 44/291/17/44 | 62/1141/51/62 |
| big_empty | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length) (1m24s | 54/928/49/75 | 38/294/17/48 |
| big_empty | claudebot13 | botv2 | claudebot13 | 500 | on length | 142/1457/52/142 | 92/166/3/94 |
| big_empty | botv2 | claudebot13 | claudebot13 | 500 | on length | 17/17/1/114 | 133/1547/52/133 |
| big_empty | claudeswarm3 | botv2 | claudeswarm3 | 343 | by elimination | 68/1178/54/70 | 61/61/1/61 |
| big_empty | botv2 | claudeswarm3 | claudeswarm3 | 142 | by elimination | 32/32/1/32 | 31/604/53/31 |
| default | botv3 | gptbot | gptbot | 78 | by elimination | 10/10/1/11 | 4/27/10/5 |
| default | gptbot | botv3 | gptbot | 262 | by elimination | 22/166/16/23 | 0/0/0/44 |
| default | botv3 | claudebot13 | claudebot13 | 195 | by elimination | 22/22/1/22 | 9/92/18/9 |
| default | claudebot13 | botv3 | claudebot13 | 211 | by elimination | 14/88/17/15 | 8/8/1/24 |
| default | botv3 | claudeswarm3 | claudeswarm3 | 164 | by elimination | 11/11/1/16 | 3/77/32/4 |
| default | claudeswarm3 | botv3 | claudeswarm3 | 198 | by elimination | 3/80/32/4 | 0/0/0/17 |
| default | botv3 | botv2 | botv3 | 500 | on length | 71/71/1/71 | 70/151/4/72 |
| default | botv2 | botv3 | botv3 | 500 | on length | 74/125/2/74 | 84/144/2/84 |
| default | gptbot | claudebot13 | claudebot13 | 500 | on length | 16/110/11/19 | 25/72/5/27 |
| default | claudebot13 | gptbot | claudebot13 | 500 | on length | 48/111/7/48 | 10/52/11/24 |
| default | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length | 10/25/3/10 | 40/134/11/40 |
| default | claudeswarm3 | gptbot | claudeswarm3 | 500 | on length | 21/99/8/21 | 14/23/3/14 |
| default | gptbot | botv2 | gptbot | 135 | by elimination | 7/60/16/8 | 27/27/1/27 |
| default | botv2 | gptbot | gptbot | 107 | by elimination | 12/12/1/13 | 6/45/14/6 |
| default | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length | 13/19/2/13 | 16/95/9/16 |
| default | claudeswarm3 | claudebot13 | claudebot13 | 500 | on length | 16/92/11/16 | 18/55/5/20 |
| default | claudebot13 | botv2 | claudebot13 | 214 | by elimination | 15/107/16/15 | 21/21/1/21 |
| default | botv2 | claudebot13 | claudebot13 | 161 | by elimination | 15/15/1/18 | 7/66/17/7 |
| default | claudeswarm3 | botv2 | claudeswarm3 | 188 | by elimination | 4/97/39/4 | 3/3/1/15 |
| default | botv2 | claudeswarm3 | claudeswarm3 | 175 | by elimination | 0/0/0/20 | 4/87/36/4 |
| default_small | botv3 | gptbot | gptbot | 36 | by elimination | 10/10/1/10 | 4/19/7/4 |
| default_small | gptbot | botv3 | gptbot | 117 | by elimination | 7/57/15/7 | 6/6/1/14 |
| default_small | botv3 | claudebot13 | claudebot13 | 28 | by elimination | 3/6/2/3 | 3/7/3/4 |
| default_small | claudebot13 | botv3 | claudebot13 | 46 | by elimination | 3/24/9/5 | 9/9/1/9 |
| default_small | botv3 | claudeswarm3 | claudeswarm3 | 53 | by elimination | 8/8/1/8 | 4/18/6/4 |
| default_small | claudeswarm3 | botv3 | claudeswarm3 | 55 | by elimination | 4/22/9/4 | 13/13/1/13 |
| default_small | botv3 | botv2 | botv2 | 500 | on length | 24/46/4/32 | 40/62/2/40 |
| default_small | botv2 | botv3 | botv3 | 500 | on length | 21/65/5/23 | 31/38/2/31 |
| default_small | gptbot | claudebot13 | claudebot13 | 270 | by elimination | 3/3/1/7 | 14/98/19/14 |
| default_small | claudebot13 | gptbot | claudebot13 | 175 | by elimination | 8/68/17/8 | 3/3/1/7 |
| default_small | gptbot | claudeswarm3 | claudeswarm3 | 160 | by elimination | 3/3/1/8 | 4/55/22/4 |
| default_small | claudeswarm3 | gptbot | gptbot | 275 | by elimination | 3/3/1/5 | 13/99/20/17 |
| default_small | gptbot | botv2 | gptbot | 48 | by elimination | 3/20/9/4 | 14/14/1/14 |
| default_small | botv2 | gptbot | gptbot | 26 | by elimination | 4/4/1/4 | 3/19/8/4 |
| default_small | claudebot13 | claudeswarm3 | claudeswarm3 | 189 | by elimination | 3/3/1/6 | 7/78/23/9 |
| default_small | claudeswarm3 | claudebot13 | claudeswarm3 | 253 | by elimination | 7/82/23/7 | 2/2/1/5 |
| default_small | claudebot13 | botv2 | claudebot13 | 44 | by elimination | 3/23/9/4 | 12/12/1/12 |
| default_small | botv2 | claudebot13 | claudebot13 | 22 | by elimination | 0/0/0/5 | 4/8/3/4 |
| default_small | claudeswarm3 | botv2 | claudeswarm3 | 65 | by elimination | 4/34/14/5 | 17/17/1/17 |
| default_small | botv2 | claudeswarm3 | claudeswarm3 | 58 | by elimination | 4/4/1/15 | 3/21/9/4 |
| devil | botv3 | gptbot | gptbot | 98 | by elimination | 6/6/1/21 | 5/42/14/11 |
| devil | gptbot | botv3 | gptbot | 125 | by elimination | 16/69/16/16 | 12/12/1/12 |
| devil | botv3 | claudebot13 | claudebot13 | 156 | by elimination | 2/2/1/21 | 13/128/30/13 |
| devil | claudebot13 | botv3 | claudebot13 | 343 | by elimination | 13/197/49/15 | 0/0/0/17 |
| devil | botv3 | claudeswarm3 | claudeswarm3 | 192 | by elimination | 3/3/1/18 | 8/174/52/12 |
| devil | claudeswarm3 | botv3 | claudeswarm3 | 198 | by elimination | 13/172/44/13 | 4/4/1/14 |
| devil | botv3 | botv2 | botv2 | 500 | on length | 13/45/7/26 | 34/162/24/36 |
| devil | botv2 | botv3 | botv3 | 500 | on length | 13/71/9/22 | 42/88/3/42 |
| devil | gptbot | claudebot13 | gptbot | 500 | on length | 20/77/13/22 | 12/23/3/38 |
| devil | claudebot13 | gptbot | claudebot13 | 500 | on length | 21/123/9/27 | 6/10/2/9 |
| devil | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length | 12/144/32/16 | 16/34/4/18 |
| devil | claudeswarm3 | gptbot | claudeswarm3 | 311 | by elimination | 15/195/45/15 | 5/5/1/9 |
| devil | gptbot | botv2 | gptbot | 88 | by elimination | 7/69/16/7 | 11/11/1/11 |
| devil | botv2 | gptbot | gptbot | 103 | by elimination | 10/10/1/14 | 8/56/15/9 |
| devil | claudebot13 | claudeswarm3 | claudebot13 | 500 | on length | 31/130/17/31 | 10/34/6/14 |
| devil | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length | 31/89/8/33 | 27/35/2/27 |
| devil | claudebot13 | botv2 | claudebot13 | 113 | by elimination | 10/74/17/10 | 0/0/0/27 |
| devil | botv2 | claudebot13 | claudebot13 | 96 | by elimination | 16/16/1/20 | 7/50/17/7 |
| devil | claudeswarm3 | botv2 | claudeswarm3 | 227 | by elimination | 11/179/50/11 | 6/6/1/12 |
| devil | botv2 | claudeswarm3 | claudeswarm3 | 92 | by elimination | 0/0/0/16 | 6/93/32/9 |
| dilemma | botv3 | gptbot | gptbot | 500 | on length | 14/26/2/14 | 17/47/4/17 |
| dilemma | gptbot | botv3 | botv3 | 500 | on length | 4/8/2/13 | 26/52/3/26 |
| dilemma | botv3 | claudebot13 | botv3 | 500 | on length | 37/37/1/37 | 14/32/4/14 |
| dilemma | claudebot13 | botv3 | botv3 | 500 | on length | 14/32/4/14 | 24/24/1/24 |
| dilemma | botv3 | claudeswarm3 | botv3 | 500 | on length | 24/50/3/24 | 17/40/4/17 |
| dilemma | claudeswarm3 | botv3 | botv3 | 500 | on length | 13/50/8/13 | 24/24/1/24 |
| dilemma | botv3 | botv2 | botv3 | 500 | on length | 27/53/3/28 | 14/38/3/15 |
| dilemma | botv2 | botv3 | botv3 | 500 | on length | 18/57/4/18 | 23/49/3/23 |
| dilemma | gptbot | claudebot13 | gptbot | 500 | on length | 13/46/5/17 | 14/32/4/14 |
| dilemma | claudebot13 | gptbot | gptbot | 500 | on length | 14/32/4/14 | 13/31/3/13 |
| dilemma | gptbot | claudeswarm3 | claudeswarm3 | 289 | by elimination | 2/2/1/13 | 6/83/35/13 |
| dilemma | claudeswarm3 | gptbot | claudeswarm3 | 190 | by elimination | 6/65/23/13 | 3/3/1/12 |
| dilemma | gptbot | botv2 | botv2 | 500 | on length | 13/39/5/16 | 21/51/4/21 |
| dilemma | botv2 | gptbot | botv2 | 500 | on length | 17/59/4/19 | 15/37/4/15 |
| dilemma | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length | 14/32/4/14 | 30/38/4/30 |
| dilemma | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length | 18/46/4/21 | 14/32/4/14 |
| dilemma | claudebot13 | botv2 | botv2 | 500 | on length | 14/32/4/14 | 18/53/4/18 |
| dilemma | botv2 | claudebot13 | botv2 | 500 | on length | 16/50/5/16 | 14/32/4/14 |
| dilemma | claudeswarm3 | botv2 | botv2 | 500 | on length | 19/29/3/19 | 21/60/4/21 |
| dilemma | botv2 | claudeswarm3 | botv2 | 500 | on length | 16/55/4/16 | 14/41/5/14 |
| help | botv3 | gptbot | botv3 | 500 | on length) (1m42s | 211/1031/15/226 | 60/1185/66/237 |
| help | gptbot | botv3 | botv3 | 500 | on length) (1m48s | 62/1259/65/172 | 128/1045/23/283 |
| help | botv3 | claudebot13 | claudebot13 | 500 | on length) (1m38s | 148/974/13/287 | 228/1835/53/243 |
| help | claudebot13 | botv3 | claudebot13 | 500 | on length) (1m17s | 236/2002/56/236 | 189/618/11/189 |
| help | botv3 | claudeswarm3 | claudeswarm3 | 500 | on length) (1m56s | 139/575/8/224 | 205/1736/53/224 |
| help | claudeswarm3 | botv3 | botv3 | 500 | on length) (1m50s | 133/1724/52/190 | 139/653/10/221 |
| help | botv3 | botv2 | botv2 | 500 | on length | 455/1727/8/455 | 493/1454/8/493 |
| help | botv2 | botv3 | botv3 | 500 | on length | 403/1267/9/409 | 493/1828/6/493 |
| help | gptbot | claudebot13 | claudebot13 | 500 | on length) (1m56s | 54/1182/65/131 | 194/1266/54/202 |
| help | claudebot13 | gptbot | claudebot13 | 500 | on length) (1m56s | 133/1159/53/167 | 60/1216/64/161 |
| help | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length) (2m03s | 59/1111/68/96 | 98/1265/53/191 |
| help | claudeswarm3 | gptbot | claudeswarm3 | 500 | on length) (2m05s | 111/1370/55/242 | 60/1108/67/94 |
| help | gptbot | botv2 | botv2 | 500 | on length) (1m07s | 108/1368/68/208 | 107/1065/35/189 |
| help | botv2 | gptbot | botv2 | 500 | on length) (1m10s | 180/1234/32/264 | 146/1685/69/209 |
| help | claudebot13 | claudeswarm3 | claudebot13 | 500 | on length) (2m10s | 93/1217/55/170 | 89/1107/54/124 |
| help | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length) (2m07s | 135/1323/54/143 | 126/1180/53/144 |
| help | claudebot13 | botv2 | claudebot13 | 500 | on length) (1m30s | 186/1458/55/300 | 136/1069/53/200 |
| help | botv2 | claudebot13 | claudebot13 | 232 | by elimination | 0/0/0/195 | 203/2130/65/203 |
| help | claudeswarm3 | botv2 | botv2 | 500 | on length) (1m18s | 188/2286/68/279 | 248/567/8/253 |
| help | botv2 | claudeswarm3 | claudeswarm3 | 500 | on length) (1m08s | 210/418/2/211 | 284/2413/55/294 |
| queen_of_spades | botv3 | gptbot | gptbot | 194 | by elimination | 36/36/1/36 | 5/34/10/7 |
| queen_of_spades | gptbot | botv3 | gptbot | 213 | by elimination | 6/31/9/7 | 7/7/1/20 |
| queen_of_spades | botv3 | claudebot13 | claudebot13 | 258 | by elimination | 14/16/2/20 | 11/75/18/11 |
| queen_of_spades | claudebot13 | botv3 | claudebot13 | 293 | by elimination | 11/68/19/11 | 0/0/0/22 |
| queen_of_spades | botv3 | claudeswarm3 | claudeswarm3 | 475 | by elimination | 0/0/0/24 | 7/79/16/12 |
| queen_of_spades | claudeswarm3 | botv3 | claudeswarm3 | 394 | by elimination | 12/79/24/12 | 19/19/1/33 |
| queen_of_spades | botv3 | botv2 | botv3 | 500 | on length | 69/71/2/71 | 57/59/2/59 |
| queen_of_spades | botv2 | botv3 | botv2 | 500 | on length | 59/97/6/64 | 48/83/5/48 |
| queen_of_spades | gptbot | claudebot13 | claudebot13 | 500 | on length | 13/13/1/13 | 41/69/4/41 |
| queen_of_spades | claudebot13 | gptbot | claudebot13 | 500 | on length | 18/51/4/25 | 11/29/4/12 |
| queen_of_spades | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length | 9/20/3/13 | 20/43/5/20 |
| queen_of_spades | claudeswarm3 | gptbot | claudeswarm3 | 283 | by elimination | 3/73/30/11 | 4/4/1/8 |
| queen_of_spades | gptbot | botv2 | gptbot | 132 | by elimination | 9/35/9/10 | 0/0/0/19 |
| queen_of_spades | botv2 | gptbot | gptbot | 82 | by elimination | 16/16/1/16 | 12/23/4/12 |
| queen_of_spades | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length | 8/27/4/15 | 13/35/4/13 |
| queen_of_spades | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length | 26/45/4/26 | 9/25/4/11 |
| queen_of_spades | claudebot13 | botv2 | claudebot13 | 195 | by elimination | 7/53/17/10 | 16/16/1/20 |
| queen_of_spades | botv2 | claudebot13 | claudebot13 | 150 | by elimination | 5/5/1/18 | 4/42/16/8 |
| queen_of_spades | claudeswarm3 | botv2 | claudeswarm3 | 364 | by elimination | 7/93/32/10 | 7/7/1/38 |
| queen_of_spades | botv2 | claudeswarm3 | claudeswarm3 | 288 | by elimination | 5/5/1/30 | 4/96/38/6 |
| schooltime | botv3 | gptbot | gptbot | 273 | by elimination | 0/0/0/44 | 89/355/26/89 |
| schooltime | gptbot | botv3 | botv3 | 500 | on length | 14/275/58/63 | 63/124/2/65 |
| schooltime | botv3 | claudebot13 | claudebot13 | 70 | by elimination | 5/5/1/8 | 4/38/16/4 |
| schooltime | claudebot13 | botv3 | botv3 | 500 | on length | 34/236/16/44 | 57/98/3/75 |
| schooltime | botv3 | claudeswarm3 | claudeswarm3 | 169 | by elimination | 27/27/1/27 | 14/184/53/14 |
| schooltime | claudeswarm3 | botv3 | claudeswarm3 | 252 | by elimination | 30/269/53/30 | 9/9/1/24 |
| schooltime | botv3 | botv2 | botv2 | 500 | on length | 91/91/1/91 | 115/208/2/120 |
| schooltime | botv2 | botv3 | botv2 | 500 | on length | 97/314/6/97 | 97/124/5/99 |
| schooltime | gptbot | claudebot13 | claudebot13 | 500 | on length | 21/229/44/25 | 32/108/8/32 |
| schooltime | claudebot13 | gptbot | claudebot13 | 500 | on length | 30/107/9/30 | 11/177/38/24 |
| schooltime | gptbot | claudeswarm3 | claudeswarm3 | 426 | by elimination | 3/3/1/15 | 110/394/42/110 |
| schooltime | claudeswarm3 | gptbot | claudeswarm3 | 500 | on length | 108/380/28/108 | 10/27/6/23 |
| schooltime | gptbot | botv2 | gptbot | 385 | by elimination | 22/335/55/89 | 45/45/1/77 |
| schooltime | botv2 | gptbot | gptbot | 139 | by elimination | 12/12/1/17 | 27/173/19/27 |
| schooltime | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length) (1m01s | 14/14/1/14 | 95/393/32/95 |
| schooltime | claudeswarm3 | claudebot13 | claudebot13 | 500 | on length | 21/264/30/22 | 46/93/4/111 |
| schooltime | claudebot13 | botv2 | botv2 | 500 | on length | 38/285/20/38 | 115/117/2/132 |
| schooltime | botv2 | claudebot13 | claudebot13 | 376 | by elimination | 0/0/0/80 | 49/357/43/49 |
| schooltime | claudeswarm3 | botv2 | claudeswarm3 | 276 | by elimination | 33/267/54/33 | 0/0/0/92 |
| schooltime | botv2 | claudeswarm3 | claudeswarm3 | 120 | by elimination | 14/14/1/14 | 4/121/50/21 |
| stronghold | botv3 | gptbot | botv3 | 500 | on length | 132/262/2/132 | 9/73/14/11 |
| stronghold | gptbot | botv3 | botv3 | 500 | on length | 5/62/14/11 | 94/94/1/94 |
| stronghold | botv3 | claudebot13 | botv3 | 500 | on length | 93/93/1/94 | 21/78/7/30 |
| stronghold | claudebot13 | botv3 | botv3 | 500 | on length | 57/74/3/57 | 130/130/1/130 |
| stronghold | botv3 | claudeswarm3 | botv3 | 500 | on length | 71/136/3/71 | 44/91/4/44 |
| stronghold | claudeswarm3 | botv3 | botv3 | 500 | on length | 45/109/5/45 | 71/86/3/79 |
| stronghold | botv3 | botv2 | botv3 | 235 | by elimination | 85/97/2/85 | 81/81/1/81 |
| stronghold | botv2 | botv3 | botv2 | 500 | on length | 124/124/1/124 | 83/85/2/85 |
| stronghold | gptbot | claudebot13 | claudebot13 | 500 | on length | 18/114/30/20 | 46/88/5/46 |
| stronghold | claudebot13 | gptbot | claudebot13 | 500 | on length | 63/88/4/63 | 7/67/18/12 |
| stronghold | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length | 28/100/16/36 | 45/76/6/45 |
| stronghold | claudeswarm3 | gptbot | claudeswarm3 | 500 | on length | 51/86/4/51 | 10/73/20/21 |
| stronghold | gptbot | botv2 | gptbot | 262 | by elimination | 9/67/14/9 | 40/77/2/40 |
| stronghold | botv2 | gptbot | gptbot | 350 | by elimination | 61/61/1/61 | 6/44/14/8 |
| stronghold | claudebot13 | claudeswarm3 | claudebot13 | 500 | on length | 62/65/2/62 | 28/59/5/28 |
| stronghold | claudeswarm3 | claudebot13 | claudebot13 | 500 | on length | 6/12/3/9 | 37/73/4/46 |
| stronghold | claudebot13 | botv2 | claudebot13 | 270 | by elimination | 10/110/27/11 | 56/56/1/56 |
| stronghold | botv2 | claudebot13 | botv2 | 500 | on length | 74/164/3/80 | 42/92/4/42 |
| stronghold | claudeswarm3 | botv2 | claudeswarm3 | 300 | by elimination | 4/112/46/10 | 100/100/1/100 |
| stronghold | botv2 | claudeswarm3 | botv2 | 500 | on length | 85/85/1/86 | 28/100/8/31 |
| trauma | botv3 | gptbot | botv3 | 500 | on length | 34/45/2/34 | 11/26/5/12 |
| trauma | gptbot | botv3 | botv3 | 500 | on length | 6/21/6/9 | 25/45/2/27 |
| trauma | botv3 | claudebot13 | botv3 | 500 | on length | 18/33/3/18 | 18/24/4/18 |
| trauma | claudebot13 | botv3 | botv3 | 500 | on length | 6/19/6/6 | 28/28/1/29 |
| trauma | botv3 | claudeswarm3 | botv3 | 500 | on length | 34/34/1/34 | 16/98/19/16 |
| trauma | claudeswarm3 | botv3 | claudeswarm3 | 500 | on length | 16/75/18/18 | 7/7/1/13 |
| trauma | botv3 | botv2 | botv3 | 152 | by elimination | 13/20/2/13 | 12/22/2/14 |
| trauma | botv2 | botv3 | botv2 | 500 | on length | 35/50/2/35 | 20/35/2/20 |
| trauma | gptbot | claudebot13 | gptbot | 500 | on length | 10/28/5/10 | 9/22/4/9 |
| trauma | claudebot13 | gptbot | gptbot | 500 | on length | 3/12/5/5 | 9/31/6/9 |
| trauma | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length | 10/44/9/13 | 19/53/7/19 |
| trauma | claudeswarm3 | gptbot | claudeswarm3 | 500 | on length | 13/87/21/13 | 13/37/5/14 |
| trauma | gptbot | botv2 | gptbot | 424 | by elimination | 10/24/4/10 | 0/0/0/28 |
| trauma | botv2 | gptbot | botv2 | 500 | on length | 28/50/2/32 | 6/29/9/8 |
| trauma | claudebot13 | claudeswarm3 | claudebot13 | 500 | on length | 14/24/2/14 | 13/63/13/14 |
| trauma | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length | 16/89/18/16 | 3/3/1/4 |
| trauma | claudebot13 | botv2 | botv2 | 500 | on length | 5/13/4/5 | 35/66/2/35 |
| trauma | botv2 | claudebot13 | botv2 | 500 | on length | 38/38/1/39 | 13/26/4/13 |
| trauma | claudeswarm3 | botv2 | claudeswarm3 | 365 | by elimination | 7/110/38/11 | 26/26/1/27 |
| trauma | botv2 | claudeswarm3 | botv2 | 500 | on length | 28/28/1/33 | 9/83/18/10 |
| trophy | botv3 | gptbot | gptbot | 76 | by elimination | 22/22/1/24 | 5/52/16/5 |
| trophy | gptbot | botv3 | gptbot | 106 | by elimination | 16/108/16/16 | 5/5/1/23 |
| trophy | botv3 | claudebot13 | claudebot13 | 100 | by elimination | 27/27/1/27 | 10/68/17/10 |
| trophy | claudebot13 | botv3 | claudebot13 | 108 | by elimination | 12/69/17/12 | 6/6/1/29 |
| trophy | botv3 | claudeswarm3 | claudeswarm3 | 48 | by elimination | 7/11/2/11 | 4/28/10/4 |
| trophy | claudeswarm3 | botv3 | claudeswarm3 | 127 | by elimination | 3/101/41/8 | 5/5/1/26 |
| trophy | botv3 | botv2 | botv2 | 500 | on length | 33/41/3/40 | 66/200/11/74 |
| trophy | botv2 | botv3 | botv3 | 500 | on length | 28/158/12/34 | 33/74/7/34 |
| trophy | gptbot | claudebot13 | gptbot | 500 | on length | 23/121/8/23 | 23/51/4/42 |
| trophy | claudebot13 | gptbot | claudebot13 | 275 | by elimination | 15/202/38/16 | 2/2/1/11 |
| trophy | gptbot | claudeswarm3 | claudeswarm3 | 248 | by elimination | 5/5/1/6 | 6/135/53/7 |
| trophy | claudeswarm3 | gptbot | claudeswarm3 | 238 | by elimination | 5/148/52/6 | 6/6/1/7 |
| trophy | gptbot | botv2 | gptbot | 91 | by elimination | 8/57/16/8 | 0/0/0/25 |
| trophy | botv2 | gptbot | gptbot | 87 | by elimination | 31/31/1/31 | 13/75/16/13 |
| trophy | claudebot13 | claudeswarm3 | claudeswarm3 | 494 | by elimination | 21/21/1/21 | 38/90/11/39 |
| trophy | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length | 40/121/8/40 | 24/27/2/24 |
| trophy | claudebot13 | botv2 | claudebot13 | 106 | by elimination | 8/59/16/8 | 24/24/1/24 |
| trophy | botv2 | claudebot13 | claudebot13 | 78 | by elimination | 24/24/1/24 | 10/69/17/10 |
| trophy | claudeswarm3 | botv2 | claudeswarm3 | 78 | by elimination | 4/52/22/6 | 19/19/1/19 |
| trophy | botv2 | claudeswarm3 | claudeswarm3 | 89 | by elimination | 21/34/2/21 | 5/47/19/5 |
| Colosseum | botv3 | gptbot | gptbot | 24 | by elimination | 9/9/1/9 | 3/14/6/4 |
| Colosseum | gptbot | botv3 | gptbot | 4 | by elimination | 2/4/2/4 | 0/0/0/4 |
| Colosseum | botv3 | claudebot13 | claudebot13 | 36 | by elimination | 13/13/1/13 | 4/45/17/4 |
| Colosseum | claudebot13 | botv3 | claudebot13 | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| Colosseum | botv3 | claudeswarm3 | claudeswarm3 | 6 | by elimination | 4/4/1/4 | 2/4/2/4 |
| Colosseum | claudeswarm3 | botv3 | claudeswarm3 | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| Colosseum | botv3 | botv2 | botv3 | 161 | by elimination | 112/112/1/112 | 62/62/1/67 |
| Colosseum | botv2 | botv3 | botv3 | 224 | by elimination | 80/80/1/80 | 67/148/5/67 |
| Colosseum | gptbot | claudebot13 | claudebot13 | 142 | by elimination | 4/4/1/5 | 16/132/26/16 |
| Colosseum | claudebot13 | gptbot | claudebot13 | 119 | by elimination | 14/115/18/14 | 3/3/1/5 |
| Colosseum | gptbot | claudeswarm3 | claudeswarm3 | 81 | by elimination | 4/4/1/6 | 5/63/23/5 |
| Colosseum | claudeswarm3 | gptbot | claudeswarm3 | 78 | by elimination | 8/86/23/8 | 0/0/0/4 |
| Colosseum | gptbot | botv2 | gptbot | 30 | by elimination | 4/27/11/4 | 11/11/1/11 |
| Colosseum | botv2 | gptbot | gptbot | 21 | by elimination | 5/5/1/5 | 3/22/9/4 |
| Colosseum | claudebot13 | claudeswarm3 | claudebot13 | 100 | by elimination | 10/109/22/11 | 0/0/0/5 |
| Colosseum | claudeswarm3 | claudebot13 | claudeswarm3 | 170 | by elimination | 9/134/29/9 | 3/3/1/4 |
| Colosseum | claudebot13 | botv2 | claudebot13 | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| Colosseum | botv2 | claudebot13 | claudebot13 | 28 | by elimination | 8/8/1/8 | 3/19/8/4 |
| Colosseum | claudeswarm3 | botv2 | claudeswarm3 | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| Colosseum | botv2 | claudeswarm3 | claudeswarm3 | 12 | by elimination | 7/7/1/7 | 3/9/4/4 |
| arena | botv3 | gptbot | gptbot | 21 | by elimination | 11/11/1/11 | 4/22/8/4 |
| arena | gptbot | botv3 | gptbot | 12 | by elimination | 4/6/2/4 | 4/4/1/4 |
| arena | botv3 | claudebot13 | claudebot13 | 17 | by elimination | 8/8/1/8 | 4/11/4/4 |
| arena | claudebot13 | botv3 | claudebot13 | 14 | by elimination | 3/5/2/4 | 6/6/1/6 |
| arena | botv3 | claudeswarm3 | claudeswarm3 | 19 | by elimination | 12/12/1/12 | 6/26/8/6 |
| arena | claudeswarm3 | botv3 | claudeswarm3 | 13 | by elimination | 3/6/2/4 | 6/6/1/6 |
| arena | botv3 | botv2 | botv2 | 97 | by elimination | 2/2/1/29 | 60/60/1/60 |
| arena | botv2 | botv3 | botv2 | 342 | by elimination | 12/83/18/48 | 0/0/0/40 |
| arena | gptbot | claudebot13 | claudebot13 | 77 | by elimination | 0/0/0/6 | 8/64/17/8 |
| arena | claudebot13 | gptbot | claudebot13 | 65 | by elimination | 10/65/18/10 | 4/4/1/6 |
| arena | gptbot | claudeswarm3 | claudeswarm3 | 88 | by elimination | 3/3/1/6 | 10/68/17/10 |
| arena | claudeswarm3 | gptbot | claudeswarm3 | 18 | by elimination | 4/17/6/4 | 0/0/0/4 |
| arena | gptbot | botv2 | gptbot | 20 | by elimination | 4/13/5/4 | 13/13/1/13 |
| arena | botv2 | gptbot | gptbot | 18 | by elimination | 11/11/1/11 | 4/15/5/4 |
| arena | claudebot13 | claudeswarm3 | claudebot13 | 56 | by elimination | 8/75/18/11 | 2/4/2/6 |
| arena | claudeswarm3 | claudebot13 | claudeswarm3 | 67 | by elimination | 9/67/18/9 | 0/0/0/7 |
| arena | claudebot13 | botv2 | claudebot13 | 18 | by elimination | 4/27/10/4 | 11/11/1/11 |
| arena | botv2 | claudebot13 | claudebot13 | 19 | by elimination | 11/11/1/11 | 4/16/6/4 |
| arena | claudeswarm3 | botv2 | claudeswarm3 | 18 | by elimination | 5/24/8/5 | 0/0/0/11 |
| arena | botv2 | claudeswarm3 | claudeswarm3 | 18 | by elimination | 10/10/1/10 | 5/25/8/6 |
| autarky | botv3 | gptbot | botv3 | 500 | on length | 63/63/1/63 | 21/105/14/21 |
| autarky | gptbot | botv3 | botv3 | 500 | on length | 18/119/16/19 | 48/67/3/50 |
| autarky | botv3 | claudebot13 | claudebot13 | 500 | on length | 17/19/2/41 | 53/102/4/53 |
| autarky | claudebot13 | botv3 | botv3 | 500 | on length | 45/112/8/47 | 63/82/3/65 |
| autarky | botv3 | claudeswarm3 | botv3 | 500 | on length | 61/80/3/63 | 29/101/9/29 |
| autarky | claudeswarm3 | botv3 | botv3 | 500 | on length | 39/108/11/39 | 86/105/3/86 |
| autarky | botv3 | botv2 | botv2 | 500 | on length | 78/111/5/78 | 85/156/11/85 |
| autarky | botv2 | botv3 | botv3 | 500 | on length | 53/140/8/53 | 58/101/6/58 |
| autarky | gptbot | claudebot13 | gptbot | 500 | on length | 21/96/13/23 | 10/18/4/21 |
| autarky | claudebot13 | gptbot | gptbot | 500 | on length | 15/25/4/45 | 21/117/15/21 |
| autarky | gptbot | claudeswarm3 | claudeswarm3 | 483 | by elimination | 0/0/0/17 | 45/123/15/45 |
| autarky | claudeswarm3 | gptbot | claudeswarm3 | 490 | by elimination | 39/140/13/39 | 6/6/1/16 |
| autarky | gptbot | botv2 | botv2 | 500 | on length | 10/107/19/17 | 73/92/3/73 |
| autarky | botv2 | gptbot | botv2 | 500 | on length | 60/79/3/60 | 18/120/15/18 |
| autarky | claudebot13 | claudeswarm3 | claudebot13 | 500 | on length | 26/43/5/36 | 14/127/19/16 |
| autarky | claudeswarm3 | claudebot13 | claudebot13 | 500 | on length | 40/114/13/40 | 41/62/4/41 |
| autarky | claudebot13 | botv2 | claudebot13 | 500 | on length | 52/115/6/52 | 52/109/4/52 |
| autarky | botv2 | claudebot13 | botv2 | 500 | on length | 62/97/4/62 | 30/66/7/32 |
| autarky | claudeswarm3 | botv2 | botv2 | 500 | on length | 27/82/5/27 | 52/133/5/52 |
| autarky | botv2 | claudeswarm3 | botv2 | 500 | on length | 89/108/3/89 | 45/87/7/45 |
| big_empty | botv3 | gptbot | gptbot | 170 | by elimination | 0/0/0/50 | 49/525/18/49 |
| big_empty | gptbot | botv3 | botv3 | 500 | on length | 68/983/60/96 | 148/296/5/148 |
| big_empty | botv3 | claudebot13 | claudebot13 | 411 | by elimination | 146/146/1/146 | 113/1402/51/113 |
| big_empty | claudebot13 | botv3 | botv3 | 500 | on length | 133/1537/54/133 | 137/197/5/137 |
| big_empty | botv3 | claudeswarm3 | claudeswarm3 | 91 | by elimination | 26/26/1/26 | 16/320/53/16 |
| big_empty | claudeswarm3 | botv3 | claudeswarm3 | 500 | on length) (1m09s | 89/1398/52/89 | 42/71/2/69 |
| big_empty | botv3 | botv2 | botv2 | 500 | on length | 279/535/2/279 | 281/821/3/281 |
| big_empty | botv2 | botv3 | botv3 | 500 | on length | 258/899/4/258 | 285/821/4/285 |
| big_empty | gptbot | claudebot13 | claudebot13 | 500 | on length | 21/388/53/44 | 89/859/39/107 |
| big_empty | claudebot13 | gptbot | claudebot13 | 500 | on length | 66/758/44/66 | 26/420/52/37 |
| big_empty | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length) (1m15s | 15/157/31/26 | 89/1305/52/92 |
| big_empty | claudeswarm3 | gptbot | claudeswarm3 | 500 | on length) (1m16s | 101/1142/53/101 | 15/177/28/29 |
| big_empty | gptbot | botv2 | botv2 | 500 | on length | 55/1223/64/92 | 132/140/2/134 |
| big_empty | botv2 | gptbot | gptbot | 63 | by elimination | 19/19/1/19 | 12/113/16/12 |
| big_empty | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length) (1m28s | 35/260/13/39 | 62/1050/52/62 |
| big_empty | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length) (1m33s | 79/974/52/91 | 38/412/26/38 |
| big_empty | claudebot13 | botv2 | claudebot13 | 438 | by elimination | 105/1442/53/110 | 0/0/0/78 |
| big_empty | botv2 | claudebot13 | claudebot13 | 500 | on length | 46/46/1/91 | 101/1413/52/101 |
| big_empty | claudeswarm3 | botv2 | claudeswarm3 | 117 | by elimination | 25/529/53/25 | 39/39/1/39 |
| big_empty | botv2 | claudeswarm3 | claudeswarm3 | 139 | by elimination | 31/31/1/31 | 28/594/53/28 |
| default | botv3 | gptbot | gptbot | 126 | by elimination | 0/0/0/24 | 8/52/14/8 |
| default | gptbot | botv3 | gptbot | 78 | by elimination | 4/20/7/8 | 12/12/1/12 |
| default | botv3 | claudebot13 | claudebot13 | 500 | on length | 56/56/1/56 | 56/118/5/56 |
| default | claudebot13 | botv3 | botv3 | 500 | on length | 18/57/4/35 | 38/74/2/38 |
| default | botv3 | claudeswarm3 | claudeswarm3 | 360 | by elimination | 0/0/0/24 | 18/148/39/18 |
| default | claudeswarm3 | botv3 | claudeswarm3 | 230 | by elimination | 5/137/52/8 | 3/3/1/27 |
| default | botv3 | botv2 | botv3 | 500 | on length | 72/110/2/72 | 72/93/2/72 |
| default | botv2 | botv3 | botv3 | 500 | on length | 79/141/2/79 | 82/85/2/83 |
| default | gptbot | claudebot13 | claudebot13 | 500 | on length | 7/11/2/8 | 39/151/10/41 |
| default | claudebot13 | gptbot | claudebot13 | 500 | on length | 39/83/5/39 | 11/49/7/12 |
| default | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length | 3/8/3/9 | 23/139/19/23 |
| default | claudeswarm3 | gptbot | gptbot | 500 | on length | 17/100/9/17 | 18/18/1/18 |
| default | gptbot | botv2 | gptbot | 55 | by elimination | 4/26/9/4 | 10/10/1/10 |
| default | botv2 | gptbot | gptbot | 198 | by elimination | 0/0/0/15 | 16/97/14/16 |
| default | claudebot13 | claudeswarm3 | claudebot13 | 500 | on length | 19/44/5/21 | 17/114/13/19 |
| default | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length | 21/138/16/21 | 16/37/4/16 |
| default | claudebot13 | botv2 | claudebot13 | 311 | by elimination | 25/153/20/27 | 65/65/1/65 |
| default | botv2 | claudebot13 | claudebot13 | 270 | by elimination | 2/2/1/45 | 20/130/21/20 |
| default | claudeswarm3 | botv2 | claudeswarm3 | 413 | by elimination | 19/153/30/22 | 14/14/1/14 |
| default | botv2 | claudeswarm3 | claudeswarm3 | 151 | by elimination | 4/4/1/10 | 4/77/32/5 |
| default_small | botv3 | gptbot | gptbot | 119 | by elimination | 5/5/1/14 | 11/78/20/11 |
| default_small | gptbot | botv3 | gptbot | 54 | by elimination | 4/23/8/5 | 13/13/1/13 |
| default_small | botv3 | claudebot13 | claudebot13 | 102 | by elimination | 0/0/0/13 | 8/66/17/8 |
| default_small | claudebot13 | botv3 | claudebot13 | 11 | by elimination | 2/4/2/4 | 0/0/0/4 |
| default_small | botv3 | claudeswarm3 | claudeswarm3 | 19 | by elimination | 4/4/1/4 | 3/5/2/4 |
| default_small | claudeswarm3 | botv3 | claudeswarm3 | 44 | by elimination | 4/30/12/4 | 9/9/1/9 |
| default_small | botv3 | botv2 | botv2 | 500 | on length | 12/21/3/19 | 12/75/11/19 |
| default_small | botv2 | botv3 | botv2 | 500 | on length | 45/87/9/45 | 33/47/4/41 |
| default_small | gptbot | claudebot13 | claudebot13 | 111 | by elimination | 5/8/2/5 | 7/53/17/8 |
| default_small | claudebot13 | gptbot | claudebot13 | 262 | by elimination | 8/93/22/11 | 2/2/1/6 |
| default_small | gptbot | claudeswarm3 | claudeswarm3 | 217 | by elimination | 2/2/1/5 | 10/106/26/12 |
| default_small | claudeswarm3 | gptbot | gptbot | 142 | by elimination | 3/3/1/4 | 11/62/14/11 |
| default_small | gptbot | botv2 | gptbot | 41 | by elimination | 3/12/5/4 | 9/9/1/9 |
| default_small | botv2 | gptbot | gptbot | 44 | by elimination | 8/8/1/8 | 4/21/8/4 |
| default_small | claudebot13 | claudeswarm3 | claudebot13 | 153 | by elimination | 10/79/17/10 | 3/3/1/4 |
| default_small | claudeswarm3 | claudebot13 | claudebot13 | 315 | by elimination | 3/3/1/4 | 9/92/21/10 |
| default_small | claudebot13 | botv2 | claudebot13 | 41 | by elimination | 3/19/7/4 | 10/10/1/10 |
| default_small | botv2 | claudebot13 | claudebot13 | 64 | by elimination | 13/13/1/13 | 7/50/16/7 |
| default_small | claudeswarm3 | botv2 | claudeswarm3 | 48 | by elimination | 3/16/7/4 | 11/11/1/11 |
| default_small | botv2 | claudeswarm3 | claudeswarm3 | 58 | by elimination | 14/14/1/14 | 3/40/16/4 |
| devil | botv3 | gptbot | gptbot | 197 | by elimination | 0/0/0/16 | 8/121/32/16 |
| devil | gptbot | botv3 | gptbot | 68 | by elimination | 5/51/14/8 | 14/14/1/22 |
| devil | botv3 | claudebot13 | claudebot13 | 206 | by elimination | 0/0/0/19 | 10/179/48/15 |
| devil | claudebot13 | botv3 | claudebot13 | 229 | by elimination | 11/169/35/18 | 13/13/1/13 |
| devil | botv3 | claudeswarm3 | claudeswarm3 | 241 | by elimination | 0/0/0/22 | 8/161/49/13 |
| devil | claudeswarm3 | botv3 | claudeswarm3 | 183 | by elimination | 7/136/45/11 | 0/0/0/23 |
| devil | botv3 | botv2 | botv3 | 390 | by elimination | 16/211/34/23 | 3/3/1/22 |
| devil | botv2 | botv3 | botv3 | 500 | on length | 28/160/15/28 | 32/66/5/32 |
| devil | gptbot | claudebot13 | gptbot | 500 | on length | 17/154/38/17 | 4/4/1/15 |
| devil | claudebot13 | gptbot | claudebot13 | 500 | on length | 40/134/12/46 | 18/18/1/18 |
| devil | gptbot | claudeswarm3 | gptbot | 500 | on length | 10/141/39/16 | 10/18/2/16 |
| devil | claudeswarm3 | gptbot | claudeswarm3 | 500 | on length | 24/122/12/30 | 19/19/1/19 |
| devil | gptbot | botv2 | gptbot | 52 | by elimination | 4/30/12/4 | 10/10/1/16 |
| devil | botv2 | gptbot | gptbot | 149 | by elimination | 26/26/1/26 | 13/88/16/13 |
| devil | claudebot13 | claudeswarm3 | claudebot13 | 500 | on length | 42/79/4/42 | 17/51/6/17 |
| devil | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length | 39/100/6/39 | 18/48/7/29 |
| devil | claudebot13 | botv2 | claudebot13 | 91 | by elimination | 10/76/18/10 | 9/9/1/11 |
| devil | botv2 | claudebot13 | claudebot13 | 245 | by elimination | 32/32/1/32 | 28/161/32/28 |
| devil | claudeswarm3 | botv2 | claudeswarm3 | 87 | by elimination | 5/86/31/6 | 11/11/1/11 |
| devil | botv2 | claudeswarm3 | claudeswarm3 | 145 | by elimination | 18/18/1/22 | 6/121/43/8 |
| dilemma | botv3 | gptbot | gptbot | 472 | by elimination | 23/23/1/23 | 6/27/6/12 |
| dilemma | gptbot | botv3 | gptbot | 455 | by elimination | 12/24/4/13 | 11/11/1/20 |
| dilemma | botv3 | claudebot13 | botv3 | 500 | on length | 22/48/3/22 | 14/32/4/14 |
| dilemma | claudebot13 | botv3 | botv3 | 500 | on length | 14/32/4/14 | 31/31/1/31 |
| dilemma | botv3 | claudeswarm3 | botv3 | 500 | on length | 27/27/1/27 | 18/35/5/18 |
| dilemma | claudeswarm3 | botv3 | botv3 | 500 | on length | 13/31/4/13 | 27/53/3/27 |
| dilemma | botv3 | botv2 | botv3 | 500 | on length | 34/34/1/34 | 15/55/4/16 |
| dilemma | botv2 | botv3 | botv3 | 500 | on length | 19/55/4/19 | 25/51/3/25 |
| dilemma | gptbot | claudebot13 | gptbot | 500 | on length | 14/42/4/14 | 14/32/4/14 |
| dilemma | claudebot13 | gptbot | claudebot13 | 500 | on length | 14/32/4/14 | 7/31/8/12 |
| dilemma | gptbot | claudeswarm3 | claudeswarm3 | 348 | by elimination | 3/3/1/13 | 6/78/32/13 |
| dilemma | claudeswarm3 | gptbot | claudeswarm3 | 500 | on length | 27/70/5/27 | 14/19/2/15 |
| dilemma | gptbot | botv2 | botv2 | 500 | on length | 3/6/2/13 | 14/26/2/14 |
| dilemma | botv2 | gptbot | gptbot | 500 | on length | 17/53/4/17 | 23/48/3/23 |
| dilemma | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length | 14/32/4/14 | 22/48/6/25 |
| dilemma | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length | 28/40/4/28 | 14/32/4/14 |
| dilemma | claudebot13 | botv2 | botv2 | 500 | on length | 14/32/4/14 | 15/56/4/16 |
| dilemma | botv2 | claudebot13 | botv2 | 500 | on length | 22/57/5/22 | 14/32/4/14 |
| dilemma | claudeswarm3 | botv2 | botv2 | 500 | on length | 15/38/6/15 | 22/53/4/22 |
| dilemma | botv2 | claudeswarm3 | claudeswarm3 | 500 | on length | 15/53/4/15 | 21/44/8/21 |
| help | botv3 | gptbot | botv3 | 500 | on length) (1m46s | 192/1011/17/193 | 90/1339/65/121 |
| help | gptbot | botv3 | botv3 | 500 | on length) (1m38s | 61/1119/68/191 | 162/1530/29/203 |
| help | botv3 | claudebot13 | claudebot13 | 500 | on length) (1m23s | 119/435/6/176 | 187/2092/55/279 |
| help | claudebot13 | botv3 | claudebot13 | 500 | on length) (1m04s | 233/2579/61/264 | 80/163/5/156 |
| help | botv3 | claudeswarm3 | claudeswarm3 | 500 | on length) (1m36s | 193/690/9/196 | 237/2082/55/266 |
| help | claudeswarm3 | botv3 | botv3 | 500 | on length) (1m29s | 157/1940/64/197 | 180/511/9/188 |
| help | botv3 | botv2 | botv3 | 500 | on length | 487/1631/5/489 | 478/2579/21/478 |
| help | botv2 | botv3 | botv3 | 500 | on length | 387/959/7/476 | 475/1369/10/475 |
| help | gptbot | claudebot13 | claudebot13 | 500 | on length) (1m58s | 74/1276/67/158 | 127/1326/57/163 |
| help | claudebot13 | gptbot | claudebot13 | 500 | on length) (2m00s | 162/1068/52/171 | 76/1330/65/121 |
| help | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length) (2m04s | 59/1075/64/165 | 188/1428/57/246 |
| help | claudeswarm3 | gptbot | claudeswarm3 | 500 | on length) (2m08s | 111/1218/54/192 | 59/1273/66/122 |
| help | gptbot | botv2 | botv2 | 500 | on length | 96/1767/66/187 | 127/761/16/300 |
| help | botv2 | gptbot | gptbot | 407 | by elimination | 408/408/1/408 | 127/1853/65/214 |
| help | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length) (2m12s | 69/940/55/179 | 148/1420/54/171 |
| help | claudeswarm3 | claudebot13 | claudebot13 | 500 | on length) (2m10s | 76/1166/53/179 | 221/1010/53/221 |
| help | claudebot13 | botv2 | claudebot13 | 384 | by elimination | 195/1745/53/220 | 0/0/0/251 |
| help | botv2 | claudebot13 | botv2 | 500 | on length) (1m01s | 268/270/2/277 | 160/2021/54/258 |
| help | claudeswarm3 | botv2 | claudeswarm3 | 121 | by elimination | 105/1801/61/105 | 114/114/1/114 |
| help | botv2 | claudeswarm3 | claudeswarm3 | 500 | on length) (1m15s | 77/118/3/221 | 204/2194/57/236 |
| queen_of_spades | botv3 | gptbot | gptbot | 174 | by elimination | 0/0/0/18 | 11/66/13/11 |
| queen_of_spades | gptbot | botv3 | gptbot | 196 | by elimination | 7/43/11/7 | 12/12/1/22 |
| queen_of_spades | botv3 | claudebot13 | claudebot13 | 500 | on length | 17/17/1/18 | 23/48/5/24 |
| queen_of_spades | claudebot13 | botv3 | claudebot13 | 306 | by elimination | 13/80/18/15 | 2/2/1/27 |
| queen_of_spades | botv3 | claudeswarm3 | claudeswarm3 | 281 | by elimination | 3/3/1/21 | 3/91/35/8 |
| queen_of_spades | claudeswarm3 | botv3 | claudeswarm3 | 424 | by elimination | 13/73/15/13 | 6/6/1/27 |
| queen_of_spades | botv3 | botv2 | botv2 | 500 | on length | 35/71/3/45 | 42/75/3/48 |
| queen_of_spades | botv2 | botv3 | botv3 | 500 | on length | 50/100/3/50 | 56/60/2/56 |
| queen_of_spades | gptbot | claudebot13 | claudebot13 | 500 | on length | 4/8/2/13 | 19/64/6/19 |
| queen_of_spades | claudebot13 | gptbot | claudebot13 | 289 | by elimination | 8/66/16/11 | 2/2/1/6 |
| queen_of_spades | gptbot | claudeswarm3 | claudeswarm3 | 405 | by elimination | 5/5/1/5 | 8/85/25/10 |
| queen_of_spades | claudeswarm3 | gptbot | claudeswarm3 | 416 | by elimination | 10/90/24/12 | 3/3/1/8 |
| queen_of_spades | gptbot | botv2 | gptbot | 148 | by elimination | 6/40/11/13 | 18/18/1/18 |
| queen_of_spades | botv2 | gptbot | gptbot | 115 | by elimination | 30/30/1/30 | 12/35/7/12 |
| queen_of_spades | claudebot13 | claudeswarm3 | claudebot13 | 500 | on length | 29/72/4/29 | 3/3/1/6 |
| queen_of_spades | claudeswarm3 | claudebot13 | claudebot13 | 500 | on length | 8/8/1/9 | 36/58/3/36 |
| queen_of_spades | claudebot13 | botv2 | claudebot13 | 265 | by elimination | 18/94/19/18 | 0/0/0/22 |
| queen_of_spades | botv2 | claudebot13 | claudebot13 | 332 | by elimination | 2/2/1/27 | 27/102/19/29 |
| queen_of_spades | claudeswarm3 | botv2 | claudeswarm3 | 381 | by elimination | 5/80/31/9 | 5/5/1/24 |
| queen_of_spades | botv2 | claudeswarm3 | claudeswarm3 | 310 | by elimination | 5/5/1/43 | 4/56/23/7 |
| schooltime | botv3 | gptbot | botv3 | 500 | on length | 83/83/1/83 | 9/206/51/61 |
| schooltime | gptbot | botv3 | botv3 | 500 | on length | 14/244/56/49 | 80/158/2/101 |
| schooltime | botv3 | claudebot13 | claudebot13 | 278 | by elimination | 7/7/1/62 | 23/207/23/23 |
| schooltime | claudebot13 | botv3 | claudebot13 | 500 | on length | 50/259/24/50 | 38/38/1/61 |
| schooltime | botv3 | claudeswarm3 | claudeswarm3 | 249 | by elimination | 6/6/1/30 | 23/288/54/23 |
| schooltime | claudeswarm3 | botv3 | claudeswarm3 | 500 | on length | 85/451/31/85 | 44/70/4/74 |
| schooltime | botv3 | botv2 | botv3 | 419 | by elimination | 97/155/2/97 | 95/95/1/120 |
| schooltime | botv2 | botv3 | botv2 | 344 | by elimination | 90/90/1/90 | 62/62/1/62 |
| schooltime | gptbot | claudebot13 | claudebot13 | 500 | on length | 15/208/46/26 | 43/139/8/43 |
| schooltime | claudebot13 | gptbot | claudebot13 | 500 | on length | 87/402/21/108 | 12/91/17/23 |
| schooltime | gptbot | claudeswarm3 | claudeswarm3 | 382 | by elimination | 5/5/1/18 | 54/318/53/54 |
| schooltime | claudeswarm3 | gptbot | claudeswarm3 | 461 | by elimination | 117/388/29/117 | 3/3/1/6 |
| schooltime | gptbot | botv2 | gptbot | 233 | by elimination | 55/302/21/55 | 0/0/0/52 |
| schooltime | botv2 | gptbot | gptbot | 216 | by elimination | 31/31/1/31 | 33/254/27/33 |
| schooltime | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length) (1m03s | 12/31/3/13 | 39/372/30/39 |
| schooltime | claudeswarm3 | claudebot13 | claudeswarm3 | 449 | by elimination | 24/274/32/67 | 7/7/1/21 |
| schooltime | claudebot13 | botv2 | claudebot13 | 329 | by elimination | 41/217/22/41 | 0/0/0/47 |
| schooltime | botv2 | claudebot13 | claudebot13 | 161 | by elimination | 0/0/0/33 | 13/91/17/13 |
| schooltime | claudeswarm3 | botv2 | claudeswarm3 | 177 | by elimination | 13/208/53/14 | 25/25/1/31 |
| schooltime | botv2 | claudeswarm3 | claudeswarm3 | 240 | by elimination | 0/0/0/48 | 18/295/55/18 |
| stronghold | botv3 | gptbot | gptbot | 315 | by elimination | 16/16/1/26 | 9/63/14/10 |
| stronghold | gptbot | botv3 | botv3 | 500 | on length | 7/54/16/12 | 96/119/3/98 |
| stronghold | botv3 | claudebot13 | botv3 | 500 | on length | 66/89/3/71 | 52/72/4/52 |
| stronghold | claudebot13 | botv3 | botv3 | 500 | on length | 58/78/4/58 | 85/193/4/94 |
| stronghold | botv3 | claudeswarm3 | botv3 | 500 | on length | 91/174/2/91 | 42/53/3/42 |
| stronghold | claudeswarm3 | botv3 | claudeswarm3 | 410 | by elimination | 16/107/24/16 | 87/87/1/87 |
| stronghold | botv3 | botv2 | botv2 | 500 | on length | 35/55/2/37 | 119/247/3/120 |
| stronghold | botv2 | botv3 | botv3 | 500 | on length | 52/92/3/54 | 133/245/2/133 |
| stronghold | gptbot | claudebot13 | claudebot13 | 500 | on length | 13/94/25/27 | 43/85/3/43 |
| stronghold | claudebot13 | gptbot | claudebot13 | 500 | on length | 63/101/4/63 | 9/80/21/11 |
| stronghold | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length | 10/108/23/35 | 51/105/4/51 |
| stronghold | claudeswarm3 | gptbot | claudeswarm3 | 500 | on length | 40/99/5/42 | 9/76/18/16 |
| stronghold | gptbot | botv2 | gptbot | 337 | by elimination | 7/64/16/12 | 0/0/0/42 |
| stronghold | botv2 | gptbot | botv2 | 500 | on length | 50/90/2/53 | 9/44/13/9 |
| stronghold | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length | 39/73/2/39 | 41/70/4/41 |
| stronghold | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length | 40/107/7/42 | 39/83/4/39 |
| stronghold | claudebot13 | botv2 | claudebot13 | 325 | by elimination | 10/123/34/11 | 60/60/1/60 |
| stronghold | botv2 | claudebot13 | botv2 | 500 | on length | 58/107/2/67 | 46/92/4/46 |
| stronghold | claudeswarm3 | botv2 | botv2 | 500 | on length | 46/79/7/46 | 105/137/2/108 |
| stronghold | botv2 | claudeswarm3 | botv2 | 500 | on length | 82/159/3/84 | 48/76/4/48 |
| trauma | botv3 | gptbot | botv3 | 500 | on length | 24/31/2/25 | 6/30/7/8 |
| trauma | gptbot | botv3 | gptbot | 500 | on length | 17/29/3/17 | 15/15/1/16 |
| trauma | botv3 | claudebot13 | botv3 | 500 | on length | 29/29/1/31 | 15/23/4/15 |
| trauma | claudebot13 | botv3 | botv3 | 500 | on length | 6/13/4/8 | 30/30/1/35 |
| trauma | botv3 | claudeswarm3 | botv3 | 500 | on length | 19/42/3/25 | 12/73/15/12 |
| trauma | claudeswarm3 | botv3 | claudeswarm3 | 500 | on length | 14/96/16/14 | 5/5/1/18 |
| trauma | botv3 | botv2 | botv2 | 500 | on length | 22/36/2/22 | 31/60/2/31 |
| trauma | botv2 | botv3 | botv2 | 500 | on length | 37/110/4/38 | 28/39/2/30 |
| trauma | gptbot | claudebot13 | claudebot13 | 500 | on length | 7/28/5/8 | 13/25/5/13 |
| trauma | claudebot13 | gptbot | claudebot13 | 500 | on length | 12/20/4/12 | 9/28/4/9 |
| trauma | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length | 7/27/7/7 | 12/54/11/12 |
| trauma | claudeswarm3 | gptbot | gptbot | 500 | on length | 15/76/11/16 | 19/42/7/19 |
| trauma | gptbot | botv2 | botv2 | 500 | on length | 10/24/5/10 | 37/37/1/37 |
| trauma | botv2 | gptbot | botv2 | 500 | on length | 34/57/2/36 | 6/33/7/10 |
| trauma | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length | 3/6/2/5 | 18/66/11/18 |
| trauma | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length | 13/84/16/13 | 8/18/4/8 |
| trauma | claudebot13 | botv2 | botv2 | 500 | on length | 9/24/4/9 | 27/27/1/27 |
| trauma | botv2 | claudebot13 | botv2 | 500 | on length | 26/48/2/27 | 17/30/5/17 |
| trauma | claudeswarm3 | botv2 | botv2 | 500 | on length | 11/69/13/13 | 42/79/3/44 |
| trauma | botv2 | claudeswarm3 | botv2 | 500 | on length | 30/30/1/31 | 18/70/15/18 |
| trophy | botv3 | gptbot | gptbot | 74 | by elimination | 19/19/1/22 | 4/44/15/5 |
| trophy | gptbot | botv3 | gptbot | 52 | by elimination | 3/24/10/4 | 20/20/1/20 |
| trophy | botv3 | claudebot13 | claudebot13 | 344 | by elimination | 3/3/1/24 | 21/240/40/22 |
| trophy | claudebot13 | botv3 | claudebot13 | 112 | by elimination | 9/84/17/9 | 32/32/1/32 |
| trophy | botv3 | claudeswarm3 | claudeswarm3 | 304 | by elimination | 5/5/1/20 | 17/181/52/17 |
| trophy | claudeswarm3 | botv3 | claudeswarm3 | 104 | by elimination | 4/85/34/6 | 5/5/1/18 |
| trophy | botv3 | botv2 | botv3 | 500 | on length | 105/137/2/105 | 69/69/1/69 |
| trophy | botv2 | botv3 | botv2 | 500 | on length | 97/104/2/97 | 79/104/4/79 |
| trophy | gptbot | claudebot13 | claudebot13 | 500 | on length | 31/31/1/31 | 47/109/5/47 |
| trophy | claudebot13 | gptbot | claudebot13 | 500 | on length | 57/109/5/59 | 42/42/1/42 |
| trophy | gptbot | claudeswarm3 | claudeswarm3 | 175 | by elimination | 2/2/1/6 | 4/132/54/5 |
| trophy | claudeswarm3 | gptbot | claudeswarm3 | 239 | by elimination | 4/142/53/8 | 5/5/1/9 |
| trophy | gptbot | botv2 | gptbot | 58 | by elimination | 5/44/15/5 | 12/12/1/12 |
| trophy | botv2 | gptbot | gptbot | 87 | by elimination | 0/0/0/21 | 6/64/16/6 |
| trophy | claudebot13 | claudeswarm3 | claudeswarm3 | 410 | by elimination | 0/0/0/11 | 15/122/25/15 |
| trophy | claudeswarm3 | claudebot13 | claudeswarm3 | 456 | by elimination | 27/158/20/27 | 0/0/0/10 |
| trophy | claudebot13 | botv2 | claudebot13 | 107 | by elimination | 11/80/17/11 | 0/0/0/34 |
| trophy | botv2 | claudebot13 | claudebot13 | 122 | by elimination | 16/16/1/17 | 16/98/17/16 |
| trophy | claudeswarm3 | botv2 | claudeswarm3 | 108 | by elimination | 3/110/44/5 | 8/8/1/20 |
| trophy | botv2 | claudeswarm3 | claudeswarm3 | 71 | by elimination | 5/5/1/10 | 4/79/32/5 |
| Colosseum | botv3 | gptbot | gptbot | 37 | by elimination | 0/0/0/9 | 4/45/17/4 |
| Colosseum | gptbot | botv3 | gptbot | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| Colosseum | botv3 | claudebot13 | claudebot13 | 22 | by elimination | 10/10/1/10 | 4/16/6/4 |
| Colosseum | claudebot13 | botv3 | claudebot13 | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| Colosseum | botv3 | claudeswarm3 | claudeswarm3 | 52 | by elimination | 3/3/1/16 | 4/47/18/4 |
| Colosseum | claudeswarm3 | botv3 | claudeswarm3 | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| Colosseum | botv3 | botv2 | botv3 | 121 | by elimination | 73/73/1/73 | 62/62/1/62 |
| Colosseum | botv2 | botv3 | botv3 | 81 | by elimination | 36/36/1/38 | 44/54/2/44 |
| Colosseum | gptbot | claudebot13 | claudebot13 | 176 | by elimination | 4/4/1/8 | 13/139/27/15 |
| Colosseum | claudebot13 | gptbot | gptbot | 160 | by elimination | 3/3/1/4 | 9/128/34/14 |
| Colosseum | gptbot | claudeswarm3 | claudeswarm3 | 200 | by elimination | 3/3/1/6 | 10/147/31/12 |
| Colosseum | claudeswarm3 | gptbot | claudeswarm3 | 167 | by elimination | 9/118/25/11 | 0/0/0/7 |
| Colosseum | gptbot | botv2 | gptbot | 23 | by elimination | 4/28/11/4 | 10/10/1/10 |
| Colosseum | botv2 | gptbot | gptbot | 49 | by elimination | 16/16/1/16 | 7/60/17/7 |
| Colosseum | claudebot13 | claudeswarm3 | claudebot13 | 153 | by elimination | 11/139/24/13 | 2/2/1/4 |
| Colosseum | claudeswarm3 | claudebot13 | claudebot13 | 124 | by elimination | 2/2/1/4 | 12/104/20/12 |
| Colosseum | claudebot13 | botv2 | claudebot13 | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| Colosseum | botv2 | claudebot13 | claudebot13 | 35 | by elimination | 7/7/1/7 | 4/18/7/4 |
| Colosseum | claudeswarm3 | botv2 | claudeswarm3 | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| Colosseum | botv2 | claudeswarm3 | claudeswarm3 | 21 | by elimination | 7/7/1/7 | 4/18/6/4 |
| arena | botv3 | gptbot | gptbot | 15 | by elimination | 7/7/1/7 | 3/7/3/4 |
| arena | gptbot | botv3 | gptbot | 19 | by elimination | 3/12/5/5 | 11/11/1/11 |
| arena | botv3 | claudebot13 | claudebot13 | 17 | by elimination | 9/9/1/9 | 4/15/6/4 |
| arena | claudebot13 | botv3 | claudebot13 | 20 | by elimination | 6/32/10/6 | 12/12/1/12 |
| arena | botv3 | claudeswarm3 | claudeswarm3 | 13 | by elimination | 5/5/1/5 | 4/9/3/4 |
| arena | claudeswarm3 | botv3 | claudeswarm3 | 12 | by elimination | 2/4/2/4 | 5/5/1/5 |
| arena | botv3 | botv2 | botv3 | 500 | on length | 54/54/1/59 | 41/80/2/47 |
| arena | botv2 | botv3 | botv2 | 500 | on length | 13/81/11/44 | 5/7/2/29 |
| arena | gptbot | claudebot13 | claudebot13 | 62 | by elimination | 3/3/1/5 | 7/93/24/14 |
| arena | claudebot13 | gptbot | claudebot13 | 21 | by elimination | 5/35/12/5 | 2/2/1/4 |
| arena | gptbot | claudeswarm3 | claudeswarm3 | 56 | by elimination | 2/2/1/5 | 7/70/20/10 |
| arena | claudeswarm3 | gptbot | claudeswarm3 | 40 | by elimination | 7/67/16/8 | 2/2/1/5 |
| arena | gptbot | botv2 | gptbot | 13 | by elimination | 3/6/2/4 | 0/0/0/6 |
| arena | botv2 | gptbot | gptbot | 15 | by elimination | 7/7/1/7 | 4/7/2/4 |
| arena | claudebot13 | claudeswarm3 | claudebot13 | 11 | by elimination | 3/5/2/4 | 3/3/1/3 |
| arena | claudeswarm3 | claudebot13 | claudeswarm3 | 27 | by elimination | 7/29/10/7 | 3/3/1/4 |
| arena | claudebot13 | botv2 | claudebot13 | 15 | by elimination | 3/10/4/4 | 5/5/1/5 |
| arena | botv2 | claudebot13 | claudebot13 | 13 | by elimination | 6/6/1/6 | 3/6/2/4 |
| arena | claudeswarm3 | botv2 | claudeswarm3 | 11 | by elimination | 3/5/2/4 | 0/0/0/4 |
| arena | botv2 | claudeswarm3 | claudeswarm3 | 18 | by elimination | 9/9/1/9 | 4/19/6/4 |
| autarky | botv3 | gptbot | botv3 | 500 | on length | 74/93/3/74 | 25/124/12/25 |
| autarky | gptbot | botv3 | botv3 | 500 | on length | 17/134/17/17 | 70/89/3/70 |
| autarky | botv3 | claudebot13 | claudebot13 | 500 | on length | 46/91/2/48 | 59/114/6/59 |
| autarky | claudebot13 | botv3 | botv3 | 500 | on length | 56/89/4/58 | 64/101/2/65 |
| autarky | botv3 | claudeswarm3 | botv3 | 500 | on length | 53/72/3/53 | 28/106/13/28 |
| autarky | claudeswarm3 | botv3 | botv3 | 500 | on length | 48/105/7/48 | 68/68/1/68 |
| autarky | botv3 | botv2 | botv3 | 500 | on length | 62/91/5/62 | 46/166/14/46 |
| autarky | botv2 | botv3 | botv2 | 500 | on length | 82/172/15/82 | 61/92/5/61 |
| autarky | gptbot | claudebot13 | claudebot13 | 500 | on length | 32/124/12/32 | 42/70/6/42 |
| autarky | claudebot13 | gptbot | claudebot13 | 500 | on length | 54/102/10/54 | 26/80/6/26 |
| autarky | gptbot | claudeswarm3 | claudeswarm3 | 477 | by elimination | 0/0/0/18 | 43/87/10/43 |
| autarky | claudeswarm3 | gptbot | claudeswarm3 | 401 | by elimination | 17/139/40/17 | 5/5/1/15 |
| autarky | gptbot | botv2 | botv2 | 500 | on length | 20/116/12/20 | 57/110/4/57 |
| autarky | botv2 | gptbot | botv2 | 500 | on length | 62/81/3/62 | 12/104/26/16 |
| autarky | claudebot13 | claudeswarm3 | claudebot13 | 500 | on length | 37/75/8/37 | 31/95/8/31 |
| autarky | claudeswarm3 | claudebot13 | claudeswarm3 | 388 | by elimination | 12/141/45/16 | 3/3/1/16 |
| autarky | claudebot13 | botv2 | botv2 | 500 | on length | 60/137/10/60 | 63/82/3/63 |
| autarky | botv2 | claudebot13 | claudebot13 | 500 | on length | 70/107/5/71 | 70/134/6/70 |
| autarky | claudeswarm3 | botv2 | claudeswarm3 | 500 | on length | 52/91/9/54 | 48/114/4/48 |
| autarky | botv2 | claudeswarm3 | claudeswarm3 | 500 | on length | 17/19/2/18 | 39/84/7/39 |
| big_empty | botv3 | gptbot | botv3 | 500 | on length | 133/395/8/133 | 68/1114/64/78 |
| big_empty | gptbot | botv3 | botv3 | 500 | on length | 48/1022/65/100 | 104/349/11/104 |
| big_empty | botv3 | claudebot13 | claudebot13 | 263 | by elimination | 87/87/1/87 | 78/1071/42/78 |
| big_empty | claudebot13 | botv3 | claudebot13 | 500 | on length | 127/1556/53/127 | 25/25/1/109 |
| big_empty | botv3 | claudeswarm3 | claudeswarm3 | 109 | by elimination | 29/29/1/30 | 22/428/53/22 |
| big_empty | claudeswarm3 | botv3 | claudeswarm3 | 500 | on length) (1m07s | 84/1273/52/89 | 74/170/4/74 |
| big_empty | botv3 | botv2 | botv2 | 500 | on length | 251/730/4/251 | 278/771/3/278 |
| big_empty | botv2 | botv3 | botv3 | 500 | on length | 211/603/4/211 | 291/897/6/291 |
| big_empty | gptbot | claudebot13 | claudebot13 | 500 | on length | 17/375/54/51 | 122/862/49/122 |
| big_empty | claudebot13 | gptbot | claudebot13 | 500 | on length) (1m02s | 69/886/53/69 | 17/380/54/44 |
| big_empty | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length) (1m12s | 18/206/31/23 | 85/1003/48/87 |
| big_empty | claudeswarm3 | gptbot | claudeswarm3 | 224 | by elimination | 36/887/52/36 | 11/11/1/29 |
| big_empty | gptbot | botv2 | gptbot | 148 | by elimination | 42/498/21/42 | 46/46/1/46 |
| big_empty | botv2 | gptbot | gptbot | 65 | by elimination | 17/17/1/17 | 8/84/17/8 |
| big_empty | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length) (1m26s | 45/216/9/45 | 92/1110/53/92 |
| big_empty | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length) (1m28s | 50/1046/52/58 | 39/269/14/39 |
| big_empty | claudebot13 | botv2 | claudebot13 | 486 | by elimination | 134/1470/53/134 | 0/0/0/78 |
| big_empty | botv2 | claudebot13 | claudebot13 | 235 | by elimination | 0/0/0/69 | 74/942/26/74 |
| big_empty | claudeswarm3 | botv2 | claudeswarm3 | 129 | by elimination | 22/516/53/22 | 26/26/1/32 |
| big_empty | botv2 | claudeswarm3 | claudeswarm3 | 296 | by elimination | 24/24/1/43 | 55/1024/52/55 |
| default | botv3 | gptbot | gptbot | 245 | by elimination | 22/22/1/22 | 26/127/19/26 |
| default | gptbot | botv3 | gptbot | 171 | by elimination | 11/85/13/11 | 4/4/1/22 |
| default | botv3 | claudebot13 | claudebot13 | 136 | by elimination | 20/20/1/20 | 6/59/17/6 |
| default | claudebot13 | botv3 | claudebot13 | 288 | by elimination | 15/127/17/15 | 0/0/0/25 |
| default | botv3 | claudeswarm3 | claudeswarm3 | 145 | by elimination | 3/3/1/17 | 4/78/31/4 |
| default | claudeswarm3 | botv3 | claudeswarm3 | 179 | by elimination | 3/105/42/4 | 6/6/1/16 |
| default | botv3 | botv2 | botv3 | 327 | by elimination | 49/111/3/49 | 72/72/1/72 |
| default | botv2 | botv3 | botv3 | 290 | by elimination | 26/26/1/26 | 55/115/3/55 |
| default | gptbot | claudebot13 | gptbot | 500 | on length | 30/111/12/30 | 13/37/5/21 |
| default | claudebot13 | gptbot | claudebot13 | 500 | on length | 50/102/6/50 | 14/22/4/14 |
| default | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length | 9/38/6/20 | 27/100/10/27 |
| default | claudeswarm3 | gptbot | claudeswarm3 | 500 | on length | 21/132/13/21 | 12/34/5/12 |
| default | gptbot | botv2 | gptbot | 290 | by elimination | 17/129/16/17 | 3/3/1/28 |
| default | botv2 | gptbot | gptbot | 88 | by elimination | 15/15/1/15 | 7/35/12/7 |
| default | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length | 20/37/3/22 | 24/135/15/24 |
| default | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length | 21/137/16/21 | 10/18/3/15 |
| default | claudebot13 | botv2 | claudebot13 | 110 | by elimination | 9/60/17/9 | 12/12/1/12 |
| default | botv2 | claudebot13 | claudebot13 | 132 | by elimination | 23/23/1/23 | 5/44/16/5 |
| default | claudeswarm3 | botv2 | claudeswarm3 | 114 | by elimination | 3/73/30/5 | 6/6/1/12 |
| default | botv2 | claudeswarm3 | claudeswarm3 | 96 | by elimination | 11/11/1/13 | 4/65/28/4 |
| default_small | botv3 | gptbot | gptbot | 131 | by elimination | 3/3/1/8 | 12/73/16/12 |
| default_small | gptbot | botv3 | gptbot | 59 | by elimination | 4/40/15/4 | 0/0/0/11 |
| default_small | botv3 | claudebot13 | claudebot13 | 70 | by elimination | 6/6/1/16 | 5/44/16/6 |
| default_small | claudebot13 | botv3 | claudebot13 | 58 | by elimination | 5/24/8/5 | 7/7/1/11 |
| default_small | botv3 | claudeswarm3 | claudeswarm3 | 49 | by elimination | 15/15/1/15 | 4/25/9/4 |
| default_small | claudeswarm3 | botv3 | claudeswarm3 | 28 | by elimination | 3/14/6/4 | 0/0/0/6 |
| default_small | botv3 | botv2 | botv3 | 500 | on length | 23/43/5/23 | 13/88/11/19 |
| default_small | botv2 | botv3 | botv2 | 500 | on length | 12/115/13/38 | 11/11/1/35 |
| default_small | gptbot | claudebot13 | claudebot13 | 182 | by elimination | 2/2/1/6 | 9/80/18/11 |
| default_small | claudebot13 | gptbot | claudebot13 | 201 | by elimination | 11/71/16/11 | 2/2/1/6 |
| default_small | gptbot | claudeswarm3 | claudeswarm3 | 84 | by elimination | 2/2/1/4 | 4/60/22/4 |
| default_small | claudeswarm3 | gptbot | claudeswarm3 | 372 | by elimination | 7/88/24/10 | 0/0/0/10 |
| default_small | gptbot | botv2 | gptbot | 60 | by elimination | 4/33/13/5 | 0/0/0/15 |
| default_small | botv2 | gptbot | gptbot | 24 | by elimination | 5/5/1/5 | 3/9/4/4 |
| default_small | claudebot13 | claudeswarm3 | claudeswarm3 | 49 | by elimination | 3/3/1/4 | 4/34/13/6 |
| default_small | claudeswarm3 | claudebot13 | claudebot13 | 210 | by elimination | 0/0/0/4 | 5/50/17/6 |
| default_small | claudebot13 | botv2 | claudebot13 | 65 | by elimination | 5/14/5/6 | 19/19/1/19 |
| default_small | botv2 | claudebot13 | claudebot13 | 50 | by elimination | 0/0/0/13 | 4/23/10/4 |
| default_small | claudeswarm3 | botv2 | claudeswarm3 | 41 | by elimination | 4/21/9/4 | 7/7/1/7 |
| default_small | botv2 | claudeswarm3 | claudeswarm3 | 71 | by elimination | 19/19/1/19 | 3/38/16/4 |
| devil | botv3 | gptbot | gptbot | 118 | by elimination | 0/0/0/15 | 13/94/15/13 |
| devil | gptbot | botv3 | gptbot | 379 | by elimination | 10/200/50/18 | 4/4/1/12 |
| devil | botv3 | claudebot13 | claudebot13 | 130 | by elimination | 23/23/1/26 | 8/84/20/10 |
| devil | claudebot13 | botv3 | claudebot13 | 92 | by elimination | 7/71/21/10 | 0/0/0/14 |
| devil | botv3 | claudeswarm3 | claudeswarm3 | 174 | by elimination | 20/20/1/26 | 7/119/41/9 |
| devil | claudeswarm3 | botv3 | claudeswarm3 | 185 | by elimination | 11/166/47/11 | 0/0/0/20 |
| devil | botv3 | botv2 | botv2 | 500 | on length | 49/61/2/51 | 65/148/3/69 |
| devil | botv2 | botv3 | botv2 | 500 | on length | 21/122/12/37 | 20/69/5/38 |
| devil | gptbot | claudebot13 | gptbot | 500 | on length | 17/164/43/18 | 6/6/1/16 |
| devil | claudebot13 | gptbot | claudebot13 | 355 | by elimination | 13/228/52/20 | 3/3/1/7 |
| devil | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length | 11/167/44/14 | 15/23/2/15 |
| devil | claudeswarm3 | gptbot | claudeswarm3 | 494 | by elimination | 31/140/9/31 | 8/8/1/10 |
| devil | gptbot | botv2 | gptbot | 103 | by elimination | 7/70/17/11 | 13/13/1/14 |
| devil | botv2 | gptbot | gptbot | 148 | by elimination | 0/0/0/15 | 12/84/16/12 |
| devil | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length | 23/95/11/42 | 25/63/4/25 |
| devil | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length | 27/148/12/27 | 10/10/1/16 |
| devil | claudebot13 | botv2 | claudebot13 | 84 | by elimination | 11/74/17/11 | 13/13/1/20 |
| devil | botv2 | claudebot13 | claudebot13 | 71 | by elimination | 9/9/1/15 | 6/59/17/6 |
| devil | claudeswarm3 | botv2 | claudeswarm3 | 280 | by elimination | 11/188/51/11 | 5/5/1/41 |
| devil | botv2 | claudeswarm3 | claudeswarm3 | 206 | by elimination | 3/3/1/22 | 14/204/51/16 |
| dilemma | botv3 | gptbot | botv3 | 500 | on length | 19/19/1/19 | 14/46/5/16 |
| dilemma | gptbot | botv3 | botv3 | 500 | on length | 5/9/2/13 | 14/26/2/14 |
| dilemma | botv3 | claudebot13 | botv3 | 500 | on length | 47/47/1/47 | 14/32/4/14 |
| dilemma | claudebot13 | botv3 | botv3 | 500 | on length | 14/32/4/14 | 22/22/1/24 |
| dilemma | botv3 | claudeswarm3 | botv3 | 500 | on length | 22/48/3/22 | 16/42/9/16 |
| dilemma | claudeswarm3 | botv3 | botv3 | 500 | on length | 25/35/6/27 | 39/39/1/39 |
| dilemma | botv3 | botv2 | botv3 | 500 | on length | 28/28/1/28 | 17/61/5/21 |
| dilemma | botv2 | botv3 | botv3 | 500 | on length | 19/56/4/19 | 26/26/1/26 |
| dilemma | gptbot | claudebot13 | gptbot | 500 | on length | 15/42/5/15 | 14/32/4/14 |
| dilemma | claudebot13 | gptbot | gptbot | 500 | on length | 14/32/4/14 | 28/54/4/28 |
| dilemma | gptbot | claudeswarm3 | claudeswarm3 | 393 | by elimination | 3/3/1/13 | 5/63/22/13 |
| dilemma | claudeswarm3 | gptbot | claudeswarm3 | 241 | by elimination | 5/61/21/13 | 6/6/1/12 |
| dilemma | gptbot | botv2 | botv2 | 500 | on length | 12/36/4/13 | 14/48/4/14 |
| dilemma | botv2 | gptbot | botv2 | 500 | on length | 16/57/4/18 | 13/38/5/13 |
| dilemma | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length | 14/32/4/14 | 17/43/5/23 |
| dilemma | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length | 25/40/5/27 | 14/32/4/14 |
| dilemma | claudebot13 | botv2 | claudebot13 | 500 | on length | 14/32/4/14 | 14/26/2/16 |
| dilemma | botv2 | claudebot13 | botv2 | 500 | on length | 16/55/4/16 | 14/32/4/14 |
| dilemma | claudeswarm3 | botv2 | botv2 | 500 | on length | 12/59/11/13 | 19/54/4/21 |
| dilemma | botv2 | claudeswarm3 | claudeswarm3 | 500 | on length | 14/26/2/14 | 29/50/6/31 |
| help | botv3 | gptbot | botv3 | 500 | on length) (1m37s | 133/951/18/256 | 38/1043/69/204 |
| help | gptbot | botv3 | botv3 | 500 | on length) (1m46s | 75/1230/65/186 | 150/1155/17/190 |
| help | botv3 | claudebot13 | claudebot13 | 500 | on length) (1m07s | 120/379/5/248 | 251/2142/53/295 |
| help | claudebot13 | botv3 | claudebot13 | 500 | on length) (1m33s | 252/1892/57/317 | 169/344/3/169 |
| help | botv3 | claudeswarm3 | botv3 | 500 | on length) (1m54s | 253/616/7/253 | 205/2066/55/210 |
| help | claudeswarm3 | botv3 | claudeswarm3 | 500 | on length) (1m36s | 300/1885/54/300 | 213/613/10/248 |
| help | botv3 | botv2 | botv3 | 500 | on length | 462/2065/21/463 | 427/1127/15/434 |
| help | botv2 | botv3 | botv3 | 500 | on length | 290/1714/26/291 | 494/2870/12/494 |
| help | gptbot | claudebot13 | claudebot13 | 500 | on length) (1m56s | 76/986/69/137 | 106/1170/55/188 |
| help | claudebot13 | gptbot | claudebot13 | 500 | on length) (1m55s | 187/1313/53/187 | 86/1218/67/122 |
| help | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length) (2m03s | 73/1147/66/104 | 99/1192/54/203 |
| help | claudeswarm3 | gptbot | claudeswarm3 | 500 | on length) (2m03s | 120/1187/51/257 | 41/940/64/110 |
| help | gptbot | botv2 | botv2 | 500 | on length) (1m13s | 119/1155/67/213 | 269/1562/62/277 |
| help | botv2 | gptbot | botv2 | 500 | on length | 176/535/4/233 | 124/1808/65/192 |
| help | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length) (2m12s | 101/1180/55/173 | 154/1502/55/181 |
| help | claudeswarm3 | claudebot13 | claudebot13 | 500 | on length) (2m12s | 57/1030/53/166 | 97/1236/54/177 |
| help | claudebot13 | botv2 | claudebot13 | 500 | on length) (1m03s | 208/2135/55/229 | 99/196/2/131 |
| help | botv2 | claudebot13 | botv2 | 500 | on length) (1m02s | 368/393/2/368 | 221/2189/61/302 |
| help | claudeswarm3 | botv2 | claudeswarm3 | 358 | by elimination | 218/2448/56/218 | 0/0/0/184 |
| help | botv2 | claudeswarm3 | claudeswarm3 | 500 | on length) (1m12s | 67/389/14/147 | 229/2416/54/251 |
| queen_of_spades | botv3 | gptbot | gptbot | 304 | by elimination | 19/19/1/31 | 11/68/11/13 |
| queen_of_spades | gptbot | botv3 | gptbot | 213 | by elimination | 4/17/6/6 | 48/48/1/48 |
| queen_of_spades | botv3 | claudebot13 | claudebot13 | 500 | on length | 17/31/2/33 | 35/66/4/35 |
| queen_of_spades | claudebot13 | botv3 | botv3 | 500 | on length | 13/39/5/20 | 20/46/5/23 |
| queen_of_spades | botv3 | claudeswarm3 | claudeswarm3 | 339 | by elimination | 3/3/1/29 | 4/90/34/10 |
| queen_of_spades | claudeswarm3 | botv3 | claudeswarm3 | 184 | by elimination | 4/56/23/7 | 6/6/1/19 |
| queen_of_spades | botv3 | botv2 | botv2 | 500 | on length | 47/47/1/54 | 51/112/3/51 |
| queen_of_spades | botv2 | botv3 | botv2 | 500 | on length | 48/137/8/50 | 39/47/3/39 |
| queen_of_spades | gptbot | claudebot13 | claudebot13 | 500 | on length | 7/7/1/7 | 24/80/7/24 |
| queen_of_spades | claudebot13 | gptbot | gptbot | 500 | on length | 16/46/4/24 | 18/27/3/18 |
| queen_of_spades | gptbot | claudeswarm3 | claudeswarm3 | 383 | by elimination | 3/3/1/6 | 11/107/32/13 |
| queen_of_spades | claudeswarm3 | gptbot | claudeswarm3 | 500 | on length | 12/76/12/13 | 8/16/3/8 |
| queen_of_spades | gptbot | botv2 | gptbot | 311 | by elimination | 8/43/10/15 | 3/3/1/29 |
| queen_of_spades | botv2 | gptbot | gptbot | 123 | by elimination | 24/24/1/24 | 5/20/6/5 |
| queen_of_spades | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length | 12/34/3/15 | 14/62/9/14 |
| queen_of_spades | claudeswarm3 | claudebot13 | claudebot13 | 500 | on length | 8/14/2/8 | 33/76/4/33 |
| queen_of_spades | claudebot13 | botv2 | claudebot13 | 331 | by elimination | 8/60/17/10 | 0/0/0/34 |
| queen_of_spades | botv2 | claudebot13 | claudebot13 | 132 | by elimination | 18/18/1/18 | 6/52/17/8 |
| queen_of_spades | claudeswarm3 | botv2 | claudeswarm3 | 112 | by elimination | 3/33/14/9 | 22/22/1/22 |
| queen_of_spades | botv2 | claudeswarm3 | claudeswarm3 | 286 | by elimination | 2/2/1/22 | 5/95/37/10 |
| schooltime | botv3 | gptbot | gptbot | 106 | by elimination | 14/14/1/14 | 19/108/16/19 |
| schooltime | gptbot | botv3 | gptbot | 500 | on length | 40/296/53/66 | 34/45/2/44 |
| schooltime | botv3 | claudebot13 | botv3 | 500 | on length | 123/123/1/123 | 41/269/12/68 |
| schooltime | claudebot13 | botv3 | claudebot13 | 500 | on length | 72/292/17/72 | 66/116/2/68 |
| schooltime | botv3 | claudeswarm3 | claudeswarm3 | 272 | by elimination | 0/0/0/25 | 21/330/53/24 |
| schooltime | claudeswarm3 | botv3 | claudeswarm3 | 500 | on length | 92/450/33/92 | 47/47/1/65 |
| schooltime | botv3 | botv2 | botv2 | 500 | on length | 99/99/1/99 | 133/246/3/133 |
| schooltime | botv2 | botv3 | botv2 | 500 | on length | 185/185/1/185 | 51/53/2/69 |
| schooltime | gptbot | claudebot13 | claudebot13 | 500 | on length | 11/135/23/22 | 29/146/10/31 |
| schooltime | claudebot13 | gptbot | claudebot13 | 500 | on length | 50/141/9/50 | 18/191/28/19 |
| schooltime | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length | 8/42/10/22 | 47/304/20/47 |
| schooltime | claudeswarm3 | gptbot | claudeswarm3 | 406 | by elimination | 54/350/44/54 | 0/0/0/13 |
| schooltime | gptbot | botv2 | botv2 | 500 | on length | 15/247/54/63 | 49/56/2/49 |
| schooltime | botv2 | gptbot | gptbot | 143 | by elimination | 31/31/1/31 | 19/173/21/19 |
| schooltime | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length | 12/12/1/18 | 66/333/27/66 |
| schooltime | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length | 27/229/21/27 | 12/15/2/15 |
| schooltime | claudebot13 | botv2 | claudebot13 | 62 | by elimination | 4/32/13/4 | 0/0/0/12 |
| schooltime | botv2 | claudebot13 | claudebot13 | 500 | on length | 12/12/1/122 | 30/334/28/34 |
| schooltime | claudeswarm3 | botv2 | claudeswarm3 | 111 | by elimination | 9/96/33/11 | 15/15/1/15 |
| schooltime | botv2 | claudeswarm3 | claudeswarm3 | 209 | by elimination | 7/7/1/17 | 10/227/53/17 |
| stronghold | botv3 | gptbot | botv3 | 500 | on length | 132/132/1/137 | 7/57/15/13 |
| stronghold | gptbot | botv3 | gptbot | 426 | by elimination | 9/67/12/12 | 46/46/1/47 |
| stronghold | botv3 | claudebot13 | botv3 | 500 | on length | 89/89/1/89 | 54/82/4/54 |
| stronghold | claudebot13 | botv3 | botv3 | 500 | on length | 40/101/4/40 | 63/121/2/64 |
| stronghold | botv3 | claudeswarm3 | botv3 | 500 | on length | 105/178/2/111 | 52/84/5/52 |
| stronghold | claudeswarm3 | botv3 | botv3 | 500 | on length | 44/118/6/44 | 81/81/1/81 |
| stronghold | botv3 | botv2 | botv3 | 500 | on length | 142/159/2/142 | 64/172/3/64 |
| stronghold | botv2 | botv3 | botv2 | 500 | on length | 132/194/3/134 | 110/110/1/110 |
| stronghold | gptbot | claudebot13 | claudebot13 | 500 | on length | 15/81/18/27 | 42/87/4/42 |
| stronghold | claudebot13 | gptbot | claudebot13 | 500 | on length | 51/96/4/51 | 9/65/15/18 |
| stronghold | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length | 21/96/24/36 | 49/72/4/49 |
| stronghold | claudeswarm3 | gptbot | claudeswarm3 | 500 | on length | 50/109/7/50 | 25/85/13/25 |
| stronghold | gptbot | botv2 | botv2 | 500 | on length | 7/75/21/17 | 115/115/1/119 |
| stronghold | botv2 | gptbot | botv2 | 500 | on length | 102/102/1/102 | 9/57/14/14 |
| stronghold | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length | 36/79/4/36 | 44/93/4/44 |
| stronghold | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length | 56/80/4/56 | 22/63/5/27 |
| stronghold | claudebot13 | botv2 | botv2 | 500 | on length | 56/71/3/56 | 82/224/4/85 |
| stronghold | botv2 | claudebot13 | botv2 | 500 | on length | 59/59/1/119 | 50/89/3/50 |
| stronghold | claudeswarm3 | botv2 | botv2 | 500 | on length | 15/28/4/17 | 147/147/1/147 |
| stronghold | botv2 | claudeswarm3 | claudeswarm3 | 368 | by elimination | 0/0/0/60 | 11/103/30/17 |
| trauma | botv3 | gptbot | botv3 | 500 | on length | 21/35/2/21 | 11/33/5/11 |
| trauma | gptbot | botv3 | botv3 | 500 | on length | 8/23/4/9 | 27/32/2/34 |
| trauma | botv3 | claudebot13 | botv3 | 500 | on length | 17/24/2/17 | 10/23/4/10 |
| trauma | claudebot13 | botv3 | botv3 | 500 | on length | 7/15/4/7 | 18/31/2/19 |
| trauma | botv3 | claudeswarm3 | claudeswarm3 | 500 | on length | 12/12/1/14 | 12/63/12/13 |
| trauma | claudeswarm3 | botv3 | claudeswarm3 | 500 | on length | 18/100/18/18 | 12/12/1/14 |
| trauma | botv3 | botv2 | botv2 | 500 | on length | 15/30/3/21 | 35/65/2/37 |
| trauma | botv2 | botv3 | botv2 | 500 | on length | 27/52/2/27 | 24/39/2/24 |
| trauma | gptbot | claudebot13 | claudebot13 | 500 | on length | 10/32/6/10 | 15/29/5/15 |
| trauma | claudebot13 | gptbot | claudebot13 | 500 | on length | 13/34/6/13 | 12/34/7/13 |
| trauma | gptbot | claudeswarm3 | claudeswarm3 | 500 | on length | 10/23/3/12 | 14/74/11/14 |
| trauma | claudeswarm3 | gptbot | claudeswarm3 | 500 | on length | 21/79/12/21 | 5/31/9/9 |
| trauma | gptbot | botv2 | botv2 | 500 | on length | 12/36/8/12 | 39/39/1/39 |
| trauma | botv2 | gptbot | botv2 | 500 | on length | 21/21/1/29 | 10/26/4/10 |
| trauma | claudebot13 | claudeswarm3 | claudebot13 | 500 | on length | 16/31/5/16 | 10/54/11/14 |
| trauma | claudeswarm3 | claudebot13 | claudeswarm3 | 500 | on length | 11/91/20/11 | 6/18/4/6 |
| trauma | claudebot13 | botv2 | botv2 | 500 | on length | 14/29/4/14 | 41/64/2/41 |
| trauma | botv2 | claudebot13 | botv2 | 500 | on length | 37/37/1/37 | 4/12/4/4 |
| trauma | claudeswarm3 | botv2 | botv2 | 500 | on length | 14/93/16/14 | 33/33/1/33 |
| trauma | botv2 | claudeswarm3 | botv2 | 500 | on length | 29/29/1/31 | 16/71/10/21 |
| trophy | botv3 | gptbot | gptbot | 133 | by elimination | 25/25/1/25 | 31/92/14/31 |
| trophy | gptbot | botv3 | gptbot | 105 | by elimination | 18/75/15/18 | 3/3/1/25 |
| trophy | botv3 | claudebot13 | claudebot13 | 51 | by elimination | 15/15/1/15 | 3/22/9/4 |
| trophy | claudebot13 | botv3 | claudebot13 | 84 | by elimination | 11/74/17/11 | 12/12/1/14 |
| trophy | botv3 | claudeswarm3 | claudeswarm3 | 91 | by elimination | 22/22/1/22 | 4/70/30/4 |
| trophy | claudeswarm3 | botv3 | claudeswarm3 | 100 | by elimination | 4/87/34/7 | 0/0/0/22 |
| trophy | botv3 | botv2 | botv3 | 500 | on length | 67/129/4/67 | 43/97/4/61 |
| trophy | botv2 | botv3 | botv2 | 500 | on length | 48/202/18/60 | 33/49/3/41 |
| trophy | gptbot | claudebot13 | gptbot | 500 | on length | 22/91/6/30 | 21/38/3/47 |
| trophy | claudebot13 | gptbot | claudebot13 | 500 | on length | 42/81/4/44 | 37/37/1/42 |
| trophy | gptbot | claudeswarm3 | claudeswarm3 | 324 | by elimination | 0/0/0/9 | 10/159/52/10 |
| trophy | claudeswarm3 | gptbot | claudeswarm3 | 295 | by elimination | 7/139/52/7 | 2/2/1/16 |
| trophy | gptbot | botv2 | gptbot | 105 | by elimination | 13/94/18/13 | 23/23/1/23 |
| trophy | botv2 | gptbot | gptbot | 58 | by elimination | 19/19/1/19 | 4/37/15/5 |
| trophy | claudebot13 | claudeswarm3 | claudeswarm3 | 500 | on length | 21/42/3/23 | 35/118/9/35 |
| trophy | claudeswarm3 | claudebot13 | claudebot13 | 488 | by elimination | 11/11/1/11 | 58/179/15/58 |
| trophy | claudebot13 | botv2 | claudebot13 | 91 | by elimination | 5/52/17/5 | 0/0/0/30 |
| trophy | botv2 | claudebot13 | claudebot13 | 81 | by elimination | 14/14/1/14 | 11/90/16/11 |
| trophy | claudeswarm3 | botv2 | claudeswarm3 | 182 | by elimination | 5/156/54/8 | 5/5/1/35 |
| trophy | botv2 | claudeswarm3 | claudeswarm3 | 106 | by elimination | 19/19/1/19 | 4/91/37/6 |
