# Tournament 20260928-214624 early-split

- status: interrupted (214/588)
- bots: botv3, botv3_split40, botv3_split75, botv3_split150, trader, hunter, blocker
- maps: Colosseum, arena, autarky, big_empty, default, default_small
- repeats: 1
- matches: 214
- errors: 16
- sandbox: yes
- wall time: 2024.9s

## Leaderboard

win = 1, draw = 0.5. Points as A/B show colour dependence.

| # | bot | played | wins | draws | losses | points | win rate | 95% CI | pts as A | pts as B | max CPU pts/turn | mean CPU pts/turn |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | botv3_split75 | 51 | 44 | 0 | 7 | 44 | 86.3% | 74–93% | 22 | 22 | 78755430 | 20276406.9 |
| 2 | botv3_split150 | 52 | 41 | 0 | 11 | 41 | 78.8% | 66–88% | 20 | 21 | 85650982 | 19958658.1 |
| 3 | botv3 | 55 | 34 | 0 | 21 | 34 | 61.8% | 49–74% | 20 | 14 | 94575772 | 21381364.3 |
| 4 | trader | 61 | 33 | 0 | 28 | 33 | 54.1% | 42–66% | 17 | 16 | 96856590 | 25928634.0 |
| 5 | botv3_split40 | 54 | 28 | 0 | 26 | 28 | 51.9% | 39–65% | 14 | 14 | 93093618 | 20586982.0 |
| 6 | blocker | 61 | 10 | 0 | 51 | 10 | 16.4% | 9–28% | 7 | 3 | 63869816 | 25191998.3 |
| 7 | hunter | 62 | 8 | 0 | 54 | 8 | 12.9% | 7–23% | 4 | 4 | 53074480 | 19934068.5 |

## Head to head

row vs column: wins-draws-losses (points).

| bot \ vs | botv3_split75 | botv3_split150 | botv3 | trader | botv3_split40 | blocker | hunter |
|---|---|---|---|---|---|---|---|
| botv3_split75 | - | 5-0-2 (5) | 4-0-2 (4) | 8-0-2 (8) | 7-0-1 (7) | 10-0-0 (10) | 10-0-0 (10) |
| botv3_split150 | 2-0-5 (2) | - | 5-0-2 (5) | 7-0-3 (7) | 7-0-1 (7) | 10-0-0 (10) | 10-0-0 (10) |
| botv3 | 2-0-4 (2) | 2-0-5 (2) | - | 5-0-6 (5) | 5-0-3 (5) | 9-0-2 (9) | 11-0-1 (11) |
| trader | 2-0-8 (2) | 3-0-7 (3) | 6-0-5 (6) | - | 4-0-6 (4) | 8-0-2 (8) | 10-0-0 (10) |
| botv3_split40 | 1-0-7 (1) | 1-0-7 (1) | 3-0-5 (3) | 6-0-4 (6) | - | 7-0-3 (7) | 10-0-0 (10) |
| blocker | 0-0-10 (0) | 0-0-10 (0) | 2-0-9 (2) | 2-0-8 (2) | 3-0-7 (3) | - | 3-0-7 (3) |
| hunter | 0-0-10 (0) | 0-0-10 (0) | 1-0-11 (1) | 0-0-10 (0) | 0-0-10 (0) | 7-0-3 (7) | - |

## Per map

points / games played.

| map | botv3_split75 | botv3_split150 | botv3 | trader | botv3_split40 | blocker | hunter |
|---|---|---|---|---|---|---|---|
| Colosseum | 9/12 | 9/12 | 4/12 | 11/12 | 4/12 | 4/12 | 1/12 |
| arena | 9/9 | 6/10 | 5/8 | 7/12 | 7/11 | 2/12 | 1/12 |
| autarky | 8/12 | 10/12 | 12/12 | 5/12 | 3/12 | 2/12 | 2/12 |
| big_empty | 6/6 | 6/6 | 5/7 | 4/12 | 7/7 | 0/12 | 3/12 |
| default | 12/12 | 10/12 | 5/12 | 5/12 | 7/12 | 2/12 | 1/12 |
| default_small | 0/0 | 0/0 | 3/4 | 1/1 | 0/0 | 0/1 | 0/2 |

## Deaths by reason

