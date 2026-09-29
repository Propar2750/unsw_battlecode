# Tournament 20260929-022345 gh-check-official

- status: done
- bots: c10gh, c10cur, gptbot, botv3
- maps: Colosseum, arena, autarky, big_empty, default, default_small, devil, dilemma, help, queen_of_spades, schooltime, stronghold, trauma, trophy
- repeats: 1
- matches: 168
- errors: 0
- wall time: 750.9s

## Leaderboard

win = 1, draw = 0.5. Points as A/B show colour dependence.

| # | bot | played | wins | draws | losses | points | win rate | 95% CI | pts as A | pts as B |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | c10cur | 84 | 54 | 0 | 30 | 54 | 64.3% | 54–74% | 27 | 27 |
| 2 | c10gh | 84 | 51 | 0 | 33 | 51 | 60.7% | 50–70% | 25 | 26 |
| 3 | botv3 | 84 | 35 | 0 | 49 | 35 | 41.7% | 32–52% | 16 | 19 |
| 4 | gptbot | 84 | 28 | 0 | 56 | 28 | 33.3% | 24–44% | 16 | 12 |

## Head to head

row vs column: wins-draws-losses (points).

| bot \ vs | c10cur | c10gh | botv3 | gptbot |
|---|---|---|---|---|
| c10cur | - | 16-0-12 (16) | 17-0-11 (17) | 21-0-7 (21) |
| c10gh | 12-0-16 (12) | - | 17-0-11 (17) | 22-0-6 (22) |
| botv3 | 11-0-17 (11) | 11-0-17 (11) | - | 13-0-15 (13) |
| gptbot | 7-0-21 (7) | 6-0-22 (6) | 15-0-13 (15) | - |

## Per map

points / games played.

| map | c10cur | c10gh | botv3 | gptbot |
|---|---|---|---|---|
| Colosseum | 4/6 | 5/6 | 0/6 | 3/6 |
| arena | 6/6 | 3/6 | 0/6 | 3/6 |
| autarky | 3/6 | 3/6 | 6/6 | 0/6 |
| big_empty | 5/6 | 4/6 | 3/6 | 0/6 |
| default | 5/6 | 5/6 | 0/6 | 2/6 |
| default_small | 6/6 | 4/6 | 0/6 | 2/6 |
| devil | 5/6 | 3/6 | 1/6 | 3/6 |
| dilemma | 4/6 | 2/6 | 5/6 | 1/6 |
| help | 2/6 | 3/6 | 5/6 | 2/6 |
| queen_of_spades | 4/6 | 6/6 | 0/6 | 2/6 |
| schooltime | 4/6 | 4/6 | 3/6 | 1/6 |
| stronghold | 0/6 | 3/6 | 6/6 | 3/6 |
| trauma | 1/6 | 1/6 | 6/6 | 4/6 |
| trophy | 5/6 | 5/6 | 0/6 | 2/6 |

## Deaths by reason

| bot | hit a wall | hit another dragon | hit itself | lost a head-to-head | total |
|---|---|---|---|---|---|
| c10cur | 793 | 7870 | 1543 | 2193 | 12399 |
| c10gh | 609 | 7563 | 1552 | 2170 | 11894 |
| botv3 | 3297 | 3737 | 14 | 1021 | 8069 |
| gptbot | 1307 | 7835 | 4780 | 1864 | 15786 |

## Dragons

dragons fielded (split children included) and "hit itself" deaths per dragon.

| bot | dragons | hit itself | self-hits per dragon |
|---|---|---|---|
| c10cur | 14427 | 1543 | 0.107 |
| c10gh | 13725 | 1552 | 0.113 |
| botv3 | 8360 | 14 | 0.002 |
| gptbot | 17071 | 4780 | 0.280 |

## Games

lengths at the end as longest/total/alive/peak (peak: the longest any dragon of that side was at any round).

