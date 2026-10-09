# Spec: attack pays for drops the enemy will eat

Date: 2026-10-09
Branch: `feat/attack-enemy-drops`

## What the user said (verbatim)

> LEts change attack a bit if the enemy is near and our friend is not near ; then the payoff should have a - term
> similar to how we have a + term in attack trade.

Answer to "What counts as 'the enemy is near'?": **Another enemy (Recommended)**: an enemy tile in view that isn't
the target's, or a sonar report in the 7x7 box around our head (`_report_near`). If the target is the only enemy
around, nothing changes.

Answer to "What should the minus term be?": **Full mirror**: b - L - ceil(b/2) - ceil(a'/2) >= 0 (keeps the `>=`).

## Why

`find_attack` rams an enemy head when its known minimum length b is at least our length L. It counts this as a
payoff of b - L >= 0. That is right only if the drops are split evenly. A head-on hit kills both dragons, and each
drops ceil(length/2) pearls. `find_trade` (#37) adds the drops to our side when an ally is near and no other enemy is.
This change does the opposite: when another enemy is near and no ally is, the enemy side eats the drops:

    our change   = -L
    their change = -b + ceil(b/2) + ceil(a'/2)
    lead change  = b - L - ceil(b/2) - ceil(a'/2)

a' is our length at the moment of the hit (`hit_length`, after pearls and paid steps on the sprint).

## Scope

In: `attacking::find_attack` only. Out: `kill_queen` (killing the queen stays unconditional), `find_trade`
(it already needs an ally head), `find_tail` (the child's split), the tail-attack order, the queen's turn and
pseudo queens.

## Design

### 1. `hp::ATTACK_ENEMY_DROPS` (hyperparameters.hpp)

`inline bool ATTACK_ENEMY_DROPS = true;`. When false, `find_attack` behaves exactly as today.

### 2. `attacking::find_attack` (attacking.cpp/.hpp)

The candidates and their order stay the same (enemy heads in view with a length record and est_length_min b >= L,
longest first). For each candidate with a viable sprint `dirs`:

1. **Gate.** The minus term applies only when all of these are true:
   - `hp::ATTACK_ENEMY_DROPS` is on,
   - `m.ally_heads` is empty (no head of ours in view, the queen included: the same "friend near" test as
     `find_trade`),
   - another enemy is near: some tile in `m.enemy_view` has `occ >> 5` different from the target's id, **or**
     `safety::_report_near(m, head)` is true.
2. **Payoff.** Walk `dirs` from `head` to get the path tiles (as `find_trade` does) and let a' = `hit_length(m,
   body_tiles, path)`. Accept the candidate only if `b - L - (b+1)/2 - (a'+1)/2 >= 0`, where L = `my_length`.
3. If the payoff fails, **try the next candidate** (as when there is no sprint). If no candidate passes, return None.

When the gate is off, the candidate is accepted exactly as today.

### 3. Measuring it (DEBUG only)

`find_attack` counts the candidates it refused at step 2 in `attacking::drop_vetoes` (a namespace int, reset to 0 at
the start of each call). In `normal_turn`, when the main `find_attack` call returns None and `drop_vetoes > 0`, log
`ATTACK dropveto <n>`. The call inside the `TAIL preempt` DEBUG block does not log.

## Behaviour

| Situation | Before | After |
|---|---|---|
| Target is the only enemy in view, no report near | attack if b >= L | same |
| Ally head in view (any number of enemies) | attack if b >= L | same |
| No ally head, another enemy dragon in view (a head or only body tiles) | attack if b >= L | attack only if floor(b/2) >= L + ceil(a'/2) |
| No ally head, target alone in view but a sonar report in our 7x7 box | attack if b >= L | same as the row above |

What the threshold means when a' = L (no pearls or paid steps on the sprint): L=2 needs b >= 6, L=3 needs b >= 10,
L=4 needs b >= 12, L=5 needs b >= 16, L=8 needs b >= 24. When the gate is on, most attacks without an ally stop.

After a refusal the turn falls through to `find_trade`, which also returns None (it needs an ally head). Then come the
queen chase and the rest of the normal turn, the same as when there is no sprint today.

### Edge cases

- **Two candidate heads in view.** Each is "another enemy" for the other, so both go through the payoff. The longer one
  is tried first. If it fails, the shorter one is tried and has to pass the same test with its own b and a'.
- **Another enemy seen only as body tiles** (head out of view) counts as near.
- **Sonar report on the target itself.** `_report_near` cannot tell whose report it is, so a report in our 7x7 box
  turns the gate on even if the reported dragon is the target. This matches `find_trade`, which refuses in the same
  case.
- **The enemy queen in view.** `kill_queen` runs before `find_attack` and does not change. If the queen is in view
  but `kill_queen` found no sprint, she counts as another enemy for any other target.
- **a' > L** (pearls on the sprint) makes the bar higher. **a' < L** (paid steps) makes it lower: the paid tiles are
  gone and nobody eats them.
- **`hit_length` returns None** cannot happen once `sprint_attack_viable` has passed `simulate`. If it does, skip the
  candidate.
- **A nbr step of -1 while walking `dirs`** cannot happen for a BFS path. If it does, skip the candidate.
- **Our own body tiles** are not in `enemy_view`, so they never count as enemies.

## Tests (tests/pt_attacking.cp)

- Gate off (ally head in view; or target is the only enemy and no report): b >= L attacks as before.
- Gate on with a second enemy dragon in view: b = 2L refused; b = 2L + 2·ceil(L/2) (or larger, so the formula
  holds) accepted.
- Gate on through a report only (`intel::board.reported` set inside the box): refused.
- Two candidates: the longer one fails the payoff, so the next one is tried.
- `ATTACK_ENEMY_DROPS = false`: today's behaviour with the gate conditions present.
- Existing `find_attack` tests that set up a second enemy without an ally must be updated to the new behaviour, not
  deleted. pt_normal_turn tests that route through "attack" are checked the same way.

`run_tests.sh` is the gate.

## How to judge it

The metric this change targets is attacks that hand drops to the enemy. On the ladder re-run bench, compare:
- `ATTACK` count and `ATTACK dropveto` count per game,
- the deaths of our refusing dragon within 5 rounds of a veto (the refused target was longer and may ram us anyway),
- the fate of the refused attack's drops vs today's version: did enemies eat them within 10 rounds.
