# Spec: trade attack — ram a shorter or equal enemy when an ally will eat the drops (issue #37)

Date: 2026-10-04
Issue: #37 (feat/ Attack enemy even when the absolute attack is a loss)
Branch: `feat/trade-attack-37`

## What the user said (verbatim)

Issue #37:

> "not to be mentioned" strategy copy
> The idea is that if i go and kill an enemy bot even if my length is more; if a nearby friendly bot can eat those
> leftover pearls and there is no nemy to eat them nearby; the consequence of this is that we will also defend more
> agressively if our bot is alone
> This should lead in net gain in our team length

In the session:

> #37 . we need to go into depth of how we can implement this because this can be a game changer edge.

Answer to "What did you mean by 'we will also defend more aggressively if our bot is alone'?":

> Both but first lets only implement the attack part that attack when your allies are near and opponents arent even
> if ure longer.

Answer to "How far should our length be allowed to exceed the enemy's?": **Payoff > 0 (Recommended)**.

Answer to "How should the bot decide that our allies (not the enemy) will eat the dropped pearls?": **Simple view
check**.

On the design below:

> yeah go ahead . and execute

## Why

`attacking::find_attack` only rams enemy heads whose known minimum length is greater than ours. A head-on collision
kills both dragons, and each dead dragon drops a pearl on every second segment, starting at the head (length L drops
ceil(L/2)). If our side eats all of those pearls, the trade gains us lead even when we are longer:

    our change   = -a + ceil(a'/2) + ceil(b/2)
    their change = -b
    lead change  = b + ceil(b/2) + ceil(a'/2) - a

Here a is our length now, a' is our length at the moment of the hit (after the sprint), and b is the enemy's length.
If the drops are split evenly, the lead change is b - a, a plain trade. If the enemy eats them all, it is strongly
negative. So the trade only pays when our side owns the drops. This spec judges that with a simple view check.

At round 500 only the queen's length counts, so these pearls pay off only if they later reach the queen (by
merging) or if the dragon-count edge wins by elimination. The ladder judges that, not this spec.

## Scope

In: the attack part (a new `find_trade`). Out: the defence half (a lone dragon of ours fearing longer enemies whose
allies are near). It gets its own issue after this one. Also out: per-pearl ownership races, and any change to
`find_attack`, `kill_queen` or the queen's turn.

## Design

### 1. `attacking::hit_length` (attacking.cpp/.hpp)

    std::optional<int> hit_length(const mapping::Map& m, const std::vector<int>& body_tiles,
                                  const std::vector<int>& path_tiles);

This is the body-walking logic now inside `simulate`. It returns our body length when the last step (the step into
the target head) is about to run, or nullopt where `simulate` returns false. `simulate` becomes
`return hit_length(m, body_tiles, path_tiles).has_value();` and behaves exactly as before.

- Pearls eaten on earlier steps add length. Paid steps (from step index ceil(L/4) on, minimum 1 free step) remove a
  segment.
- The last step is paid for (the "can pay" check runs) but removes no segment before the hit: the engine kills both
  dragons at the destination check, before step 4 of "Applying a move".
- Empty `path_tiles`: returns `body_tiles.size()`. `simulate` returned true for that case, so it still does.

### 2. `safety::_report_near` made public (safety.cpp/.hpp)

`_report_near(m, idx)` moves out of the anonymous namespace and is declared in safety.hpp. Its behaviour is
unchanged: true if some sonar-reported enemy tile (`intel::board.reported`) is inside the wrapped 7x7 box around
idx, and false for idx < 0 or no reports. `_in_view_box` stays private.

### 3. `hp::TRADE_ATTACK` (hyperparameters.hpp)

`inline bool TRADE_ATTACK = true;   // #37 trade attack (spec 2026-10-04-trade-attack-37)`. False makes
`find_trade` always return nullopt (for A/B runs).

### 4. `attacking::find_trade` (attacking.cpp/.hpp)

    std::optional<std::vector<int>> find_trade(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                                               int now, int my_length);

It returns the directions of a sprint into the head of one enemy that is no longer than us, or nullopt. In order:

1. `!hp::TRADE_ATTACK`, `head < 0` or empty `body_tiles` → nullopt.
2. **An ally is near:** `m.ally_heads` is empty → nullopt. (The queen counts as an ally.)
3. **No other enemy is near:** every tile in `m.enemy_view` must hold the same dragon id (`occ >> 5`), and one of
   those tiles must be its head (`occ & 4`). Two or more enemy dragon ids in view, including a second dragon whose
   body alone is in view, → nullopt. No enemy head in view → nullopt.
4. **No reported enemy is near:** `safety::_report_near(m, head)` → nullopt.
5. **Target length:** the target id is not in `enemy_length::enemies.table` → nullopt. Otherwise
   b = `est_length_min`. If b > my_length → nullopt (`find_attack` handles longer enemies).
6. **Path:** `dirs = sprint_attack_viable(m, body_tiles, head, target, now)`. None or empty → nullopt.
7. **Payoff:** turn dirs into path tiles by walking `m.nbr[t * 4 + d]` from head. a' = `hit_length(...)`.
   Trade only if `b + ceil(b/2) + ceil(a'/2) - my_length > 0` (ceil(x/2) = (x + 1) / 2), else nullopt.

Examples (path of 1 step, so a' = a):

| a | b | lead change | trade? |
|---|---|---|---|
| 8 | 3 | 3+2+4-8 = 1 | yes |
| 10 | 3 | 3+2+5-10 = 0 | no |
| 5 | 5 | 5+3+3-5 = 6 | yes |
| 2 | 2 | 2+1+1-2 = 2 | yes |
| 12 | 4 | 4+2+6-12 = 0 | no |

With sprint cost (a = 8, b = 3, a 5-step path, 2 free steps): steps 3 and 4 are paid and each removes a segment,
so a' = 6 and the lead change is 3+2+3-8 = 0. No trade.

### 5. normal_turn (normal_turn.cpp)

Right after the `find_attack` block and before the queen chase:

    {
        const auto dirs = attacking::find_trade(m, tiles, head, now, ct.get_length());
        if (dirs.has_value() && !dirs->empty()) {
            if (config::DEBUG) ct.output_log("ATTACK trade", now, py_str(*dirs));
            attacking::attack(ct, *dirs);
            return "attack-trade";
        }
    }

The order becomes kill_queen > find_attack (longer enemies) > find_trade > chase > the rest. The queen's turn
(`queen_turn`) does not call it, so the queen never trades.

## Behaviour and edge cases

- **Equal lengths** now trade when the view check passes. Before this, nothing attacked an enemy of our own length.
- **Enemy queen in view:** `kill_queen` runs first with the same path finder. If that fails, `find_trade` fails too.
- **A 2 rams a 2** (lead change +2). `simulate` already refuses a step the dragon can't pay for.
- **An ally head right next to the enemy** still counts as near. The view rule doesn't model that the ally might
  be the next to collide.
- **Stale enemies** are not considered. `m.enemy_view` is this turn's view only.
- **Portals:** vision doesn't reach through a portal, so an enemy just across one goes unseen. This is a known gap
  shared with the rest of the bot.
- **Last rounds / merge phase:** no special case. Drops in the last few rounds may never be eaten. Revisit only if
  ladder data shows it.
- **b is the minimum known length.** The true length is at least b, so the real lead change is at least the
  computed one.

## Tests (bots/ourbot/tests/pt_attacking.cp; run_tests.sh is the gate)

- `hit_length`: a straight path gives the length; a pearl on the path adds 1; a paid step before the last removes 1;
  a paid last step removes nothing; an unpayable step gives nullopt; `simulate` still matches on the existing tests.
- `find_trade`:
  - trades 8 into 3 with one ally head in view;
  - no trade for 10 into 3;
  - trades 5 into 5;
  - no trade with no ally head;
  - no trade with a second enemy dragon's body (no head) in view;
  - no trade with a sonar-reported enemy inside the 7x7 box;
  - no trade when the enemy is not in the length table;
  - no trade when the enemy is longer than us;
  - no trade with `hp::TRADE_ATTACK = false` (restore it after);
  - a sprint cost that flips the decision (8 into 3 trades next to us, but not 5 steps away).
- `safety::_report_near`: a report inside the box is true, outside is false, idx < 0 is false.

## Evaluation (ladder, per CLAUDE.md)

After an upload: the rate of `attack-trade` turns; for each trade in replays, the dropped pearls eaten by our side
against theirs within about 10 rounds; the dragon-count gap at r40 and r100; and the win rate against the previous
version on the same maps.
