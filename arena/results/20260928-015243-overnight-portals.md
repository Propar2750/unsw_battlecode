# Tournament 20260928-015243 overnight-portals

- bots: botv2, botv1
- maps: g03_small_portals, g09_portal_heavy, g19_portal_islands, g20_huge_portal_maze
- repeats: 2
- matches: 16
- errors: 0
- sandbox: yes
- wall time: 132.4s

## Leaderboard

win = 1, draw = 0.5. Points as A/B show colour dependence.

| # | bot | played | wins | draws | losses | points | win rate | pts as A | pts as B | max CPU pts/turn | mean CPU pts/turn |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | botv1 | 16 | 9 | 1 | 6 | 9.5 | 56.2% | 5 | 4.5 | 99746397 | 21628423.0 |
| 2 | botv2 | 16 | 6 | 1 | 9 | 6.5 | 37.5% | 3.5 | 3 | 99983685 | 21507695.0 |

## Head to head

row vs column: wins-draws-losses (points).

| bot \ vs | botv1 | botv2 |
|---|---|---|
| botv1 | - | 9-1-6 (9.5) |
| botv2 | 6-1-9 (6.5) | - |

## Per map

points / games played.

| map | botv1 | botv2 |
|---|---|---|
| g03_small_portals | 2.5/4 | 1.5/4 |
| g09_portal_heavy | 2/4 | 2/4 |
| g19_portal_islands | 3/4 | 1/4 |
| g20_huge_portal_maze | 2/4 | 2/4 |

## Deaths by reason

| bot | hit a wall | hit another dragon | hit itself | lost a head-to-head | total |
|---|---|---|---|---|---|
| botv1 | 360 | 525 | 3 | 13 | 901 |
| botv2 | 216 | 322 | 2 | 7 | 547 |

## Dragons

dragons fielded (split children included) and "hit itself" deaths per dragon.

| bot | dragons | hit itself | self-hits per dragon |
|---|---|---|---|
| botv1 | 930 | 3 | 0.003 |
| botv2 | 561 | 2 | 0.004 |

## Sandbox CPU points

| bot | max/turn | mean/turn | turns sampled |
|---|---|---|---|
| botv1 | 99746397 | 21628423.0 | 16214 |
| botv2 | 99983685 | 21507695.0 | 13502 |

## Games

lengths at the end as longest/total/alive/peak (peak: the longest any dragon of that side was at any round).

| map | A | B | winner | rounds | reason | A lengths | B lengths |
|---|---|---|---|---|---|---|---|
| g03_small_portals | botv2 | botv1 | botv1 | 115 | by elimination | 54/54/1/54 | 27/27/1/34 |
| g03_small_portals | botv1 | botv2 | botv1 | 98 | by elimination | 59/61/2/62 | 55/55/1/55 |
| g09_portal_heavy | botv2 | botv1 | botv2 | 113 | by elimination | 96/279/3/96 | 89/89/1/89 |
| g09_portal_heavy | botv1 | botv2 | botv1 | 153 | by elimination | 134/392/3/134 | 2/2/1/132 |
| g19_portal_islands | botv2 | botv1 | botv2 | 500 | on length) (1m42s | 229/229/1/236 | 168/590/5/170 |
| g19_portal_islands | botv1 | botv2 | botv1 | 419 | by elimination | 220/220/1/223 | 275/275/1/275 |
| g20_huge_portal_maze | botv2 | botv1 | botv2 | 500 | on length) (1m17s | 442/604/2/442 | 388/388/1/388 |
| g20_huge_portal_maze | botv1 | botv2 | botv1 | 364 | by elimination) (1m23s | 264/1017/6/264 | 293/293/1/293 |
| g03_small_portals | botv2 | botv1 | draw | 75 | both teams eliminated | 51/51/1/51 | 54/54/1/54 |
| g03_small_portals | botv1 | botv2 | botv2 | 40 | by elimination | 25/25/1/25 | 26/48/2/26 |
| g09_portal_heavy | botv2 | botv1 | botv1 | 251 | by elimination | 226/226/1/226 | 200/202/2/205 |
| g09_portal_heavy | botv1 | botv2 | botv2 | 309 | by elimination | 124/124/1/143 | 280/280/1/280 |
| g19_portal_islands | botv2 | botv1 | botv1 | 263 | by elimination | 70/70/1/214 | 207/338/2/207 |
| g19_portal_islands | botv1 | botv2 | botv1 | 318 | by elimination | 240/318/2/240 | 241/241/1/241 |
| g20_huge_portal_maze | botv2 | botv1 | botv1 | 500 | on length) (1m40s | 113/339/4/314 | 339/899/4/347 |
| g20_huge_portal_maze | botv1 | botv2 | botv2 | 500 | on length) (1m11s | 380/1087/4/380 | 449/449/1/449 |
