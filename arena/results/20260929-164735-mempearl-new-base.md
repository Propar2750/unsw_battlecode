# Tournament 20260929-164735 mempearl-new-base

- status: done
- bots: botv3_new, botv3_base
- maps: Colosseum, arena, autarky, big_empty, default, default_small, devil, dilemma, help, queen_of_spades, schooltime, stronghold, trauma, trophy
- repeats: 7
- matches: 196
- errors: 0
- wall time: 181.2s

## Leaderboard

win = 1, draw = 0.5. Points as A/B show colour dependence.

| # | bot | played | wins | draws | losses | points | win rate | 95% CI | pts as A | pts as B |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | botv3_new | 196 | 100 | 1 | 95 | 100.5 | 51.0% | 44–58% | 50.5 | 50 |
| 2 | botv3_base | 196 | 95 | 1 | 100 | 95.5 | 48.5% | 42–55% | 48 | 47.5 |

## Head to head

row vs column: wins-draws-losses (points).

| bot \ vs | botv3_new | botv3_base |
|---|---|---|
| botv3_new | - | 100-1-95 (100.5) |
| botv3_base | 95-1-100 (95.5) | - |

## Per map

points / games played.

| map | botv3_new | botv3_base |
|---|---|---|
| Colosseum | 8.5/14 | 5.5/14 |
| arena | 8/14 | 6/14 |
| autarky | 7/14 | 7/14 |
| big_empty | 7/14 | 7/14 |
| default | 7/14 | 7/14 |
| default_small | 7/14 | 7/14 |
| devil | 7/14 | 7/14 |
| dilemma | 7/14 | 7/14 |
| help | 10/14 | 4/14 |
| queen_of_spades | 6/14 | 8/14 |
| schooltime | 8/14 | 6/14 |
| stronghold | 9/14 | 5/14 |
| trauma | 1/14 | 13/14 |
| trophy | 8/14 | 6/14 |

## Deaths by reason

| bot | hit a wall | hit another dragon | hit itself | lost a head-to-head | no valid action | total |
|---|---|---|---|---|---|---|
| botv3_new | 8029 | 8634 | 18 | 3672 | 1831 | 22184 |
| botv3_base | 7745 | 9231 | 9 | 3814 | 1625 | 22424 |

## Dragons

dragons fielded (split children included) and "hit itself" deaths per dragon.

| bot | dragons | hit itself | self-hits per dragon |
|---|---|---|---|
| botv3_new | 22597 | 18 | 0.001 |
| botv3_base | 22780 | 9 | 0.000 |

## Games

lengths at the end as longest/total/alive/peak (peak: the longest any dragon of that side was at any round).