| map | A | B | winner | rounds | reason | A lengths | B lengths |
|---|---|---|---|---|---|---|---|
| Colosseum | c10gh | c10cur | c10gh | 500 | on length | 30/112/5/30 | 23/30/2/23 |
| Colosseum | c10cur | c10gh | c10gh | 465 | by elimination | 27/27/1/27 | 21/87/6/21 |
| Colosseum | c10gh | gptbot | gptbot | 194 | by elimination | 0/0/0/5 | 9/134/32/12 |
| Colosseum | gptbot | c10gh | c10gh | 186 | by elimination | 0/0/0/9 | 9/100/20/9 |
| Colosseum | c10gh | botv3 | c10gh | 19 | by elimination | 4/17/6/5 | 11/11/1/11 |
| Colosseum | botv3 | c10gh | c10gh | 15 | by elimination | 6/6/1/6 | 4/12/4/4 |
| Colosseum | c10cur | gptbot | c10cur | 222 | by elimination | 13/165/28/13 | 5/5/1/11 |
| Colosseum | gptbot | c10cur | c10cur | 261 | by elimination | 3/3/1/10 | 10/146/33/13 |
| Colosseum | c10cur | botv3 | c10cur | 28 | by elimination | 4/30/11/5 | 10/10/1/10 |
| Colosseum | botv3 | c10cur | c10cur | 46 | by elimination | 15/15/1/15 | 5/51/17/5 |
| Colosseum | gptbot | botv3 | gptbot | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
| Colosseum | botv3 | gptbot | gptbot | 18 | by elimination | 7/7/1/7 | 4/11/4/4 |
| arena | c10gh | c10cur | c10cur | 57 | by elimination | 0/0/0/11 | 6/59/17/11 |
| arena | c10cur | c10gh | c10cur | 115 | by elimination | 7/76/20/15 | 2/2/1/6 |
| arena | c10gh | gptbot | c10gh | 106 | by elimination | 9/68/18/10 | 6/6/1/11 |
| arena | gptbot | c10gh | gptbot | 113 | by elimination | 15/83/15/21 | 5/5/1/12 |
| arena | c10gh | botv3 | c10gh | 20 | by elimination | 6/23/4/6 | 12/12/1/12 |
| arena | botv3 | c10gh | c10gh | 20 | by elimination | 10/10/1/10 | 5/16/4/5 |
| arena | c10cur | gptbot | c10cur | 141 | by elimination | 9/77/19/9 | 5/5/1/13 |
| arena | gptbot | c10cur | c10cur | 128 | by elimination | 4/4/1/10 | 8/77/23/11 |
| arena | c10cur | botv3 | c10cur | 17 | by elimination | 6/17/4/6 | 0/0/0/7 |
| arena | botv3 | c10cur | c10cur | 15 | by elimination | 9/9/1/9 | 3/9/4/5 |
| arena | gptbot | botv3 | gptbot | 16 | by elimination | 3/5/2/4 | 8/8/1/8 |
| arena | botv3 | gptbot | gptbot | 19 | by elimination | 10/10/1/10 | 3/13/5/4 |
| autarky | c10gh | c10cur | c10gh | 500 | on length | 13/99/15/17 | 7/56/15/17 |
| autarky | c10cur | c10gh | c10cur | 500 | on length | 21/134/17/22 | 6/62/17/16 |
| autarky | c10gh | gptbot | c10gh | 500 | on length | 68/209/20/68 | 2/2/1/15 |
| autarky | gptbot | c10gh | c10gh | 241 | by elimination | 0/0/0/15 | 37/97/17/37 |
| autarky | c10gh | botv3 | botv3 | 500 | on length | 10/131/23/17 | 29/48/3/65 |
| autarky | botv3 | c10gh | botv3 | 500 | on length | 60/108/4/60 | 20/130/22/20 |
| autarky | c10cur | gptbot | c10cur | 500 | on length | 14/152/19/22 | 7/31/9/15 |
| autarky | gptbot | c10cur | c10cur | 329 | by elimination | 3/3/1/15 | 8/72/18/16 |
| autarky | c10cur | botv3 | botv3 | 500 | on length | 13/155/25/24 | 70/89/3/70 |
| autarky | botv3 | c10cur | botv3 | 500 | on length | 17/22/3/35 | 12/119/21/16 |
| autarky | gptbot | botv3 | botv3 | 500 | on length | 28/114/15/28 | 32/51/3/46 |
| autarky | botv3 | gptbot | botv3 | 500 | on length | 65/84/3/65 | 22/95/10/25 |
| big_empty | c10gh | c10cur | c10cur | 500 | on length) (1m28s | 64/739/47/77 | 68/862/58/79 |
| big_empty | c10cur | c10gh | c10gh | 500 | on length) (1m41s | 49/721/54/69 | 51/726/45/62 |
| big_empty | c10gh | gptbot | c10gh | 500 | on length) (1m21s | 100/1190/64/102 | 15/274/47/33 |
| big_empty | gptbot | c10gh | c10gh | 500 | on length) (1m15s | 29/459/56/33 | 126/1102/58/126 |
| big_empty | c10gh | botv3 | botv3 | 500 | on length) (1m10s | 57/1353/64/93 | 126/158/3/128 |
| big_empty | botv3 | c10gh | c10gh | 500 | on length) (1m14s | 67/125/7/90 | 88/1493/64/109 |
| big_empty | c10cur | gptbot | c10cur | 500 | on length) (1m18s | 81/1149/52/86 | 33/443/56/54 |
| big_empty | gptbot | c10cur | c10cur | 500 | on length) (1m16s | 28/513/57/51 | 77/897/46/100 |
| big_empty | c10cur | botv3 | c10cur | 500 | on length) (1m10s | 77/1273/64/96 | 25/124/13/89 |
| big_empty | botv3 | c10cur | c10cur | 257 | by elimination | 0/0/0/64 | 83/1105/26/83 |
| big_empty | gptbot | botv3 | botv3 | 500 | on length | 64/980/63/92 | 205/388/3/205 |
| big_empty | botv3 | gptbot | botv3 | 500 | on length | 139/215/8/139 | 55/1269/63/87 |
| default | c10gh | c10cur | c10cur | 500 | on length | 8/41/11/8 | 11/72/10/13 |
| default | c10cur | c10gh | c10gh | 500 | on length | 11/61/8/17 | 25/53/7/27 |
| default | c10gh | gptbot | c10gh | 500 | on length | 24/160/20/25 | 6/24/6/16 |
| default | gptbot | c10gh | c10gh | 438 | by elimination | 0/0/0/10 | 13/105/17/21 |
| default | c10gh | botv3 | c10gh | 292 | by elimination | 9/84/17/9 | 0/0/0/39 |
| default | botv3 | c10gh | c10gh | 171 | by elimination | 21/21/1/21 | 15/85/16/15 |
| default | c10cur | gptbot | c10cur | 500 | on length | 31/172/20/32 | 7/26/5/9 |
| default | gptbot | c10cur | c10cur | 500 | on length | 9/35/8/12 | 14/128/18/28 |
| default | c10cur | botv3 | c10cur | 412 | by elimination | 18/160/19/18 | 0/0/0/53 |
| default | botv3 | c10cur | c10cur | 400 | by elimination | 0/0/0/40 | 11/146/23/13 |
| default | gptbot | botv3 | gptbot | 215 | by elimination | 20/113/15/21 | 20/20/1/28 |
| default | botv3 | gptbot | gptbot | 111 | by elimination | 10/10/1/16 | 11/56/14/11 |
| default_small | c10gh | c10cur | c10cur | 491 | by elimination | 3/3/1/5 | 8/119/33/16 |
| default_small | c10cur | c10gh | c10cur | 500 | on length | 15/107/17/15 | 5/10/3/9 |
| default_small | c10gh | gptbot | c10gh | 231 | by elimination | 8/69/19/8 | 0/0/0/7 |
| default_small | gptbot | c10gh | c10gh | 202 | by elimination | 3/3/1/6 | 7/73/17/12 |
| default_small | c10gh | botv3 | c10gh | 101 | by elimination | 5/43/16/5 | 16/16/1/16 |
| default_small | botv3 | c10gh | c10gh | 72 | by elimination | 0/0/0/11 | 9/50/17/9 |
| default_small | c10cur | gptbot | c10cur | 240 | by elimination | 10/68/17/10 | 6/6/1/11 |
| default_small | gptbot | c10cur | c10cur | 225 | by elimination | 0/0/0/6 | 10/68/17/13 |
| default_small | c10cur | botv3 | c10cur | 34 | by elimination | 3/9/4/4 | 6/6/1/6 |
| default_small | botv3 | c10cur | c10cur | 34 | by elimination | 8/8/1/8 | 4/17/7/4 |
| default_small | gptbot | botv3 | gptbot | 92 | by elimination | 5/51/15/5 | 11/11/1/11 |
| default_small | botv3 | gptbot | gptbot | 40 | by elimination | 8/8/1/8 | 4/21/8/4 |
| devil | c10gh | c10cur | c10cur | 500 | on length | 7/162/44/12 | 8/49/12/11 |
| devil | c10cur | c10gh | c10cur | 500 | on length | 17/131/30/17 | 7/41/9/19 |
| devil | c10gh | gptbot | c10gh | 362 | by elimination | 10/203/42/15 | 0/0/0/9 |
| devil | gptbot | c10gh | gptbot | 500 | on length | 16/89/21/16 | 10/29/5/10 |
| devil | c10gh | botv3 | c10gh | 93 | by elimination | 7/39/13/7 | 14/14/1/23 |
| devil | botv3 | c10gh | c10gh | 272 | by elimination | 0/0/0/29 | 12/135/32/22 |
| devil | c10cur | gptbot | c10cur | 500 | on length | 12/225/56/15 | 5/7/2/11 |
| devil | gptbot | c10cur | gptbot | 500 | on length | 9/64/14/15 | 8/121/30/24 |
| devil | c10cur | botv3 | c10cur | 86 | by elimination | 9/89/25/11 | 2/2/1/15 |
| devil | botv3 | c10cur | c10cur | 118 | by elimination | 0/0/0/15 | 11/125/22/12 |
| devil | gptbot | botv3 | gptbot | 65 | by elimination | 6/40/13/6 | 21/21/1/21 |
| devil | botv3 | gptbot | botv3 | 500 | on length | 18/50/4/23 | 6/164/47/21 |
| dilemma | c10gh | c10cur | c10cur | 500 | on length | 2/2/1/13 | 13/60/15/13 |
| dilemma | c10cur | c10gh | c10cur | 500 | on length | 16/35/4/16 | 5/5/1/13 |
| dilemma | c10gh | gptbot | c10gh | 500 | on length | 8/76/20/13 | 3/3/1/13 |
| dilemma | gptbot | c10gh | c10gh | 500 | on length | 2/4/2/13 | 8/71/20/13 |
| dilemma | c10gh | botv3 | botv3 | 500 | on length | 13/48/12/13 | 23/57/4/23 |
| dilemma | botv3 | c10gh | botv3 | 500 | on length | 15/49/4/15 | 7/57/17/13 |
| dilemma | c10cur | gptbot | c10cur | 500 | on length | 8/73/21/13 | 3/6/2/13 |
| dilemma | gptbot | c10cur | c10cur | 500 | on length | 3/6/2/13 | 13/77/19/13 |
| dilemma | c10cur | botv3 | botv3 | 500 | on length | 8/40/11/13 | 17/52/4/17 |
| dilemma | botv3 | c10cur | botv3 | 500 | on length | 17/58/4/17 | 8/51/13/13 |
| dilemma | gptbot | botv3 | gptbot | 500 | on length | 47/51/2/47 | 25/51/3/27 |
| dilemma | botv3 | gptbot | botv3 | 500 | on length | 22/58/4/22 | 13/38/6/13 |
| help | c10gh | c10cur | c10cur | 500 | on length) (3m33s | 78/1070/65/151 | 70/1209/65/154 |
| help | c10cur | c10gh | c10cur | 500 | on length) (3m34s | 80/1260/67/110 | 52/1124/62/112 |
| help | c10gh | gptbot | c10gh | 500 | on length) (3m19s | 78/1298/67/114 | 66/1073/67/106 |
| help | gptbot | c10gh | c10gh | 500 | on length) (3m16s | 39/997/67/230 | 118/1633/66/239 |
| help | c10gh | botv3 | botv3 | 500 | on length) (2m37s | 86/1344/67/188 | 301/1218/67/304 |
| help | botv3 | c10gh | c10gh | 500 | on length) (1m48s | 15/15/1/354 | 115/2132/64/166 |
| help | c10cur | gptbot | gptbot | 500 | on length) (3m18s | 53/1175/66/127 | 53/1148/66/151 |
| help | gptbot | c10cur | gptbot | 500 | on length) (3m17s | 84/1116/63/120 | 73/1236/65/133 |
| help | c10cur | botv3 | botv3 | 500 | on length) (2m02s | 79/1414/64/197 | 226/891/21/230 |
| help | botv3 | c10cur | botv3 | 500 | on length) (2m09s | 287/741/18/290 | 157/1643/64/222 |
| help | gptbot | botv3 | botv3 | 500 | on length) (1m45s | 79/1146/66/255 | 402/1544/30/408 |
| help | botv3 | gptbot | botv3 | 500 | on length) (2m24s | 102/1715/67/294 | 50/1055/67/178 |
| queen_of_spades | c10gh | c10cur | c10gh | 500 | on length | 13/33/5/16 | 11/51/12/13 |
| queen_of_spades | c10cur | c10gh | c10gh | 500 | on length | 14/58/9/22 | 15/32/6/15 |
| queen_of_spades | c10gh | gptbot | c10gh | 303 | by elimination | 9/93/20/12 | 5/5/1/10 |
| queen_of_spades | gptbot | c10gh | c10gh | 472 | by elimination | 3/3/1/11 | 24/113/21/26 |
| queen_of_spades | c10gh | botv3 | c10gh | 500 | on length | 17/133/20/18 | 4/4/1/20 |
| queen_of_spades | botv3 | c10gh | c10gh | 131 | by elimination | 8/8/1/19 | 4/27/10/10 |
| queen_of_spades | c10cur | gptbot | c10cur | 500 | on length | 10/91/19/22 | 4/19/6/9 |
| queen_of_spades | gptbot | c10cur | c10cur | 500 | on length | 2/2/1/9 | 21/135/23/21 |
| queen_of_spades | c10cur | botv3 | c10cur | 500 | on length | 11/109/21/13 | 4/4/1/32 |
| queen_of_spades | botv3 | c10cur | c10cur | 500 | on length | 5/5/1/31 | 14/148/26/19 |
| queen_of_spades | gptbot | botv3 | gptbot | 190 | by elimination | 7/51/14/13 | 18/18/1/23 |
| queen_of_spades | botv3 | gptbot | gptbot | 396 | by elimination | 12/12/1/51 | 14/96/16/14 |
| schooltime | c10gh | c10cur | c10gh | 500 | on length | 27/89/10/98 | 21/117/15/21 |
| schooltime | c10cur | c10gh | c10cur | 500 | on length | 25/77/11/27 | 18/122/13/20 |
| schooltime | c10gh | gptbot | c10gh | 500 | on length | 22/290/41/32 | 8/33/6/15 |
| schooltime | gptbot | c10gh | c10gh | 456 | by elimination | 0/0/0/10 | 88/331/30/88 |
| schooltime | c10gh | botv3 | botv3 | 500 | on length | 28/300/46/28 | 153/155/2/155 |
| schooltime | botv3 | c10gh | c10gh | 449 | by elimination | 0/0/0/70 | 59/424/61/68 |
| schooltime | c10cur | gptbot | c10cur | 478 | by elimination | 25/252/30/25 | 12/12/1/16 |
| schooltime | gptbot | c10cur | c10cur | 500 | on length | 3/3/1/7 | 20/367/55/31 |
| schooltime | c10cur | botv3 | botv3 | 500 | on length | 22/326/43/24 | 67/157/5/113 |
| schooltime | botv3 | c10cur | c10cur | 500 | on length | 17/34/2/98 | 53/469/63/77 |
| schooltime | gptbot | botv3 | botv3 | 500 | on length | 14/161/32/24 | 122/233/4/122 |
| schooltime | botv3 | gptbot | gptbot | 349 | by elimination | 34/34/1/34 | 16/216/53/41 |
| stronghold | c10gh | c10cur | c10gh | 500 | on length | 9/81/21/11 | 8/84/23/10 |
| stronghold | c10cur | c10gh | c10gh | 500 | on length | 7/107/26/14 | 9/93/21/10 |
| stronghold | c10gh | gptbot | c10gh | 500 | on length | 10/103/27/14 | 9/67/14/14 |
| stronghold | gptbot | c10gh | gptbot | 500 | on length | 25/102/18/45 | 8/79/22/11 |
| stronghold | c10gh | botv3 | botv3 | 500 | on length | 8/109/30/14 | 80/80/1/80 |
| stronghold | botv3 | c10gh | botv3 | 500 | on length | 96/224/3/96 | 9/82/20/11 |
| stronghold | c10cur | gptbot | gptbot | 500 | on length | 5/106/33/10 | 9/65/16/13 |
| stronghold | gptbot | c10cur | gptbot | 500 | on length | 18/84/13/46 | 7/82/21/10 |
| stronghold | c10cur | botv3 | botv3 | 500 | on length | 9/104/31/10 | 72/72/1/72 |
| stronghold | botv3 | c10cur | botv3 | 500 | on length | 144/172/2/146 | 7/80/22/14 |
| stronghold | gptbot | botv3 | botv3 | 500 | on length | 6/63/16/15 | 67/67/1/69 |
| stronghold | botv3 | gptbot | botv3 | 500 | on length | 80/95/3/80 | 11/62/14/12 |
| trauma | c10gh | c10cur | c10gh | 500 | on length | 6/40/13/6 | 6/30/10/6 |
| trauma | c10cur | c10gh | c10cur | 500 | on length | 5/34/11/5 | 4/29/9/4 |
| trauma | c10gh | gptbot | gptbot | 500 | on length | 3/31/11/4 | 8/37/9/10 |
| trauma | gptbot | c10gh | gptbot | 500 | on length | 7/59/17/11 | 5/31/9/5 |
| trauma | c10gh | botv3 | botv3 | 500 | on length | 4/31/11/4 | 12/22/3/12 |
| trauma | botv3 | c10gh | botv3 | 500 | on length | 12/12/1/13 | 4/34/12/4 |
| trauma | c10cur | gptbot | gptbot | 500 | on length | 4/28/10/4 | 9/30/7/9 |
| trauma | gptbot | c10cur | gptbot | 500 | on length | 11/72/19/13 | 4/26/10/6 |
| trauma | c10cur | botv3 | botv3 | 500 | on length | 5/34/12/5 | 40/40/1/40 |
| trauma | botv3 | c10cur | botv3 | 500 | on length | 37/37/1/37 | 5/30/9/5 |
| trauma | gptbot | botv3 | botv3 | 500 | on length | 9/28/5/10 | 38/38/1/41 |
| trauma | botv3 | gptbot | botv3 | 500 | on length | 23/23/1/23 | 10/32/6/10 |
| trophy | c10gh | c10cur | c10cur | 500 | on length | 18/92/12/20 | 14/76/12/18 |
| trophy | c10cur | c10gh | c10gh | 500 | on length | 10/66/11/14 | 14/129/19/16 |
| trophy | c10gh | gptbot | c10gh | 233 | by elimination | 19/162/24/19 | 3/3/1/7 |
| trophy | gptbot | c10gh | c10gh | 465 | by elimination | 0/0/0/21 | 19/168/22/26 |
| trophy | c10gh | botv3 | c10gh | 76 | by elimination | 4/45/16/6 | 16/16/1/16 |
| trophy | botv3 | c10gh | c10gh | 36 | by elimination | 8/8/1/8 | 3/13/6/4 |
| trophy | c10cur | gptbot | c10cur | 500 | on length | 16/192/26/21 | 7/16/5/12 |
| trophy | gptbot | c10cur | c10cur | 500 | on length | 5/16/4/14 | 22/220/29/22 |
| trophy | c10cur | botv3 | c10cur | 99 | by elimination | 16/91/17/16 | 10/10/1/26 |
| trophy | botv3 | c10cur | c10cur | 62 | by elimination | 0/0/0/20 | 4/34/14/5 |
| trophy | gptbot | botv3 | gptbot | 105 | by elimination | 19/103/15/19 | 0/0/0/20 |
| trophy | botv3 | gptbot | gptbot | 83 | by elimination | 23/23/1/23 | 5/35/13/5 |
