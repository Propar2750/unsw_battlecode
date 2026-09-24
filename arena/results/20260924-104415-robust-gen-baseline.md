# Tournament 20260924-104415 robust-gen-baseline

- bots: claudebot6, claudebot5, swarm
- maps: g01_tiny_open, g02_tiny_maze, g03_small_portals, g04_thin_tall, g05_thin_wide, g06_max_open, g07_max_maze, g08_rooms, g09_portal_heavy, g10_corridors, g11_coils, g12_sparse_pearls, g13_rich_pearls, g14_many_dragons, g15_long_dragons, g16_odd_maze, g17_deadends, g18_border_kelp, g19_portal_islands, g20_huge_portal_maze, g21_pillars_perfect_maze, g22_crowded_small
- repeats: 1
- matches: 132
- errors: 0
- wall time: 1767.7s

## Leaderboard

win = 1, draw = 0.5. Points as A/B show colour dependence.

| # | bot | played | wins | draws | losses | points | win rate | pts as A | pts as B |
|---|---|---|---|---|---|---|---|---|---|
| 1 | claudebot5 | 88 | 60 | 0 | 28 | 60 | 68.2% | 32 | 28 |
| 2 | claudebot6 | 88 | 59 | 0 | 29 | 59 | 67.0% | 30 | 29 |
| 3 | swarm | 88 | 13 | 0 | 75 | 13 | 14.8% | 8 | 5 |

## Head to head

row vs column: wins-draws-losses (points).

| bot \ vs | claudebot5 | claudebot6 | swarm |
|---|---|---|---|
| claudebot5 | - | 23-0-21 (23) | 37-0-7 (37) |
| claudebot6 | 21-0-23 (21) | - | 38-0-6 (38) |
| swarm | 7-0-37 (7) | 6-0-38 (6) | - |

## Per map

points / games played.

| map | claudebot5 | claudebot6 | swarm |
|---|---|---|---|
| g01_tiny_open | 2/4 | 2/4 | 2/4 |
| g02_tiny_maze | 1/4 | 4/4 | 1/4 |
| g03_small_portals | 0/4 | 2/4 | 4/4 |
| g04_thin_tall | 4/4 | 2/4 | 0/4 |
| g05_thin_wide | 3/4 | 3/4 | 0/4 |
| g06_max_open | 4/4 | 2/4 | 0/4 |
| g07_max_maze | 4/4 | 2/4 | 0/4 |
| g08_rooms | 2/4 | 4/4 | 0/4 |
| g09_portal_heavy | 0/4 | 4/4 | 2/4 |
| g10_corridors | 4/4 | 2/4 | 0/4 |
| g11_coils | 2/4 | 3/4 | 1/4 |
| g12_sparse_pearls | 3/4 | 3/4 | 0/4 |
| g13_rich_pearls | 2/4 | 4/4 | 0/4 |
| g14_many_dragons | 4/4 | 2/4 | 0/4 |
| g15_long_dragons | 3/4 | 3/4 | 0/4 |
| g16_odd_maze | 4/4 | 1/4 | 1/4 |
| g17_deadends | 2/4 | 4/4 | 0/4 |
| g18_border_kelp | 2/4 | 4/4 | 0/4 |
| g19_portal_islands | 3/4 | 3/4 | 0/4 |
| g20_huge_portal_maze | 4/4 | 2/4 | 0/4 |
| g21_pillars_perfect_maze | 4/4 | 2/4 | 0/4 |
| g22_crowded_small | 3/4 | 1/4 | 2/4 |

## Deaths by reason

| bot | hit a wall | hit another dragon | hit itself | lost a head-to-head | total |
|---|---|---|---|---|---|
| claudebot5 | 0 | 17864 | 10029 | 4827 | 32720 |
| claudebot6 | 0 | 17361 | 10142 | 4709 | 32212 |
| swarm | 53941 | 57390 | 3925 | 48890 | 164146 |

## Dragons

dragons fielded (split children included) and "hit itself" deaths per dragon.

| bot | dragons | hit itself | self-hits per dragon |
|---|---|---|---|
| claudebot5 | 34077 | 10029 | 0.294 |
| claudebot6 | 33632 | 10142 | 0.302 |
| swarm | 168913 | 3925 | 0.023 |

