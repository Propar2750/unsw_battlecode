# Tournament 20260929-072641 trapdbg-bench-gpt

- status: done
- bots: c12_trapdbg, gptbot
- maps: g07_max_maze, g06_max_open
- repeats: 1
- matches: 4
- errors: 0
- wall time: 309.2s

## Leaderboard

win = 1, draw = 0.5. Points as A/B show colour dependence.

| # | bot | played | wins | draws | losses | points | win rate | 95% CI | pts as A | pts as B |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | c12_trapdbg | 4 | 4 | 0 | 0 | 4 | 100.0% | 51–100% | 2 | 2 |
| 2 | gptbot | 4 | 0 | 0 | 4 | 0 | 0.0% | 0–49% | 0 | 0 |

## Head to head

row vs column: wins-draws-losses (points).

| bot \ vs | c12_trapdbg | gptbot |
|---|---|---|
| c12_trapdbg | - | 4-0-0 (4) |
| gptbot | 0-0-4 (0) | - |

## Per map

points / games played.

| map | c12_trapdbg | gptbot |
|---|---|---|
| g07_max_maze | 2/2 | 0/2 |
| g06_max_open | 2/2 | 0/2 |

## Deaths by reason

| bot | hit a wall | hit another dragon | hit itself | lost a head-to-head | total |
|---|---|---|---|---|---|
| c12_trapdbg | 84 | 1036 | 307 | 510 | 1937 |
| gptbot | 1422 | 1926 | 1161 | 510 | 5019 |

## Dragons

dragons fielded (split children included) and "hit itself" deaths per dragon.

| bot | dragons | hit itself | self-hits per dragon |
|---|---|---|---|
| c12_trapdbg | 2153 | 307 | 0.143 |
| gptbot | 5253 | 1161 | 0.221 |

## Games

lengths at the end as longest/total/alive/peak (peak: the longest any dragon of that side was at any round).

| map | A | B | winner | rounds | reason | A lengths | B lengths |
|---|---|---|---|---|---|---|---|
| g07_max_maze | c12_trapdbg | gptbot | c12_trapdbg | 500 | on length) (1m21s | 89/1030/54/92 | 20/410/60/75 |
| g07_max_maze | gptbot | c12_trapdbg | c12_trapdbg | 500 | on length) (1m15s | 19/492/57/56 | 72/1238/55/85 |
| g06_max_open | c12_trapdbg | gptbot | c12_trapdbg | 500 | on length) (1m15s | 83/1216/61/153 | 56/994/64/95 |
| g06_max_open | gptbot | c12_trapdbg | c12_trapdbg | 500 | on length) (1m12s | 40/866/64/95 | 80/1181/53/172 |
