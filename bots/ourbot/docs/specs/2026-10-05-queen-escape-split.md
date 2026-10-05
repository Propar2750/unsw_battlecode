# Spec: queen own-body box: narrow certain death (A) and the escape split (B)

Date: 2026-10-05
Branch: `fix/queen-escape-split`
Follows: #34 (spec `2026-10-04-queen-death-34.md` §3, merged a81ced6, on the ladder as v25 = sub 16871)

## What the user said (verbatim)

> investigate - no_valid_action queen deaths went from 9 to 17. This is the one number that touches #34. When she's boxed in by things that can't move, she now splits down to length 2 and then dies with no valid action, as designed. But it could also be boxes the rule wrongly judges as permanent. I'd look at those 17 games before drawing conclusions.

After the findings and three options (A: only the neck counts as a permanent wall; B: the escape split; A now and B
as its own issue):

> Go ahead with both A and B

Answers to the design questions:

- Q10 "When does the escape split count as safe?" → **Strict**: the child's head needs at least one free step, and
  none of its free steps holds a pearl.
- Q11 "Two or more own segments block sides: which one?" → **Keep queen the longest** (the largest segment index).

## Why: v25 ladder, 4 queens killed by #34 §3

`ladder_replays/16871-v25/analysis/nva-queen/` (git-ignored). Queen `no_valid_action` deaths went from 9 (v24) to 17
(v25). Three of those were v24 games misfiled under v25 (submission switch lag, series 1056091). Of the 14 real ones,
4 (1056421, 1056464, 1056427, 1056493) were §3 max splits in a box made partly of her own body:

- A split child takes the last k segments reversed: its head is old index L-1, its tail is old index L-k. It moves
  in the same round, after the queen. Its first step frees only old index L-k.
- After a max split (k = L-2), own segment i frees only after i-1 child steps. The queen (length 2) gets one more
  turn, and only odd segments (3, 5, ...) can touch her head, so the box never opens in time and she dies.
- With v24's 2-splits all 4 got out (replay counterfactual, other dragons' moves fixed).

The other 10 match v24 (5 static dead ends, 3 boxed at L <= 3, 2 Portals spawn-side cases).

Segment index: 0 = head, 1 = neck, L-1 = tail (`Map::self_index`).

## A. `movement::certain_death`: only the neck is a permanent "self" side

A side whose `why_not` is `"self"` counts as permanent only if it is the neck (`m.self_index(n) == 1`) or the
`self_wall` slot (the neck behind an unlinked portal). Any other own segment on a side makes it **not** certain,
so she splits 2 (`QUEEN_FALLBACK_SPLIT`) as in v24. Kelp and portal sides are unchanged.

Behaviour: a dead end of kelp/portals plus her neck still gets the max split (L-2), as in the 5 static v25 deaths.

## B. `movement::escape_split`: free a tile by making a blocking segment the child's tail

New, queen only, asked in `movement::_trapped` (she has no legal step) **before** `certain_death`:

```
k = escape_split(m, head, now, length)   // 0 = none
```

For each side d of her head whose `why_not` is `"self"` with segment index i (from `m.self_index`), a candidate if:
- `2 <= i <= L-2`, so the queen keeps i >= 2 and the child k = L-i >= 2 (`MIN_SIZE`); and
- **strict child check**: the child's head (the tile of her old segment L-1) has at least one free step, and none of
  its free steps holds a pearl (`m.pearl[n] != 0`). A free step from the child's head is a neighbour `n` with
  `n >= 0` (not kelp, not an unknown-exit portal), not occupied by a dragon seen this round (this includes every
  tile of her own body, the child's neck among them).

Of the candidates, the **largest i** wins (the queen keeps the most). k = L - i.

`_trapped`'s order for the queen becomes: escape split (k > 0) → else `certain_death` → max split L-2 → else
`QUEEN_FALLBACK_SPLIT`. Then `may_split(ct, k, true)` and the distress call, as today. `trapped_split` returns this k
(so `queen_turn::_fallback`'s DEBUG line stays right).

Behaviour:
- She keeps i >= 3 in practice (only odd segments touch her head). The child moves later this round, its tail
  leaves segment i's tile, and next round she can step there.
- Applies even if another dragon also blocks a side: waiting for that dragon is not sure.
- Edge: the child's head has no free step, or only steps with a pearl (eating keeps the tail in place): that
  candidate is skipped. No candidate: fall through to A / the 2-split.
- Edge: a side blocked by her own segment i = L-1 (the tail): k = 1 < 2, not a candidate (2-split as before, which
  is what freed 1056493's tail).
- Edge: L < 4 or head < 0: no escape split (0).
- Edge: before round 75, when `splitting::decide` gives a split, `queen_turn` step 1b splits by `decide` and never
  reaches `_trapped`; unchanged.
- Not guaranteed: the child picks its own step (normal_turn), and dragons acting between her and the child can take
  the free tile.
- 968480 (round 380): W = segment 3 → k = L-3 = 7, she keeps 3.

Normal dragons: unchanged.

## Testing

`run_tests.sh` is the gate; `pt_movement.cp` gets the tests, `pt_queen_survival.cp` / existing #34 tests are updated if
they pin the old own-body max split.

- A: kelp + neck box → L-2; kelp + neck + own segment 3 → 2 (no escape candidate, e.g. child boxed); portal sides +
  neck → L-2.
- B: own segment 3 on a side, child head free → k = L-3; two own-segment sides (3 and 5), both pass → k = L-5;
  child head's only free step has a pearl → no escape (falls to A); child head boxed → no escape; segment L-1 on a
  side → not a candidate; L = 3 → 0; other dragon on another side + own segment 3 → escape split still.
- A 968480 round-380-shaped fixture → SPLIT 7.

## Commits (atomic, one branch, one merge)

1. spec (this file)
2. A: `certain_death` neck-only + tests
3. B: `escape_split` + `_trapped` order + tests
