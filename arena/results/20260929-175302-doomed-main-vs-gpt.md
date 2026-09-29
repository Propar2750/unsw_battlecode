# Tournament 20260929-175302 doomed-main-vs-gpt

- status: done
- bots: botv3_main, gptbot
- maps: Colosseum, arena, autarky, big_empty, default, default_small, devil, dilemma, help, queen_of_spades, schooltime, stronghold, trauma, trophy
- repeats: 5
- matches: 140
- errors: 0
- wall time: 217.0s

## Leaderboard

win = 1, draw = 0.5. Points as A/B show colour dependence.

| # | bot | played | wins | draws | losses | points | win rate | 95% CI | pts as A | pts as B |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | gptbot | 140 | 84 | 0 | 56 | 84 | 60.0% | 52–68% | 44 | 40 |
| 2 | botv3_main | 140 | 56 | 0 | 84 | 56 | 40.0% | 32–48% | 30 | 26 |

## Head to head

row vs column: wins-draws-losses (points).

| bot \ vs | gptbot | botv3_main |
|---|---|---|
| gptbot | - | 84-0-56 (84) |
| botv3_main | 56-0-84 (56) | - |

## Per map

points / games played.

| map | gptbot | botv3_main |
|---|---|---|
| Colosseum | 10/10 | 0/10 |
| arena | 10/10 | 0/10 |
| autarky | 1/10 | 9/10 |
| big_empty | 3/10 | 7/10 |
| default | 10/10 | 0/10 |
| default_small | 10/10 | 0/10 |
| devil | 9/10 | 1/10 |
| dilemma | 1/10 | 9/10 |
| help | 0/10 | 10/10 |
| queen_of_spades | 8/10 | 2/10 |
| schooltime | 10/10 | 0/10 |
| stronghold | 0/10 | 10/10 |
| trauma | 2/10 | 8/10 |
| trophy | 10/10 | 0/10 |

## Deaths by reason

| bot | hit a wall | hit another dragon | hit itself | lost a head-to-head | no valid action | total |
|---|---|---|---|---|---|---|
| gptbot | 1090 | 11669 | 7214 | 2124 | 0 | 22097 |
| botv3_main | 0 | 183 | 13 | 2032 | 20517 | 22745 |

## Dragons

dragons fielded (split children included) and "hit itself" deaths per dragon.

| bot | dragons | hit itself | self-hits per dragon |
|---|---|---|---|
| gptbot | 24823 | 7214 | 0.291 |
| botv3_main | 23047 | 13 | 0.001 |

## Games

lengths at the end as longest/total/alive/peak (peak: the longest any dragon of that side was at any round).