| bot | hit a wall | hit another dragon | hit itself | lost a head-to-head | no valid action | total |
|---|---|---|---|---|---|---|
| botv3_split75 | 340 | 2402 | 40 | 945 | 1 | 3728 |
| botv3_split150 | 509 | 2309 | 73 | 1230 | 0 | 4121 |
| botv3 | 2963 | 527 | 6 | 167 | 0 | 3663 |
| trader | 355 | 627 | 362 | 971 | 5 | 2320 |
| botv3_split40 | 235 | 1330 | 4 | 431 | 10 | 2010 |
| blocker | 62 | 102 | 122 | 37 | 0 | 323 |
| hunter | 73 | 141 | 151 | 71 | 0 | 436 |

## Dragons

dragons fielded (split children included) and "hit itself" deaths per dragon.

| bot | dragons | hit itself | self-hits per dragon |
|---|---|---|---|
| botv3_split75 | 4450 | 40 | 0.009 |
| botv3_split150 | 4951 | 73 | 0.015 |
| botv3 | 3841 | 6 | 0.002 |
| trader | 2952 | 362 | 0.123 |
| botv3_split40 | 2359 | 4 | 0.002 |
| blocker | 406 | 122 | 0.300 |
| hunter | 496 | 151 | 0.304 |

## Other notices

engine lines such as `exceeded CPU limit`, counted per bot.

| bot | ran out of time |
|---|---|
| botv3_split75 | 1 |
| botv3_split150 | 0 |
| botv3 | 0 |
| trader | 5 |
| botv3_split40 | 10 |
| blocker | 0 |
| hunter | 0 |

## Sandbox CPU points

| bot | max/turn | mean/turn | turns sampled |
|---|---|---|---|
| botv3_split75 | 78755430 | 20276406.9 | 252644 |
| botv3_split150 | 85650982 | 19958658.1 | 298100 |
| botv3 | 94575772 | 21381364.3 | 75999 |
| trader | 96856590 | 25928634.0 | 345793 |
| botv3_split40 | 93093618 | 20586982.0 | 132850 |
| blocker | 63869816 | 25191998.3 | 55634 |
| hunter | 53074480 | 19934068.5 | 62464 |

## Games

lengths at the end as longest/total/alive/peak (peak: the longest any dragon of that side was at any round).

