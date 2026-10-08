# Spec: explore pulls towards enemies (option D), ally penalty removed

**Status: REVERTED 2026-10-08** (ed715bd) after the ladder test as v49. The user said: "U shd revert".

Date: 2026-10-08
Branch: `feat/explore-enemy-pull`
Replaces: `2026-10-02-explore-ally-penalty.md` (the ally penalty is deleted)

## What the user said (verbatim)

> from exploration remove tendency to go away from friendly and add a strong tendency to go towards any enemy tile to explore.

Answers to the design questions (2026-10-08):

- "What should count as an "enemy tile" that explore pulls towards?" → **"Any enemy body tile seen"**
- "How should the pull work?" → **"Re-rank unseen tiles and increase the cap so that it is better"**
- "Should the queen get the enemy pull too?" → **"Normal dragons only (Recommended)"**

> lets discuss a bit about what is a good way to rerank candidates

> go with D

Option D as offered: rank key `(cheb(c, enemy), dist)`: "the unexplored tile closest to any enemy, whatever our
own distance to it". Strongest pull; can send a dragon 20 steps past nearer frontier.

## Behaviour

### 1. Ally penalty removed

`explorer::_allies`, the `+pen` branch of `_ranked`, the "EXPLORE ally" DEBUG line, `hp::EXPLORE_ALLY_PENALTY` and
the policy field `explore_ally_penalty` are deleted. Allies no longer change the explore order at all.

### 2. Enemy tiles

`enemy tiles` = every tile `i` with `m.is_enemy(i, now, 0)`: any enemy dragon tile (head or body) seen **this
round**. Computed once per `explore_dir` call, and only when the pull is on (below). Enemies seen in earlier rounds
do not count.

The pull is **active** for a call when `pol.explore_enemy_pull` is true **and** there is at least one enemy tile.

### 3. Rank key (option D)

When the pull is active, candidates sort by

    (enemy_d(c), dist(c), first_step(c) != heading)

where `enemy_d(c)` = the Chebyshev distance (`intel::_cheb`) from the candidate's tile (`std::get<2>(c)`; for a
portal crossing that is the tile the unknown portal is on) to the nearest enemy tile. `dist` is the candidate's BFS
distance as today (+1 for a crossing). Stable sort, as today.

When the pull is not active the key is the old one without the penalty: `(dist, first_step != heading)`.

### 4. Candidate cap

- Pull not active: collection stops at `EXPLORE_TRIES` (7) candidates, unchanged.
- Pull active: collection does **not** stop early; every non-blacklisted candidate within `EXPLORE_RADIUS` (20) BFS
  steps is collected (plain unseen tiles and unknown-portal crossings, same rules as today), then sorted.
- In both cases only the first `EXPLORE_TRIES` of the sorted list are tried (refusal + sprint plan), unchanged.

### 5. Sticky target

`_rank_dist` becomes the sticky comparison value: `enemy_d(c)` when the pull is active, else `dist(c)`. The rule is
unchanged otherwise: last round's target is dropped for the best candidate when
`rank(best) <= rank(kept) - EXPLORE_STICKY_MARGIN` (3). So with the pull active, a dragon switches when another
frontier is 3+ tiles closer to an enemy; when it was exploring with no enemy in view and an enemy appears, the
kept target is compared on enemy distance too.

### 6. Switches

- `hp::EXPLORE_ENEMY_PULL = true` (new; `false` turns the pull off for NORMAL).
- Policy field `explore_enemy_pull` (bool) replaces `explore_ally_penalty` in the same field slot (index 6):
  NORMAL = `hp::EXPLORE_ENEMY_PULL`, QUEEN = `false`.

### 7. DEBUG

"EXPLORE enemy <round> <old x,y> -> <new x,y>" replaces "EXPLORE ally": logged to `ally_log` when the pull is active
and the first candidate differs from what the plain `(dist, heading)` order would put first.

## Edge cases

- **Queen**: pull off, cap 7, order `(dist, heading)`. Her explore is the same as before (she never had the
  penalty).
- **No enemy in view**: identical to the old order minus the ally penalty.
- **Safety unchanged**: `_refusal` and the sprint plan still run on each tried candidate. A first step the enemy
  check refuses is refused (not blacklisted); an empty plan skips the candidate. Since all 7 tries may lie on the
  enemy side, a dragon can run out of tries and explore returns nullopt (falls through to idle/fallback). Dead-end
  and probe refusals blacklist every candidate with that first step, as today.
- **Far frontier**: D ignores our own distance (it is only the tiebreak), so the pick can be up to 20 steps away
  when a nearer frontier is further from enemies.
- **Behind the enemy**: the closest unseen tile may lie past the enemy; the path may run next to or through it. The
  checks refuse such steps; the candidate is then skipped.
- **Portals**: distance to enemies is grid Chebyshev, so an enemy beyond a portal pulls by grid position, not path.
- **Head-tile crossing**: gets `enemy_d(head)` like any candidate (no exemption needed: there is no penalty now).
- **Moving enemies**: ranks change every round; the 3-tile sticky margin stops flip-flops between frontiers that
  are about equally close to an enemy.
- **CPU**: a full collect within radius 20 plus `candidates x enemy tiles` Chebyshev distances, only on explore turns
  with an enemy in view.

## Tests

- Delete `tests/pt_explore_ally_penalty.cp`; add `tests/pt_explore_enemy_pull.cp` covering: pull orders by enemy
  distance over our distance; tiebreak by dist then heading; queen policy unchanged; no enemy → old order; stale
  enemy (seen an earlier round) ignored; full collection beyond 7 when active, 7 when not; sticky switch on enemy
  distance margin; enemy-refused first step still refused.
- Update the policy tests (`test_policy.cp`, `pt_policy.cp`), `pt_fake.hh` hp list, and any test that sets
  `explore_ally_penalty`.
- Gate: `bots/ourbot/run_tests.sh`.

## Result (reverted)

- Local A/B vs main 79bf1ef (24 games, 6 ladder maps): pull 13-11 (n.s.); round-limit wins 9-2, elimination wins
  4-9; queen deaths before r100 7 vs 4.
- Ladder as v49 (sub 20872), same 12 opponents ranked: 17-48 (26%) vs v48 41-69 (37%), Fisher p .14.
  Eliminations 8-26 vs 18-39; round-limit games decided by queen length 4-12 vs 14-15; queen dead by r100 34% vs
  25% (p .22); no_valid_action deaths/game 182 vs 158.
- Replays (every 5th round, r1-300): our head to nearest enemy tile median 6 vs 5, nearest own head 2 vs 2. The
  pull did not visibly move dragons towards enemies.
- Report: `ladder_replays/20872-v49/analysis/push-and-test/report.md`.
