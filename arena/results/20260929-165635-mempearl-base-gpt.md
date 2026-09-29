# Tournament 20260929-165635 mempearl-base-gpt

- status: done
- bots: botv3_base, gptbot
- maps: Colosseum, arena, autarky, big_empty, default, default_small, devil, dilemma, help, queen_of_spades, schooltime, stronghold, trauma, trophy
- repeats: 5
- matches: 140
- errors: 0
- wall time: 220.6s

## Leaderboard

win = 1, draw = 0.5. Points as A/B show colour dependence.

| # | bot | played | wins | draws | losses | points | win rate | 95% CI | pts as A | pts as B |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | gptbot | 140 | 83 | 0 | 57 | 83 | 59.3% | 51–67% | 43 | 40 |
| 2 | botv3_base | 140 | 57 | 0 | 83 | 57 | 40.7% | 33–49% | 30 | 27 |

## Head to head

row vs column: wins-draws-losses (points).

| bot \ vs | gptbot | botv3_base |
|---|---|---|
| gptbot | - | 83-0-57 (83) |
| botv3_base | 57-0-83 (57) | - |

## Per map

points / games played.

| map | gptbot | botv3_base |
|---|---|---|
| Colosseum | 10/10 | 0/10 |
| arena | 10/10 | 0/10 |
| autarky | 1/10 | 9/10 |
| big_empty | 1/10 | 9/10 |
| default | 10/10 | 0/10 |
| default_small | 10/10 | 0/10 |
| devil | 10/10 | 0/10 |
| dilemma | 4/10 | 6/10 |
| help | 0/10 | 10/10 |
| queen_of_spades | 10/10 | 0/10 |
| schooltime | 4/10 | 6/10 |
| stronghold | 1/10 | 9/10 |
| trauma | 2/10 | 8/10 |
| trophy | 10/10 | 0/10 |

## Deaths by reason

| bot | hit a wall | hit another dragon | hit itself | lost a head-to-head | no valid action | total |
|---|---|---|---|---|---|---|
| gptbot | 2011 | 11986 | 7364 | 1898 | 0 | 23259 |
| botv3_base | 4888 | 12473 | 309 | 3770 | 1569 | 23009 |

## Dragons

dragons fielded (split children included) and "hit itself" deaths per dragon.

| bot | dragons | hit itself | self-hits per dragon |
|---|---|---|---|
| gptbot | 26135 | 7364 | 0.282 |
| botv3_base | 23364 | 309 | 0.013 |

## Games

lengths at the end as longest/total/alive/peak (peak: the longest any dragon of that side was at any round).

