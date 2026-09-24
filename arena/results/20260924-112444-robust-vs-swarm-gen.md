# Tournament 20260924-112444 robust-vs-swarm-gen

- bots: robust, swarm
- maps: g01_tiny_open, g02_tiny_maze, g03_small_portals, g04_thin_tall, g05_thin_wide, g06_max_open, g07_max_maze, g08_rooms, g09_portal_heavy, g10_corridors, g11_coils, g12_sparse_pearls, g13_rich_pearls, g14_many_dragons, g15_long_dragons, g16_odd_maze, g17_deadends, g18_border_kelp, g19_portal_islands, g20_huge_portal_maze, g21_pillars_perfect_maze, g22_crowded_small
- repeats: 1
- matches: 44
- errors: 0
- wall time: 983.0s

## Leaderboard

win = 1, draw = 0.5. Points as A/B show colour dependence.

| # | bot | played | wins | draws | losses | points | win rate | pts as A | pts as B |
|---|---|---|---|---|---|---|---|---|---|
| 1 | robust | 44 | 41 | 0 | 3 | 41 | 93.2% | 20 | 21 |
| 2 | swarm | 44 | 3 | 0 | 41 | 3 | 6.8% | 1 | 2 |

## Head to head

row vs column: wins-draws-losses (points).

| bot \ vs | robust | swarm |
|---|---|---|
| robust | - | 41-0-3 (41) |
| swarm | 3-0-41 (3) | - |

## Per map

points / games played.

| map | robust | swarm |
|---|---|---|
| g01_tiny_open | 2/2 | 0/2 |
| g02_tiny_maze | 2/2 | 0/2 |
| g03_small_portals | 2/2 | 0/2 |
| g04_thin_tall | 2/2 | 0/2 |
| g05_thin_wide | 2/2 | 0/2 |
| g06_max_open | 2/2 | 0/2 |
| g07_max_maze | 2/2 | 0/2 |
| g08_rooms | 2/2 | 0/2 |
| g09_portal_heavy | 2/2 | 0/2 |
| g10_corridors | 2/2 | 0/2 |
| g11_coils | 2/2 | 0/2 |
| g12_sparse_pearls | 2/2 | 0/2 |
| g13_rich_pearls | 2/2 | 0/2 |
| g14_many_dragons | 2/2 | 0/2 |
| g15_long_dragons | 2/2 | 0/2 |
| g16_odd_maze | 1/2 | 1/2 |
| g17_deadends | 2/2 | 0/2 |
| g18_border_kelp | 2/2 | 0/2 |
| g19_portal_islands | 2/2 | 0/2 |
| g20_huge_portal_maze | 2/2 | 0/2 |
| g21_pillars_perfect_maze | 2/2 | 0/2 |
| g22_crowded_small | 0/2 | 2/2 |

## Deaths by reason

| bot | hit a wall | hit another dragon | hit itself | lost a head-to-head | total |
|---|---|---|---|---|---|
| robust | 0 | 6600 | 4195 | 2895 | 13690 |
| swarm | 27584 | 29695 | 1973 | 25083 | 84335 |

## Dragons

dragons fielded (split children included) and "hit itself" deaths per dragon.

| bot | dragons | hit itself | self-hits per dragon |
|---|---|---|---|
| robust | 14358 | 4195 | 0.292 |
| swarm | 86705 | 1973 | 0.023 |

## Games

lengths at the end as longest/total/alive/peak (peak: the longest any dragon of that side was at any round).

