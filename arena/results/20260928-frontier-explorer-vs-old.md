# Frontier explorer (feat/explore-frontier) vs old explorer (main 22178af)

- new: botv2 with explorer.explore_dir (nearest unknown tile / unlinked portal by walking distance, EXPLORE_RADIUS 20, EXPLORE_TRIES 7)
- old: botv2 on main (Explorer class: sectors + A*)
- 17 maps (13 official, help excluded; 4 generated portal maps) x 2 colour orders x seeds 1, 2, 3 = 102 games
- unsandboxed, traced (lab/explore_tools run2.sh / analyze2.py); CPU points estimated as 4.1M + 400 per bytecode

```
== 102 games; wins {'old': 38, 'draw': 4, 'new': 60} ; no result: []
== per map (new-old-draw)
  Colosseum                2-2-2
  arena                    3-3-0
  autarky                  3-3-0
  big_empty                3-3-0
  default                  5-1-0
  default_small            5-1-0
  devil                    4-2-0
  dilemma                  3-3-0
  g03_small_portals        3-1-2
  g09_portal_heavy         2-4-0
  g19_portal_islands       4-2-0
  g20_huge_portal_maze     1-5-0
  queen_of_spades          3-3-0
  schooltime               6-0-0
  stronghold               3-3-0
  trauma                   6-0-0
  trophy                   4-2-0
== CPU points per turn (M), whole turn
  new  turns 135907  mean  17.8  p50  17.3  p99  37.5  max  146.3  >80M 61  >100M 10
  old  turns 132429  mean  17.2  p50  17.1  p99  31.0  max  143.1  >80M 90  >100M 29
== CPU points (M) spent inside explore_dir, per call
  new  calls  80767  mean  4.94  p50  3.15  p99 24.29  max  55.67
  old  calls  81673  mean  4.06  p50  3.53  p99 13.49  max  18.69
== top spikes (>60M)
   (146.3, 'g20_huge_portal_maze-newA-s3', 'new', 89, {'pearl/sc/safety': 124.2, 'map_update': 5.9, 'pearl': 4.6})
   (143.1, 'stronghold-newB-s3', 'old', 482, {'pearl/sc/safety': 111.9, 'fallback/safety': 9.8, 'explore/astar': 5.6})
   (137.5, 'g09_portal_heavy-newB-s1', 'old', 48, {'pearl/sc/safety': 112.6, 'map_update': 6.3, 'explore/sc/safety': 4.9})
   (130.8, 'g20_huge_portal_maze-newB-s3', 'new', 246, {'pearl/sc/safety': 102.0, 'map_update': 13.2, 'pearl': 4.4})
   (130.5, 'stronghold-newB-s3', 'old', 487, {'pearl/sc/safety': 101.6, 'fallback/safety': 8.9, 'map_update': 5.1})
   (130.4, 'g19_portal_islands-newA-s3', 'old', 59, {'pearl/sc/safety': 107.8, 'map_update': 6.2, 'explore/sc/safety': 4.6})
   (128.3, 'stronghold-newB-s3', 'old', 486, {'pearl/sc/safety': 99.3, 'fallback/safety': 9.0, 'map_update': 5.1})
   (124.1, 'stronghold-newB-s3', 'old', 493, {'pearl/sc/safety': 96.6, 'fallback/safety': 7.9, 'map_update': 4.8})
== explore_dir outcome per call
  new: 80767 calls
     49994   61.9%  moved: towards fog
     29998   37.1%  -1: no candidate
       771    1.0%  moved: crossed portal
         4    0.0%  -1: rejected (sc2)
  old: 81673 calls
     46983   57.5%  moved: towards fog
     18354   22.5%  -1: rejected ()
      8331   10.2%  -1: no candidate
      7493    9.2%  -1: rejected (sc2)
       512    0.6%  moved: crossed portal
== explore_dir outcome per map (new)
  Colosseum                calls    23  -1: no candidate   52%  moved   48%
  arena                    calls  4600  -1: no candidate   76%  moved   24%
  autarky                  calls 14412  -1: no candidate   35%  moved   65%
  big_empty                calls  1154  -1: no candidate   32%  moved   68%
  default                  calls  5058  -1: no candidate   10%  moved   90%
  default_small            calls  6489  -1: no candidate   35%  moved   65%
  devil                    calls 12161  -1: no candidate   43%  moved   57%
  dilemma                  calls  9855  -1: no candidate   50%  moved   50%
  g03_small_portals        calls    72  -1: no candidate   47%  moved   53%
  g09_portal_heavy         calls   175  -1: no candidate   40%  moved   60%
  g19_portal_islands       calls  1766  -1: no candidate   70%  moved   30%
  g20_huge_portal_maze     calls  4047  -1: no candidate   64%  moved   36%
  queen_of_spades          calls  4388  -1: no candidate   13%  -1: rejected    0%  moved   87%
  schooltime               calls  4687  -1: no candidate   18%  moved   82%
  stronghold               calls  4028  -1: no candidate   27%  -1: rejected    0%  moved   73%
  trauma                   calls  5399  -1: no candidate   19%  moved   81%
  trophy                   calls  2453  -1: no candidate   29%  moved   71%
== coverage: best dragon's seen fraction by round, mean over games
  new  {100: 0.6, 200: 0.685, 300: 0.731}
  old  {100: 0.59, 200: 0.701, 300: 0.734}
== new tiles seen per no-pearl turn (mean)
  new  3.84 over 80499 turns
  old  3.38 over 81405 turns
```

## Why explore_dir gives -1 (12 extra traced games: arena, dilemma, devil, g19, default_small, autarky; seed 1)

Of 7272 no-candidate calls, the head's BFS reached <= 3 tiles in 77% (median 2): the head is in a tight
spot (kelp, its own coils, other dragons), not in an explored-out area.

```
33.0%  our own body hides the fog (tiny reach)
29.7%  other dragons hide the fog (tiny reach)
15.3%  other dragons hide the fog
14.0%  no fog within 20 even ignoring body / dragons (tiny reach)
 6.5%  our own body hides the fog
 1.4%  no fog within 20 even ignoring body / dragons
```

"Other dragons" = the BFS treats dragons seen this round as walls at every depth; ignoring them, fog is reachable.
