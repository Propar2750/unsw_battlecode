# Spec: attack at zero payoff (find_attack and find_trade take >= instead of >)

Date: 2026-10-07
Branch: `feat/attack-ge-zero`

## What the user said (verbatim)

> In the attacking strategy we currently do, if the payoff is greater than zero, I want to change that to if the
> payoff is greater than or equal to zero, so a 2-length snake will attack another 2-length snake.

Answer to "Which check: find_attack (> to >=), find_trade (> 0 to >= 0), or both?": **Both**.

> After that push and test

## Change

1. `attacking::find_attack` (attacking.cpp): candidates are enemy heads with `est_length_min >= my_length` (was `>`).
   Its implicit payoff is b - a (no drops counted); it now fires at b - a = 0, so equal lengths ram head-on.
2. `attacking::find_trade` (attacking.cpp): trades when `b + ceil(b/2) + ceil(a'/2) - my_length >= 0` (was `> 0`).

Tail attack (`find_tail`'s payoff check and its k cap) is unchanged.

## Behaviour and edge cases

- **2 vs 2:** a length-2 dragon next to a length-2 enemy head rams it (find_attack), with no ally needed. Both die.
  The sprint step rules are unchanged: a length 2 still only has its one free step.
- **Equal lengths, any length:** find_attack fires before find_trade, so find_trade's own equal-length case (from
  #37) now only matters when find_attack's sprint fails. It uses the same path finder, so it fails there too.
- **b is the minimum known length:** the true enemy length is >= b, so the real payoff is >= the computed one.
- **New zero-payoff trades** (ally in view, lone enemy): 10 into 3, 12 into 4, 6 into 2, 11 into 3 adjacent.
  12 into 3 (-1) still does not trade. A sprint can still flip a trade: 11 into 3 five steps away hits at 10,
  payoff -1, no trade.
- **Queen:** unchanged. queen_turn calls neither function.
- **Order unchanged:** kill_queen > tail attack > find_attack > find_trade > chase.
- **child_sure** (tail attack) still requires the child to see more than k enemy segments. With the new >= it is
  more conservative than the child's find_attack. Left as is.
