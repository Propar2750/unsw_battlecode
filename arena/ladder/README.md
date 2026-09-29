# arena/ladder: the maps the ladder plays

Request (verbatim):

> Task A — ladder map set. [...] The ladder replays embed their map text [...] Write each
> distinct map as a .map file in a new dir `arena/ladder/` in the exact local map file format
> [...] If a map with the same content already exists in maps/ or arena/bench/, still copy it
> (so arena/ladder is a complete set) but note which ones duplicate in arena/ladder/README.md
> (short: what the dir is, source replay per map, duplicates).

Every map seen in our ladder replays (20 matches: `replays/ladder/*.zip`, M5797xx, M5798xx,
M5799xx, M6086xx), written verbatim from the map text embedded in the replay
(`tools/replayview`, `Match.map.text`). Play them with
`arena/tournament.py A B --mapdir arena/ladder --maps all`.

| file | name | size | dragons | source replay |
|---|---|---|---|---|
| autarky.map | Autarky | 54x18 | 12 | M579970 |
| default.map | Default | 32x32 | 8 | M579813 |
| portals.map | Portals | 32x16 | 6 | M579814 |
| prisoners_dilemma.map | Prisoners Dilemma | 32x16 | 10 | M579795, M608647 |
| prisoners_dilemma_6dragons.map | Prisoners Dilemma (older) | 32x16 | 6 | M579812 |
| queen_of_spades.map | Queen Of Spades | 25x35 | 4 | M608646 |
| schooltime.map | Schooltime | 60x40 | 6 | M579792, M608648 |
| slithery_fight.map | Slithery Fight | 63x27 | 14 | M579794 |
| trauma.map | Trauma | 48x24 | 4 | M579967 |
| trophy.map | Trophy | 25x25 | 4 | M579968 |

Colour variants: the ladder sometimes hands out the same map with every `DRAGON` line's team
swapped (Autarky M579791/M579815, Portals M579793, Queen Of Spades M579969, Slithery Fight
M579811/M579971/M608645, Trophy M608649). The arena plays both colour orders anyway, so only
one of each is kept (the one whose first `DRAGON` is team 0, where both exist).

Prisoners Dilemma came in two real versions: the 10-dragon one (the newer, 2 of 3 replays)
adds four 2-segment dragons to the 6-dragon one; both are kept.

Duplicates: none. No file here is identical to one in `maps/` or `arena/bench/`. Same kelp,
portals and size, but different pearl spawn ranges (`TILE` lines) and sometimes swapped or
extra dragons: `maps/autarky.map`, `maps/default.map`, `maps/dilemma.map`,
`maps/queen_of_spades.map` (= `arena/bench/queen_of_spades.map`), `maps/schooltime.map`,
`maps/trauma.map`, `maps/trophy.map`. `arena/bench/default.map` also differs in its edges.
Portals and Slithery Fight have no local copy.