## Games

lengths at the end as longest/total/alive/peak (peak: the longest any dragon of that side was at any round).

| map | A | B | winner | rounds | reason | A lengths | B lengths |
|---|---|---|---|---|---|---|---|
| g01_tiny_open | claudebot6 | claudebot5 | claudebot6 | 500 | on length | 12/28/5/20 | 11/48/8/16 |
| g01_tiny_open | claudebot5 | claudebot6 | claudebot5 | 500 | on length | 12/31/6/14 | 6/26/6/14 |
| g01_tiny_open | claudebot6 | swarm | swarm | 197 | by elimination | 3/3/1/8 | 4/58/21/4 |
| g01_tiny_open | swarm | claudebot6 | claudebot6 | 71 | by elimination | 0/0/0/4 | 7/54/15/14 |
| g01_tiny_open | claudebot5 | swarm | claudebot5 | 500 | on length | 9/34/6/20 | 4/26/10/4 |
| g01_tiny_open | swarm | claudebot5 | swarm | 408 | by elimination | 4/48/20/4 | 3/3/1/16 |
| g02_tiny_maze | claudebot6 | claudebot5 | claudebot6 | 500 | on length | 10/38/5/19 | 8/16/3/17 |
| g02_tiny_maze | claudebot5 | claudebot6 | claudebot6 | 500 | on length | 3/14/5/14 | 10/31/5/21 |
| g02_tiny_maze | claudebot6 | swarm | claudebot6 | 500 | on length | 9/26/7/19 | 4/31/11/4 |
| g02_tiny_maze | swarm | claudebot6 | claudebot6 | 500 | on length | 4/35/12/4 | 9/22/5/20 |
| g02_tiny_maze | claudebot5 | swarm | claudebot5 | 224 | by elimination | 11/38/8/15 | 3/3/1/4 |
| g02_tiny_maze | swarm | claudebot5 | swarm | 265 | by elimination | 4/44/16/4 | 5/7/2/12 |
| g03_small_portals | claudebot6 | claudebot5 | claudebot6 | 452 | by elimination | 17/64/8/22 | 18/18/1/18 |
| g03_small_portals | claudebot5 | claudebot6 | claudebot6 | 500 | on length | 11/62/10/28 | 11/35/7/20 |
| g03_small_portals | claudebot6 | swarm | swarm | 133 | by elimination | 3/6/2/8 | 4/70/27/4 |
| g03_small_portals | swarm | claudebot6 | swarm | 201 | by elimination | 4/73/28/4 | 4/4/1/10 |
| g03_small_portals | claudebot5 | swarm | swarm | 251 | by elimination | 4/4/1/10 | 4/76/30/4 |
| g03_small_portals | swarm | claudebot5 | swarm | 210 | by elimination | 4/79/31/4 | 3/3/1/10 |
| g04_thin_tall | claudebot6 | claudebot5 | claudebot5 | 500 | on length | 21/182/12/79 | 27/212/14/60 |
| g04_thin_tall | claudebot5 | claudebot6 | claudebot5 | 500 | on length | 37/165/8/52 | 32/293/18/93 |
| g04_thin_tall | claudebot6 | swarm | claudebot6 | 500 | on length) (1m22s | 16/64/7/34 | 6/201/67/14 |
| g04_thin_tall | swarm | claudebot6 | claudebot6 | 500 | on length) (1m27s | 9/226/65/13 | 28/79/8/28 |
| g04_thin_tall | claudebot5 | swarm | claudebot5 | 500 | on length) (1m25s | 15/48/6/35 | 7/200/66/16 |
| g04_thin_tall | swarm | claudebot5 | claudebot5 | 500 | on length) (1m29s | 7/194/69/11 | 25/111/8/32 |
| g05_thin_wide | claudebot6 | claudebot5 | claudebot6 | 500 | on length | 30/203/17/37 | 25/152/13/45 |
| g05_thin_wide | claudebot5 | claudebot6 | claudebot5 | 500 | on length | 33/127/10/41 | 30/230/16/47 |
| g05_thin_wide | claudebot6 | swarm | claudebot6 | 500 | on length) (1m24s | 23/111/9/26 | 12/208/64/15 |
| g05_thin_wide | swarm | claudebot6 | claudebot6 | 500 | on length) (1m23s | 8/231/68/13 | 16/66/7/24 |
| g05_thin_wide | claudebot5 | swarm | claudebot5 | 500 | on length) (1m22s | 24/94/9/24 | 9/231/67/13 |
| g05_thin_wide | swarm | claudebot5 | claudebot5 | 500 | on length) (1m18s | 8/253/68/16 | 14/57/8/22 |
| g06_max_open | claudebot6 | claudebot5 | claudebot5 | 500 | on length) (1m24s | 97/924/33/159 | 109/1135/32/228 |
| g06_max_open | claudebot5 | claudebot6 | claudebot5 | 500 | on length) (1m23s | 119/1077/32/154 | 102/1076/32/154 |
| g06_max_open | claudebot6 | swarm | claudebot6 | 500 | on length) (1m13s | 162/937/31/198 | 54/976/69/84 |
| g06_max_open | swarm | claudebot6 | claudebot6 | 500 | on length) (1m11s | 84/968/65/145 | 149/906/32/158 |
| g06_max_open | claudebot5 | swarm | claudebot5 | 500 | on length) (1m11s | 133/1304/31/150 | 42/747/65/85 |
| g06_max_open | swarm | claudebot5 | claudebot5 | 500 | on length) (1m11s | 48/737/64/87 | 136/1355/32/166 |
| g07_max_maze | claudebot6 | claudebot5 | claudebot5 | 500 | on length) (1m04s | 73/996/32/124 | 139/922/31/139 |
| g07_max_maze | claudebot5 | claudebot6 | claudebot5 | 500 | on length) (1m03s | 68/880/33/119 | 56/885/30/160 |
| g07_max_maze | claudebot6 | swarm | claudebot6 | 500 | on length) (1m04s | 85/851/32/151 | 37/601/65/71 |
| g07_max_maze | swarm | claudebot6 | claudebot6 | 500 | on length) (1m04s | 54/715/66/67 | 69/948/31/146 |
| g07_max_maze | claudebot5 | swarm | claudebot5 | 500 | on length) (1m05s | 65/850/31/118 | 53/765/67/66 |
| g07_max_maze | swarm | claudebot5 | claudebot5 | 500 | on length) (1m04s | 48/634/64/58 | 68/843/32/107 |
| g08_rooms | claudebot6 | claudebot5 | claudebot6 | 500 | on length) (1m00s | 56/409/29/70 | 33/460/32/55 |
| g08_rooms | claudebot5 | claudebot6 | claudebot6 | 500 | on length | 24/378/29/64 | 31/436/32/71 |
| g08_rooms | claudebot6 | swarm | claudebot6 | 500 | on length) (1m05s | 36/409/30/65 | 14/281/67/40 |
| g08_rooms | swarm | claudebot6 | claudebot6 | 500 | on length) (1m04s | 21/348/70/53 | 45/500/32/53 |
| g08_rooms | claudebot5 | swarm | claudebot5 | 500 | on length) (1m11s | 30/473/32/52 | 18/282/68/29 |
| g08_rooms | swarm | claudebot5 | claudebot5 | 500 | on length) (1m03s | 19/267/64/36 | 31/458/32/78 |
| g09_portal_heavy | claudebot6 | claudebot5 | claudebot6 | 500 | on length | 57/335/19/58 | 24/235/21/63 |
| g09_portal_heavy | claudebot5 | claudebot6 | claudebot6 | 500 | on length | 29/284/18/67 | 37/367/28/57 |
| g09_portal_heavy | claudebot6 | swarm | claudebot6 | 500 | on length) (1m22s | 31/202/12/37 | 25/380/73/29 |
| g09_portal_heavy | swarm | claudebot6 | claudebot6 | 500 | on length) (1m22s | 16/337/65/28 | 28/180/12/54 |
| g09_portal_heavy | claudebot5 | swarm | swarm | 500 | on length) (1m18s | 19/86/9/46 | 22/483/67/32 |
| g09_portal_heavy | swarm | claudebot5 | swarm | 500 | on length) (1m21s | 43/470/67/43 | 12/69/7/41 |
| g10_corridors | claudebot6 | claudebot5 | claudebot5 | 500 | on length | 28/283/26/48 | 29/136/14/42 |
| g10_corridors | claudebot5 | claudebot6 | claudebot5 | 500 | on length | 30/247/17/37 | 27/166/12/51 |
| g10_corridors | claudebot6 | swarm | claudebot6 | 500 | on length) (1m31s | 23/83/7/37 | 6/212/65/19 |
| g10_corridors | swarm | claudebot6 | claudebot6 | 500 | on length) (1m32s | 11/235/67/17 | 19/81/6/49 |
| g10_corridors | claudebot5 | swarm | claudebot5 | 500 | on length) (1m34s | 14/80/8/34 | 12/262/66/21 |
| g10_corridors | swarm | claudebot5 | claudebot5 | 500 | on length) (1m34s | 8/239/67/16 | 22/109/11/49 |
| g11_coils | claudebot6 | claudebot5 | claudebot6 | 500 | on length | 29/188/14/35 | 25/113/10/30 |
| g11_coils | claudebot5 | claudebot6 | claudebot6 | 500 | on length | 16/77/7/31 | 20/151/13/40 |
| g11_coils | claudebot6 | swarm | swarm | 208 | by elimination | 3/3/1/13 | 10/231/69/10 |
| g11_coils | swarm | claudebot6 | claudebot6 | 500 | on length) (1m37s | 6/205/68/10 | 9/31/6/17 |
| g11_coils | claudebot5 | swarm | claudebot5 | 500 | on length) (1m34s | 11/11/1/13 | 8/224/67/12 |
| g11_coils | swarm | claudebot5 | claudebot5 | 500 | on length) (1m36s | 5/190/68/11 | 10/46/8/17 |
| g12_sparse_pearls | claudebot6 | claudebot5 | claudebot5 | 500 | on length) (1m14s | 22/316/28/38 | 28/333/27/38 |
| g12_sparse_pearls | claudebot5 | claudebot6 | claudebot6 | 500 | on length) (1m12s | 24/344/29/69 | 30/385/32/43 |
| g12_sparse_pearls | claudebot6 | swarm | claudebot6 | 500 | on length) (1m08s | 24/325/26/44 | 13/281/66/27 |
| g12_sparse_pearls | swarm | claudebot6 | claudebot6 | 500 | on length) (1m11s | 6/205/67/26 | 41/456/32/41 |
| g12_sparse_pearls | claudebot5 | swarm | claudebot5 | 500 | on length) (1m12s | 22/360/31/30 | 10/252/65/23 |
| g12_sparse_pearls | swarm | claudebot5 | claudebot5 | 500 | on length) (1m06s | 12/286/64/25 | 26/300/25/35 |
| g13_rich_pearls | claudebot6 | claudebot5 | claudebot6 | 500 | on length | 20/201/18/45 | 18/176/19/56 |
| g13_rich_pearls | claudebot5 | claudebot6 | claudebot6 | 500 | on length | 30/198/18/53 | 26/186/15/50 |
| g13_rich_pearls | claudebot6 | swarm | claudebot6 | 500 | on length) (2m48s | 15/66/7/47 | 12/300/71/17 |
| g13_rich_pearls | swarm | claudebot6 | claudebot6 | 500 | on length) (2m54s | 9/270/70/18 | 23/101/9/38 |
| g13_rich_pearls | claudebot5 | swarm | claudebot5 | 500 | on length) (2m54s | 26/78/8/34 | 15/267/69/20 |
| g13_rich_pearls | swarm | claudebot5 | claudebot5 | 500 | on length) (2m57s | 17/294/70/18 | 27/97/7/31 |
| g14_many_dragons | claudebot6 | claudebot5 | claudebot5 | 500 | on length) (1m40s | 35/304/24/42 | 36/419/30/52 |
| g14_many_dragons | claudebot5 | claudebot6 | claudebot5 | 500 | on length) (1m39s | 33/382/29/55 | 29/280/25/54 |
| g14_many_dragons | claudebot6 | swarm | claudebot6 | 500 | on length) (1m59s | 20/259/22/54 | 13/322/68/24 |
| g14_many_dragons | swarm | claudebot6 | claudebot6 | 500 | on length) (2m01s | 12/306/66/22 | 27/309/27/49 |
| g14_many_dragons | claudebot5 | swarm | claudebot5 | 500 | on length) (1m56s | 27/328/27/54 | 17/298/68/26 |
| g14_many_dragons | swarm | claudebot5 | claudebot5 | 500 | on length) (2m00s | 15/251/67/20 | 26/381/33/49 |
| g15_long_dragons | claudebot6 | claudebot5 | claudebot5 | 500 | on length) (1m30s | 39/412/29/61 | 58/460/31/58 |
| g15_long_dragons | claudebot5 | claudebot6 | claudebot6 | 500 | on length) (1m33s | 27/449/33/61 | 47/357/28/57 |
| g15_long_dragons | claudebot6 | swarm | claudebot6 | 500 | on length) (2m03s | 24/318/29/58 | 21/363/67/30 |
| g15_long_dragons | swarm | claudebot6 | claudebot6 | 500 | on length) (1m58s | 16/299/67/33 | 36/423/29/54 |
| g15_long_dragons | claudebot5 | swarm | claudebot5 | 500 | on length) (2m04s | 32/385/29/56 | 16/306/64/28 |
| g15_long_dragons | swarm | claudebot5 | claudebot5 | 500 | on length) (2m09s | 14/313/68/33 | 33/420/33/59 |
| g16_odd_maze | claudebot6 | claudebot5 | claudebot5 | 500 | on length | 15/62/7/45 | 28/254/22/43 |
| g16_odd_maze | claudebot5 | claudebot6 | claudebot5 | 500 | on length | 30/135/8/38 | 18/103/10/35 |
| g16_odd_maze | claudebot6 | swarm | claudebot6 | 500 | on length) (2m09s | 8/18/3/15 | 7/213/70/10 |
| g16_odd_maze | swarm | claudebot6 | swarm | 443 | by elimination) (1m55s | 10/241/68/12 | 3/8/3/14 |
| g16_odd_maze | claudebot5 | swarm | claudebot5 | 500 | on length) (2m16s | 9/35/7/17 | 4/181/68/13 |
| g16_odd_maze | swarm | claudebot5 | claudebot5 | 500 | on length) (2m09s | 6/213/65/12 | 10/19/3/17 |
| g17_deadends | claudebot6 | claudebot5 | claudebot6 | 500 | on length | 26/276/26/72 | 9/46/8/24 |
| g17_deadends | claudebot5 | claudebot6 | claudebot6 | 500 | on length | 22/76/9/38 | 32/247/18/79 |
| g17_deadends | claudebot6 | swarm | claudebot6 | 500 | on length) (2m21s | 31/96/7/71 | 10/241/71/13 |
| g17_deadends | swarm | claudebot6 | claudebot6 | 500 | on length) (2m23s | 9/220/68/12 | 23/75/7/70 |
| g17_deadends | claudebot5 | swarm | claudebot5 | 500 | on length) (2m29s | 18/64/7/53 | 15/259/67/15 |
| g17_deadends | swarm | claudebot5 | claudebot5 | 500 | on length) (2m22s | 7/205/68/13 | 28/145/13/71 |
| g18_border_kelp | claudebot6 | claudebot5 | claudebot6 | 500 | on length | 26/305/29/40 | 14/104/10/43 |
| g18_border_kelp | claudebot5 | claudebot6 | claudebot6 | 500 | on length | 29/142/10/39 | 54/267/20/59 |
| g18_border_kelp | claudebot6 | swarm | claudebot6 | 500 | on length) (2m02s | 17/83/8/30 | 11/223/67/18 |
| g18_border_kelp | swarm | claudebot6 | claudebot6 | 500 | on length) (2m03s | 9/259/66/18 | 22/84/6/25 |
| g18_border_kelp | claudebot5 | swarm | claudebot5 | 500 | on length) (2m00s | 15/77/9/23 | 14/263/68/20 |
| g18_border_kelp | swarm | claudebot5 | claudebot5 | 500 | on length) (2m01s | 16/273/67/19 | 19/63/8/27 |
| g19_portal_islands | claudebot6 | claudebot5 | claudebot6 | 500 | on length) (1m41s | 36/360/29/42 | 29/284/24/47 |
| g19_portal_islands | claudebot5 | claudebot6 | claudebot5 | 500 | on length) (1m39s | 41/441/33/54 | 34/210/11/52 |
| g19_portal_islands | claudebot6 | swarm | claudebot6 | 500 | on length) (2m17s | 34/295/22/45 | 14/272/66/18 |
| g19_portal_islands | swarm | claudebot6 | claudebot6 | 500 | on length) (2m12s | 15/300/70/25 | 32/312/25/41 |
| g19_portal_islands | claudebot5 | swarm | claudebot5 | 500 | on length) (2m10s | 24/249/17/54 | 16/303/68/25 |
| g19_portal_islands | swarm | claudebot5 | claudebot5 | 500 | on length) (2m03s | 19/380/64/27 | 22/179/14/47 |
| g20_huge_portal_maze | claudebot6 | claudebot5 | claudebot5 | 500 | on length) (2m03s | 77/804/30/121 | 89/775/32/107 |
| g20_huge_portal_maze | claudebot5 | claudebot6 | claudebot5 | 500 | on length) (2m00s | 112/743/32/112 | 61/674/30/111 |
| g20_huge_portal_maze | claudebot6 | swarm | claudebot6 | 500 | on length) (2m20s | 55/745/33/116 | 37/572/65/55 |
| g20_huge_portal_maze | swarm | claudebot6 | claudebot6 | 500 | on length) (2m17s | 30/549/66/61 | 66/809/34/104 |
| g20_huge_portal_maze | claudebot5 | swarm | claudebot5 | 500 | on length) (2m21s | 49/778/31/120 | 27/473/68/65 |
| g20_huge_portal_maze | swarm | claudebot5 | claudebot5 | 500 | on length) (2m18s | 28/555/67/76 | 59/766/31/101 |
| g21_pillars_perfect_maze | claudebot6 | claudebot5 | claudebot5 | 500 | on length | 17/112/11/43 | 25/89/8/55 |
| g21_pillars_perfect_maze | claudebot5 | claudebot6 | claudebot5 | 500 | on length | 24/104/9/43 | 19/86/7/55 |
| g21_pillars_perfect_maze | claudebot6 | swarm | claudebot6 | 500 | on length) (1m15s | 10/43/7/50 | 4/156/58/5 |
| g21_pillars_perfect_maze | swarm | claudebot6 | claudebot6 | 500 | on length) (1m38s | 4/167/64/6 | 15/50/7/52 |
| g21_pillars_perfect_maze | claudebot5 | swarm | claudebot5 | 500 | on length) (1m36s | 9/36/6/52 | 4/168/64/5 |
| g21_pillars_perfect_maze | swarm | claudebot5 | claudebot5 | 500 | on length) (1m50s | 4/154/56/5 | 7/42/9/52 |
| g22_crowded_small | claudebot6 | claudebot5 | claudebot5 | 500 | on length | 12/68/7/31 | 15/70/8/26 |
| g22_crowded_small | claudebot5 | claudebot6 | claudebot5 | 500 | on length | 30/93/9/30 | 23/79/8/27 |
| g22_crowded_small | claudebot6 | swarm | claudebot6 | 500 | on length) (1m25s | 13/42/6/28 | 4/98/36/4 |
| g22_crowded_small | swarm | claudebot6 | swarm | 184 | by elimination | 4/123/46/4 | 14/14/1/15 |
| g22_crowded_small | claudebot5 | swarm | claudebot5 | 500 | on length) (1m24s | 10/41/9/19 | 4/97/37/4 |
| g22_crowded_small | swarm | claudebot5 | swarm | 473 | by elimination) (1m14s | 4/115/44/4 | 17/17/1/17 |
