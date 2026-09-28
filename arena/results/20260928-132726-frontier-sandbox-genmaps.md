# Tournament 20260928-132726 frontier-sandbox-genmaps

- bots: frontier_new, explorer_old
- maps: g03_small_portals, g06_max_open, g07_max_maze, g09_portal_heavy, g19_portal_islands, g20_huge_portal_maze
- repeats: 3
- matches: 36
- errors: 0
- sandbox: yes
- wall time: 686.4s

## Leaderboard

win = 1, draw = 0.5. Points as A/B show colour dependence.

| # | bot | played | wins | draws | losses | points | win rate | pts as A | pts as B | max CPU pts/turn | mean CPU pts/turn |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | frontier_new | 36 | 19 | 0 | 17 | 19 | 52.8% | 8 | 11 | 99957260 | 22024176.3 |
| 2 | explorer_old | 36 | 17 | 0 | 19 | 17 | 47.2% | 7 | 10 | 99952200 | 22880144.8 |

## Head to head

row vs column: wins-draws-losses (points).

| bot \ vs | frontier_new | explorer_old |
|---|---|---|
| frontier_new | - | 19-0-17 (19) |
| explorer_old | 17-0-19 (17) | - |

## Per map

points / games played.

| map | frontier_new | explorer_old |
|---|---|---|
| g03_small_portals | 1/6 | 5/6 |
| g06_max_open | 4/6 | 2/6 |
| g07_max_maze | 5/6 | 1/6 |
| g09_portal_heavy | 3/6 | 3/6 |
| g19_portal_islands | 3/6 | 3/6 |
| g20_huge_portal_maze | 3/6 | 3/6 |

## Deaths by reason

| bot | hit a wall | hit another dragon | hit itself | lost a head-to-head | total |
|---|---|---|---|---|---|
| frontier_new | 794 | 2538 | 12 | 95 | 3439 |
| explorer_old | 994 | 2919 | 7 | 187 | 4107 |

## Dragons

dragons fielded (split children included) and "hit itself" deaths per dragon.

| bot | dragons | hit itself | self-hits per dragon |
|---|---|---|---|
| frontier_new | 3549 | 12 | 0.003 |
| explorer_old | 4251 | 7 | 0.002 |

## Sandbox CPU points

| bot | max/turn | mean/turn | turns sampled |
|---|---|---|---|
| frontier_new | 99957260 | 22024176.3 | 61799 |
| explorer_old | 99952200 | 22880144.8 | 70664 |

## Games

lengths at the end as longest/total/alive/peak (peak: the longest any dragon of that side was at any round).

