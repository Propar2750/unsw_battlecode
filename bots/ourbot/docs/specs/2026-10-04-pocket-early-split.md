# Spec: split early on a pocket route (issue #36)

Date: 2026-10-04
Issue: #36 (feat/Improve dragon splitting)
Branch: `feat/pocket-early-split`

## What the user said (verbatim)

Issue #36:

> if the dragon in a pocket can eat 2 more pearls and is already length 4 then it should split right now.
> our aim is that the dragon should be only length 2 in the end and do maximum number of splits along the way.

In chat:

> Read Issue #36 i want to implement that behavior

Answers to the design questions:

- Child length when the dragon is longer than 4: "L−2, parent back to 2 (Recommended)"
- Where the split fires: "Whenever tagged (Recommended)", meaning on the way in as well as inside the pocket
- Round cap: "Any round", so `SPLIT_UNTIL_ROUND` does not apply

On the design:

> yes write the spec and implement

## Why

While a dragon has the pocket tag (`normal_turn::pocket_left > 0`), `execute_turn` returns from `_in_pocket` before
`splitting::decide` runs. A dragon on a pocket route therefore never splits on the way: it grows by one segment per
pearl and makes a single POCKET split (child `L − 2`) at the end.

Ladder match 1033704 (v23, Autarky), rounds 68-71, shows the cost:

1. Dragon 75 starts its pocket route at length 3 and eats 3 pearls, ending at length 6.
2. It POCKET-splits off one 4-long child, #78.
3. #78 splits again on its birth turn inside the 1-wide corridor.
4. The grandchild #79 dies the same round.

With this rule, #75 splits in round 69 at length 4 with 2 pearls left. Its 2-long child walks out of the corridor.
#75 then eats the last 2 pearls and makes the final POCKET split, so it leaves 2 children of length 2.

## Behaviour

Each turn on a pocket route, `_in_pocket` replans as today (`routes::plan(..., in_pocket=true, ...)`). If the plan
gives a route `r`, the dragon then checks the early split **before** sending the route. Write `L = ct.get_length()`
and `child = L − 2`. It splits when all of these hold:

1. `L >= 4`;
2. `r->pearls >= 2`: at least 2 pearls are still ahead, so the parent grows back to at least 4 and can make the
   final POCKET split;
3. `actions::may_split(ct, child, false)`: the queen's last-slot reserve applies;
4. `!safety::split_trapped(m, tiles, child, now, POL)`: the #28 gate, so the child is not sure to be trapped.

If all four hold, the dragon:

- calls `actions::split(ct, child)`. The old tail walks off as a new dragon and 2 segments stay;
- keeps the tag. `pocket_left` is set as `_send_route` would set it for `r`: `r->steps + 1` for a `POCKET` route,
  otherwise `0`;
- writes the DEBUG log `POCKET early <now> <child> <r->pearls>`;
- returns `"split"`, which `execute_turn` returns as the turn's result.

If any condition fails, the turn is exactly as today: `_send_route`, then the final POCKET split logic.

There is no round limit and no new hyperparameter. The final POCKET split (no route left and trapped) does not
change.

### Resulting cycle

The parent goes 2 → (eats) → 4 → split → 2 → … for as long as at least 2 pearls lie ahead. With 0-1 pearls left it
finishes eating and takes today's final POCKET split, so it always ends the pocket at length 2.

## Edge cases

| Case | Behaviour |
|---|---|
| Length 3 with 3 or more pearls ahead | no split; it eats one pearl, reaches 4, then splits on the next tagged turn |
| Length 4 with exactly 1 pearl ahead | no early split; it eats to 5, then makes the final POCKET split (child 3) as today |
| Length 5 or more with 2 or more pearls | child `L − 2` (3 or more); the parent drops to 2 |
| Length 6 or more on entry | the child is 4 or longer and may split again on its birth turn (the 1033704 fog case); out of scope |
| Tagged but still walking towards the pocket | splits too; the child is born in open water |
| `may_split` false (unit cap reserve) | no split; follow the route |
| `split_trapped` true | no split; follow the route; the gate runs again next turn |
| Replanned route is ROOM or FOG while tagged | it still splits, and `pocket_left` becomes 0, the same as `_send_route` for that kind |
| `plan` returns no route | unchanged: today's room check, then the final POCKET split |
| Head unknown or `tiles` empty | unchanged: `_in_pocket` clears the tag first |
| The queen | not affected; she does not use `normal_turn` |

**Known risk, measured rather than guarded:** a fresh child might turn back toward the pocket. It could block the
corridor that the parent's later child needs.

## Code

- `bots/ourbot/normal_turn.cpp`/`.hpp`: a new helper
  `bool _pocket_early_split(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int now,
  const routes::Route& r)`. It checks the 4 conditions, and on success it splits, sets `pocket_left`, writes the log
  and returns true. `_in_pocket` calls it right after `plan` when `r` has a value, and returns `"split"` when it
  fires.
- No change to `splitting`, `routes`, `safety` or `actions`.

## Tests

New tests in `bots/ourbot/tests/pt_normal_turn.cp`, next to the existing `_in_pocket` tests:

1. Tagged, length 4, route with 2 pearls: the dragon splits with child 2, `pocket_left` = steps + 1, and the log
   line is written.
2. Length 5 with 2 pearls: child 3.
3. Length 3 with 3 pearls: no split, the route is sent.
4. Length 4 with 1 pearl: no split, the route is sent.
5. `may_split` false: no split, the route is sent.
6. `split_trapped` true: no split, the route is sent.

Existing `_in_pocket` tests that now meet the conditions are updated to the new behaviour. Each such update is listed
in its commit message. `bots/ourbot/run_tests.sh` must pass.

## Checks before merge

- Re-run ladder match 1033704 with `lab/ladder_review/rerun_all.py`: #75 makes `POCKET early` in round 69.
- Self-play, branch vs main, on the ladder maps, including Autarky, Schooltime and Queen of Spades, with at least
  3 repeats per map and colour. Count:
  - `POCKET early` splits;
  - children that die within 5 rounds of birth;
  - dragon count at round 100;
  - pearls eaten.

  Local wins are noise-level evidence. The ladder decides.

## Delivery

One branch, `feat/pocket-early-split`, with atomic commits: this spec, the helper plus its call in `_in_pocket`,
then the tests. Merge into main after the user approves the checks.