| map | A | B | winner | rounds | reason | A lengths | B lengths |
|---|---|---|---|---|---|---|---|
| Colosseum | botv3_base | gptbot | gptbot | 34 | by elimination | 3/3/1/9 | 4/38/14/4 |
| Colosseum | gptbot | botv3_base | gptbot | 3 | by elimination | 2/4/2/4 | 0/0/0/4 |
| arena | botv3_base | gptbot | gptbot | 19 | by elimination | 11/11/1/11 | 3/12/5/5 |
| arena | gptbot | botv3_base | gptbot | 21 | by elimination | 3/12/5/4 | 12/12/1/12 |
| autarky | botv3_base | gptbot | botv3_base | 500 | on length | 40/80/2/42 | 27/145/11/27 |
| autarky | gptbot | botv3_base | botv3_base | 500 | on length | 16/130/17/21 | 62/81/3/62 |
| big_empty | botv3_base | gptbot | botv3_base | 500 | on length | 152/252/5/152 | 73/1221/63/118 |
| big_empty | gptbot | botv3_base | gptbot | 500 | on length | 121/1179/60/121 | 71/247/6/71 |
| default | botv3_base | gptbot | gptbot | 111 | by elimination | 16/16/1/16 | 5/43/14/11 |
| default | gptbot | botv3_base | gptbot | 206 | by elimination | 18/89/14/18 | 30/30/1/30 |
| default_small | botv3_base | gptbot | gptbot | 82 | by elimination | 0/0/0/8 | 7/58/17/8 |
| default_small | gptbot | botv3_base | gptbot | 64 | by elimination | 4/37/13/5 | 0/0/0/15 |
| devil | botv3_base | gptbot | gptbot | 321 | by elimination | 5/5/1/18 | 15/157/39/19 |
| devil | gptbot | botv3_base | gptbot | 70 | by elimination | 6/55/16/6 | 9/9/1/9 |
| dilemma | botv3_base | gptbot | gptbot | 478 | by elimination | 26/26/1/26 | 8/27/5/12 |
| dilemma | gptbot | botv3_base | gptbot | 500 | on length | 29/56/5/29 | 14/26/2/14 |
| help | botv3_base | gptbot | botv3_base | 500 | on length) (1m44s | 163/1199/19/237 | 62/1122/66/217 |
| help | gptbot | botv3_base | botv3_base | 500 | on length) (1m53s | 60/1085/64/193 | 206/1100/27/235 |
| queen_of_spades | botv3_base | gptbot | gptbot | 133 | by elimination | 23/23/1/23 | 5/15/4/6 |
| queen_of_spades | gptbot | botv3_base | gptbot | 315 | by elimination | 11/51/8/14 | 0/0/0/36 |
| schooltime | botv3_base | gptbot | botv3_base | 500 | on length | 111/233/5/111 | 8/193/50/21 |
| schooltime | gptbot | botv3_base | botv3_base | 500 | on length | 13/229/52/50 | 29/71/4/40 |
| stronghold | botv3_base | gptbot | gptbot | 384 | by elimination | 45/45/1/48 | 6/55/14/7 |
| stronghold | gptbot | botv3_base | botv3_base | 500 | on length | 18/68/15/19 | 59/71/2/61 |
| trauma | botv3_base | gptbot | botv3_base | 500 | on length | 27/27/1/27 | 5/22/7/8 |
| trauma | gptbot | botv3_base | botv3_base | 500 | on length | 18/31/3/18 | 25/25/1/25 |
| trophy | botv3_base | gptbot | gptbot | 75 | by elimination | 5/5/1/10 | 8/72/17/8 |
| trophy | gptbot | botv3_base | gptbot | 125 | by elimination | 23/110/15/23 | 6/6/1/21 |
| Colosseum | botv3_base | gptbot | gptbot | 28 | by elimination | 10/10/1/10 | 3/37/16/4 |
| Colosseum | gptbot | botv3_base | gptbot | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| arena | botv3_base | gptbot | gptbot | 21 | by elimination | 13/13/1/13 | 4/18/6/4 |
| arena | gptbot | botv3_base | gptbot | 22 | by elimination | 4/21/8/4 | 13/13/1/13 |
| autarky | botv3_base | gptbot | botv3_base | 500 | on length | 44/46/2/44 | 17/123/12/17 |
| autarky | gptbot | botv3_base | botv3_base | 500 | on length | 19/121/13/19 | 70/70/1/71 |
| big_empty | botv3_base | gptbot | botv3_base | 500 | on length | 141/499/17/143 | 69/957/65/79 |
| big_empty | gptbot | botv3_base | botv3_base | 500 | on length | 51/1020/63/113 | 133/475/13/134 |
| default | botv3_base | gptbot | gptbot | 351 | by elimination | 50/50/1/50 | 24/143/18/24 |
| default | gptbot | botv3_base | gptbot | 124 | by elimination | 5/40/13/8 | 10/10/1/15 |
| default_small | botv3_base | gptbot | gptbot | 36 | by elimination | 6/11/2/6 | 3/21/9/4 |
| default_small | gptbot | botv3_base | gptbot | 70 | by elimination | 6/42/13/6 | 9/9/1/15 |
| devil | botv3_base | gptbot | gptbot | 181 | by elimination | 6/6/1/20 | 15/70/17/15 |
| devil | gptbot | botv3_base | gptbot | 130 | by elimination | 11/93/20/11 | 0/0/0/11 |
| dilemma | botv3_base | gptbot | botv3_base | 500 | on length | 38/38/1/38 | 5/7/2/13 |
| dilemma | gptbot | botv3_base | botv3_base | 500 | on length | 18/47/6/18 | 28/54/3/28 |
| help | botv3_base | gptbot | botv3_base | 500 | on length) (1m52s | 188/1286/18/267 | 68/1237/67/193 |
| help | gptbot | botv3_base | botv3_base | 500 | on length) (2m00s | 72/1254/66/161 | 225/890/17/273 |
| queen_of_spades | botv3_base | gptbot | gptbot | 174 | by elimination | 0/0/0/20 | 9/71/17/12 |
| queen_of_spades | gptbot | botv3_base | gptbot | 248 | by elimination | 11/60/10/13 | 0/0/0/27 |
| schooltime | botv3_base | gptbot | gptbot | 80 | by elimination | 11/11/1/11 | 5/52/16/8 |
| schooltime | gptbot | botv3_base | gptbot | 289 | by elimination | 53/430/58/53 | 28/28/1/28 |
| stronghold | botv3_base | gptbot | botv3_base | 500 | on length | 130/130/1/130 | 9/46/11/12 |
| stronghold | gptbot | botv3_base | botv3_base | 500 | on length | 10/76/22/10 | 88/212/3/89 |
| trauma | botv3_base | gptbot | botv3_base | 500 | on length | 37/37/1/37 | 8/28/6/10 |
| trauma | gptbot | botv3_base | botv3_base | 500 | on length | 13/29/5/13 | 37/37/1/37 |
| trophy | botv3_base | gptbot | gptbot | 313 | by elimination | 10/10/1/15 | 20/229/27/21 |
| trophy | gptbot | botv3_base | gptbot | 61 | by elimination | 5/20/8/5 | 16/16/1/16 |
| Colosseum | botv3_base | gptbot | gptbot | 19 | by elimination | 8/8/1/8 | 3/9/3/4 |
| Colosseum | gptbot | botv3_base | gptbot | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| arena | botv3_base | gptbot | gptbot | 18 | by elimination | 10/10/1/10 | 4/13/4/4 |
| arena | gptbot | botv3_base | gptbot | 21 | by elimination | 4/32/11/4 | 14/14/1/14 |
| autarky | botv3_base | gptbot | botv3_base | 500 | on length | 47/47/1/49 | 22/127/12/22 |
| autarky | gptbot | botv3_base | botv3_base | 500 | on length | 18/127/15/18 | 56/56/1/57 |
| big_empty | botv3_base | gptbot | botv3_base | 500 | on length | 145/352/8/145 | 55/968/62/91 |
| big_empty | gptbot | botv3_base | botv3_base | 500 | on length | 59/1077/61/83 | 80/305/9/106 |
| default | botv3_base | gptbot | gptbot | 159 | by elimination | 19/19/1/20 | 5/39/11/8 |
| default | gptbot | botv3_base | gptbot | 193 | by elimination | 20/69/11/20 | 18/18/1/18 |
| default_small | botv3_base | gptbot | gptbot | 53 | by elimination | 11/17/2/11 | 5/26/9/5 |
| default_small | gptbot | botv3_base | gptbot | 70 | by elimination | 4/36/12/5 | 11/11/1/11 |
| devil | botv3_base | gptbot | gptbot | 283 | by elimination | 0/0/0/33 | 12/166/42/17 |
| devil | gptbot | botv3_base | gptbot | 101 | by elimination | 9/69/17/9 | 12/12/1/13 |
| dilemma | botv3_base | gptbot | botv3_base | 500 | on length | 21/56/4/21 | 21/43/5/21 |
| dilemma | gptbot | botv3_base | gptbot | 500 | on length | 26/52/4/26 | 25/27/2/27 |
| help | botv3_base | gptbot | botv3_base | 500 | on length) (1m43s | 310/1165/19/310 | 55/953/65/210 |
| help | gptbot | botv3_base | botv3_base | 500 | on length) (1m48s | 60/1400/67/194 | 172/998/13/288 |
| queen_of_spades | botv3_base | gptbot | gptbot | 499 | by elimination | 3/3/1/18 | 15/91/18/15 |
| queen_of_spades | gptbot | botv3_base | gptbot | 182 | by elimination | 13/38/8/13 | 0/0/0/27 |
| schooltime | botv3_base | gptbot | gptbot | 59 | by elimination | 8/8/1/8 | 4/23/9/4 |
| schooltime | gptbot | botv3_base | botv3_base | 500 | on length | 12/199/43/45 | 119/165/2/119 |
| stronghold | botv3_base | gptbot | botv3_base | 500 | on length | 113/158/2/113 | 5/50/15/11 |
| stronghold | gptbot | botv3_base | botv3_base | 500 | on length | 11/74/18/12 | 67/78/2/69 |
| trauma | botv3_base | gptbot | botv3_base | 500 | on length | 36/57/3/36 | 7/30/6/8 |
| trauma | gptbot | botv3_base | gptbot | 206 | by elimination | 5/10/3/5 | 14/22/2/16 |
| trophy | botv3_base | gptbot | gptbot | 43 | by elimination | 4/4/1/14 | 2/6/3/4 |
| trophy | gptbot | botv3_base | gptbot | 78 | by elimination | 7/63/16/7 | 0/0/0/14 |
| Colosseum | botv3_base | gptbot | gptbot | 59 | by elimination | 3/3/1/12 | 11/68/17/11 |
| Colosseum | gptbot | botv3_base | gptbot | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| arena | botv3_base | gptbot | gptbot | 22 | by elimination | 13/13/1/13 | 4/32/12/4 |
| arena | gptbot | botv3_base | gptbot | 15 | by elimination | 4/13/5/4 | 7/7/1/7 |
| autarky | botv3_base | gptbot | botv3_base | 500 | on length | 54/54/1/54 | 20/129/12/23 |
| autarky | gptbot | botv3_base | gptbot | 495 | by elimination | 18/133/19/18 | 56/56/1/56 |
| big_empty | botv3_base | gptbot | botv3_base | 500 | on length | 145/360/7/145 | 94/1018/60/94 |
| big_empty | gptbot | botv3_base | botv3_base | 500 | on length | 72/988/64/73 | 140/505/11/140 |
| default | botv3_base | gptbot | gptbot | 139 | by elimination | 16/16/1/16 | 8/64/15/10 |
| default | gptbot | botv3_base | gptbot | 205 | by elimination | 12/71/11/12 | 32/32/1/32 |
| default_small | botv3_base | gptbot | gptbot | 110 | by elimination | 2/2/1/22 | 7/57/15/7 |
| default_small | gptbot | botv3_base | gptbot | 113 | by elimination | 14/63/15/14 | 0/0/0/15 |
| devil | botv3_base | gptbot | gptbot | 166 | by elimination | 0/0/0/25 | 12/74/14/18 |
| devil | gptbot | botv3_base | gptbot | 171 | by elimination | 9/105/26/12 | 0/0/0/15 |
| dilemma | botv3_base | gptbot | botv3_base | 500 | on length | 23/49/3/25 | 13/39/4/13 |
| dilemma | gptbot | botv3_base | gptbot | 478 | by elimination | 12/30/4/13 | 0/0/0/27 |
| help | botv3_base | gptbot | botv3_base | 500 | on length) (1m32s | 181/937/12/181 | 52/1144/67/209 |
| help | gptbot | botv3_base | botv3_base | 500 | on length) (1m33s | 50/1031/62/168 | 162/1192/24/179 |
| queen_of_spades | botv3_base | gptbot | gptbot | 130 | by elimination | 22/22/1/22 | 6/48/13/13 |
| queen_of_spades | gptbot | botv3_base | gptbot | 376 | by elimination | 14/94/21/14 | 0/0/0/20 |
| schooltime | botv3_base | gptbot | gptbot | 134 | by elimination | 0/0/0/32 | 17/146/19/17 |
| schooltime | gptbot | botv3_base | botv3_base | 500 | on length | 11/210/47/55 | 108/162/4/108 |
| stronghold | botv3_base | gptbot | botv3_base | 500 | on length | 82/82/1/84 | 8/49/14/11 |
| stronghold | gptbot | botv3_base | botv3_base | 500 | on length | 7/51/16/12 | 90/252/3/90 |
| trauma | botv3_base | gptbot | botv3_base | 500 | on length | 26/43/2/26 | 9/29/8/9 |
| trauma | gptbot | botv3_base | botv3_base | 500 | on length | 14/26/3/14 | 21/37/2/23 |
| trophy | botv3_base | gptbot | gptbot | 90 | by elimination | 22/22/1/22 | 11/68/16/11 |
| trophy | gptbot | botv3_base | gptbot | 72 | by elimination | 4/13/5/5 | 14/14/1/19 |
| Colosseum | botv3_base | gptbot | gptbot | 42 | by elimination | 13/13/1/13 | 4/28/11/4 |
| Colosseum | gptbot | botv3_base | gptbot | 21 | by elimination | 4/24/9/4 | 12/12/1/12 |
| arena | botv3_base | gptbot | gptbot | 13 | by elimination | 5/5/1/5 | 4/7/2/4 |
| arena | gptbot | botv3_base | gptbot | 15 | by elimination | 3/10/4/4 | 8/8/1/8 |
| autarky | botv3_base | gptbot | botv3_base | 500 | on length | 63/82/3/63 | 10/118/31/21 |
| autarky | gptbot | botv3_base | botv3_base | 500 | on length | 24/132/12/24 | 76/76/1/76 |
| big_empty | botv3_base | gptbot | botv3_base | 500 | on length | 132/443/13/136 | 50/1111/64/96 |
| big_empty | gptbot | botv3_base | botv3_base | 500 | on length | 53/1190/64/87 | 87/276/9/87 |
| default | botv3_base | gptbot | gptbot | 108 | by elimination | 0/0/0/13 | 7/60/16/7 |
| default | gptbot | botv3_base | gptbot | 156 | by elimination | 13/80/14/13 | 18/18/1/18 |
| default_small | botv3_base | gptbot | gptbot | 69 | by elimination | 0/0/0/11 | 7/53/16/7 |
| default_small | gptbot | botv3_base | gptbot | 27 | by elimination | 2/6/3/4 | 5/5/1/5 |
| devil | botv3_base | gptbot | gptbot | 471 | by elimination | 3/3/1/30 | 10/205/52/28 |
| devil | gptbot | botv3_base | gptbot | 171 | by elimination | 11/121/24/16 | 4/4/1/16 |
| dilemma | botv3_base | gptbot | botv3_base | 500 | on length | 47/47/1/47 | 5/8/2/12 |
| dilemma | gptbot | botv3_base | botv3_base | 500 | on length | 5/9/2/13 | 33/33/1/33 |
| help | botv3_base | gptbot | botv3_base | 500 | on length) (1m14s | 130/1527/30/352 | 75/1118/67/176 |
| help | gptbot | botv3_base | botv3_base | 500 | on length) (1m15s | 66/1153/66/141 | 189/1264/17/198 |
| queen_of_spades | botv3_base | gptbot | gptbot | 336 | by elimination | 57/57/1/57 | 7/41/9/12 |
| queen_of_spades | gptbot | botv3_base | gptbot | 369 | by elimination | 11/73/15/14 | 0/0/0/24 |
| schooltime | botv3_base | gptbot | botv3_base | 500 | on length | 90/138/2/90 | 19/297/58/31 |
| schooltime | gptbot | botv3_base | botv3_base | 500 | on length | 9/198/51/38 | 104/205/5/104 |
| stronghold | botv3_base | gptbot | botv3_base | 500 | on length | 75/75/1/77 | 10/57/17/20 |
| stronghold | gptbot | botv3_base | botv3_base | 500 | on length | 6/44/15/11 | 132/166/3/134 |
| trauma | botv3_base | gptbot | botv3_base | 500 | on length | 22/22/1/24 | 13/47/8/13 |
| trauma | gptbot | botv3_base | gptbot | 405 | by elimination | 14/20/3/14 | 0/0/0/32 |
| trophy | botv3_base | gptbot | gptbot | 166 | by elimination | 2/2/1/14 | 19/129/25/19 |
| trophy | gptbot | botv3_base | gptbot | 63 | by elimination | 4/16/5/5 | 11/11/1/18 |
