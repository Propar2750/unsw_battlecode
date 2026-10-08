# Spec: yield pearls an ally is closer to; routes ranked by pearls eaten this turn

Date: 2026-10-08
Branch: `feat/ally-closer-pearl`

## What the user said (verbatim)

> i also want to implement another change if a pearl is closer to an ally than yourself and you can see this than you
> dont choose it as a target at all ; this works for both nearest pearl finding and the first pearl in routes (i dont
> have clarity in routes so you can ask me behavorial questions related to it after explaining how it works

Answers:
- Distance: "Ally walking distance (Recommended)".
- Ties: "Lower id keeps it (Recommended)".
- Who: "Everyone, queen counts".
- Routes: "the first pearl only; though i was thinking for another change in the routes which i wanted to bring up and
  this is the right time to include that aswell so basically the idea is that when we are ranking different routes we
  shd rank it first by number of pearls eaten in first step with sprint on , this can also be 0 in some cases which is
  no problem. and we dont go for the pearl only if this number of pearls eaten is <=2 since for longer paths it is
  gaining way more than leaving it for the friendly. ask me questions related to this change as well if it is not
  clear"
- Count: "Pearls on free steps (Recommended)".
- Threshold: "This-turn pearls".
- Key order: "First of all".
- Early stop: "Drop it, keep budget (Recommended)".

## 1. Ally-closer test (`pearls`)

`bool pearls::ally_closer(const mapping::Map& m, int pearl, int our_dist, int now)`: true if some ally head in
`m.ally_heads` (allies seen this round, the queen included) reaches `pearl` by walking in fewer steps than
`our_dist`, or in exactly `our_dist` steps with a lower id (`m.occ[head] >> 5 < m.my_id`).

- The ally's walking distance comes from `pathfinding::bfs` started at the ally head (no avoid set, no virtual body,
  `pol.cross_portals` of the caller, radius `PEARL_RADIUS`). Kelp, dragon tiles and portals are treated as for our own
  search.
- A pearl the ally can't reach within `PEARL_RADIUS` is not ally-closer.
- No ally in view: false, and no search is run.
- The ally searches run at most once per ally head per turn. The cache is reset when `now` changes, because the
  nearest-pearl search and routes both ask.
- Every dragon applies it, the queen included. The queen also counts as an ally for normal dragons.

## 2. Nearest pearl (`find_nearest_pearl`)

A candidate with `ally_closer(m, idx, s->dist[idx], now)` is skipped. That means no veto, no plan, and not a fog
fallback. It's as if it were claimed. `find_remembered_pearl` is unchanged (out of scope).

## 3. Routes (`routes::plan`)

For each walked route:

- **This turn's pearls** `now_pearls`: the number of distinct tiles among the route's first `free_steps(L)` walked
  tiles (L = `body_tiles.size()`, fixed at the move start) with `m.probable_pearl(tile, now + i)` (i = 0 for the
  first step, matching `_advance`'s timing). It can be 0.
- **Ally rule:** if `ally_closer(m, seq[0], s->dist[seq[0]], now)` and `now_pearls <= 2`, the route is skipped
  (no turn plan). With 3 or more pearls this turn it is kept. Only dragons with L ≥ 9 can eat 3 in one turn.
- **Key:** the best route is the highest `(now_pearls, kind != FOG, score, pearls)`. It was `(kind != FOG, score,
  pearls)`. A FOG route that eats 1 this turn beats a ROOM route that eats 0.
- **No early stop:** the `est < best->score` break is removed. The search ends only on `ROUTE_WALKS` (24) /
  `ROUTE_CHECKS` (8).
- `Route` gains `int now_pearls`.

Unchanged: candidates, ranking order (`ranked`), the claims filter, the end-state room rules (queen ROOM only), and
the turn plan on a route about to become the best.

## Behaviour and edge cases

- **Two dragons in view of each other, same pearl:** each computes both distances. The nearer one keeps it; on a tie
  the lower id keeps it. Their searches start from different heads, so they can disagree. Both may then skip it (each
  thinks the other is closer) or both keep it.
- **The ally is heading somewhere else:** we still yield (the rule looks at distance only).
- **Ally we can't see:** not counted (pearl claims #43 still apply).
- **Route whose first pearl is ally-closer but which eats 3+ pearls this turn:** kept.
- **Ally-closer pearl later in a route, or passed over on the way:** allowed, and it still counts as eaten.
- **All candidates ally-closer:** no route and no nearest pearl. The dragon falls through to the remembered pearl
  search, then explore.
- **Free steps:** `now_pearls` counts the route's tiles only. The real turn plan may stop short (checks, pacing),
  so the count can be higher than what is eaten.
- **CPU:** one BFS per ally in view per turn (radius 8), plus more route walks now that there's no early stop. Run a
  cpucheck before upload.

## Tests

- `pt_pearls`: an ally nearer to the closest pearl makes `find_nearest_pearl` pick the next one; a tie with a lower
  id ally yields and with a higher id keeps; no ally = today's result; an ally walled off by kelp doesn't count.
- `pt_routes`: `now_pearls` counting (0, a passed-over pearl, the free-step limit); the ally rule skips a route
  with `now_pearls <= 2` and keeps one with 3; the key prefers more pearls this turn over a better score and over
  ROOM vs FOG; there's no early stop (a lower-est route with more pearls this turn wins).
- Existing tests that depended on the early stop or the old key follow the change.
- Gate: `bots/ourbot/run_tests.sh`.

## Amendment 2026-10-08: fair distances, pockets exempt

What the user said (verbatim, as relayed):

> Pearls on an ally's last way out are always given up now. ... This shd not happen ; nd yes ignore in pockets.

(The first sentence quotes the implementation report: our search leaves out first steps the safety checks flag, so
going round them made our distance 3 against the ally's 1 on a pearl at an ally head's last way out.)

1. **Fair distances (§1).** `ally_closer(m, head, pearl, now, portals)` compares our plain walking distance with the
   ally's, both measured the same way: `pathfinding::bfs` from the head (ours, or the ally's) with no avoid set, no
   virtual body, the caller's `pol.cross_portals`, radius `PEARL_RADIUS`. The caller's own search distance
   (`s->dist`, which leaves out flagged first steps) is no longer used. Our search goes through the same per-turn
   cache as the allies'. If our plain search doesn't reach the pearl within `PEARL_RADIUS`, it is not ally-closer
   (we keep it). Ties still go to the lower id.
2. **Pockets are exempt (§3).** `routes::plan` with `in_pocket` never applies the ally rule, as it ignores claims
   there. `find_nearest_pearl` is unchanged by this.
