# Spec: the queen splits like a normal dragon (botv5)

Date: 2026-10-02
Branch: `feat/botv5-queen-split` (worktree `../unsw_battlecode-qsplit`), branched off `feat/botv5-queen-bubble` (60323be): both change `queen_turn.py`.
Status: approved by the user ("yeah go ahead"); implementing.

## What the user said (verbatim)

> i think one change that we shd do is that the queen should also be using the same splitting rule as normal turn so that we populate the map with enough bots. which is ig why we are losing some games.

Design approved: "yeah go ahead".

Context (documentation/official/structure.md): a game ends early only when a whole team is eliminated; at round 500 the longer queen wins (a dead queen is length 0). Against botv4 we often lose by elimination (rounds 14-25 on small maps), so more dragons matter.

## Behaviour

1. `policy.QUEEN.may_split` becomes True (only `splitting.decide` reads it). `splitting.decide(ct, m, body, now, pol=QUEEN)` then applies the same rules as for normal dragons: 1 (early, L >= SPLIT_MIN_LEN_EARLY), 2 (L >= SPLIT_MIN_LEN until SPLIT_UNTIL_ROUND), 3 (tail pearl race), E (eat first), legality (`ct.can_split`). Its docstrings' "the queen: no split" lines are updated.
2. New step in `queen_turn.execute_turn`, after `defense.defend` and before the pearls step: `k = splitting.decide(...)`; if k and the guard (3) passes: `actions.split(ct, k)`, return `"split"` (the same string as her trapped split; under DEBUG log `QUEEN split <round> <k> <L>` so the two can be told apart). Skipped on her first turn (first_turn runs instead) and when defense acted.
3. **Queen-only guard:** a split turn means she does not move, so she splits only if her current head tile is safe to stand on: `safety.enemy_check(m, head, now, body_after, pol=QUEEN)` is False, where body_after = her body tiles minus the k rear segments that leave (`tiles[k:]`, tail first). This uses her strict check, reported enemies included (sonar §6). No head (< 0) or no body tiles: no split.
   - Note: enemy_check simulates "our head moves onto idx" (final_body appends idx); for standing still pass the tiles such that the result is her real post-split body — e.g. `body_after[:-1]` with idx = head, or add a small helper; pick whichever is exact and say which in the docstring.
4. The child is the rear k segments; it is a new process with id > 1, so it plays `normal_turn`.
5. Unchanged: her trapped fallback split (`QUEEN_FALLBACK_SPLIT`, `movement.trapped`), normal dragons' splitting.

Edge cases:
- before round SPLIT_FREE_UNTIL_ROUND she splits whenever she reaches length 4, so she is often length 2-3: then she cannot do her trapped split (needs length >= 4) and has 1 free sprint step;
- a team at UNIT_LIMIT: `ct.can_split` false -> no split (as for normals);
- defense acted this turn: no split (defense comes first);
- endgame: rules 1-2 stop at SPLIT_UNTIL_ROUND (350), so she stops splitting well before the merge (last 75 rounds) feeds her.

## Tests

- QUEEN.may_split True; decide() for the queen gives the same k as for NORMAL on the same board.
- queen_turn: splits (actions.split k) when decide says so and nothing threatens her tile; does not split when an enemy head can reach her current tile (in view), or when a reported enemy's view covers it; defense acting first wins; first turn never takes this step.
- Normal dragons unchanged (existing splitting / normal_turn tests pass).

## Measuring

Arena: this branch (combined with feat/botv5-enemies-queen, as the "combo" A/B) vs combo and botv4, 13 maps x both colours: wins, eliminations, queen death round and reason, number of our dragons over time if cheap to get.