| map | A | B | winner | rounds | reason | A lengths | B lengths |
|---|---|---|---|---|---|---|---|
| g03_small_portals | frontier_new | explorer_old | explorer_old | 31 | by elimination | 20/20/1/20 | 17/17/1/17 |
| g03_small_portals | explorer_old | frontier_new | frontier_new | 39 | by elimination | 0/0/0/22 | 23/45/2/23 |
| g06_max_open | frontier_new | explorer_old | frontier_new | 500 | on length) (9m19s | 407/1864/13/409 | 227/1414/11/232 |
| g06_max_open | explorer_old | frontier_new | explorer_old | 500 | on length) (8m18s | 406/1459/11/410 | 321/1973/16/336 |
| g07_max_maze | frontier_new | explorer_old | frontier_new | 500 | on length) (1m37s | 286/474/2/286 | 264/757/3/384 |
| g07_max_maze | explorer_old | frontier_new | frontier_new | 500 | on length) (2m09s | 349/1029/6/354 | 392/832/4/396 |
| g09_portal_heavy | frontier_new | explorer_old | explorer_old | 185 | by elimination | 159/159/1/159 | 155/307/2/155 |
| g09_portal_heavy | explorer_old | frontier_new | explorer_old | 128 | by elimination | 112/329/3/112 | 113/113/1/113 |
| g19_portal_islands | frontier_new | explorer_old | explorer_old | 500 | on length) (1m04s | 122/124/2/227 | 449/449/1/449 |
| g19_portal_islands | explorer_old | frontier_new | explorer_old | 500 | on length) (1m07s | 357/357/1/357 | 193/193/1/282 |
| g20_huge_portal_maze | frontier_new | explorer_old | frontier_new | 500 | on length) (1m41s | 373/744/2/374 | 370/1156/4/371 |
| g20_huge_portal_maze | explorer_old | frontier_new | explorer_old | 500 | on length) (2m12s | 459/902/5/459 | 305/305/1/310 |
| g03_small_portals | frontier_new | explorer_old | explorer_old | 63 | by elimination | 50/50/1/50 | 51/51/1/51 |
| g03_small_portals | explorer_old | frontier_new | explorer_old | 104 | by elimination | 26/26/1/67 | 58/58/1/58 |
| g06_max_open | frontier_new | explorer_old | explorer_old | 500 | on length) (8m51s | 222/1474/12/229 | 263/1546/12/270 |
| g06_max_open | explorer_old | frontier_new | frontier_new | 500 | on length) (8m14s | 249/1694/15/254 | 452/3952/16/452 |
| g07_max_maze | frontier_new | explorer_old | frontier_new | 500 | on length) (1m59s | 384/656/4/384 | 353/907/4/353 |
| g07_max_maze | explorer_old | frontier_new | frontier_new | 500 | on length) (2m07s | 370/1431/6/370 | 376/1086/4/377 |
| g09_portal_heavy | frontier_new | explorer_old | frontier_new | 260 | by elimination | 238/238/1/238 | 204/204/1/204 |
| g09_portal_heavy | explorer_old | frontier_new | frontier_new | 229 | by elimination | 208/208/1/208 | 215/428/2/215 |
| g19_portal_islands | frontier_new | explorer_old | frontier_new | 500 | on length) (1m14s | 444/444/1/447 | 238/238/1/244 |
| g19_portal_islands | explorer_old | frontier_new | frontier_new | 500 | on length) (1m37s | 122/122/1/129 | 264/526/3/268 |
| g20_huge_portal_maze | frontier_new | explorer_old | explorer_old | 500 | on length) (2m42s | 249/249/1/318 | 280/363/2/343 |
| g20_huge_portal_maze | explorer_old | frontier_new | frontier_new | 500 | on length) (2m37s | 393/440/3/393 | 446/782/3/446 |
| g03_small_portals | frontier_new | explorer_old | explorer_old | 69 | by elimination | 2/2/1/54 | 45/45/1/47 |
| g03_small_portals | explorer_old | frontier_new | explorer_old | 42 | by elimination | 29/29/1/29 | 30/30/1/30 |
| g06_max_open | frontier_new | explorer_old | frontier_new | 500 | on length) (7m00s | 302/1226/9/310 | 230/1844/20/236 |
| g06_max_open | explorer_old | frontier_new | frontier_new | 500 | on length) (6m45s | 321/1917/21/321 | 402/1748/11/408 |
| g07_max_maze | frontier_new | explorer_old | frontier_new | 500 | on length) (2m14s | 329/1152/4/332 | 274/781/5/275 |
| g07_max_maze | explorer_old | frontier_new | explorer_old | 500 | on length) (2m26s | 352/1065/4/352 | 259/408/2/264 |
| g09_portal_heavy | frontier_new | explorer_old | explorer_old | 151 | by elimination | 135/135/1/135 | 135/267/2/135 |
| g09_portal_heavy | explorer_old | frontier_new | frontier_new | 283 | by elimination | 266/266/1/266 | 261/261/1/261 |
| g19_portal_islands | frontier_new | explorer_old | explorer_old | 223 | by elimination | 41/41/1/181 | 186/353/2/186 |
| g19_portal_islands | explorer_old | frontier_new | frontier_new | 291 | by elimination | 156/156/1/213 | 144/144/1/168 |
| g20_huge_portal_maze | frontier_new | explorer_old | explorer_old | 393 | by elimination | 319/319/1/319 | 347/636/2/347 |
| g20_huge_portal_maze | explorer_old | frontier_new | frontier_new | 500 | on length) (1m25s | 61/61/1/325 | 354/729/3/354 |
