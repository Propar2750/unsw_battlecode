# Spec: find_remembered_pearl vetoes pearls whose first step it refuses (Portals circling)

Date: 2026-10-02
Status: implemented, merged into main 0b1f6b5 (branch `feat/botv7-mem-veto`) on the user's word ("merge it") before the A/B regression ran
Builds on: [2026-10-02-pearl-veto.md](2026-10-02-pearl-veto.md) (issue #21)

## What the user said (verbatim)

> in map portals our bots are again looping why ?

> implement 1)

Option 1, as offered: "Extend the veto. When `find_remembered_pearl` refuses a pearl because its first step has no way
back, veto that pearl for 20 rounds as well. Next turn, from (13,0), it won't aim for (15,5) any more. This reuses the
existing veto and costs almost nothing per turn. The downside: a pearl that could be reached another way later stays
skipped for those 20 rounds."

## Problem

Analysis: `lab/issue21/README.md`, "Portals" section. On Portals a 1-wide dead-end corridor at x=15 holds pearls at
(15,1), (15,3), (15,5), (15,7); its only entrance is (15,0). With the issue-21 veto in place, a len-3 dragon still
circles (13..14, 0..1). From (13,0), (13,1) and (14,1), `find_remembered_pearl` targets (15,5): it's 6-8 steps away,
and the first step from those tiles doesn't enter the corridor, so the first-step check passes. From (14,0) the first
step would be into the entrance (15,0); safe_check rates it NO_WAY_BACK, so the finder refuses (15,5) and the
explorer sends the dragon W. Next turn the finder picks (15,5) again. `find_nearest_pearl` never judges (15,5) (it's
always 6+ steps away), so the issue-21 veto never covers it.

## Behaviour

In `find_remembered_pearl`, after the first-step check: every candidate it passes over because `ok[d]` is False
(its first step is NO_WAY_BACK) is written as `veto[idx] = now + PEARL_VETO_ROUNDS`, overwriting any older entry.
It's the same `pearls.veto` dict and the same hyperparameter as the issue-21 veto. Nothing else changes: the finder
still returns the first candidate whose first step passes.

On the Portals circle: at (14,0) the finder refuses (15,5) and (15,7) (both have first step E into (15,0)) and vetoes
them. From (13,0) on the next turn they're skipped, so the dragon goes for another pearl or explores, and doesn't come
back for 20 rounds.

## Edge cases

- **Only candidates looked at are vetoed:** the loop returns at the first candidate whose first step passes, so
  candidates after it aren't vetoed. Every candidate before it whose first direction failed is vetoed, including ones
  that share a direction already found bad (`ok[d]` cached False).
- **Only NO_WAY_BACK vetoes.** First steps that `enemy_check` or `friendly_check` flags are left out of the BFS
  (`avoid_first`), so pearls behind them are just not candidates this turn and aren't vetoed. Those threats move;
  a dead end doesn't.
- **Accepted downside:** a refused pearl might be reachable by another first step later (e.g. once our body has
  moved). It stays skipped by this finder for up to 20 rounds. `find_nearest_pearl` ignores the veto, so once the pearl
  is within PEARL_RADIUS it's judged fresh.
- **Refreshing:** if the dragon refuses the same pearl again, the expiry moves to now + 20.
- **Per process, queen included:** as for the issue-21 veto (the queen calls both finders). Split children start empty.
- **No result:** if every candidate is refused, all of them are vetoed and the finder returns None, as before.

## Out of scope

- A full-path check in `find_remembered_pearl` (option 2 this time, not chosen).
- Stripes' leftover route + chase circling.

## Tests (add to `tests/test_pearl_veto.py`)

- A remembered pearl whose only route starts with a NO_WAY_BACK first step: the finder returns None and the pearl is in
  `pearls.veto` with expiry now + PEARL_VETO_ROUNDS.
- The Portals case: a dead-end corridor with a remembered pearl 6+ steps in. From the tile at its mouth, the finder
  refuses and vetoes it. From a tile 1 step back, where the first step passes, it returns None (vetoed), not the pearl.
  With the veto cleared, it returns the pearl (the bug).
- A refused candidate followed by a passing one: the first is vetoed, the second is returned and not vetoed.
- An enemy-flagged first step (left out of the BFS) vetoes nothing.

## Delivery

One branch `feat/botv7-mem-veto` (worktree `../unsw_battlecode-i21b`), atomic commits: this spec; the `pearls.py`
change with docstrings; the tests. Regression: A/B vs botv7 main (435e756) on the usual map set incl. Portals and
Stripes + a loop count with `lab/issue21/loopfind.py`, once the other session's arena run is done. Then merge into main.
