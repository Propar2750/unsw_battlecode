# Spec: explore blacklists a portal step the portal probe blocks, for 10 rounds

Date: 2026-10-05
Branch: `fix/explore-probe-blacklist`
Follows: `2026-10-05-explore-target.md` (its "Known edge case")

## What the user said (verbatim)

> what fix do u suggest for this edge case

> go ahead build the fix and merge it

The fix proposed and accepted: a crossing step refused by the portal probe is a temporary blocked exit; blacklist that
candidate and every candidate behind the same first step for 10 rounds (new `EXPLORE_PROBE_BLACKLIST_ROUNDS = 10`).
Enemy and friendly refusals stay un-blacklisted.

## Why

Explore-only self-play on genmap g07_max_maze: dragon A#4 has two unlinked portals next to each other ((7,55) cross
0 and (7,54) cross 2). Their exits (7,9) / (7,8) are where B#5 stands, and B#5 also wants to cross. The portal probe
reports the peer, so the crossing step is refused with `portal`. That is not a dead end, so explore-target doesn't
blacklist it; the sticky target walks to the other portal, gets refused the same way, and the pair ping-pongs every 4
rounds for 100+ rounds (B#5 mirrors it).

## Change (explorer only)

1. **New refusal kind** `STEP_PROBE` from `explorer::_refusal(d)`, checked in this order:
   - `portalprobe::probe.wall_dirs` contains d (what `movement::why_not` reports as `portal` first) → `STEP_PROBE`;
   - otherwise `!movement::can_move` → `STEP_REFUSED` (as today);
   - otherwise `safety::portal_check(d)` (the probe's `avoid_dirs`) → `STEP_PROBE`;
   - then enemy / friendly → `STEP_REFUSED`, `safe_check == NO_WAY_BACK` → `STEP_DEAD_END`, else `STEP_OK`, as today.
   The step is taken or refused exactly as today; only the refusal kind is new.
2. **Blacklist duration per kind.** A dead-end refusal blacklists for `EXPLORE_BLACKLIST_ROUNDS` (20), a probe refusal
   for `EXPLORE_PROBE_BLACKLIST_ROUNDS` (10). The keys are the same as for dead ends: the tried candidate and every
   candidate this turn with the same first step. Both in the sorted-list loop and for a refused kept target (spec
   explore-target B.3).
3. **Storage.** A blacklist entry holds the first round it is a candidate again (`until = now + rounds`); a key is
   blacklisted while `now < until`. Re-blacklisting keeps the later `until` (a 10-round probe entry never shortens a
   20-round dead-end entry). Dead-end entries behave exactly as before (blacklisted at r → candidate again at r+20).
4. **Switch.** `EXPLORE_PROBE_BLACKLIST_ROUNDS = 0` turns probe blacklisting off (STEP_PROBE then behaves like
   STEP_REFUSED). `EXPLORE_BLACKLIST_ROUNDS = 0` still turns dead-end blacklisting off; each switch is independent.
5. **Log.** `EXPLORE black <round> <x,y> <cross> <n>` gains a last token: `noway` or `probe`.

## Behaviour and edge cases

- g07 case: refused at (7,55) → that key (and same-first-step keys) blacklisted 10 rounds → the next pick is (7,54) →
  refused → blacklisted → explore picks something else. After 10 rounds the portals are candidates again; if the exit
  is still blocked, the same happens once more.
- `wall_dirs` / `avoid_dirs` only exist while a probe exchange is live (next to a portal), so this only fires on a
  first step into a portal.
- A probe refusal on a step onto a normal tile (avoid_dirs on a non-portal direction) blacklists too; same rule.
- The queen: her policy never crosses portals, so crossing candidates never reach her; a probe refusal on her first
  step blacklists the same way if it happens.
- In the full bot a normal dragon with probe peers runs `normal_turn::_portal_yield` before explore, so this mostly
  matters on turns where explore does run next to a portal (no peers that turn, or the queen).
- Unchanged: enemy / friendly / kelp / dragon / self refusals never blacklist.

## Tests

`bots/ourbot/run_tests.sh` is the gate. New tests:
- a `wall_dirs` refusal of a crossing candidate blacklists it and same-first-step candidates for 10 rounds (skipped at
  r+9, candidate again at r+10), log token `probe`;
- an `avoid_dirs` (portal_check) refusal blacklists the same way;
- a probe entry does not shorten a dead-end entry for the same key (still blacklisted at r+19);
- `EXPLORE_PROBE_BLACKLIST_ROUNDS = 0`: no blacklist on a probe refusal;
- a kept (sticky) target refused by the probe is blacklisted and the other direction is taken;
- the g07 shape: two adjacent crossing candidates, both exits probe-blocked → after two refusals neither is picked.

## Lab check (2026-10-05)

Explore-only self-play, 22 genmaps, explore-target (before) vs this fix:

| | explore-target | + probe blacklist |
|---|---|---|
| normal flip-flops / 100 consecutive explore pairs | 1.50 | 0.03 |
| normal head oscillation / 100 explore turns | 1.73 | 0.01 |
| team coverage r50 / r100 | 78.3 / 89.5% | 79.9 / 90.4% |
| normal dragons died | 105/113 | 105/113 |

g07_max_maze: the A#4 / B#5 ping-pong (59 / 53 oscillations) is gone; 6 `EXPLORE black ... probe` lines in that game.
`portals` (2 games): no oscillation or flip-flops either way.