| map | A | B | winner | rounds | reason | A lengths | B lengths |
|---|---|---|---|---|---|---|---|
| Colosseum | botv3_new | botv3_base | botv3_base | 261 | by elimination | 111/111/1/114 | 67/85/3/73 |
| Colosseum | botv3_base | botv3_new | botv3_new | 89 | by elimination | 36/36/1/36 | 48/48/1/48 |
| arena | botv3_new | botv3_base | botv3_base | 457 | by elimination | 31/31/1/31 | 38/38/1/38 |
| arena | botv3_base | botv3_new | botv3_base | 429 | by elimination | 14/36/4/48 | 3/3/1/45 |
| autarky | botv3_new | botv3_base | botv3_base | 500 | on length | 69/69/1/69 | 73/73/1/73 |
| autarky | botv3_base | botv3_new | botv3_new | 500 | on length | 63/82/3/63 | 70/103/2/70 |
| big_empty | botv3_new | botv3_base | botv3_new | 500 | on length | 276/547/2/276 | 234/388/2/234 |
| big_empty | botv3_base | botv3_new | botv3_new | 500 | on length | 244/244/1/244 | 274/885/4/274 |
| default | botv3_new | botv3_base | botv3_new | 203 | by elimination | 36/107/5/36 | 6/6/1/14 |
| default | botv3_base | botv3_new | botv3_base | 500 | on length | 89/89/1/89 | 49/49/1/56 |
| default_small | botv3_new | botv3_base | botv3_base | 500 | on length | 27/27/1/27 | 40/40/1/40 |
| default_small | botv3_base | botv3_new | botv3_base | 481 | by elimination | 30/53/2/31 | 24/24/1/32 |
| devil | botv3_new | botv3_base | botv3_base | 500 | on length | 50/50/1/50 | 53/118/4/57 |
| devil | botv3_base | botv3_new | botv3_base | 452 | by elimination | 34/59/2/34 | 29/29/1/31 |
| dilemma | botv3_new | botv3_base | botv3_new | 465 | by elimination | 22/32/2/22 | 16/16/1/16 |
| dilemma | botv3_base | botv3_new | botv3_base | 500 | on length | 34/34/1/35 | 30/30/1/30 |
| help | botv3_new | botv3_base | botv3_new | 500 | on length | 474/1283/6/474 | 232/598/3/367 |
| help | botv3_base | botv3_new | botv3_base | 500 | on length | 494/1584/6/494 | 461/1103/5/461 |
| queen_of_spades | botv3_new | botv3_base | botv3_base | 500 | on length | 6/6/1/29 | 65/156/3/65 |
| queen_of_spades | botv3_base | botv3_new | botv3_base | 72 | by elimination | 19/34/2/19 | 5/5/1/8 |
| schooltime | botv3_new | botv3_base | botv3_base | 500 | on length | 89/138/2/89 | 107/180/2/107 |
| schooltime | botv3_base | botv3_new | botv3_new | 500 | on length | 120/120/1/120 | 139/325/4/139 |
| stronghold | botv3_new | botv3_base | botv3_new | 500 | on length | 117/147/2/121 | 94/94/1/94 |
| stronghold | botv3_base | botv3_new | botv3_base | 500 | on length | 113/173/2/113 | 93/93/1/93 |
| trauma | botv3_new | botv3_base | botv3_base | 500 | on length | 26/43/2/26 | 36/36/1/36 |
| trauma | botv3_base | botv3_new | botv3_base | 500 | on length | 38/70/2/40 | 31/31/1/33 |
| trophy | botv3_new | botv3_base | botv3_base | 465 | by elimination | 62/62/1/62 | 103/119/2/103 |
| trophy | botv3_base | botv3_new | botv3_base | 500 | on length | 59/106/2/59 | 44/44/1/44 |
| Colosseum | botv3_new | botv3_base | botv3_base | 155 | by elimination | 55/55/1/55 | 98/98/1/99 |
| Colosseum | botv3_base | botv3_new | botv3_new | 122 | by elimination | 74/74/1/74 | 64/64/1/64 |
| arena | botv3_new | botv3_base | botv3_new | 461 | by elimination | 41/41/1/41 | 14/14/1/35 |
| arena | botv3_base | botv3_new | botv3_new | 430 | by elimination | 7/9/2/52 | 11/36/4/30 |
| autarky | botv3_new | botv3_base | botv3_base | 500 | on length | 65/96/2/65 | 73/73/1/73 |
| autarky | botv3_base | botv3_new | botv3_base | 500 | on length | 67/106/3/69 | 62/81/3/62 |
| big_empty | botv3_new | botv3_base | botv3_base | 500 | on length | 285/471/2/285 | 301/508/2/301 |
| big_empty | botv3_base | botv3_new | botv3_new | 500 | on length | 208/208/1/237 | 263/902/5/263 |
| default | botv3_new | botv3_base | botv3_base | 499 | by elimination | 78/78/1/78 | 97/136/2/97 |
| default | botv3_base | botv3_new | botv3_base | 500 | on length | 112/112/1/112 | 82/82/1/82 |
| default_small | botv3_new | botv3_base | botv3_new | 500 | on length | 37/37/1/37 | 33/62/2/42 |
| default_small | botv3_base | botv3_new | botv3_base | 486 | by elimination | 37/37/1/37 | 34/34/1/34 |
| devil | botv3_new | botv3_base | botv3_base | 500 | on length | 48/48/1/53 | 57/145/4/57 |
| devil | botv3_base | botv3_new | botv3_new | 500 | on length | 36/61/2/36 | 42/42/1/42 |
| dilemma | botv3_new | botv3_base | botv3_new | 500 | on length | 47/47/1/47 | 29/29/1/29 |
| dilemma | botv3_base | botv3_new | botv3_base | 500 | on length | 38/38/1/38 | 26/26/1/26 |
| help | botv3_new | botv3_base | botv3_new | 500 | on length | 492/1515/6/492 | 281/518/3/379 |
| help | botv3_base | botv3_new | botv3_new | 500 | on length | 318/1455/9/321 | 494/1384/4/494 |
| queen_of_spades | botv3_new | botv3_base | botv3_new | 500 | on length | 51/87/2/51 | 46/46/1/46 |
| queen_of_spades | botv3_base | botv3_new | botv3_base | 500 | on length | 70/70/1/72 | 34/34/1/40 |
| schooltime | botv3_new | botv3_base | botv3_base | 500 | on length | 73/73/1/73 | 78/141/2/100 |
| schooltime | botv3_base | botv3_new | botv3_new | 500 | on length | 102/223/3/102 | 143/143/1/143 |
| stronghold | botv3_new | botv3_base | botv3_base | 500 | on length | 86/152/3/93 | 118/155/2/121 |
| stronghold | botv3_base | botv3_new | botv3_new | 500 | on length | 91/103/2/95 | 126/156/2/128 |
| trauma | botv3_new | botv3_base | botv3_base | 500 | on length | 33/49/2/33 | 36/55/2/38 |
| trauma | botv3_base | botv3_new | botv3_base | 500 | on length | 37/52/2/37 | 24/24/1/24 |
| trophy | botv3_new | botv3_base | botv3_new | 478 | by elimination | 95/124/2/95 | 74/74/1/85 |
| trophy | botv3_base | botv3_new | botv3_new | 497 | by elimination | 34/34/1/34 | 41/77/2/41 |
| Colosseum | botv3_new | botv3_base | botv3_base | 452 | by elimination | 21/23/2/95 | 68/68/1/75 |
| Colosseum | botv3_base | botv3_new | botv3_new | 113 | by elimination | 65/65/1/67 | 56/67/2/56 |
| arena | botv3_new | botv3_base | botv3_new | 430 | by elimination | 12/28/3/27 | 6/6/1/34 |
| arena | botv3_base | botv3_new | botv3_new | 441 | by elimination | 18/18/1/27 | 23/23/1/23 |
| autarky | botv3_new | botv3_base | botv3_base | 500 | on length | 56/93/2/56 | 74/93/3/74 |
| autarky | botv3_base | botv3_new | botv3_new | 500 | on length | 56/56/1/56 | 63/101/4/63 |
| big_empty | botv3_new | botv3_base | botv3_new | 500 | on length | 282/760/3/282 | 245/245/1/248 |
| big_empty | botv3_base | botv3_new | botv3_base | 500 | on length | 271/527/2/271 | 257/791/5/257 |
| default | botv3_new | botv3_base | botv3_new | 466 | by elimination | 82/145/3/82 | 80/82/2/81 |
| default | botv3_base | botv3_new | botv3_base | 430 | by elimination | 74/201/3/74 | 45/45/1/45 |
| default_small | botv3_new | botv3_base | botv3_new | 438 | by elimination | 18/57/5/22 | 10/10/1/22 |
| default_small | botv3_base | botv3_new | botv3_new | 441 | by elimination | 7/7/1/35 | 29/57/3/37 |
| devil | botv3_new | botv3_base | botv3_new | 479 | by elimination | 49/88/2/49 | 2/2/1/27 |
| devil | botv3_base | botv3_new | botv3_base | 500 | on length | 66/94/3/66 | 37/37/1/37 |
| dilemma | botv3_new | botv3_base | botv3_new | 500 | on length | 24/24/1/24 | 23/23/1/25 |
| dilemma | botv3_base | botv3_new | botv3_base | 456 | by elimination | 30/30/1/30 | 24/24/1/24 |
| help | botv3_new | botv3_base | botv3_new | 500 | on length | 501/2659/13/501 | 461/1131/5/461 |
| help | botv3_base | botv3_new | botv3_base | 500 | on length | 467/1474/8/471 | 391/1458/8/391 |
| queen_of_spades | botv3_new | botv3_base | botv3_new | 446 | by elimination | 52/125/3/52 | 27/29/2/38 |
| queen_of_spades | botv3_base | botv3_new | botv3_new | 500 | on length | 44/80/2/44 | 52/81/2/52 |
| schooltime | botv3_new | botv3_base | botv3_base | 472 | by elimination | 97/97/1/97 | 56/58/2/62 |
| schooltime | botv3_base | botv3_new | botv3_base | 500 | on length | 78/154/2/80 | 66/66/1/150 |
| stronghold | botv3_new | botv3_base | botv3_new | 500 | on length | 96/149/2/96 | 64/64/1/67 |
| stronghold | botv3_base | botv3_new | botv3_base | 500 | on length | 129/155/2/129 | 42/42/1/90 |
| trauma | botv3_new | botv3_base | botv3_base | 500 | on length | 15/25/2/15 | 39/70/3/39 |
| trauma | botv3_base | botv3_new | botv3_new | 500 | on length | 33/48/2/35 | 36/49/2/36 |
| trophy | botv3_new | botv3_base | botv3_new | 500 | on length | 107/107/1/107 | 100/100/1/102 |
| trophy | botv3_base | botv3_new | botv3_new | 500 | on length | 55/80/2/55 | 83/83/1/83 |
| Colosseum | botv3_new | botv3_base | botv3_new | 433 | by elimination | 22/62/5/81 | 8/8/1/108 |
| Colosseum | botv3_base | botv3_new | botv3_new | 83 | by elimination | 31/31/1/31 | 41/49/2/41 |
| arena | botv3_new | botv3_base | botv3_base | 392 | by elimination | 3/3/1/25 | 8/63/16/18 |
| arena | botv3_base | botv3_new | botv3_base | 233 | by elimination | 14/101/19/48 | 9/9/1/21 |
| autarky | botv3_new | botv3_base | botv3_base | 500 | on length | 64/83/3/70 | 70/107/2/70 |
| autarky | botv3_base | botv3_new | botv3_base | 500 | on length | 33/33/1/48 | 17/19/2/34 |
| big_empty | botv3_new | botv3_base | botv3_new | 500 | on length | 286/551/2/286 | 257/743/4/259 |
| big_empty | botv3_base | botv3_new | botv3_new | 500 | on length | 244/244/1/244 | 273/767/3/273 |
| default | botv3_new | botv3_base | botv3_base | 348 | by elimination | 0/0/0/62 | 39/97/3/39 |
| default | botv3_base | botv3_new | botv3_new | 449 | by elimination | 5/5/1/45 | 68/195/6/68 |
| default_small | botv3_new | botv3_base | botv3_base | 500 | on length | 24/24/1/28 | 48/48/1/48 |
| default_small | botv3_base | botv3_new | botv3_new | 433 | by elimination | 10/19/2/18 | 25/60/4/25 |
| devil | botv3_new | botv3_base | botv3_base | 500 | on length | 41/41/1/41 | 66/66/1/66 |
| devil | botv3_base | botv3_new | botv3_base | 436 | by elimination | 21/78/7/21 | 12/12/1/25 |
| dilemma | botv3_new | botv3_base | botv3_new | 477 | by elimination | 30/30/1/30 | 21/21/1/21 |
| dilemma | botv3_base | botv3_new | botv3_base | 500 | on length | 24/24/1/24 | 14/39/3/14 |
| help | botv3_new | botv3_base | botv3_new | 500 | on length | 494/1144/6/494 | 487/1984/12/487 |
| help | botv3_base | botv3_new | botv3_new | 500 | on length | 314/1207/5/392 | 490/2165/9/490 |
| queen_of_spades | botv3_new | botv3_base | botv3_new | 500 | on length | 58/97/2/58 | 17/17/1/36 |
| queen_of_spades | botv3_base | botv3_new | botv3_base | 500 | on length | 62/62/1/62 | 27/27/1/35 |
| schooltime | botv3_new | botv3_base | botv3_new | 500 | on length | 99/148/2/99 | 86/160/2/86 |
| schooltime | botv3_base | botv3_new | botv3_new | 500 | on length | 88/88/1/142 | 138/138/1/138 |
| stronghold | botv3_new | botv3_base | botv3_base | 500 | on length | 96/96/1/96 | 101/173/2/101 |
| stronghold | botv3_base | botv3_new | botv3_new | 500 | on length | 80/80/1/80 | 97/97/1/97 |
| trauma | botv3_new | botv3_base | botv3_base | 500 | on length | 22/22/1/22 | 38/38/1/38 |
| trauma | botv3_base | botv3_new | botv3_base | 500 | on length | 37/63/2/37 | 22/37/2/24 |
| trophy | botv3_new | botv3_base | botv3_base | 500 | on length | 50/50/1/56 | 104/104/1/104 |
| trophy | botv3_base | botv3_new | botv3_new | 442 | by elimination | 91/91/1/91 | 94/94/1/94 |
| Colosseum | botv3_new | botv3_base | botv3_base | 105 | by elimination | 52/52/1/52 | 54/58/2/54 |
| Colosseum | botv3_base | botv3_new | botv3_new | 72 | by elimination | 36/36/1/36 | 40/40/1/40 |
| arena | botv3_new | botv3_base | botv3_new | 427 | by elimination | 10/67/15/23 | 3/7/3/29 |
| arena | botv3_base | botv3_new | botv3_base | 442 | by elimination | 22/22/1/71 | 20/20/1/27 |
| autarky | botv3_new | botv3_base | botv3_new | 500 | on length | 70/138/2/70 | 64/87/2/64 |
| autarky | botv3_base | botv3_new | botv3_new | 500 | on length | 51/84/2/51 | 67/67/1/67 |
| big_empty | botv3_new | botv3_base | botv3_base | 500 | on length | 259/499/2/259 | 281/825/3/281 |
| big_empty | botv3_base | botv3_new | botv3_base | 500 | on length | 276/726/5/276 | 273/651/4/273 |
| default | botv3_new | botv3_base | botv3_base | 500 | on length | 41/41/1/65 | 89/89/1/89 |
| default | botv3_base | botv3_new | botv3_new | 443 | by elimination | 22/22/1/68 | 83/166/2/83 |
| default_small | botv3_new | botv3_base | botv3_new | 468 | by elimination | 29/50/2/29 | 14/14/1/30 |
| default_small | botv3_base | botv3_new | botv3_new | 455 | by elimination | 16/16/1/25 | 28/45/2/36 |
| devil | botv3_new | botv3_base | botv3_new | 500 | on length | 48/48/1/49 | 37/37/1/37 |
| devil | botv3_base | botv3_new | botv3_new | 500 | on length | 24/24/1/28 | 54/107/2/54 |
| dilemma | botv3_new | botv3_base | botv3_base | 500 | on length | 14/14/1/14 | 41/41/1/41 |
| dilemma | botv3_base | botv3_new | botv3_new | 500 | on length | 14/26/2/14 | 28/54/3/28 |
| help | botv3_new | botv3_base | botv3_new | 500 | on length | 496/2144/7/496 | 434/985/5/434 |
| help | botv3_base | botv3_new | botv3_new | 500 | on length | 386/1884/6/389 | 484/1446/15/484 |
| queen_of_spades | botv3_new | botv3_base | botv3_new | 500 | on length | 85/85/1/85 | 34/34/1/38 |
| queen_of_spades | botv3_base | botv3_new | botv3_base | 277 | by elimination | 32/57/2/32 | 55/55/1/55 |
| schooltime | botv3_new | botv3_base | botv3_new | 500 | on length | 146/303/3/146 | 77/77/1/77 |
| schooltime | botv3_base | botv3_new | botv3_new | 500 | on length | 97/220/3/105 | 98/119/2/98 |
| stronghold | botv3_new | botv3_base | botv3_new | 500 | on length | 125/125/1/125 | 84/84/1/89 |
| stronghold | botv3_base | botv3_new | botv3_new | 500 | on length | 47/65/2/49 | 106/210/2/113 |
| trauma | botv3_new | botv3_base | botv3_base | 500 | on length | 20/35/2/20 | 42/42/1/42 |
| trauma | botv3_base | botv3_new | botv3_base | 500 | on length | 43/56/2/43 | 14/19/2/16 |
| trophy | botv3_new | botv3_base | botv3_base | 500 | on length | 66/66/1/66 | 83/105/2/83 |
| trophy | botv3_base | botv3_new | botv3_new | 500 | on length | 35/35/1/45 | 68/122/2/68 |
| Colosseum | botv3_new | botv3_base | botv3_base | 24 | by elimination | 11/11/1/11 | 11/11/1/11 |
| Colosseum | botv3_base | botv3_new | botv3_new | 251 | by elimination | 34/36/2/66 | 129/129/1/129 |
| arena | botv3_new | botv3_base | botv3_new | 500 | on length | 53/55/2/58 | 44/46/2/49 |
| arena | botv3_base | botv3_new | botv3_base | 430 | by elimination | 10/33/4/44 | 4/4/1/34 |
| autarky | botv3_new | botv3_base | botv3_base | 500 | on length | 49/95/4/49 | 60/60/1/60 |
| autarky | botv3_base | botv3_new | botv3_new | 500 | on length | 17/19/2/18 | 62/115/3/62 |
| big_empty | botv3_new | botv3_base | botv3_base | 500 | on length | 237/742/4/237 | 267/657/3/267 |
| big_empty | botv3_base | botv3_new | botv3_new | 500 | on length | 274/526/2/274 | 285/497/2/285 |
| default | botv3_new | botv3_base | botv3_new | 500 | on length | 77/120/2/77 | 68/84/2/69 |
| default | botv3_base | botv3_new | botv3_new | 500 | on length | 65/118/2/66 | 82/82/1/82 |
| default_small | botv3_new | botv3_base | botv3_base | 443 | by elimination | 11/11/1/23 | 17/32/2/25 |
| default_small | botv3_base | botv3_new | botv3_base | 456 | by elimination | 26/55/3/26 | 2/2/1/25 |
| devil | botv3_new | botv3_base | botv3_new | 500 | on length | 46/108/3/47 | 32/48/2/34 |
| devil | botv3_base | botv3_new | botv3_new | 500 | on length | 46/192/5/46 | 46/46/1/46 |
| dilemma | botv3_new | botv3_base | botv3_base | 494 | by elimination | 31/31/1/31 | 37/37/1/38 |
| dilemma | botv3_base | botv3_new | botv3_base | 477 | by elimination | 31/31/1/31 | 23/23/1/23 |
| help | botv3_new | botv3_base | botv3_new | 500 | on length | 448/1124/3/452 | 389/1457/5/389 |
| help | botv3_base | botv3_new | botv3_base | 500 | on length | 495/1641/8/495 | 445/1364/7/450 |
| queen_of_spades | botv3_new | botv3_base | botv3_base | 500 | on length | 9/9/1/34 | 55/84/2/55 |
| queen_of_spades | botv3_base | botv3_new | botv3_base | 500 | on length | 61/61/1/61 | 56/110/2/57 |
| schooltime | botv3_new | botv3_base | botv3_new | 500 | on length | 68/132/3/85 | 81/146/2/156 |
| schooltime | botv3_base | botv3_new | botv3_new | 329 | by elimination | 66/66/1/66 | 62/238/6/63 |
| stronghold | botv3_new | botv3_base | botv3_new | 500 | on length | 118/192/2/118 | 55/55/1/55 |
| stronghold | botv3_base | botv3_new | botv3_new | 500 | on length | 120/305/3/120 | 119/119/1/121 |
| trauma | botv3_new | botv3_base | botv3_base | 500 | on length | 15/48/4/15 | 56/56/1/56 |
| trauma | botv3_base | botv3_new | botv3_base | 500 | on length | 40/66/2/40 | 23/23/1/27 |
| trophy | botv3_new | botv3_base | botv3_new | 495 | by elimination | 83/107/2/83 | 38/38/1/46 |
| trophy | botv3_base | botv3_new | botv3_base | 500 | on length | 114/114/1/114 | 76/76/1/76 |
| Colosseum | botv3_new | botv3_base | draw | 212 | both teams eliminated | 98/98/1/98 | 89/89/1/89 |
| Colosseum | botv3_base | botv3_new | botv3_new | 81 | by elimination | 32/32/1/34 | 32/72/3/32 |
| arena | botv3_new | botv3_base | botv3_new | 434 | by elimination | 15/39/3/41 | 6/6/1/21 |
| arena | botv3_base | botv3_new | botv3_new | 176 | by elimination | 0/0/0/20 | 16/98/15/33 |
| autarky | botv3_new | botv3_base | botv3_new | 500 | on length | 61/105/4/61 | 27/27/1/27 |
| autarky | botv3_base | botv3_new | botv3_new | 500 | on length | 64/99/2/64 | 68/118/4/68 |
| big_empty | botv3_new | botv3_base | botv3_base | 500 | on length | 246/718/3/246 | 250/250/1/250 |
| big_empty | botv3_base | botv3_new | botv3_base | 500 | on length | 304/529/2/304 | 247/650/4/247 |
| default | botv3_new | botv3_base | botv3_base | 500 | on length | 79/79/1/79 | 93/93/1/93 |
| default | botv3_base | botv3_new | botv3_new | 500 | on length | 20/20/1/68 | 87/87/1/87 |
| default_small | botv3_new | botv3_base | botv3_new | 488 | by elimination | 43/43/1/43 | 27/27/1/27 |
| default_small | botv3_base | botv3_new | botv3_base | 500 | on length | 39/39/1/39 | 31/54/2/31 |
| devil | botv3_new | botv3_base | botv3_new | 447 | by elimination | 36/77/3/38 | 14/14/1/26 |
| devil | botv3_base | botv3_new | botv3_base | 458 | by elimination | 32/86/3/48 | 22/22/1/25 |
| dilemma | botv3_new | botv3_base | botv3_new | 500 | on length | 25/51/3/25 | 24/24/1/24 |
| dilemma | botv3_base | botv3_new | botv3_new | 500 | on length | 21/47/3/21 | 42/42/1/42 |
| help | botv3_new | botv3_base | botv3_new | 500 | on length | 468/1520/5/468 | 270/617/7/317 |
| help | botv3_base | botv3_new | botv3_base | 500 | on length | 497/1047/4/497 | 448/1690/9/448 |
| queen_of_spades | botv3_new | botv3_base | botv3_new | 446 | by elimination | 70/110/4/70 | 11/11/1/42 |
| queen_of_spades | botv3_base | botv3_new | botv3_base | 40 | by elimination | 5/10/2/5 | 3/3/1/11 |
| schooltime | botv3_new | botv3_base | botv3_base | 500 | on length | 88/219/3/88 | 146/146/1/146 |
| schooltime | botv3_base | botv3_new | botv3_base | 500 | on length | 167/265/2/167 | 60/101/3/63 |
| stronghold | botv3_new | botv3_base | botv3_base | 500 | on length | 97/97/1/97 | 98/162/2/98 |
| stronghold | botv3_base | botv3_new | botv3_new | 500 | on length | 117/117/1/117 | 118/118/1/120 |
| trauma | botv3_new | botv3_base | botv3_base | 500 | on length | 29/38/2/29 | 35/35/1/37 |
| trauma | botv3_base | botv3_new | botv3_base | 500 | on length | 40/62/2/40 | 25/25/1/25 |
| trophy | botv3_new | botv3_base | botv3_new | 500 | on length | 51/86/2/51 | 29/29/1/36 |
| trophy | botv3_base | botv3_new | botv3_base | 500 | on length | 55/103/2/55 | 49/49/1/49 |
