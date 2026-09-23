# claudebot1

Baseline. One long dragon, no splitting, no sonar.

- Persistent world map (kelp, portals, spawn countdowns, pearls, occupancy) built from the 7x7 window.
- Exact own-body tracking across turns; other dragons reconstructed from segment facings so we know
  when each visible segment will vacate.
- Movement legality in one module: kelp, unlinked portals, bodies, heads, head-on risk, trap flood fill.
- Bounded time-aware BFS to the best of: visible pearl, remembered pearl, predicted spawn, unexplored space.
- Budget guard and helper-only emergency move on any exception.

## Results (frozen 2026-09-23 at cd7eb72)

- vs mybot, all 9 maps, both colours, local pricing: 18 wins of 18.
- Judge pricing (`--sandbox`) vs mybot on arena, default, big_empty and help: 8 of 8. Max round 0
  38.6M points (help), max steady turn 33.7M (big_empty self-play), mean 25.9M. Limit is 100M.
- Under judge pricing, long late-game dragons trip the soft budget. On big_empty self-play, 516 of
  about 1,300 turns fell back to a trap-safe local move with no BFS target. Cheaper floods are a
  claudebot2 lever.
- Refbot smoke tournament (`arena/results/20260923-181643-refbots-smoke.md`, 180 matches): 36-2-34,
  3rd of 5. vs swarm 1-0-17, vs hunter 5-0-13, vs greedy 12-2-4, vs mybot 18-0-0.
  Deaths: 76 hit itself, 28 hit another dragon, 19 lost head-to-head, 0 hit wall.

## Weaknesses to fix next

1. Self-traps in crowded boards: the one-step trap flood cannot see bodies that close the pocket later.
2. No splitting: every self-trap loses a large share of the team, while swarm keeps up to 64 dragons.
3. On help, one dragon per team dies at round 0 ("hit itself"). mybot does too, so it looks like the
   map's spawn layout, but that is not confirmed.
