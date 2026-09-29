# claudebot12

Based on claudebot11 (frozen, merged to main). Goal: robust long dragons (the ladder rewards them:
botv3 beats our claudebots there) and at least 90% vs gptbot and botv3 locally.

Focus (from the trap analysis of claudebot11, lab/c12_trapdbg, 28 games, 405k dragon-turns):
3,779 trapped splits and 6,226 emergency splits against 397 voluntary; children of forced splits die
within 10 turns 28-51% of the time. Causes: giants' split-off-2 wait loop (emergency_wait_huge),
knife-edge static after_path (room == need, frozen heads, open-at-cap), teammate crowding (a
teammate entered the region in 65% of bad runs), own coiling in pearl fields for 20+ dragons.

## Changes

## Results