| map | A | B | winner | rounds | reason | A lengths | B lengths |
|---|---|---|---|---|---|---|---|
| g01_tiny_open | robust | swarm | robust | 500 | on length | 7/27/5/16 | 4/39/14/4 |
| g01_tiny_open | swarm | robust | robust | 78 | by elimination | 3/3/1/4 | 10/60/13/11 |
| g02_tiny_maze | robust | swarm | robust | 106 | by elimination | 10/38/8/14 | 3/3/1/4 |
| g02_tiny_maze | swarm | robust | robust | 212 | by elimination | 3/6/2/4 | 13/52/8/20 |
| g03_small_portals | robust | swarm | robust | 500 | on length | 5/24/7/14 | 4/59/23/4 |
| g03_small_portals | swarm | robust | robust | 500 | on length | 4/60/22/4 | 12/35/8/18 |
| g04_thin_tall | robust | swarm | robust | 500 | on length) (1m05s | 15/60/8/36 | 8/217/66/12 |
| g04_thin_tall | swarm | robust | robust | 500 | on length) (1m12s | 7/222/67/12 | 17/64/9/28 |
| g05_thin_wide | robust | swarm | robust | 500 | on length) (1m20s | 12/76/9/22 | 9/228/68/13 |
| g05_thin_wide | swarm | robust | robust | 500 | on length) (1m21s | 9/227/67/16 | 18/83/8/23 |
| g06_max_open | robust | swarm | robust | 500 | on length) (1m49s | 96/1241/32/139 | 46/712/66/86 |
| g06_max_open | swarm | robust | robust | 500 | on length) (1m49s | 84/968/65/145 | 149/906/32/158 |
| g07_max_maze | robust | swarm | robust | 500 | on length) (1m40s | 116/1085/31/119 | 46/628/66/88 |
| g07_max_maze | swarm | robust | robust | 500 | on length) (1m40s | 25/557/66/78 | 103/1094/32/150 |
| g08_rooms | robust | swarm | robust | 500 | on length) (1m41s | 34/429/32/64 | 29/390/65/36 |
| g08_rooms | swarm | robust | robust | 500 | on length) (1m37s | 23/305/66/45 | 39/481/31/56 |
| g09_portal_heavy | robust | swarm | robust | 500 | on length) (1m37s | 32/361/28/47 | 18/260/65/29 |
| g09_portal_heavy | swarm | robust | robust | 500 | on length) (1m40s | 10/271/68/31 | 24/369/30/54 |
| g10_corridors | robust | swarm | robust | 500 | on length) (1m11s | 22/105/9/40 | 12/233/68/16 |
| g10_corridors | swarm | robust | robust | 500 | on length) (1m09s | 11/227/67/17 | 23/95/8/49 |
| g11_coils | robust | swarm | robust | 500 | on length) (1m11s | 25/59/6/25 | 5/184/68/12 |
| g11_coils | swarm | robust | robust | 500 | on length) (1m12s | 7/179/66/11 | 11/35/6/17 |
| g12_sparse_pearls | robust | swarm | robust | 500 | on length | 25/353/25/29 | 14/252/65/26 |
| g12_sparse_pearls | swarm | robust | robust | 500 | on length) (1m05s | 12/248/66/31 | 36/376/26/42 |
| g13_rich_pearls | robust | swarm | robust | 500 | on length) (2m34s | 30/129/8/43 | 10/261/70/16 |
| g13_rich_pearls | swarm | robust | robust | 500 | on length) (2m36s | 11/288/73/19 | 17/103/10/35 |
| g14_many_dragons | robust | swarm | robust | 500 | on length) (1m55s | 28/255/20/58 | 18/335/65/26 |
| g14_many_dragons | swarm | robust | robust | 500 | on length) (2m00s | 13/305/68/27 | 38/330/26/45 |
| g15_long_dragons | robust | swarm | robust | 500 | on length) (1m48s | 47/390/31/52 | 19/317/67/27 |
| g15_long_dragons | swarm | robust | robust | 500 | on length) (1m43s | 19/352/68/42 | 36/383/31/73 |
| g16_odd_maze | robust | swarm | swarm | 439 | by elimination) (1m21s | 2/2/1/13 | 7/199/64/11 |
| g16_odd_maze | swarm | robust | robust | 500 | on length) (1m40s | 6/180/68/10 | 12/40/7/22 |
| g17_deadends | robust | swarm | robust | 500 | on length) (2m09s | 30/106/7/71 | 6/212/69/15 |
| g17_deadends | swarm | robust | robust | 500 | on length) (2m15s | 8/223/68/14 | 21/110/9/54 |
| g18_border_kelp | robust | swarm | robust | 500 | on length) (1m47s | 26/72/7/26 | 11/286/69/16 |
| g18_border_kelp | swarm | robust | robust | 500 | on length) (1m45s | 10/256/67/18 | 17/77/8/23 |
| g19_portal_islands | robust | swarm | robust | 500 | on length) (1m46s | 28/280/21/41 | 15/284/66/23 |
| g19_portal_islands | swarm | robust | robust | 500 | on length) (1m51s | 14/307/67/25 | 27/300/21/48 |
| g20_huge_portal_maze | robust | swarm | robust | 500 | on length) (2m03s | 61/724/30/108 | 39/588/65/66 |
| g20_huge_portal_maze | swarm | robust | robust | 500 | on length) (2m02s | 33/577/65/55 | 79/709/33/89 |
| g21_pillars_perfect_maze | robust | swarm | robust | 500 | on length) (1m18s | 11/35/7/39 | 4/170/65/7 |
| g21_pillars_perfect_maze | swarm | robust | robust | 500 | on length) (1m50s | 4/160/62/6 | 13/58/8/43 |
| g22_crowded_small | robust | swarm | swarm | 440 | by elimination) (1m14s | 3/3/1/15 | 4/131/49/4 |
| g22_crowded_small | swarm | robust | swarm | 460 | by elimination) (1m17s | 4/112/42/4 | 12/12/1/18 |
