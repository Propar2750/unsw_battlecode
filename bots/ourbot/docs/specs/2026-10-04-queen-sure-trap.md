# Spec: the queen splits 2 + calls distress instead of stepping into a sure trap (match 1056421)

Date: 2026-10-04
Branch: `fix/queen-sure-trap`, off `main` c051072 (v25)

## What the user said (verbatim)

> i want to make a change in the queen, it shd prefer to send the distress signal (if helpful) and split off 2
> rather than going into a position where it is surely trapped. https://game.battlecode.au/visualiser?match=1056421
> this death shdnt happen again.

Answer to "At r354 the queen had two dead ends ... Where should 'split 2 + distress' rank?":
**Only below sure traps (Recommended)**: move > split+distress > sure-trap move.

Answer to "When she would split but can't (length 3, or the team is at 64 with no queen slot), what should she do?":
**Move + distress**: take the same move, and also send distress naming the allies next to her current head.

## The death (ladder game 1056421, weakhold, v25 = c051072)

Re-run on the ladder bench (`lab/ladder_review/rerun_all.py`, DEBUG copy of c051072): 500/500 rounds identical,
so the logs below are the real ladder turns.

- r353: queen #1, length 7, head (33,2) after a pearl sprint. Body (33,2) (33,1) (32,1) (31,1) (31,0) (30,0) (29,0).
- r354: `TURN 354 QUEEN fallback`. N is her own body, E (34,2) is ally #63's tail. Two legal steps:
  - S (33,3): NO_WAY_BACK, room 0. It is boxed only by ally #63's head (34,3) and an enemy tail (33,4). Both moved
    away the next round. With other dragons ignored, the room search gives **ROOM (35)**.
  - W (32,2): NO_WAY_BACK, room 1. A two-tile corridor (32,2)-(31,2) closed by kelp and her own body (31,1). With
    other dragons ignored it is still **NO_WAY_BACK**. This is a sure trap.
  - `fallback::_pick` keeps the NO_WAY_BACK move with the most room, so it picks **W**.
- r355: W again, into (31,2). Kelp on W and S, her own body on N and E.
- r356: no legal step. `certain_death`, so the #34 max split: child 5, queen 2. The child's tail stays on (31,1).
- r357: no legal step, nothing to split. Death by `no_valid_action`.

## Change

"Sure trap" is a new helper in `safety`:

```
bool sure_trap(const Map& m, const std::vector<int>& body_tiles, int nxt, int now, const Policy& pol)
```

It returns true iff stepping onto `nxt` is NO_WAY_BACK **even with every other dragon removed**. Kelp, unlinked
walls and her own body (which frees over time, as in every room search) still close the pocket. It runs `_room_search`
on `final_body(body_tiles, {nxt}, pearl[nxt] != 0)` with `max_age = -1`, the same "ignore other dragons" search
that `split_trapped` (#28) uses. Fog (UNKNOWN_NO_PATH) is not sure. `nxt < 0` (unknown portal exit) is not sure.

The queen only (`&pol == &policy::QUEEN`; normal dragons are unchanged):

1. **Ranking, `fallback::_pick`.** Among NO_WAY_BACK candidates, one that is not a sure trap beats a sure trap,
   whatever the room. Inside each group the most room still wins and the first of equals still wins. ROOM still
   returns at once, and fog still beats NO_WAY_BACK.
2. **Ranking, `queen_turn::_least_risky`.** The sort key becomes `(sure_trap, NO_WAY_BACK, enemy flag, code rank,
   -room)`. A sure trap ranks below everything, including an enemy-flagged step. The rest of the #34 order stays.
3. **Split instead of a sure-trap step, `queen_turn::_fallback`.** Both of her fallback moves go through a new
   helper `_sure_trap_split`: the `fallback_dir` move and the `_least_risky` move. If the chosen step's tile is a
   sure trap:
   - if `actions::may_split(ct, hp::QUEEN_FALLBACK_SPLIT, true)`: `SPLIT 2`, then `intel::board.call_distress(ct,
     m, head, now)`, and return `"sure-split"` (no move). DEBUG log `QUEEN sure-split <round> <dir> <length>`.
   - otherwise: `call_distress`, then take the step as today (`"fallback"` / `"risky"`).

   If the chosen step is not a sure trap, nothing changes.

"If helpful": `call_distress` already names only allies with a part on one of her four neighbouring tiles, seen
this round. With none, distress stays empty and she sends her position as usual.

At r354 under this spec: (1) makes `_pick` choose S (33,3), which is not a sure trap, so no split happens. Rule (3)
fires only when every legal step is a sure trap.

## Behaviour and edge cases

- **Some step is ROOM or fog:** unchanged. `_pick` returns ROOM at once, and fog beats NO_WAY_BACK.
- **Only dead ends, at least one not sure:** she takes the best non-sure dead end (most room). No split. (r354.)
- **Only sure traps, split possible:** SPLIT 2 in place, so her head stays where it is. The child is her last two
  tail segments and walks off head first from the old tail. Distress names every ally next to her head:
  - An ally with a **higher id** hears it later the same round, plays `distress-die` and frees its tiles before
    her next turn. An ally with a **lower id** hears it next round, before her turn, and dies then.
  - Distress travels by sonar, from her head, N/E/S/W. A named ally gets it only if its tile is the first dragon
    part a ray hits. An adjacent ally is always hit first in its own direction.
- **Next turn after the split:** she is 2 shorter. The pocket may stop being a sure trap, because her body frees 2
  turns sooner. A freed ally tile may also open a step. She re-runs the whole chain. If every step is still a sure
  trap she splits again: 7 → 5 → 3, or 6 → 4 → 2.
- **Only sure traps, can't split** (length 3 or 2, or 64 alive): distress, then the step as today.
  **Note:** by definition a sure trap stays NO_WAY_BACK with every dragon removed, so killing an adjacent ally
  can't open it. In this case distress costs an ally and her position broadcast for that turn, and cannot save
  her. Kept because the user asked for it. One-line change to drop it if wanted.
- **Enemy head next to her when she splits in place:** same exposure as the existing trapped split. Not guarded.
- **Pearl on the step:** `final_body` grows her by one there, as in every other room check.
- **Unknown portal exit (`nxt < 0`):** never a sure trap. `_decide` already prefers such a step over a split.
- **No legal step at all:** unchanged (`movement::trapped`, the #34 rule).
- **Defense, routes, pearl, explore, idle:** unchanged. This only touches her fallback.
- **CPU:** at most 4 extra room searches, only on her fallback turns.

## Out of scope

- Defense (`defense::choose`) and pearl sprints stepping into sure traps.
- Normal dragons.
- A hyperparameter switch.

## Delivery

One branch, `fix/queen-sure-trap`, worktree `../queen-sure-trap`. Commits:

1. this spec;
2. `safety`: `sure_trap` + `pt_safety` tests (sure corridor, dragon-only box, fog, `nxt < 0`, pearl on step);
3. `fallback`: queen ranks non-sure dead ends above sure traps + `pt_fallback` tests (the r354 layout, normal
   dragons unchanged);
4. `queen_turn`: `_least_risky` key + `_sure_trap_split` in `_fallback` + `pt_queen_turn` tests (split + distress,
   can't-split move + distress, non-sure step unchanged);
5. merge into main.

Gate: `bots/ourbot/run_tests.sh`. Check: re-run 1056421 on the ladder bench. r0-353 must stay identical and r354
must log the step S. After r354 the replay is a counterfactual (the puppet can't react), so the queen surviving
past r357 is only a sanity check.
