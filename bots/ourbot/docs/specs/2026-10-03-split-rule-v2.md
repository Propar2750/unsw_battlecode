# Split rule v2: split at length >= 4 until round 350, queen stops at round 75

User (verbatim, 2026-10-03): "okay slightly different splitting rule, we split uncodonditionally till round 350 at length >=4 and we remove the >=7 case altogether. And we stop queen splitting at round 75 . do this in botv8 .
Also after it run a deep check on why we are losing etc. and i will upload and run matches on that bot"

Answers to follow-up questions (2026-10-03):
- Rule E (eat first) **stays**; "unconditionally" removes the length/round bands only.
- The queen's round-75 stop covers her **strategic split only** (queen_turn step 1b). Her trapped split (fallback 4.3, `movement.trapped`, QUEEN_FALLBACK_SPLIT) is unchanged.
- Before round 75 the queen uses the same new rule **plus** her existing `_split_safe` guard (unchanged).

Why: ladder review lab/ladder_review/README.md (botv7, 60 games). The queen's max length was <= 4 in 40 of 60 games. We were eliminated on small maps in 19 of 36 losses, behind on dragon count by round 100.

## 1. splitting.decide (normal dragons and the queen)

Old rules (first match wins): 1. `now < 125` and L >= 4; 2. `now < 350` and L >= 7; 3. `now < 350` and 4 <= L < 7 and the tail wins a pearl race (`race_child`). Then rule E, then `ct.can_split(k)`.

New rules:
- 0. `not pol.may_split` -> 0 (unchanged).
- 1. `now < SPLIT_UNTIL_ROUND` (350) and `L >= SPLIT_MIN_LEN` (4) -> k = SPLIT_CHILD_LEN (2).
- Rules 2 and 3 are **removed**, with rule 3's helpers (`race_child`, `tail_nearest`, `head_round`) and TAIL_PEARL_RADIUS: nothing else uses them.
- Rule E (`head_pearls` - `tail_pearls` > EAT_FIRST_MARGIN -> 0) and `ct.can_split(k)` are unchanged.

Hyperparameters: delete SPLIT_FREE_UNTIL_ROUND (125), the old SPLIT_MIN_LEN (7) and TAIL_PEARL_RADIUS. Rename SPLIT_MIN_LEN_EARLY (4) to SPLIT_MIN_LEN. Keep SPLIT_UNTIL_ROUND = 350 and SPLIT_CHILD_LEN = 2 (its comment no longer mentions rule 3).

Behaviour, including edge cases:
- Rounds 0..349: any dragon of length >= 4 asks to split off 2 (its rear 2 segments) every turn, unless rule E holds it back for a turn or the engine forbids the split (64 dragons alive -> `can_split` false -> 0). A long dragon sheds 2 segments a turn until it is length 3. The parent keeps L-2 >= 2 and the child gets 2, both legal.
- Round 350 onward: no strategic split (unchanged).
- Length 2-3: never splits (4 = 2 + 2 is the smallest legal split).
- Unknown tail / empty body: rule 1 needs no tail. Rule E's T is 0 (tail_pearls) and H still counts, as before.
- Not affected (separate code paths): pocket-route tail split (routes), `movement.trapped` splits (normal and queen), distress, merge.

## 2. queen_turn step 1b

New hyperparameter QUEEN_SPLIT_UNTIL_ROUND = 75. Step 1b (strategic split) runs only when `now < QUEEN_SPLIT_UNTIL_ROUND`. It still calls `splitting.decide(..., pol=QUEEN)` and then `_split_safe`, unchanged.

Behaviour, including edge cases:
- Rounds 0..74: as before, but with the new rule 1 (length >= 4 before 350, so effectively length >= 4).
- Round 75 onward: step 1b is skipped entirely. She goes on to routes / pearls / explore / patrol / idle / fallback and keeps all her length.
- Her trapped split (fallback 4.3 via `movement.trapped`, QUEEN_FALLBACK_SPLIT = 2) still fires at any round when no step passes her checks and the split is legal. This is a survival move, not a strategic split.
- Her first turn (`first_turn`) is unchanged: no strategic split on the process's first turn.
- `splitting.decide` itself knows nothing about the queen's cutoff. The round gate lives in queen_turn, so a normal dragon at round 75+ still splits.

## 3. Tests

- test_splitting.py: drop the rule 2/3 and race_child tests. Rule 1 holds at rounds 10, 124, 125, 200 and 349 for length 4. Round 350 gives 0. Length 3 gives 0. Rule E and the illegal-split tests stay. The queen gets the same k as NORMAL from `decide` at any round (the cutoff is not in `decide`).
- test_queen_turn (or the existing queen split tests): at round 74, a safe queen of length >= 4 splits ("split"). At round 75 she does not ("split" not returned by step 1b). A trapped queen at round >= 75 of length >= 4 still splits via fallback.
- test_normal_turn.py: fix tests that assumed no split at round 150 (NOW = 150 was "rule 1 off"). Pick a round >= 350, or a body of length <= 3, where the test is about something other than splitting, and keep what each test checks.
- Full suite passes: `bots/ourbot/botv8/run_tests.sh`.