| map | A | B | winner | rounds | reason | A lengths | B lengths |
|---|---|---|---|---|---|---|---|
| Colosseum | botv3_main | gptbot | gptbot | 14 | by elimination | 6/6/1/6 | 4/12/5/4 |
| Colosseum | gptbot | botv3_main | gptbot | 47 | by elimination | 5/54/17/5 | 13/13/1/13 |
| arena | botv3_main | gptbot | gptbot | 17 | by elimination | 9/9/1/9 | 3/8/3/4 |
| arena | gptbot | botv3_main | gptbot | 15 | by elimination | 3/11/4/4 | 0/0/0/6 |
| autarky | botv3_main | gptbot | botv3_main | 500 | on length | 73/92/3/73 | 29/96/11/34 |
| autarky | gptbot | botv3_main | botv3_main | 500 | on length | 21/141/18/26 | 64/83/3/64 |
| big_empty | botv3_main | gptbot | gptbot | 500 | on length | 26/26/1/143 | 63/1250/63/115 |
| big_empty | gptbot | botv3_main | botv3_main | 500 | on length | 59/1232/63/79 | 146/146/1/146 |
| default | botv3_main | gptbot | gptbot | 106 | by elimination | 10/10/1/13 | 6/52/15/6 |
| default | gptbot | botv3_main | gptbot | 324 | by elimination | 24/161/17/24 | 0/0/0/34 |
| default_small | botv3_main | gptbot | gptbot | 43 | by elimination | 5/5/1/7 | 3/14/6/5 |
| default_small | gptbot | botv3_main | gptbot | 38 | by elimination | 3/11/5/4 | 9/9/1/9 |
| devil | botv3_main | gptbot | gptbot | 68 | by elimination | 11/11/1/11 | 5/21/7/5 |
| devil | gptbot | botv3_main | gptbot | 179 | by elimination | 12/121/24/15 | 0/0/0/14 |
| dilemma | botv3_main | gptbot | botv3_main | 500 | on length | 34/34/1/34 | 4/8/2/13 |
| dilemma | gptbot | botv3_main | botv3_main | 500 | on length | 20/50/4/20 | 23/23/1/23 |
| help | botv3_main | gptbot | botv3_main | 500 | on length) (1m45s | 117/1017/22/295 | 71/1299/64/228 |
| help | gptbot | botv3_main | botv3_main | 500 | on length) (1m53s | 100/1434/66/321 | 167/848/8/183 |
| queen_of_spades | botv3_main | gptbot | botv3_main | 500 | on length | 29/56/3/30 | 17/71/10/17 |
| queen_of_spades | gptbot | botv3_main | gptbot | 390 | by elimination | 14/80/12/18 | 12/12/1/38 |
| schooltime | botv3_main | gptbot | gptbot | 70 | by elimination | 4/4/1/10 | 10/37/10/10 |
| schooltime | gptbot | botv3_main | gptbot | 323 | by elimination | 29/297/58/49 | 69/69/1/69 |
| stronghold | botv3_main | gptbot | botv3_main | 500 | on length | 109/109/1/109 | 7/51/14/10 |
| stronghold | gptbot | botv3_main | botv3_main | 500 | on length | 10/67/15/13 | 77/99/3/77 |
| trauma | botv3_main | gptbot | botv3_main | 500 | on length | 9/9/1/14 | 8/37/6/8 |
| trauma | gptbot | botv3_main | botv3_main | 500 | on length | 14/25/4/14 | 20/35/2/22 |
| trophy | botv3_main | gptbot | gptbot | 60 | by elimination | 10/10/1/10 | 5/36/14/5 |
| trophy | gptbot | botv3_main | gptbot | 96 | by elimination | 7/62/15/7 | 8/8/1/24 |
| Colosseum | botv3_main | gptbot | gptbot | 16 | by elimination | 6/6/1/6 | 3/8/3/4 |
| Colosseum | gptbot | botv3_main | gptbot | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| arena | botv3_main | gptbot | gptbot | 18 | by elimination | 10/10/1/10 | 4/12/4/4 |
| arena | gptbot | botv3_main | gptbot | 14 | by elimination | 3/6/2/4 | 0/0/0/6 |
| autarky | botv3_main | gptbot | botv3_main | 500 | on length | 43/76/3/43 | 14/121/13/17 |
| autarky | gptbot | botv3_main | gptbot | 499 | by elimination | 18/147/18/18 | 62/62/1/62 |
| big_empty | botv3_main | gptbot | botv3_main | 500 | on length | 138/288/5/146 | 57/1107/63/99 |
| big_empty | gptbot | botv3_main | gptbot | 49 | by elimination | 7/62/16/7 | 11/11/1/11 |
| default | botv3_main | gptbot | gptbot | 224 | by elimination | 19/19/1/19 | 12/74/12/12 |
| default | gptbot | botv3_main | gptbot | 204 | by elimination | 13/97/13/18 | 0/0/0/27 |
| default_small | botv3_main | gptbot | gptbot | 120 | by elimination | 6/6/1/12 | 7/75/17/8 |
| default_small | gptbot | botv3_main | gptbot | 47 | by elimination | 3/17/7/4 | 9/9/1/10 |
| devil | botv3_main | gptbot | gptbot | 236 | by elimination | 0/0/0/30 | 11/117/23/22 |
| devil | gptbot | botv3_main | gptbot | 332 | by elimination | 13/175/35/21 | 3/3/1/25 |
| dilemma | botv3_main | gptbot | botv3_main | 500 | on length | 27/27/1/27 | 16/45/8/19 |
| dilemma | gptbot | botv3_main | botv3_main | 500 | on length | 4/7/2/13 | 49/49/1/49 |
| help | botv3_main | gptbot | botv3_main | 500 | on length) (1m47s | 130/687/11/399 | 82/1762/69/423 |
| help | gptbot | botv3_main | botv3_main | 500 | on length) (1m44s | 75/1193/67/134 | 163/1281/30/189 |
| queen_of_spades | botv3_main | gptbot | gptbot | 422 | by elimination | 3/3/1/20 | 11/86/17/16 |
| queen_of_spades | gptbot | botv3_main | gptbot | 374 | by elimination | 14/69/13/15 | 6/6/1/20 |
| schooltime | botv3_main | gptbot | gptbot | 228 | by elimination | 44/44/1/44 | 55/308/30/55 |
| schooltime | gptbot | botv3_main | gptbot | 200 | by elimination | 17/223/25/23 | 41/41/1/41 |
| stronghold | botv3_main | gptbot | botv3_main | 500 | on length | 79/79/1/79 | 5/54/14/12 |
| stronghold | gptbot | botv3_main | botv3_main | 500 | on length | 8/68/20/14 | 100/100/1/100 |
| trauma | botv3_main | gptbot | botv3_main | 500 | on length | 18/34/2/18 | 13/27/3/13 |
| trauma | gptbot | botv3_main | gptbot | 500 | on length | 10/27/4/10 | 10/17/2/20 |
| trophy | botv3_main | gptbot | gptbot | 137 | by elimination | 33/33/1/33 | 16/76/15/16 |
| trophy | gptbot | botv3_main | gptbot | 357 | by elimination | 26/259/40/30 | 3/3/1/20 |
| Colosseum | botv3_main | gptbot | gptbot | 20 | by elimination | 8/8/1/8 | 4/14/5/4 |
| Colosseum | gptbot | botv3_main | gptbot | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| arena | botv3_main | gptbot | gptbot | 17 | by elimination | 10/10/1/10 | 2/6/3/4 |
| arena | gptbot | botv3_main | gptbot | 21 | by elimination | 4/16/6/4 | 12/12/1/12 |
| autarky | botv3_main | gptbot | botv3_main | 500 | on length | 62/81/3/62 | 15/104/14/15 |
| autarky | gptbot | botv3_main | botv3_main | 500 | on length | 16/112/14/26 | 78/97/3/78 |
| big_empty | botv3_main | gptbot | gptbot | 76 | by elimination | 19/19/1/19 | 16/114/16/16 |
| big_empty | gptbot | botv3_main | botv3_main | 500 | on length | 73/945/62/73 | 135/425/11/137 |
| default | botv3_main | gptbot | gptbot | 135 | by elimination | 0/0/0/16 | 6/52/15/6 |
| default | gptbot | botv3_main | gptbot | 201 | by elimination | 19/94/17/19 | 15/15/1/15 |
| default_small | botv3_main | gptbot | gptbot | 39 | by elimination | 11/11/1/11 | 4/23/9/4 |
| default_small | gptbot | botv3_main | gptbot | 115 | by elimination | 10/67/16/16 | 0/0/0/15 |
| devil | botv3_main | gptbot | botv3_main | 500 | on length | 25/25/1/27 | 19/136/33/21 |
| devil | gptbot | botv3_main | gptbot | 388 | by elimination | 10/152/38/14 | 0/0/0/11 |
| dilemma | botv3_main | gptbot | botv3_main | 500 | on length | 23/49/3/23 | 17/50/4/17 |
| dilemma | gptbot | botv3_main | botv3_main | 500 | on length | 15/29/3/15 | 30/45/2/32 |
| help | botv3_main | gptbot | botv3_main | 500 | on length) (1m49s | 225/1133/16/228 | 67/1209/66/141 |
| help | gptbot | botv3_main | botv3_main | 500 | on length) (1m53s | 69/1090/65/144 | 345/1351/22/348 |
| queen_of_spades | botv3_main | gptbot | gptbot | 185 | by elimination | 6/6/1/35 | 5/29/8/7 |
| queen_of_spades | gptbot | botv3_main | gptbot | 96 | by elimination | 3/16/6/7 | 15/15/1/16 |
| schooltime | botv3_main | gptbot | gptbot | 124 | by elimination | 16/16/1/16 | 15/115/16/15 |
| schooltime | gptbot | botv3_main | gptbot | 128 | by elimination | 15/88/15/15 | 18/18/1/27 |
| stronghold | botv3_main | gptbot | botv3_main | 500 | on length | 71/71/1/73 | 12/77/13/12 |
| stronghold | gptbot | botv3_main | botv3_main | 500 | on length | 8/73/19/12 | 67/91/2/67 |
| trauma | botv3_main | gptbot | botv3_main | 500 | on length | 8/8/1/17 | 7/25/6/7 |
| trauma | gptbot | botv3_main | gptbot | 500 | on length | 16/31/2/16 | 16/30/2/16 |
| trophy | botv3_main | gptbot | gptbot | 98 | by elimination | 29/29/1/29 | 11/81/15/11 |
| trophy | gptbot | botv3_main | gptbot | 113 | by elimination | 14/99/17/14 | 15/15/1/15 |
| Colosseum | botv3_main | gptbot | gptbot | 58 | by elimination | 15/15/1/15 | 8/67/17/8 |
| Colosseum | gptbot | botv3_main | gptbot | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| arena | botv3_main | gptbot | gptbot | 24 | by elimination | 17/17/1/17 | 4/32/12/5 |
| arena | gptbot | botv3_main | gptbot | 18 | by elimination | 3/9/3/4 | 0/0/0/6 |
| autarky | botv3_main | gptbot | botv3_main | 500 | on length | 61/80/3/61 | 14/103/14/16 |
| autarky | gptbot | botv3_main | botv3_main | 500 | on length | 19/124/14/20 | 70/89/3/70 |
| big_empty | botv3_main | gptbot | botv3_main | 500 | on length | 162/540/16/162 | 60/932/59/70 |
| big_empty | gptbot | botv3_main | botv3_main | 500 | on length | 46/1077/64/123 | 61/257/8/96 |
| default | botv3_main | gptbot | gptbot | 244 | by elimination | 0/0/0/39 | 17/93/16/25 |
| default | gptbot | botv3_main | gptbot | 173 | by elimination | 9/56/12/10 | 4/4/1/35 |
| default_small | botv3_main | gptbot | gptbot | 42 | by elimination | 11/11/1/11 | 4/19/7/4 |
| default_small | gptbot | botv3_main | gptbot | 108 | by elimination | 7/43/14/7 | 10/10/1/28 |
| devil | botv3_main | gptbot | gptbot | 385 | by elimination | 0/0/0/23 | 10/184/51/15 |
| devil | gptbot | botv3_main | gptbot | 210 | by elimination | 11/118/28/13 | 0/0/0/19 |
| dilemma | botv3_main | gptbot | botv3_main | 500 | on length | 22/48/3/22 | 12/30/4/12 |
| dilemma | gptbot | botv3_main | botv3_main | 500 | on length | 5/9/2/13 | 36/50/2/36 |
| help | botv3_main | gptbot | botv3_main | 500 | on length) (1m46s | 176/1220/24/202 | 69/1287/65/200 |
| help | gptbot | botv3_main | botv3_main | 500 | on length) (1m38s | 58/1158/69/137 | 126/1026/18/198 |
| queen_of_spades | botv3_main | gptbot | gptbot | 151 | by elimination | 22/42/2/22 | 5/30/8/6 |
| queen_of_spades | gptbot | botv3_main | botv3_main | 500 | on length | 17/89/16/17 | 18/18/1/46 |
| schooltime | botv3_main | gptbot | gptbot | 159 | by elimination | 15/15/1/15 | 29/192/22/29 |
| schooltime | gptbot | botv3_main | gptbot | 231 | by elimination | 54/332/41/54 | 30/30/1/31 |
| stronghold | botv3_main | gptbot | botv3_main | 500 | on length | 104/104/1/104 | 7/64/17/10 |
| stronghold | gptbot | botv3_main | botv3_main | 500 | on length | 9/72/18/12 | 92/129/3/94 |
| trauma | botv3_main | gptbot | botv3_main | 500 | on length | 39/39/1/41 | 9/26/5/10 |
| trauma | gptbot | botv3_main | botv3_main | 500 | on length | 8/21/4/8 | 26/26/1/27 |
| trophy | botv3_main | gptbot | gptbot | 81 | by elimination | 10/10/1/24 | 5/39/12/6 |
| trophy | gptbot | botv3_main | gptbot | 39 | by elimination | 4/20/8/4 | 10/10/1/10 |
| Colosseum | botv3_main | gptbot | gptbot | 33 | by elimination | 9/9/1/9 | 4/41/16/4 |
| Colosseum | gptbot | botv3_main | gptbot | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| arena | botv3_main | gptbot | gptbot | 13 | by elimination | 7/7/1/7 | 3/8/3/4 |
| arena | gptbot | botv3_main | gptbot | 17 | by elimination | 3/8/3/4 | 10/10/1/10 |
| autarky | botv3_main | gptbot | botv3_main | 500 | on length | 60/79/3/60 | 13/90/17/20 |
| autarky | gptbot | botv3_main | botv3_main | 500 | on length | 12/119/24/16 | 71/90/3/71 |
| big_empty | botv3_main | gptbot | botv3_main | 500 | on length | 131/488/14/132 | 61/947/59/80 |
| big_empty | gptbot | botv3_main | botv3_main | 500 | on length | 42/1082/60/74 | 134/338/6/134 |
| default | botv3_main | gptbot | gptbot | 175 | by elimination | 25/25/1/25 | 11/66/12/11 |
| default | gptbot | botv3_main | gptbot | 472 | by elimination | 15/229/50/21 | 20/20/1/26 |
| default_small | botv3_main | gptbot | gptbot | 45 | by elimination | 9/9/1/11 | 3/19/8/4 |
| default_small | gptbot | botv3_main | gptbot | 49 | by elimination | 3/23/10/4 | 8/8/1/8 |
| devil | botv3_main | gptbot | gptbot | 126 | by elimination | 6/6/1/11 | 7/68/16/9 |
| devil | gptbot | botv3_main | gptbot | 357 | by elimination | 11/205/52/31 | 3/3/1/24 |
| dilemma | botv3_main | gptbot | botv3_main | 500 | on length | 25/51/3/25 | 4/4/1/13 |
| dilemma | gptbot | botv3_main | gptbot | 500 | on length | 29/61/3/29 | 16/16/1/20 |
| help | botv3_main | gptbot | botv3_main | 500 | on length) (1m20s | 242/1478/16/242 | 60/1217/68/150 |
| help | gptbot | botv3_main | botv3_main | 500 | on length) (1m14s | 69/1187/60/223 | 225/880/11/329 |
| queen_of_spades | botv3_main | gptbot | gptbot | 429 | by elimination | 3/3/1/40 | 18/104/18/18 |
| queen_of_spades | gptbot | botv3_main | gptbot | 324 | by elimination | 8/69/13/15 | 0/0/0/22 |
| schooltime | botv3_main | gptbot | gptbot | 134 | by elimination | 0/0/0/26 | 26/112/15/26 |
| schooltime | gptbot | botv3_main | gptbot | 500 | on length | 21/396/59/48 | 8/8/1/55 |
| stronghold | botv3_main | gptbot | botv3_main | 500 | on length | 116/116/1/116 | 6/59/16/13 |
| stronghold | gptbot | botv3_main | botv3_main | 500 | on length | 9/66/14/12 | 103/148/2/105 |
| trauma | botv3_main | gptbot | botv3_main | 500 | on length | 17/34/2/17 | 5/19/6/8 |
| trauma | gptbot | botv3_main | botv3_main | 500 | on length | 12/33/3/12 | 18/30/2/21 |
| trophy | botv3_main | gptbot | gptbot | 104 | by elimination | 17/17/1/17 | 14/88/16/14 |
| trophy | gptbot | botv3_main | gptbot | 93 | by elimination | 6/69/16/6 | 23/23/1/23 |
