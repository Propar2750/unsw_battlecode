# claudebot4

Based on claudebot3 (frozen at 7fe99c4).

## Hypothesis

Unseen kelp was the biggest cause of self-traps in claudebot2's diagnosis. Each child starts with an
empty map. Every map has a declared symmetry (the SYMMETRY line in map files; see map-info.md), so
every static tile we see also tells us its mirror image. Inferring the symmetry, then mirror-filling
kelp, portals and spawn tiles into the world map (design: docs/superpowers/specs/2026-09-21-map-storage-design.md),
should make the survival flood and pathing see much more of the map, especially for new children.

## Results

(pending)
