# Tournament 20260924-113512 robust-vs-cb6-sandbox

- bots: robust, claudebot6
- maps: g06_max_open, g07_max_maze, g09_portal_heavy, g20_huge_portal_maze
- repeats: 1
- matches: 8
- errors: 0
- sandbox: yes
- wall time: 3383.6s

## Leaderboard

win = 1, draw = 0.5. Points as A/B show colour dependence.

| # | bot | played | wins | draws | losses | points | win rate | pts as A | pts as B | max CPU pts/turn | mean CPU pts/turn |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | claudebot6 | 8 | 6 | 0 | 2 | 6 | 75.0% | 4 | 2 | 43680947 | 23705142.0 |
| 2 | robust | 8 | 2 | 0 | 6 | 2 | 25.0% | 2 | 0 | 44477829 | 23418611.5 |

## Head to head

row vs column: wins-draws-losses (points).

| bot \ vs | claudebot6 | robust |
|---|---|---|
| claudebot6 | - | 6-0-2 (6) |
| robust | 2-0-6 (2) | - |

## Per map

points / games played.

| map | claudebot6 | robust |
|---|---|---|
| g06_max_open | 1/2 | 1/2 |
| g07_max_maze | 2/2 | 0/2 |
| g09_portal_heavy | 1/2 | 1/2 |
| g20_huge_portal_maze | 2/2 | 0/2 |

## Deaths by reason

| bot | hit another dragon | hit itself | lost a head-to-head | total |
|---|---|---|---|---|
| claudebot6 | 1856 | 843 | 210 | 2909 |
| robust | 2026 | 932 | 208 | 3166 |

## Dragons

dragons fielded (split children included) and "hit itself" deaths per dragon.

| bot | dragons | hit itself | self-hits per dragon |
|---|---|---|---|
| claudebot6 | 3129 | 843 | 0.269 |
| robust | 3410 | 932 | 0.273 |

## Sandbox CPU points

| bot | max/turn | mean/turn | turns sampled |
|---|---|---|---|
| claudebot6 | 43680947 | 23705142.0 | 102776 |
| robust | 44477829 | 23418611.5 | 109622 |

## Games

lengths at the end as longest/total/alive/peak (peak: the longest any dragon of that side was at any round).

| map | A | B | winner | rounds | reason | A lengths | B lengths |
|---|---|---|---|---|---|---|---|
| g06_max_open | robust | claudebot6 | robust | 500 | on length) (11m35s | 114/1125/32/138 | 107/1134/30/221 |
| g06_max_open | claudebot6 | robust | claudebot6 | 500 | on length) (11m51s | 135/1097/30/235 | 119/1081/32/192 |
| g07_max_maze | robust | claudebot6 | claudebot6 | 500 | on length) (10m54s | 78/989/32/135 | 189/976/33/189 |
| g07_max_maze | claudebot6 | robust | claudebot6 | 500 | on length) (11m28s | 99/897/32/107 | 97/866/32/117 |
| g09_portal_heavy | robust | claudebot6 | robust | 500 | on length) (23m20s | 40/502/32/62 | 31/202/16/58 |
| g09_portal_heavy | claudebot6 | robust | claudebot6 | 500 | on length) (22m23s | 39/292/20/55 | 32/402/28/62 |
| g20_huge_portal_maze | robust | claudebot6 | claudebot6 | 500 | on length) (23m06s | 51/661/33/103 | 77/835/34/96 |
| g20_huge_portal_maze | claudebot6 | robust | claudebot6 | 500 | on length) (21m42s | 128/878/33/128 | 55/604/30/95 |
