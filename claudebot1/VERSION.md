# claudebot1

Baseline. One long dragon, no splitting, no sonar.

- Persistent world map (kelp, portals, spawn countdowns, pearls, occupancy) built from the 7x7 window.
- Exact own-body tracking across turns; other dragons reconstructed from segment facings so we know
  when each visible segment will vacate.
- Movement legality in one module: kelp, unlinked portals, bodies, heads, head-on risk, trap flood fill.
- Bounded time-aware BFS to the best of: visible pearl, remembered pearl, predicted spawn, unexplored space.
- Budget guard and helper-only emergency move on any exception.

Harness result: (filled in once the tournament harness exists)
