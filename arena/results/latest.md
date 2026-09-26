# Tournament 20260925-190717 botv1map

- bots: botv1, mybot
- maps: arena, default_small, Colosseum
- repeats: 1
- matches: 6
- errors: 0
- sandbox: yes
- wall time: 4.3s

## Leaderboard

win = 1, draw = 0.5. Points as A/B show colour dependence.

| # | bot | played | wins | draws | losses | points | win rate | pts as A | pts as B | max CPU pts/turn | mean CPU pts/turn |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | mybot | 6 | 4 | 2 | 0 | 5 | 66.7% | 2 | 3 | 17556228 | 5608009.0 |
| 2 | botv1 | 6 | 0 | 2 | 4 | 1 | 0.0% | 0 | 1 | 40203638 | 17466709.0 |

## Head to head

row vs column: wins-draws-losses (points).

| bot \ vs | mybot | botv1 |
|---|---|---|
| mybot | - | 4-2-0 (5) |
| botv1 | 0-2-4 (1) | - |

## Per map

points / games played.

| map | mybot | botv1 |
|---|---|---|
| arena | 1.5/2 | 0.5/2 |
| default_small | 2/2 | 0/2 |
| Colosseum | 1.5/2 | 0.5/2 |

## Deaths by reason

| bot | hit a wall | hit another dragon | lost a head-to-head | total |
|---|---|---|---|---|
| mybot | 0 | 0 | 2 | 2 |
| botv1 | 4 | 2 | 2 | 8 |

## Dragons

dragons fielded (split children included) and "hit itself" deaths per dragon.

| bot | dragons | hit itself | self-hits per dragon |
|---|---|---|---|
| mybot | 8 | 0 | 0.000 |
| botv1 | 8 | 0 | 0.000 |

## Sandbox CPU points

| bot | max/turn | mean/turn | turns sampled |
|---|---|---|---|
| mybot | 17556228 | 5608009.0 | 162 |
| botv1 | 40203638 | 17466709.0 | 162 |

## Games

lengths at the end as longest/total/alive/peak (peak: the longest any dragon of that side was at any round).

| map | A | B | winner | rounds | reason | A lengths | B lengths |
|---|---|---|---|---|---|---|---|
| arena | botv1 | mybot | mybot | 5 | by elimination | 3/3/1/3 | 3/3/1/3 |
| arena | mybot | botv1 | draw | 3 | both teams eliminated | 3/3/1/3 | 3/3/1/3 |
| default_small | botv1 | mybot | mybot | 12 | by elimination | 3/6/2/3 | 3/6/2/3 |
| default_small | mybot | botv1 | mybot | 12 | by elimination | 3/6/2/3 | 3/6/2/3 |
| Colosseum | botv1 | mybot | mybot | 26 | by elimination | 4/4/1/4 | 4/4/1/4 |
| Colosseum | mybot | botv1 | draw | 80 | both teams eliminated | 15/15/1/15 | 11/11/1/11 |
