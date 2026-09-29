# Tournament 20260929-165036 enemypearl-base-pre

- status: done
- bots: botv3_base, botv3_pre
- maps: Colosseum, arena, autarky, big_empty, default, default_small, devil, dilemma, help, queen_of_spades, schooltime, stronghold, trauma, trophy
- repeats: 7
- matches: 196
- errors: 0
- wall time: 151.6s

## Leaderboard

win = 1, draw = 0.5. Points as A/B show colour dependence.

| # | bot | played | wins | draws | losses | points | win rate | 95% CI | pts as A | pts as B |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | botv3_pre | 196 | 105 | 1 | 90 | 105.5 | 53.6% | 47–60% | 45.5 | 60 |
| 2 | botv3_base | 196 | 90 | 1 | 105 | 90.5 | 45.9% | 39–53% | 38 | 52.5 |

## Head to head

row vs column: wins-draws-losses (points).

| bot \ vs | botv3_pre | botv3_base |
|---|---|---|
| botv3_pre | - | 105-1-90 (105.5) |
| botv3_base | 90-1-105 (90.5) | - |

## Per map

points / games played.

| map | botv3_pre | botv3_base |
|---|---|---|
| Colosseum | 7.5/14 | 6.5/14 |
| arena | 9/14 | 5/14 |
| autarky | 12/14 | 2/14 |
| big_empty | 10/14 | 4/14 |
| default | 4/14 | 10/14 |
| default_small | 11/14 | 3/14 |
| devil | 5/14 | 9/14 |
| dilemma | 6/14 | 8/14 |
| help | 7/14 | 7/14 |
| queen_of_spades | 6/14 | 8/14 |
| schooltime | 6/14 | 8/14 |
| stronghold | 9/14 | 5/14 |
| trauma | 6/14 | 8/14 |
| trophy | 7/14 | 7/14 |

## Deaths by reason

| bot | hit a wall | hit another dragon | hit itself | lost a head-to-head | no valid action | total |
|---|---|---|---|---|---|---|
| botv3_pre | 7469 | 7420 | 8 | 2640 | 1427 | 18964 |
| botv3_base | 7817 | 8786 | 13 | 3298 | 1699 | 21613 |

## Dragons

dragons fielded (split children included) and "hit itself" deaths per dragon.

| bot | dragons | hit itself | self-hits per dragon |
|---|---|---|---|
| botv3_pre | 19339 | 8 | 0.000 |
| botv3_base | 21995 | 13 | 0.001 |

## Games

lengths at the end as longest/total/alive/peak (peak: the longest any dragon of that side was at any round).

