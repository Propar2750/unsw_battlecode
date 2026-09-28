# enemy_check (merged 4ed3bc5) vs main before it (4e3ebd1)

`safety.enemy_check`: the explorer rejects a step next to an enemy head seen this round; `fallback_dir`
avoids such steps, else returns SPLIT and main splits off all but 2 segments. Only from length 7.

## Against head-hunting sparring bots (sandboxed, deterministic; 13 official maps x 2 colours x seeds 1-2)

| opponent | enemy-check | main before | games that changed |
|---|---|---|---|
| trader (steps onto longer enemy heads) | 27-25 | 19-33 | 8 losses became wins, 0 wins became losses (default 4, default_small 2, big_empty 1, queen_of_spades 1) |
| hunter (cuts across enemy paths) | 49-3 | 48-4 | 1 loss became a win (schooltime) |

Head-to-head losses vs trader: 138 (enemy-check) vs 104. Wins still went up, so they cost less
than they save, most likely because the 2-segment piece a split leaves behind is what dies.

## Against itself (102 traced games, unsandboxed, 17 maps x 2 colours x seeds 1-3)

50-48-4: no difference. The check fired 834 times (353 in the explorer, 481 in fallback), with 218
HEAD splits. Head-to-head losses per dragon: 4.8% vs 4.0%. CPU per turn unchanged (mean 17.8M, p99 37.1M).

## Hidden CPU restarts (sandboxed, 19 maps x 2 colours x seeds 1-2, restart marker; see lab/timeout_demo)

enemy-check 118 vs main 92 in the same games; main 98 vs the old explorer 105. Almost all are on
the 64x64 generated maps, and the problem was there before both changes. The CPU fix is a separate branch.