| map | A | B | winner | rounds | reason | A lengths | B lengths |
|---|---|---|---|---|---|---|---|
| Colosseum | botv3 | botv3_split40 | botv3 | 265 | by elimination | 33/53/2/59 | 102/102/1/102 |
| Colosseum | botv3_split40 | botv3 | botv3_split40 | 133 | by elimination | 41/41/1/41 | 71/71/1/71 |
| Colosseum | botv3 | botv3_split75 | botv3_split75 | 100 | by elimination | 36/36/1/38 | 34/98/5/34 |
| Colosseum | botv3_split75 | botv3 | botv3_split75 | 101 | by elimination | 16/96/10/23 | 5/5/1/30 |
| Colosseum | botv3 | botv3_split150 | botv3_split150 | 198 | by elimination) (1m31s | 55/55/1/65 | 12/78/10/82 |
| Colosseum | botv3_split150 | botv3 | botv3_split150 | 87 | by elimination | 43/43/1/43 | 40/40/1/40 |
| Colosseum | botv3 | trader | trader | 30 | by elimination | 14/14/1/14 | 4/26/10/4 |
| Colosseum | trader | botv3 | trader | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| Colosseum | botv3 | hunter | botv3 | 243 | by elimination | 105/144/3/105 | 9/9/1/30 |
| Colosseum | hunter | botv3 | botv3 | 370 | by elimination | 36/36/1/48 | 101/101/1/101 |
| Colosseum | botv3 | blocker | botv3 | 295 | by elimination | 74/131/3/74 | 12/12/1/29 |
| Colosseum | blocker | botv3 | blocker | 154 | by elimination | 17/35/3/28 | 82/82/1/82 |
| Colosseum | botv3_split40 | botv3_split75 | botv3_split40 | 56 | by elimination | 27/27/1/27 | 27/27/1/27 |
| Colosseum | botv3_split75 | botv3_split40 | botv3_split75 | 78 | by elimination | 16/58/7/23 | 14/14/1/22 |
| Colosseum | botv3_split40 | botv3_split150 | botv3_split150 | 160 | by elimination | 4/4/1/83 | 7/115/26/59 |
| Colosseum | botv3_split150 | botv3_split40 | botv3_split150 | 123 | by elimination) (1m02s | 9/94/31/20 | 0/0/0/23 |
| Colosseum | botv3_split40 | trader | trader | 24 | by elimination | 7/7/1/7 | 4/24/9/4 |
| Colosseum | trader | botv3_split40 | trader | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| Colosseum | botv3_split40 | hunter | botv3_split40 | 310 | by elimination | 64/96/3/66 | 18/18/1/54 |
| Colosseum | hunter | botv3_split40 | botv3_split40 | 188 | by elimination | 19/19/1/38 | 66/97/3/66 |
| Colosseum | botv3_split40 | blocker | blocker | 62 | by elimination | 28/28/1/28 | 18/41/3/18 |
| Colosseum | blocker | botv3_split40 | blocker | 111 | by elimination | 18/43/3/26 | 39/39/1/39 |
| Colosseum | botv3_split75 | botv3_split150 | botv3_split75 | 500 | on length) (6m05s | 24/112/9/24 | 5/9/3/28 |
| Colosseum | botv3_split150 | botv3_split75 | botv3_split75 | 18 | by elimination | 9/9/1/9 | 9/9/1/9 |
| Colosseum | botv3_split75 | trader | trader | 33 | by elimination | 13/13/1/13 | 4/28/11/4 |
| Colosseum | trader | botv3_split75 | trader | 26 | by elimination | 3/20/8/4 | 11/11/1/11 |
| Colosseum | botv3_split75 | hunter | botv3_split75 | 156 | by elimination | 25/50/3/65 | 49/49/1/49 |
| Colosseum | hunter | botv3_split75 | botv3_split75 | 101 | by elimination | 0/0/0/17 | 23/129/15/24 |
| Colosseum | botv3_split75 | blocker | botv3_split75 | 82 | by elimination | 11/103/27/19 | 8/8/1/18 |
| Colosseum | blocker | botv3_split75 | botv3_split75 | 272 | by elimination | 58/58/1/58 | 79/98/3/79 |
| Colosseum | botv3_split150 | trader | trader | 354 | by elimination) (3m43s | 27/27/1/32 | 16/89/10/16 |
| Colosseum | trader | botv3_split150 | botv3_split150 | 196 | by elimination) (2m02s | 4/4/1/15 | 14/102/11/14 |
| Colosseum | botv3_split150 | hunter | botv3_split150 | 71 | by elimination | 31/76/5/31 | 23/23/1/23 |
| Colosseum | hunter | botv3_split150 | botv3_split150 | 129 | by elimination) (1m01s | 13/13/1/27 | 7/88/28/24 |
| Colosseum | botv3_split150 | blocker | botv3_split150 | 75 | by elimination | 29/68/11/29 | 15/15/1/18 |
| Colosseum | blocker | botv3_split150 | botv3_split150 | 115 | by elimination | 15/15/1/18 | 11/99/28/27 |
| Colosseum | trader | hunter | trader | 174 | by elimination | 27/101/10/27 | 19/19/1/19 |
| Colosseum | hunter | trader | trader | 57 | by elimination | 18/18/1/18 | 11/72/10/11 |
| Colosseum | trader | blocker | trader | 101 | by elimination | 20/101/11/20 | 16/16/1/16 |
| Colosseum | blocker | trader | trader | 214 | by elimination | 8/8/1/18 | 14/77/10/33 |
| Colosseum | hunter | blocker | blocker | 132 | by elimination | 57/57/1/57 | 13/22/2/18 |
| Colosseum | blocker | hunter | hunter | 164 | by elimination | 9/9/1/28 | 39/84/5/39 |
| arena | botv3 | botv3_split40 | botv3 | 500 | on length) (2m58s | 53/53/1/56 | 49/49/1/52 |
| arena | botv3_split40 | botv3 | - | - | - | - | - |
| arena | botv3 | botv3_split75 | - | - | - | - | - |
| arena | botv3_split75 | botv3 | - | - | - | - | - |
| arena | botv3 | botv3_split150 | - | - | - | - | - |
| arena | botv3_split150 | botv3 | botv3_split150 | 139 | by elimination) (2m05s | 8/69/19/51 | 0/0/0/26 |
| arena | botv3 | trader | botv3 | 455 | by elimination) (3m12s | 38/74/2/57 | 42/42/1/42 |
| arena | trader | botv3 | trader | 17 | by elimination | 4/14/5/4 | 0/0/0/9 |
| arena | botv3 | hunter | botv3 | 84 | by elimination | 36/36/1/36 | 42/42/1/42 |
| arena | hunter | botv3 | botv3 | 75 | by elimination | 32/32/1/32 | 25/25/1/26 |
| arena | botv3 | blocker | botv3 | 110 | by elimination | 41/61/2/42 | 17/17/1/25 |
| arena | blocker | botv3 | blocker | 53 | by elimination | 13/25/2/18 | 46/46/1/46 |
| arena | botv3_split40 | botv3_split75 | botv3_split75 | 67 | by elimination | 2/2/1/42 | 6/50/14/37 |
| arena | botv3_split75 | botv3_split40 | botv3_split75 | 167 | by elimination) (2m45s | 17/94/15/39 | 3/3/1/28 |
| arena | botv3_split40 | botv3_split150 | botv3_split150 | 25 | by elimination | 16/16/1/16 | 4/12/4/11 |
| arena | botv3_split150 | botv3_split40 | botv3_split40 | 132 | by elimination) (1m59s | 2/2/1/35 | 14/79/14/30 |
| arena | botv3_split40 | trader | botv3_split40 | 439 | by elimination) (4m36s | 19/96/17/51 | 21/21/1/21 |
| arena | trader | botv3_split40 | botv3_split40 | 356 | by elimination) (4m53s | 3/3/1/12 | 20/77/11/27 |
| arena | botv3_split40 | hunter | botv3_split40 | 20 | by elimination | 11/11/1/11 | 6/9/2/8 |
| arena | hunter | botv3_split40 | botv3_split40 | 50 | by elimination | 16/16/1/20 | 23/45/2/30 |
| arena | botv3_split40 | blocker | botv3_split40 | 52 | by elimination | 13/56/7/25 | 16/16/1/18 |
| arena | blocker | botv3_split40 | botv3_split40 | 75 | by elimination | 13/13/1/18 | 23/74/8/29 |
| arena | botv3_split75 | botv3_split150 | - | - | - | - | - |
| arena | botv3_split150 | botv3_split75 | botv3_split75 | 416 | by elimination) (9m36s | 6/6/1/43 | 10/102/19/36 |
| arena | botv3_split75 | trader | botv3_split75 | 420 | by elimination) (6m02s | 21/91/10/31 | 8/8/1/16 |
| arena | trader | botv3_split75 | botv3_split75 | 206 | by elimination) (2m47s | 5/5/1/20 | 24/84/11/24 |
| arena | botv3_split75 | hunter | botv3_split75 | 83 | by elimination | 21/67/8/31 | 27/27/1/28 |
| arena | hunter | botv3_split75 | botv3_split75 | 64 | by elimination | 36/36/1/36 | 7/50/13/27 |
| arena | botv3_split75 | blocker | botv3_split75 | 54 | by elimination | 9/39/8/34 | 16/16/1/18 |
| arena | blocker | botv3_split75 | botv3_split75 | 68 | by elimination | 13/13/1/18 | 7/61/17/36 |
| arena | botv3_split150 | trader | trader | 18 | by elimination | 10/10/1/10 | 2/10/5/4 |
| arena | trader | botv3_split150 | trader | 26 | by elimination | 3/7/3/4 | 17/17/1/17 |
| arena | botv3_split150 | hunter | botv3_split150 | 70 | by elimination | 16/39/6/51 | 27/27/1/27 |
| arena | hunter | botv3_split150 | botv3_split150 | 61 | by elimination | 24/24/1/24 | 8/58/18/29 |
| arena | botv3_split150 | blocker | botv3_split150 | 94 | by elimination | 5/55/16/30 | 17/17/1/18 |
| arena | blocker | botv3_split150 | botv3_split150 | 79 | by elimination | 14/14/1/21 | 8/63/16/32 |
| arena | trader | hunter | trader | 16 | by elimination | 3/7/3/4 | 6/6/1/6 |
| arena | hunter | trader | trader | 71 | by elimination | 12/12/1/27 | 12/33/5/12 |
| arena | trader | blocker | trader | 24 | by elimination | 9/36/6/9 | 13/13/1/13 |
| arena | blocker | trader | trader | 255 | by elimination) (1m07s | 16/38/3/23 | 11/38/5/22 |
| arena | hunter | blocker | hunter | 36 | by elimination | 21/29/2/21 | 14/14/1/18 |
| arena | blocker | hunter | blocker | 101 | by elimination | 26/26/1/26 | 15/15/1/47 |
| autarky | botv3 | botv3_split40 | botv3 | 500 | on length) (5m15s | 44/132/11/46 | 23/138/20/25 |
| autarky | botv3_split40 | botv3 | botv3 | 500 | on length) (4m58s | 30/128/11/36 | 41/77/7/51 |
| autarky | botv3 | botv3_split75 | botv3 | 500 | on length) (4m52s | 76/168/11/76 | 17/65/7/20 |
| autarky | botv3_split75 | botv3 | botv3 | 500 | on length) (4m28s | 41/94/3/41 | 73/92/3/73 |
| autarky | botv3 | botv3_split150 | botv3 | 500 | on length) (4m44s | 75/109/4/75 | 32/134/7/32 |
| autarky | botv3_split150 | botv3 | botv3 | 500 | on length) (6m02s | 11/92/18/14 | 68/124/10/68 |
| autarky | botv3 | trader | botv3 | 500 | on length) (5m14s | 41/99/4/46 | 9/92/21/17 |
| autarky | trader | botv3 | botv3 | 500 | on length) (5m10s | 11/82/19/16 | 57/95/4/57 |
| autarky | botv3 | hunter | botv3 | 500 | on length) (3m47s | 62/183/9/62 | 19/29/2/19 |
| autarky | hunter | botv3 | botv3 | 500 | on length) (3m48s | 27/46/3/27 | 55/162/7/55 |
| autarky | botv3 | blocker | botv3 | 500 | on length) (3m50s | 61/185/8/61 | 15/32/3/33 |
| autarky | blocker | botv3 | botv3 | 295 | by elimination) (2m13s | 7/14/2/17 | 34/145/9/34 |
| autarky | botv3_split40 | botv3_split75 | botv3_split75 | 500 | on length) (2m08s | 17/95/14/21 | 20/115/13/26 |
| autarky | botv3_split75 | botv3_split40 | botv3_split75 | 500 | on length) (1m28s | 24/134/13/26 | 23/75/8/23 |
| autarky | botv3_split40 | botv3_split150 | botv3_split150 | 500 | on length) (1m55s | 18/104/11/19 | 24/108/12/24 |
| autarky | botv3_split150 | botv3_split40 | botv3_split150 | 500 | on length) (2m13s | 33/107/9/33 | 18/70/7/20 |
| autarky | botv3_split40 | trader | trader | 442 | by elimination) (1m34s | 47/47/1/47 | 7/70/22/17 |
| autarky | trader | botv3_split40 | trader | 373 | by elimination) (1m18s | 11/115/24/17 | 3/3/1/17 |
| autarky | botv3_split40 | hunter | botv3_split40 | 315 | by elimination | 31/147/10/35 | 7/7/1/17 |
| autarky | hunter | botv3_split40 | botv3_split40 | 500 | on length | 16/45/4/21 | 51/130/5/52 |
| autarky | botv3_split40 | blocker | botv3_split40 | 500 | on length) (1m01s | 40/165/8/40 | 18/38/3/18 |
| autarky | blocker | botv3_split40 | blocker | 500 | on length | 52/68/3/52 | 46/151/6/46 |
| autarky | botv3_split75 | botv3_split150 | botv3_split150 | 500 | on length) (2m01s | 15/81/9/25 | 37/123/10/37 |
| autarky | botv3_split150 | botv3_split75 | botv3_split150 | 500 | on length) (2m02s | 28/125/12/28 | 16/76/10/18 |
| autarky | botv3_split75 | trader | botv3_split75 | 500 | on length) (1m57s | 50/79/3/50 | 10/63/12/17 |
| autarky | trader | botv3_split75 | botv3_split75 | 500 | on length) (1m27s | 16/80/13/22 | 44/44/1/44 |
| autarky | botv3_split75 | hunter | botv3_split75 | 431 | by elimination) (1m04s | 35/167/11/37 | 20/20/1/20 |
| autarky | hunter | botv3_split75 | botv3_split75 | 394 | by elimination) (1m01s | 5/5/1/16 | 19/184/16/19 |
| autarky | botv3_split75 | blocker | botv3_split75 | 374 | by elimination | 26/151/11/26 | 11/11/1/18 |
| autarky | blocker | botv3_split75 | botv3_split75 | 500 | on length) (1m16s | 17/41/3/18 | 28/178/15/28 |
| autarky | botv3_split150 | trader | botv3_split150 | 500 | on length) (1m53s | 29/60/3/29 | 14/50/7/17 |
| autarky | trader | botv3_split150 | botv3_split150 | 500 | on length) (1m35s | 11/73/17/17 | 57/60/2/59 |
| autarky | botv3_split150 | hunter | botv3_split150 | 130 | by elimination | 7/63/20/14 | 7/7/1/16 |
| autarky | hunter | botv3_split150 | botv3_split150 | 500 | on length) (1m40s | 6/12/2/17 | 21/215/19/21 |
| autarky | botv3_split150 | blocker | botv3_split150 | 500 | on length) (1m21s | 26/189/15/26 | 12/33/3/16 |
| autarky | blocker | botv3_split150 | botv3_split150 | 350 | by elimination | 12/12/1/17 | 17/140/16/19 |
| autarky | trader | hunter | trader | 235 | by elimination | 6/79/25/16 | 7/7/1/16 |
| autarky | hunter | trader | trader | 500 | on length) (1m14s | 6/15/3/17 | 21/113/14/21 |
| autarky | trader | blocker | trader | 500 | on length) (1m08s | 18/121/18/18 | 17/17/1/17 |
| autarky | blocker | trader | blocker | 500 | on length) (1m09s | 42/64/3/50 | 12/70/12/16 |
| autarky | hunter | blocker | hunter | 500 | on length | 32/50/2/32 | 29/55/3/29 |
| autarky | blocker | hunter | hunter | 469 | by elimination | 9/9/1/32 | 40/112/4/48 |
| big_empty | botv3 | botv3_split40 | botv3_split40 | 500 | on length) (6m50s | 118/390/4/122 | 152/1682/20/152 |
| big_empty | botv3_split40 | botv3 | - | - | - | - | - |
| big_empty | botv3 | botv3_split75 | - | - | - | - | - |
| big_empty | botv3_split75 | botv3 | - | - | - | - | - |
| big_empty | botv3 | botv3_split150 | - | - | - | - | - |
| big_empty | botv3_split150 | botv3 | - | - | - | - | - |
| big_empty | botv3 | trader | botv3 | 500 | on length) (1m22s | 139/407/4/139 | 129/801/10/133 |
| big_empty | trader | botv3 | botv3 | 500 | on length) (1m40s | 75/442/8/113 | 188/757/9/188 |
| big_empty | botv3 | hunter | botv3 | 500 | on length | 273/736/3/273 | 84/219/4/160 |
| big_empty | hunter | botv3 | hunter | 500 | on length | 265/265/1/265 | 247/635/3/247 |
| big_empty | botv3 | blocker | botv3 | 500 | on length | 295/799/3/295 | 41/99/3/117 |
| big_empty | blocker | botv3 | botv3 | 500 | on length | 163/346/3/163 | 259/842/4/259 |
| big_empty | botv3_split40 | botv3_split75 | - | - | - | - | - |
| big_empty | botv3_split75 | botv3_split40 | - | - | - | - | - |
| big_empty | botv3_split40 | botv3_split150 | - | - | - | - | - |
| big_empty | botv3_split150 | botv3_split40 | - | - | - | - | - |
| big_empty | botv3_split40 | trader | botv3_split40 | 500 | on length) (9m43s | 123/1542/32/123 | 64/279/10/71 |
| big_empty | trader | botv3_split40 | botv3_split40 | 500 | on length) (6m38s | 131/273/5/131 | 132/1259/18/132 |
| big_empty | botv3_split40 | hunter | botv3_split40 | 431 | by elimination) (5m49s | 142/1784/24/142 | 40/40/1/68 |
| big_empty | hunter | botv3_split40 | botv3_split40 | 319 | by elimination | 109/109/1/109 | 111/1116/16/111 |
| big_empty | botv3_split40 | blocker | botv3_split40 | 500 | on length) (5m34s | 192/1996/18/193 | 23/45/3/107 |
| big_empty | blocker | botv3_split40 | botv3_split40 | 500 | on length) (8m28s | 37/87/3/94 | 165/2158/21/166 |
| big_empty | botv3_split75 | botv3_split150 | - | - | - | - | - |
| big_empty | botv3_split150 | botv3_split75 | - | - | - | - | - |
| big_empty | botv3_split75 | trader | botv3_split75 | 500 | on length) (8m34s | 70/1415/62/72 | 23/132/10/41 |
| big_empty | trader | botv3_split75 | botv3_split75 | 500 | on length) (9m20s | 33/89/6/58 | 64/1575/64/64 |
| big_empty | botv3_split75 | hunter | botv3_split75 | 344 | by elimination) (5m36s | 68/1534/62/68 | 37/37/1/37 |
| big_empty | hunter | botv3_split75 | botv3_split75 | 500 | on length) (5m36s | 24/24/1/27 | 72/1844/64/74 |
| big_empty | botv3_split75 | blocker | botv3_split75 | 500 | on length) (6m26s | 79/2013/63/86 | 12/12/1/47 |
| big_empty | blocker | botv3_split75 | botv3_split75 | 500 | on length) (6m33s | 13/13/1/54 | 74/2004/60/78 |
| big_empty | botv3_split150 | trader | botv3_split150 | 500 | on length) (6m30s | 47/1364/61/47 | 39/190/12/39 |
| big_empty | trader | botv3_split150 | botv3_split150 | 500 | on length) (6m50s | 22/180/13/27 | 65/1577/63/65 |
| big_empty | botv3_split150 | hunter | botv3_split150 | 412 | by elimination) (4m12s | 62/1632/61/64 | 12/12/1/23 |
| big_empty | hunter | botv3_split150 | botv3_split150 | 500 | on length) (6m12s | 4/4/1/38 | 72/1796/64/72 |
| big_empty | botv3_split150 | blocker | botv3_split150 | 486 | by elimination) (6m13s | 66/1854/63/69 | 14/14/1/35 |
| big_empty | blocker | botv3_split150 | botv3_split150 | 394 | by elimination) (4m10s | 17/17/1/29 | 64/1637/62/66 |
| big_empty | trader | hunter | trader | 500 | on length) (1m20s | 99/680/10/136 | 75/197/4/75 |
| big_empty | hunter | trader | trader | 500 | on length) (1m20s | 86/159/2/86 | 107/873/14/152 |
| big_empty | trader | blocker | trader | 500 | on length) (1m18s | 138/924/11/138 | 61/79/3/78 |
| big_empty | blocker | trader | trader | 500 | on length) (1m16s | 21/60/3/65 | 156/894/10/156 |
| big_empty | hunter | blocker | hunter | 500 | on length | 269/525/5/269 | 184/245/3/191 |
| big_empty | blocker | hunter | hunter | 500 | on length | 92/273/3/106 | 107/159/4/221 |
| default | botv3 | botv3_split40 | botv3_split40 | 500 | on length) (1m22s | 34/108/12/57 | 50/243/9/52 |
| default | botv3_split40 | botv3 | botv3 | 500 | on length | 49/64/2/99 | 69/108/3/69 |
| default | botv3 | botv3_split75 | botv3_split75 | 500 | on length) (1m04s | 41/74/3/58 | 66/115/3/66 |
| default | botv3_split75 | botv3 | botv3_split75 | 121 | by elimination | 11/75/10/11 | 8/8/1/16 |
| default | botv3 | botv3_split150 | botv3_split150 | 500 | on length) (1m38s | 26/49/3/28 | 51/135/6/51 |
| default | botv3_split150 | botv3 | botv3_split150 | 500 | on length) (1m18s | 64/102/2/64 | 59/76/2/59 |
| default | botv3 | trader | trader | 327 | by elimination) (1m01s | 8/11/2/32 | 10/86/24/10 |
| default | trader | botv3 | trader | 385 | by elimination | 9/81/25/13 | 0/0/0/39 |
| default | botv3 | hunter | botv3 | 500 | on length | 62/185/6/82 | 6/9/2/37 |
| default | hunter | botv3 | botv3 | 494 | by elimination | 20/20/1/29 | 81/197/4/81 |
| default | botv3 | blocker | botv3 | 500 | on length | 98/280/7/98 | 15/34/3/25 |
| default | blocker | botv3 | botv3 | 500 | on length | 40/58/3/51 | 96/165/2/97 |
| default | botv3_split40 | botv3_split75 | botv3_split75 | 500 | on length) (1m01s | 45/85/6/46 | 53/222/7/53 |
| default | botv3_split75 | botv3_split40 | botv3_split75 | 500 | on length | 74/142/3/74 | 63/117/2/64 |
| default | botv3_split40 | botv3_split150 | botv3_split150 | 500 | on length) (1m31s | 39/39/1/39 | 52/181/5/52 |
| default | botv3_split150 | botv3_split40 | botv3_split150 | 500 | on length) (1m21s | 75/208/6/75 | 27/27/1/39 |
| default | botv3_split40 | trader | botv3_split40 | 500 | on length) (1m32s | 43/86/3/43 | 12/75/11/15 |
| default | trader | botv3_split40 | botv3_split40 | 500 | on length) (1m20s | 10/79/13/13 | 81/81/1/81 |
| default | botv3_split40 | hunter | botv3_split40 | 500 | on length | 126/220/4/126 | 33/33/1/33 |
| default | hunter | botv3_split40 | botv3_split40 | 421 | by elimination | 4/4/1/14 | 63/179/5/63 |
| default | botv3_split40 | blocker | botv3_split40 | 500 | on length | 87/246/7/87 | 14/27/2/27 |
| default | blocker | botv3_split40 | botv3_split40 | 208 | by elimination | 17/17/1/17 | 27/109/6/27 |
| default | botv3_split75 | botv3_split150 | botv3_split75 | 500 | on length) (1m54s | 54/80/2/54 | 39/94/4/48 |
| default | botv3_split150 | botv3_split75 | botv3_split75 | 500 | on length) (2m36s | 27/83/5/36 | 35/139/8/37 |
| default | botv3_split75 | trader | botv3_split75 | 500 | on length) (1m28s | 47/77/4/49 | 16/78/10/17 |
| default | trader | botv3_split75 | botv3_split75 | 500 | on length) (1m34s | 22/96/10/22 | 42/79/2/44 |
| default | botv3_split75 | hunter | botv3_split75 | 500 | on length) (1m14s | 40/189/10/42 | 9/13/2/14 |
| default | hunter | botv3_split75 | botv3_split75 | 500 | on length) (1m11s | 4/4/1/18 | 30/155/8/62 |
| default | botv3_split75 | blocker | botv3_split75 | 500 | on length | 79/190/4/79 | 11/19/2/18 |
| default | blocker | botv3_split75 | botv3_split75 | 500 | on length | 37/63/3/45 | 62/122/3/102 |
| default | botv3_split150 | trader | botv3_split150 | 500 | on length) (1m45s | 52/142/9/62 | 11/66/8/15 |
| default | trader | botv3_split150 | botv3_split150 | 500 | on length) (1m59s | 18/111/17/18 | 54/54/1/54 |
| default | botv3_split150 | hunter | botv3_split150 | 446 | by elimination) (1m44s | 31/248/16/32 | 6/6/1/16 |
| default | hunter | botv3_split150 | botv3_split150 | 500 | on length) (1m38s | 6/6/1/24 | 46/171/7/46 |
| default | botv3_split150 | blocker | botv3_split150 | 500 | on length) (1m35s | 41/221/12/43 | 17/33/2/26 |
| default | blocker | botv3_split150 | botv3_split150 | 196 | by elimination) (1m07s | 7/7/1/8 | 10/124/25/11 |
| default | trader | hunter | trader | 271 | by elimination | 9/87/25/9 | 4/4/1/8 |
| default | hunter | trader | trader | 500 | on length) (1m14s | 7/7/1/9 | 11/114/21/11 |
| default | trader | blocker | trader | 253 | by elimination | 11/88/24/11 | 10/10/1/10 |
| default | blocker | trader | blocker | 500 | on length) (1m14s | 15/23/2/15 | 9/71/15/12 |
| default | hunter | blocker | blocker | 500 | on length | 32/39/2/34 | 13/32/3/27 |
| default | blocker | hunter | hunter | 500 | on length | 14/22/2/42 | 40/73/4/40 |
| default_small | botv3 | trader | trader | 29 | by elimination | 0/0/0/3 | 3/11/5/4 |
| default_small | botv3 | hunter | botv3 | 195 | by elimination | 35/74/3/35 | 7/7/1/19 |
| default_small | hunter | botv3 | botv3 | 190 | by elimination | 9/9/1/9 | 21/95/11/23 |
| default_small | botv3 | blocker | botv3 | 119 | by elimination | 21/62/5/23 | 15/15/1/15 |

## Errors

| # | map | A | B | rep | error |
|---|---|---|---|---|---|
| 43 | arena | botv3_split40 | botv3 | 1 | timeout after 600s |
| 44 | arena | botv3 | botv3_split75 | 1 | timeout after 600s |
| 45 | arena | botv3_split75 | botv3 | 1 | timeout after 600s |
| 46 | arena | botv3 | botv3_split150 | 1 | timeout after 600s |
| 64 | arena | botv3_split75 | botv3_split150 | 1 | timeout after 600s |
| 127 | big_empty | botv3_split40 | botv3 | 1 | timeout after 600s |
| 128 | big_empty | botv3 | botv3_split75 | 1 | timeout after 600s |
| 129 | big_empty | botv3_split75 | botv3 | 1 | timeout after 600s |
| 130 | big_empty | botv3 | botv3_split150 | 1 | timeout after 600s |
| 131 | big_empty | botv3_split150 | botv3 | 1 | timeout after 600s |
| 138 | big_empty | botv3_split40 | botv3_split75 | 1 | timeout after 600s |
| 139 | big_empty | botv3_split75 | botv3_split40 | 1 | timeout after 600s |
| 140 | big_empty | botv3_split40 | botv3_split150 | 1 | timeout after 600s |
| 141 | big_empty | botv3_split150 | botv3_split40 | 1 | timeout after 600s |
| 148 | big_empty | botv3_split75 | botv3_split150 | 1 | timeout after 600s |
| 149 | big_empty | botv3_split150 | botv3_split75 | 1 | timeout after 600s |
