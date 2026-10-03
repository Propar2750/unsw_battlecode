# arena/ladder: the maps the ladder plays

Request (verbatim):

> go ahead with improvements in claudebot series. do it all on a branch and dont merge it before my approval and this branch will obv have more branches u can take inspo from our best performing bot botv4 and nextchanges.md to implement in your own bot and also the input the claudeswarm wins locally but has no standing online . figure out why might that be and yeah just iterate on the claudebot series.

The ten maps active on the ladder, written verbatim from the `mapText` of the official API
(`GET /api/v1/maps`, fetched 2026-09-29; a copy of the response is in the git-ignored
`ladder_replays/_api/maps.json`). Play them with
`arena/tournament.py A B --mapdir arena/ladder --maps all`.

| file | ladder map id | size |
|---|---|---|
| autarky.map | 19 | 54x18 |
| default.map | 4 | 32x32 |
| devil.map | 13 | 32x16 |
| portals.map | 20 | 32x16 |
| prisoners_dilemma.map | 17 | 32x16 |
| queen_of_spades.map | 7 | 25x35 |
| schooltime.map | 9 | 60x40 |
| slithery_fight.map | 21 | 63x27 |
| trauma.map | 15 | 48x24 |
| trophy.map | 11 | 25x25 |

**Why not the replays' map text.** An earlier version of this folder was taken from the map
text embedded in ladder replays. Replays zero every pearl spawn window (`TILE x y 0 0`), so games on
those maps had no pearl spawns at all. They were pure attrition, and every bot scored 41-45%. Use
these API maps.

Eight of these are byte-identical to the files in `maps/`: autarky, default, devil, dilemma
(prisoners_dilemma), queen_of_spades, schooltime, trauma and trophy. So local results on `maps/`
were already valid for them. Portals and Slithery Fight are new here.
