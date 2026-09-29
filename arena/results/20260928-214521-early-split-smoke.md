# Tournament 20260928-214521 early-split-smoke

- status: done
- bots: botv3_split150, trader
- maps: default_small, Colosseum
- repeats: 1
- matches: 4
- errors: 0
- sandbox: yes
- wall time: 40.6s

## Leaderboard

win = 1, draw = 0.5. Points as A/B show colour dependence.

| # | bot | played | wins | draws | losses | points | win rate | 95% CI | pts as A | pts as B | max CPU pts/turn | mean CPU pts/turn |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | botv3_split150 | 4 | 2 | 0 | 2 | 2 | 50.0% | 15–85% | 1 | 1 | 61353997 | 18724681.8 |
| 2 | trader | 4 | 2 | 0 | 2 | 2 | 50.0% | 15–85% | 1 | 1 | 68594229 | 20445537.4 |

## Head to head

row vs column: wins-draws-losses (points).

| bot \ vs | botv3_split150 | trader |
|---|---|---|
| botv3_split150 | - | 2-0-2 (2) |
| trader | 2-0-2 (2) | - |

## Per map

points / games played.

| map | botv3_split150 | trader |
|---|---|---|
| default_small | 2/2 | 0/2 |
| Colosseum | 0/2 | 2/2 |

## Deaths by reason

| bot | hit a wall | hit another dragon | hit itself | lost a head-to-head | total |
|---|---|---|---|---|---|
| botv3_split150 | 40 | 45 | 1 | 108 | 194 |
| trader | 35 | 40 | 14 | 100 | 189 |

## Dragons

dragons fielded (split children included) and "hit itself" deaths per dragon.

| bot | dragons | hit itself | self-hits per dragon |
|---|---|---|---|
| botv3_split150 | 215 | 1 | 0.005 |
| trader | 200 | 14 | 0.070 |

## Sandbox CPU points

| bot | max/turn | mean/turn | turns sampled |
|---|---|---|---|
| botv3_split150 | 61353997 | 18724681.8 | 6975 |
| trader | 68594229 | 20445537.4 | 8258 |

## Games

lengths at the end as longest/total/alive/peak (peak: the longest any dragon of that side was at any round).

| map | A | B | winner | rounds | reason | A lengths | B lengths |
|---|---|---|---|---|---|---|---|
| default_small | botv3_split150 | trader | botv3_split150 | 499 | by elimination | 27/89/5/27 | 22/22/1/22 |
| default_small | trader | botv3_split150 | botv3_split150 | 210 | by elimination | 2/2/1/4 | 13/90/16/13 |
| Colosseum | botv3_split150 | trader | trader | 387 | by elimination | 17/17/1/37 | 33/99/10/33 |
| Colosseum | trader | botv3_split150 | trader | 2 | by elimination | 2/4/2/4 | 0/0/0/4 |
