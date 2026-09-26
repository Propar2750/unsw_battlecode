# Safety search cost

## Summary

Some of our dragons still die from the judge's CPU limit (100M points per
dragon per turn) in the middle of games. Almost all of that time is spent in
the trap-safety check (`decisions._safety`). Two changes are done and don't
change any move. One more change is proposed here: **a safety search also
passes once it has reached 100 tiles.** In a prototype this cut the dragons
over the limit from 12 to 1 across 28 games, with no extra deaths.

## Background: what the safety check does

Before we take a pearl (or pick a direction when there's no pearl),
`_safety` imagines our body after the move and runs a search from the new
head. The state is safe as soon as the search finds one of:

- **trail**: a tile our body has already left, with a step to spare. We can
  follow our own trail round forever;
- **loop**: a loop of free tiles at least our length + 2 long. We can circle
  it forever.

If the search runs out of tiles without either, the state is a trap.

Each check runs in one of two modes: **known-only** treats edges we haven't
seen as kelp; **optimistic** treats them as open. A turn runs up to about 20
checks: `find_nearest_pearl` checks up to 4 pearls (known-only, then
optimistic plus a known-only check of the first step), and `fallback_dir`
checks each direction (known-only, then optimistic).

## What the data shows

Measured 2026-09-26: every safety search logged over 5 games that had
over-limit turns (3,251 searches).

| Search | Count | Mean tiles | p90 tiles | Max tiles |
|---|---|---|---|---|
| known-only, **passed** | 2,441 | 55 | 122 | 408 |
| known-only, failed | 510 | 25 | 45 | 452 |
| optimistic, **passed** | 156 | 198 | 483 | 633 |
| optimistic, failed | 144 | 23 | 22 | 263 |

**Correction to what I said earlier.** I said the spikes came from failed
searches exploring whole regions. They don't: failed searches are usually
small pockets (mean 25 tiles). The expensive searches are the ones that
*pass*. For a long snake, the loop proof needs a loop at least length + 2
long, so the search spreads out about length/2 steps in every direction
before a long enough loop closes. At length 30–45 that is hundreds of
tiles, and a turn can run several such searches.

**Why some checks still fail.** A failed check is the check doing its job:
the state has no way out that the search can prove. Typical cases are a
pearl in a pocket, a pearl right next to our own body, or (in known-only
mode) a way out that goes through terrain we haven't seen yet. About 21% of
checks fail. That's expected and cheap.

## Done on this branch (no move changes)

1. **Cache safety results for the turn** (`decisions._safety`). The same end
   state is checked only once per turn: e.g. the first-step check for a
   pearl and `fallback_dir`'s check of the same direction. This removes
   repeated searches. It does not make any search cheaper or make fewer
   checks fail; that was never its purpose.
2. **Inline `can_enter` in `Search.run`**. The same rules without a
   function call per neighbour, so every tile costs a little less.

Result: all 28 games (14 maps × seeds 1–2) are identical to `main`, move for
move. The median turn dropped on every map, but only ~3%, and 12 dragons
still went over the limit (13 before). These two changes don't touch the real cost,
which is how many tiles a passing search has to visit.

## Proposed: the 100-tile rule

### Rule

A safety search also passes when it has reached `ROOM_TILES = 100` tiles.
The trail and loop proofs stay. Whichever comes first wins, so a search
never visits more than about 100 tiles.

The limit lives only in `decisions._safety` (its goal callback), and
`ROOM_TILES` is a constant in `decisions.py`. `pathfinding` gets no limit:
`bfs` and `Search.run` still search everything reachable unless the
caller passes a limit, as `find_nearest_pearl` does with
`max_dist=PEARL_RADIUS`.

Why 100 tiles is good enough: to trap us, a space has to be too small to
keep moving in. A space with 100 tiles we can reach is room to manoeuvre for
any snake we have in practice (our dragons are rarely longer than ~50).

### Unseen tiles

No special rule. Each mode counts the tiles it can reach under its own view
of the map, exactly as it already does for trails and loops:

- **known-only** walks only through edges we've seen, so every tile it
  counts is real;
- **optimistic** also walks through unseen edges, so its count includes
  tiles we haven't seen, just as its loops can already go through them.

Unseen terrain is already handled one level up, by how the modes are used:
an optimistic result is never acted on alone. A pearl found only by the
optimistic check is taken only if its first step passes the known-only
check, and `fallback_dir` tries known-only first. So every move we actually
make keeps a known way out: a trail, a loop, or 100 real tiles. As we move,
unseen tiles come into view and everything is re-checked the next turn.

What that means for an unexplored area:

- **known-only**: the unexplored area is invisible to the search, as if it
  were walled off. It never helps a check pass. A move passes only if the
  seen terrain alone gives a trail, a loop or 100 tiles;
- **optimistic**: the unexplored area counts as open ground, so it usually
  passes;
- **the move we make**: we step towards unexplored terrain freely while a
  known way out remains behind us. We stop following it (e.g. deeper into a
  corridor whose end we can't see) once the next step would leave no known
  way out. We don't go there only because it's unexplored, and we don't
  avoid it only because it's unexplored.

### Known risk

A 1-wide dead end longer than 100 tiles would now count as safe. No current
map has one. You decided against guards for this.

### Measured with a prototype (seeds 1–2, all 14 maps, vs starterbot)

| | Branch without the rule | With the rule |
|---|---|---|
| **No CPU limit** (does it play worse?) | | |
| Our dragons that died | 34 | 33 |
| Games won | 26 / 28 | 26 / 28 |
| Deaths from hitting ourselves | 14 | 13 |
| **Judge's CPU limit** (`--sandbox`) | | |
| Dragons over the CPU limit | 12 | **1** |
| Our dragons that died | 40 | 33 |
| Games won | 23 / 28 | 26 / 28 |
| Worst single turn | 99.8M | 83.3M |
| Games with a turn over 90M | 4 | 0 |
| Average median turn | 20.1M | 19.8M |

The one dragon still over the limit is `stronghold` seed 1, round 282.
It isn't investigated yet.

*Implemented 2026-09-26:* the final code plays all 28 games move for move
the same as the prototype, both with and without the CPU limit, so the
numbers above are the implementation's.

### Tests

- A 100-tile open room with no trail and no loop close enough passes, and
  stops at 100 tiles.
- A pocket under 100 tiles with no way out still fails (existing trap tests
  must all still pass).
- Known-only mode: a region of 100 tiles through unseen edges does not
  pass; the same region seen does.
- `fallback_dir`'s room comparison still picks the roomiest direction when
  nothing passes (counts are now at most 100).

## Delivery

One branch `perf/safety-search`, atomic commits: the cache and inlining
(done), then the 100-tile rule and its tests, then this spec's final
numbers. Merged into `main` once, after the rule is approved and checked.

## Out of scope

- The remaining over-limit turn (`stronghold` seed 1, round 282).
- The ~16M import cost on round 0.
- Map symmetry (would turn many unseen tiles into known ones).