| map | A | B | winner | rounds | reason | A lengths | B lengths |
|---|---|---|---|---|---|---|---|
| Colosseum | botv3_base | botv3_pre | botv3_pre | 140 | by elimination | 66/66/1/66 | 83/83/1/84 |
| Colosseum | botv3_pre | botv3_base | botv3_base | 136 | by elimination | 53/53/1/53 | 69/101/2/69 |
| arena | botv3_base | botv3_pre | botv3_base | 500 | on length | 65/65/1/70 | 31/31/1/34 |
| arena | botv3_pre | botv3_base | botv3_pre | 318 | by elimination | 21/118/13/39 | 3/3/1/54 |
| autarky | botv3_base | botv3_pre | botv3_pre | 500 | on length | 28/28/1/28 | 77/126/4/77 |
| autarky | botv3_pre | botv3_base | botv3_pre | 500 | on length | 67/124/4/67 | 63/63/1/64 |
| big_empty | botv3_base | botv3_pre | botv3_pre | 500 | on length | 275/515/2/275 | 279/719/3/279 |
| big_empty | botv3_pre | botv3_base | botv3_pre | 500 | on length | 276/522/2/276 | 261/546/3/261 |
| default | botv3_base | botv3_pre | botv3_pre | 500 | on length | 74/74/1/74 | 80/138/2/80 |
| default | botv3_pre | botv3_base | botv3_pre | 500 | on length | 86/164/2/86 | 75/75/1/76 |
| default_small | botv3_base | botv3_pre | botv3_pre | 471 | by elimination | 16/16/1/33 | 32/46/3/32 |
| default_small | botv3_pre | botv3_base | botv3_base | 493 | by elimination | 34/34/1/34 | 34/34/1/34 |
| devil | botv3_base | botv3_pre | botv3_pre | 500 | on length | 36/62/2/36 | 47/47/1/47 |
| devil | botv3_pre | botv3_base | botv3_pre | 500 | on length | 47/47/1/47 | 40/66/2/41 |
| dilemma | botv3_base | botv3_pre | botv3_pre | 460 | by elimination | 18/18/1/18 | 27/27/1/27 |
| dilemma | botv3_pre | botv3_base | botv3_base | 470 | by elimination | 23/23/1/23 | 26/26/1/26 |
| help | botv3_base | botv3_pre | botv3_pre | 500 | on length | 479/1351/4/479 | 492/1227/3/492 |
| help | botv3_pre | botv3_base | botv3_base | 500 | on length | 437/1787/9/437 | 471/967/6/471 |
| queen_of_spades | botv3_base | botv3_pre | botv3_base | 455 | by elimination | 45/112/3/49 | 16/16/1/39 |
| queen_of_spades | botv3_pre | botv3_base | botv3_base | 500 | on length | 37/99/3/37 | 58/99/3/58 |
| schooltime | botv3_base | botv3_pre | botv3_base | 500 | on length | 112/171/2/112 | 108/138/2/132 |
| schooltime | botv3_pre | botv3_base | botv3_base | 500 | on length | 169/169/1/169 | 169/169/1/169 |
| stronghold | botv3_base | botv3_pre | botv3_pre | 500 | on length | 67/132/2/82 | 122/191/2/122 |
| stronghold | botv3_pre | botv3_base | botv3_pre | 500 | on length | 120/138/2/121 | 105/105/1/105 |
| trauma | botv3_base | botv3_pre | botv3_pre | 500 | on length | 27/29/2/29 | 41/41/1/41 |
| trauma | botv3_pre | botv3_base | botv3_base | 500 | on length | 7/7/1/13 | 50/50/1/50 |
| trophy | botv3_base | botv3_pre | botv3_pre | 500 | on length | 63/63/1/63 | 76/116/2/76 |
| trophy | botv3_pre | botv3_base | botv3_base | 500 | on length | 91/91/1/91 | 103/103/1/103 |
| Colosseum | botv3_base | botv3_pre | botv3_pre | 92 | by elimination | 50/50/1/50 | 48/48/1/48 |
| Colosseum | botv3_pre | botv3_base | draw | 31 | both teams eliminated | 14/14/1/14 | 13/13/1/13 |
| arena | botv3_base | botv3_pre | botv3_base | 184 | by elimination | 13/74/13/41 | 0/0/0/38 |
| arena | botv3_pre | botv3_base | botv3_base | 437 | by elimination | 16/16/1/42 | 16/16/1/30 |
| autarky | botv3_base | botv3_pre | botv3_pre | 493 | by elimination | 85/85/1/85 | 87/87/1/87 |
| autarky | botv3_pre | botv3_base | botv3_pre | 500 | on length | 76/76/1/76 | 73/92/3/73 |
| big_empty | botv3_base | botv3_pre | botv3_pre | 500 | on length | 249/249/1/249 | 276/750/3/276 |
| big_empty | botv3_pre | botv3_base | botv3_pre | 500 | on length | 269/790/3/269 | 249/722/3/249 |
| default | botv3_base | botv3_pre | botv3_base | 464 | by elimination | 75/75/1/75 | 58/58/1/58 |
| default | botv3_pre | botv3_base | botv3_base | 500 | on length | 76/76/1/76 | 109/109/1/109 |
| default_small | botv3_base | botv3_pre | botv3_pre | 456 | by elimination | 11/11/1/28 | 26/61/3/29 |
| default_small | botv3_pre | botv3_base | botv3_pre | 476 | by elimination | 31/31/1/34 | 23/23/1/23 |
| devil | botv3_base | botv3_pre | botv3_base | 500 | on length | 53/53/1/53 | 48/48/1/48 |
| devil | botv3_pre | botv3_base | botv3_base | 500 | on length | 52/52/1/52 | 80/110/2/80 |
| dilemma | botv3_base | botv3_pre | botv3_pre | 500 | on length | 25/25/1/25 | 27/53/3/27 |
| dilemma | botv3_pre | botv3_base | botv3_base | 487 | by elimination | 26/26/1/26 | 32/32/1/32 |
| help | botv3_base | botv3_pre | botv3_base | 500 | on length | 469/2071/10/469 | 453/1278/5/453 |
| help | botv3_pre | botv3_base | botv3_pre | 500 | on length | 491/1371/3/491 | 476/1391/7/476 |
| queen_of_spades | botv3_base | botv3_pre | botv3_base | 426 | by elimination | 56/56/1/56 | 52/52/1/55 |
| queen_of_spades | botv3_pre | botv3_base | botv3_pre | 500 | on length | 55/74/2/55 | 55/55/1/55 |
| schooltime | botv3_base | botv3_pre | botv3_pre | 500 | on length | 75/75/1/75 | 100/100/1/100 |
| schooltime | botv3_pre | botv3_base | botv3_base | 500 | on length | 72/129/2/72 | 119/344/4/119 |
| stronghold | botv3_base | botv3_pre | botv3_base | 500 | on length | 105/105/1/105 | 102/102/1/105 |
| stronghold | botv3_pre | botv3_base | botv3_pre | 500 | on length | 119/219/2/119 | 52/52/1/52 |
| trauma | botv3_base | botv3_pre | botv3_pre | 500 | on length | 22/55/3/22 | 31/52/2/36 |
| trauma | botv3_pre | botv3_base | botv3_base | 500 | on length | 29/29/1/33 | 46/60/2/48 |
| trophy | botv3_base | botv3_pre | botv3_base | 500 | on length | 116/116/1/116 | 57/57/1/80 |
| trophy | botv3_pre | botv3_base | botv3_base | 500 | on length | 98/98/1/98 | 106/128/2/106 |
| Colosseum | botv3_base | botv3_pre | botv3_pre | 109 | by elimination | 41/41/1/41 | 55/60/2/55 |
| Colosseum | botv3_pre | botv3_base | botv3_base | 81 | by elimination | 39/39/1/39 | 49/49/1/49 |
| arena | botv3_base | botv3_pre | botv3_pre | 443 | by elimination | 15/15/1/59 | 30/52/2/39 |
| arena | botv3_pre | botv3_base | botv3_pre | 241 | by elimination | 20/75/15/44 | 0/0/0/24 |
| autarky | botv3_base | botv3_pre | botv3_pre | 500 | on length | 60/93/2/60 | 83/83/1/83 |
| autarky | botv3_pre | botv3_base | botv3_base | 500 | on length | 65/114/2/65 | 73/92/3/73 |
| big_empty | botv3_base | botv3_pre | botv3_pre | 500 | on length | 282/674/3/282 | 285/716/3/285 |
| big_empty | botv3_pre | botv3_base | botv3_base | 500 | on length | 232/600/4/232 | 285/802/3/285 |
| default | botv3_base | botv3_pre | botv3_base | 500 | on length | 92/117/2/92 | 70/101/2/70 |
| default | botv3_pre | botv3_base | botv3_base | 470 | by elimination | 48/48/1/48 | 62/200/5/62 |
| default_small | botv3_base | botv3_pre | botv3_pre | 476 | by elimination | 13/13/1/20 | 33/33/1/33 |
| default_small | botv3_pre | botv3_base | botv3_base | 500 | on length | 27/49/2/27 | 34/34/1/34 |
| devil | botv3_base | botv3_pre | botv3_base | 500 | on length | 49/89/2/49 | 39/76/2/39 |
| devil | botv3_pre | botv3_base | botv3_base | 500 | on length | 39/39/1/39 | 55/92/2/55 |
| dilemma | botv3_base | botv3_pre | botv3_base | 453 | by elimination | 22/22/1/22 | 21/21/1/21 |
| dilemma | botv3_pre | botv3_base | botv3_pre | 499 | by elimination | 34/34/1/34 | 13/13/1/15 |
| help | botv3_base | botv3_pre | botv3_base | 500 | on length | 491/2244/17/491 | 371/1363/6/371 |
| help | botv3_pre | botv3_base | botv3_pre | 500 | on length | 447/1476/4/447 | 345/784/4/345 |
| queen_of_spades | botv3_base | botv3_pre | botv3_pre | 500 | on length | 24/33/2/24 | 43/100/3/43 |
| queen_of_spades | botv3_pre | botv3_base | botv3_base | 500 | on length | 27/27/1/27 | 29/98/5/29 |
| schooltime | botv3_base | botv3_pre | botv3_pre | 500 | on length | 103/103/1/103 | 142/142/1/142 |
| schooltime | botv3_pre | botv3_base | botv3_base | 500 | on length | 74/118/2/74 | 117/195/2/117 |
| stronghold | botv3_base | botv3_pre | botv3_pre | 500 | on length | 47/47/1/49 | 136/149/2/136 |
| stronghold | botv3_pre | botv3_base | botv3_base | 500 | on length | 73/133/3/75 | 117/129/2/121 |
| trauma | botv3_base | botv3_pre | botv3_pre | 500 | on length | 29/44/2/30 | 38/73/3/38 |
| trauma | botv3_pre | botv3_base | botv3_base | 500 | on length | 24/24/1/24 | 33/33/1/33 |
| trophy | botv3_base | botv3_pre | botv3_base | 500 | on length | 105/211/3/105 | 84/84/1/84 |
| trophy | botv3_pre | botv3_base | botv3_pre | 302 | by elimination | 90/144/2/90 | 87/89/2/89 |
| Colosseum | botv3_base | botv3_pre | botv3_base | 162 | by elimination | 50/92/5/53 | 73/73/1/75 |
| Colosseum | botv3_pre | botv3_base | botv3_pre | 76 | by elimination | 34/34/1/34 | 46/46/1/46 |
| arena | botv3_base | botv3_pre | botv3_pre | 434 | by elimination | 7/7/1/30 | 13/13/1/49 |
| arena | botv3_pre | botv3_base | botv3_pre | 426 | by elimination | 11/66/11/42 | 4/4/1/42 |
| autarky | botv3_base | botv3_pre | botv3_pre | 500 | on length | 62/81/3/64 | 65/123/4/65 |
| autarky | botv3_pre | botv3_base | botv3_pre | 500 | on length | 67/105/2/67 | 61/95/4/61 |
| big_empty | botv3_base | botv3_pre | botv3_base | 500 | on length | 259/458/2/259 | 257/723/3/257 |
| big_empty | botv3_pre | botv3_base | botv3_pre | 500 | on length | 270/729/3/270 | 254/499/2/254 |
| default | botv3_base | botv3_pre | botv3_base | 500 | on length | 72/126/2/74 | 69/121/2/69 |
| default | botv3_pre | botv3_base | botv3_base | 500 | on length | 111/111/1/111 | 125/125/1/127 |
| default_small | botv3_base | botv3_pre | botv3_pre | 436 | by elimination | 7/7/1/19 | 16/53/5/30 |
| default_small | botv3_pre | botv3_base | botv3_pre | 495 | by elimination | 40/40/1/40 | 27/27/1/27 |
| devil | botv3_base | botv3_pre | botv3_base | 500 | on length | 55/62/2/55 | 31/31/1/31 |
| devil | botv3_pre | botv3_base | botv3_base | 500 | on length | 39/78/2/39 | 61/61/1/61 |
| dilemma | botv3_base | botv3_pre | botv3_base | 476 | by elimination | 29/29/1/29 | 17/17/1/23 |
| dilemma | botv3_pre | botv3_base | botv3_base | 500 | on length | 17/17/1/24 | 38/38/1/38 |
| help | botv3_base | botv3_pre | botv3_pre | 500 | on length | 344/1268/7/349 | 402/1858/9/406 |
| help | botv3_pre | botv3_base | botv3_base | 500 | on length | 343/1103/6/348 | 489/2093/6/489 |
| queen_of_spades | botv3_base | botv3_pre | botv3_pre | 497 | by elimination | 62/62/1/62 | 69/69/1/69 |
| queen_of_spades | botv3_pre | botv3_base | botv3_base | 500 | on length | 26/26/1/48 | 79/79/1/79 |
| schooltime | botv3_base | botv3_pre | botv3_base | 500 | on length | 172/279/2/172 | 78/78/1/80 |
| schooltime | botv3_pre | botv3_base | botv3_base | 500 | on length | 91/91/1/103 | 130/206/3/130 |
| stronghold | botv3_base | botv3_pre | botv3_base | 265 | by elimination | 67/118/2/67 | 71/102/2/71 |
| stronghold | botv3_pre | botv3_base | botv3_pre | 500 | on length | 149/172/2/151 | 80/97/2/81 |
| trauma | botv3_base | botv3_pre | botv3_base | 500 | on length | 45/58/3/45 | 37/37/1/37 |
| trauma | botv3_pre | botv3_base | botv3_base | 500 | on length | 30/30/1/30 | 33/33/1/33 |
| trophy | botv3_base | botv3_pre | botv3_base | 490 | by elimination | 74/182/3/74 | 49/49/1/49 |
| trophy | botv3_pre | botv3_base | botv3_pre | 500 | on length | 93/93/1/93 | 60/60/1/60 |
| Colosseum | botv3_base | botv3_pre | botv3_base | 28 | by elimination | 7/9/2/9 | 0/0/0/11 |
| Colosseum | botv3_pre | botv3_base | botv3_base | 156 | by elimination | 85/85/1/85 | 60/77/2/60 |
| arena | botv3_base | botv3_pre | botv3_pre | 430 | by elimination | 8/8/1/40 | 12/33/5/33 |
| arena | botv3_pre | botv3_base | botv3_pre | 431 | by elimination | 62/62/1/63 | 26/26/1/48 |
| autarky | botv3_base | botv3_pre | botv3_pre | 469 | by elimination | 18/18/1/18 | 69/144/5/69 |
| autarky | botv3_pre | botv3_base | botv3_pre | 500 | on length | 59/78/3/59 | 57/111/3/57 |
| big_empty | botv3_base | botv3_pre | botv3_base | 500 | on length | 244/467/2/244 | 234/607/3/234 |
| big_empty | botv3_pre | botv3_base | botv3_pre | 500 | on length | 256/676/3/256 | 224/847/5/224 |
| default | botv3_base | botv3_pre | botv3_base | 462 | by elimination | 70/147/3/70 | 6/6/1/63 |
| default | botv3_pre | botv3_base | botv3_pre | 500 | on length | 83/157/2/83 | 77/77/1/77 |
| default_small | botv3_base | botv3_pre | botv3_base | 471 | by elimination | 30/30/1/35 | 23/23/1/23 |
| default_small | botv3_pre | botv3_base | botv3_pre | 500 | on length | 45/45/1/45 | 33/64/2/33 |
| devil | botv3_base | botv3_pre | botv3_pre | 500 | on length | 47/80/2/47 | 54/78/3/54 |
| devil | botv3_pre | botv3_base | botv3_pre | 500 | on length | 58/88/2/60 | 50/50/1/50 |
| dilemma | botv3_base | botv3_pre | botv3_pre | 481 | by elimination | 27/27/1/27 | 29/29/1/29 |
| dilemma | botv3_pre | botv3_base | botv3_pre | 500 | on length | 52/52/1/52 | 9/9/1/16 |
| help | botv3_base | botv3_pre | botv3_pre | 500 | on length | 329/1158/5/334 | 459/1216/7/459 |
| help | botv3_pre | botv3_base | botv3_base | 500 | on length | 366/910/4/366 | 491/1608/5/491 |
| queen_of_spades | botv3_base | botv3_pre | botv3_base | 500 | on length | 57/57/1/57 | 45/85/2/45 |
| queen_of_spades | botv3_pre | botv3_base | botv3_base | 500 | on length | 38/56/2/39 | 56/83/2/56 |
| schooltime | botv3_base | botv3_pre | botv3_pre | 418 | by elimination | 108/108/1/110 | 125/263/3/126 |
| schooltime | botv3_pre | botv3_base | botv3_base | 500 | on length | 75/119/3/78 | 97/221/3/97 |
| stronghold | botv3_base | botv3_pre | botv3_pre | 500 | on length | 92/230/4/92 | 114/114/1/114 |
| stronghold | botv3_pre | botv3_base | botv3_base | 500 | on length | 104/155/2/106 | 124/175/2/124 |
| trauma | botv3_base | botv3_pre | botv3_pre | 55 | by elimination | 5/5/1/11 | 5/10/2/5 |
| trauma | botv3_pre | botv3_base | botv3_base | 500 | on length | 42/58/2/42 | 46/46/1/46 |
| trophy | botv3_base | botv3_pre | botv3_base | 500 | on length | 82/82/1/82 | 80/127/2/80 |
| trophy | botv3_pre | botv3_base | botv3_pre | 496 | by elimination | 56/56/1/56 | 49/49/1/49 |
| Colosseum | botv3_base | botv3_pre | botv3_pre | 177 | by elimination | 2/2/1/86 | 76/85/2/77 |
| Colosseum | botv3_pre | botv3_base | botv3_pre | 122 | by elimination | 50/57/2/52 | 68/68/1/68 |
| arena | botv3_base | botv3_pre | botv3_pre | 438 | by elimination | 13/13/1/45 | 20/20/1/66 |
| arena | botv3_pre | botv3_base | botv3_base | 390 | by elimination | 0/0/0/52 | 12/66/13/23 |
| autarky | botv3_base | botv3_pre | botv3_pre | 500 | on length | 56/122/3/56 | 64/64/1/64 |
| autarky | botv3_pre | botv3_base | botv3_base | 500 | on length | 60/79/3/60 | 94/94/1/94 |
| big_empty | botv3_base | botv3_pre | botv3_pre | 500 | on length | 252/493/3/254 | 281/789/3/281 |
| big_empty | botv3_pre | botv3_base | botv3_base | 500 | on length | 243/437/2/243 | 267/960/4/267 |
| default | botv3_base | botv3_pre | botv3_base | 500 | on length | 66/109/2/66 | 46/46/1/46 |
| default | botv3_pre | botv3_base | botv3_base | 500 | on length | 49/49/1/49 | 90/223/4/90 |
| default_small | botv3_base | botv3_pre | botv3_pre | 463 | by elimination | 15/15/1/21 | 24/41/2/29 |
| default_small | botv3_pre | botv3_base | botv3_pre | 500 | on length | 48/48/1/48 | 17/17/1/27 |
| devil | botv3_base | botv3_pre | botv3_base | 432 | by elimination | 17/141/14/23 | 6/6/1/16 |
| devil | botv3_pre | botv3_base | botv3_pre | 500 | on length | 49/49/1/49 | 28/28/1/28 |
| dilemma | botv3_base | botv3_pre | botv3_pre | 471 | by elimination | 10/10/1/17 | 33/41/2/33 |
| dilemma | botv3_pre | botv3_base | botv3_base | 500 | on length | 30/56/3/30 | 31/31/1/31 |
| help | botv3_base | botv3_pre | botv3_pre | 500 | on length | 418/989/7/418 | 488/1518/6/488 |
| help | botv3_pre | botv3_base | botv3_base | 500 | on length | 400/2298/8/400 | 428/1898/10/432 |
| queen_of_spades | botv3_base | botv3_pre | botv3_pre | 500 | on length | 21/21/1/54 | 72/72/1/72 |
| queen_of_spades | botv3_pre | botv3_base | botv3_base | 500 | on length | 59/59/1/59 | 68/102/2/68 |
| schooltime | botv3_base | botv3_pre | botv3_pre | 500 | on length | 47/91/3/68 | 137/215/2/137 |
| schooltime | botv3_pre | botv3_base | botv3_pre | 500 | on length | 125/243/2/125 | 53/53/1/85 |
| stronghold | botv3_base | botv3_pre | botv3_base | 500 | on length | 124/302/5/124 | 71/71/1/71 |
| stronghold | botv3_pre | botv3_base | botv3_pre | 500 | on length | 71/105/2/71 | 33/45/2/38 |
| trauma | botv3_base | botv3_pre | botv3_pre | 500 | on length | 43/51/2/43 | 44/44/1/44 |
| trauma | botv3_pre | botv3_base | botv3_base | 500 | on length | 19/36/2/19 | 29/38/2/29 |
| trophy | botv3_base | botv3_pre | botv3_pre | 500 | on length | 57/57/1/82 | 77/80/2/77 |
| trophy | botv3_pre | botv3_base | botv3_base | 500 | on length | 43/43/1/43 | 48/76/2/48 |
| Colosseum | botv3_base | botv3_pre | botv3_base | 195 | by elimination | 51/87/4/61 | 65/67/2/66 |
| Colosseum | botv3_pre | botv3_base | botv3_pre | 153 | by elimination | 63/124/2/63 | 99/99/1/99 |
| arena | botv3_base | botv3_pre | botv3_pre | 433 | by elimination | 6/6/1/30 | 21/57/4/41 |
| arena | botv3_pre | botv3_base | botv3_base | 439 | by elimination | 15/15/1/41 | 22/40/2/43 |
| autarky | botv3_base | botv3_pre | botv3_pre | 500 | on length | 52/71/3/52 | 73/100/2/73 |
| autarky | botv3_pre | botv3_base | botv3_pre | 500 | on length | 61/124/3/61 | 61/61/1/61 |
| big_empty | botv3_base | botv3_pre | botv3_pre | 500 | on length | 274/567/3/274 | 276/505/2/276 |
| big_empty | botv3_pre | botv3_base | botv3_pre | 500 | on length | 275/735/4/275 | 258/717/3/258 |
| default | botv3_base | botv3_pre | botv3_base | 184 | by elimination | 40/72/2/40 | 23/35/2/23 |
| default | botv3_pre | botv3_base | botv3_pre | 500 | on length | 97/97/1/97 | 58/58/1/73 |
| default_small | botv3_base | botv3_pre | botv3_pre | 500 | on length | 24/46/2/25 | 36/36/1/36 |
| default_small | botv3_pre | botv3_base | botv3_pre | 482 | by elimination | 29/29/1/29 | 27/27/1/27 |
| devil | botv3_base | botv3_pre | botv3_base | 500 | on length | 44/78/2/44 | 30/30/1/30 |
| devil | botv3_pre | botv3_base | botv3_base | 444 | by elimination | 31/31/1/38 | 38/123/5/51 |
| dilemma | botv3_base | botv3_pre | botv3_base | 500 | on length | 30/30/1/30 | 24/24/1/24 |
| dilemma | botv3_pre | botv3_base | botv3_base | 494 | by elimination | 23/23/1/23 | 36/36/1/36 |
| help | botv3_base | botv3_pre | botv3_base | 500 | on length | 478/1367/4/478 | 351/1194/6/392 |
| help | botv3_pre | botv3_base | botv3_pre | 500 | on length | 474/1728/6/477 | 380/1326/7/383 |
| queen_of_spades | botv3_base | botv3_pre | botv3_pre | 468 | by elimination | 44/44/1/44 | 56/95/3/56 |
| queen_of_spades | botv3_pre | botv3_base | botv3_pre | 467 | by elimination | 78/78/1/78 | 47/47/1/47 |
| schooltime | botv3_base | botv3_pre | botv3_pre | 500 | on length | 53/105/2/59 | 159/282/3/159 |
| schooltime | botv3_pre | botv3_base | botv3_base | 500 | on length | 32/32/1/130 | 101/182/3/101 |
| stronghold | botv3_base | botv3_pre | botv3_pre | 500 | on length | 102/102/1/102 | 117/117/1/118 |
| stronghold | botv3_pre | botv3_base | botv3_pre | 500 | on length | 147/177/2/147 | 92/92/1/92 |
| trauma | botv3_base | botv3_pre | botv3_pre | 500 | on length | 32/59/2/32 | 40/51/3/42 |
| trauma | botv3_pre | botv3_base | botv3_base | 500 | on length | 29/29/1/29 | 48/48/1/48 |
| trophy | botv3_base | botv3_pre | botv3_pre | 500 | on length | 34/34/1/51 | 68/131/2/68 |
| trophy | botv3_pre | botv3_base | botv3_pre | 495 | by elimination | 101/166/2/101 | 47/47/1/77 |
