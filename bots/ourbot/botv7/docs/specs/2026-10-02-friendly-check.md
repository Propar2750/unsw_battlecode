# Spec: friendly_check — don't box in an ally (botv7, Phase 1)

Date: 2026-10-02
Branch: `feat/botv7-friendly-check` (worktree `../unsw_battlecode-friendly`), off main 26abe60.
Issue: #16 (communication between bots so they don't block each other's path). Related, deferred: #24 (ally collisions through portals).
Status: spec written, waiting for the user's review. No code yet.

## What the user said (verbatim)

> i wanna work on communication between bots so that they all can work together and not waste turns and collide with each other or block each other. some of these rules could be fixed some could be through sonar. think about what all shapes this can take ?

> dont box in an ally sounds obvious but how do u actually implement it , what if ure route is through there do u still take the route? or u ban those move in map only, what if u can kill an enemy queen . 2. yeah also makes sense but we cant know if the friendly doesnt hv one which is even closer so we dont do 2nd. 3. i like this idea. 4. nope 4.
> in shape b: i was thinking about 2. and blacklisting those pearls basically letting them for 5 rounds imagine that there isnt actually any pearl there.
> Yeah feel free to run a lot of tests and try and determine what is going on in the background . primarily aiming for a and b lets say

> so it will also go as a friendly_check in safety and then functions will call it and flagged and each function will indiviually handled this . and yeah im only gonna do a level 1 check. first claim heard wins.
> i decided it to simply be 5 rounds. so ig i dont see much use of sonar except communicating pearl location, we have space but how do we use it . , nah we shall send the same word in each direction , pearl is the lowest priority communication. ig the reach is probably there

> Okay lets implement this in phases with a full arena regression test in between each of the changes
> 1. friendly_check LEvel 1 implementation. (gets its full spec behavior questions etc.)
> 2. The exploration gets slightly penalized if you are going towards your friendly bots (also full spec and behavior analysis before implementing)
> Deffered for later :- Pearl target communication , Portal Collisions. (Also raise a github issue for portal collisions)

Answers to the questions asked before this spec:
- **What a planner does with the flag:** "Like the enemy flag (Recommended)". Pearls and routes leave flagged first steps out of their search. Explore skips flagged directions. A sprint end that boxes an ally in is cut shorter. first_turn and fallback prefer unflagged moves but still take a flagged one if it is their only safe move.
- **The queen:** "No, queen untouched (Recommended)".
- **Regression:** "A/B + australia cpu test should be enough since it is not that big, and basically arena on botv7 unchanged(if it is not same as botv6) and botv6 and botv5 and yeah. also changes to be done in botv7."

## Why (measurement, `lab/allycomm`, botv6 = botv7 today, 55 games, 2026-10-02)

- About 80% of our deaths are dragons boxed in: all 4 neighbours blocked, so they send nothing.
- In **20–31% of all our deaths, an ally's move closed the dragon's last free neighbour** since its previous turn.
- The Level 1 rule below fires 14–24 times per 1,000 dragon-turns. The boxed ally then dies within 2 turns in 78% of cases; only about 13% get out because tails moved.
- The rule fires before **97–99%** of the deaths where an ally closed the last way out.
- This is correlation only: the measurement did not check whether the moving dragon had another good move.

## 1. The rule (Level 1)

An **ally head** is a tile with an ally segment's head seen this round:
- in `occ`, team bit = `m.my_team`, head bit set, `last_seen == now`;
- our own segments are never in `occ` (they live in the self layer), so we are never our own ally.

A move **boxes in** ally head H if:
- before the move H had **at least 1 free neighbour**, and
- after the move it has **0**.

"Before" is the board as it is at the start of our turn. "After" is the same board, with our current body removed and our body after the move put in.

A neighbour n of H is one of the 4 tiles `m.nbr[H*4 + d]`. Linked portals lead to their exit tile, as everywhere else. n is **blocked** if any of these holds:
- `n == -1`: kelp, or a row not built yet (lazy map);
- another dragon's segment (any team, H's own body and tail included) was seen on n this round: `occ[n]` and `last_seen[n] == now`. A dragon can't step onto its own tail, and other dragons' tails are treated as staying put;
- our body is on n: `m.is_self(n)` before the move, n in our body after the move;
- n is in `m.reserved` (the ring round our queen's head) **and H is not our queen**. A normal ally refuses ring tiles, so for it they are walls.

Otherwise n is **free**. That includes two cases:
- `n == -2`, a portal whose exit we have never seen: it might lead out;
- n not seen this round (`last_seen[n] != now`): we can't see it, so we don't claim it is blocked.

## 2. `safety.friendly_check(m, idx, now, body_tiles, *, pol) -> bool`

Same shape as `enemy_check`, so callers add it in the same places: we step our head onto idx from body_tiles.
- Our body after the move is `final_body(body_tiles, [idx], eat=bool(m.pearl[idx]))`.
- For a sprint, the caller passes the body from before the last step, exactly as `_end_ok` already does for `enemy_check`.

Returns True if the move boxes in **at least one** ally head (§1).

Order of work (cheap first):
1. False if `not pol.avoid_boxing_allies` (QUEEN), if `not hyperparameters.FRIENDLY_CHECK`, or if `idx < 0`.
2. False if no ally head is in view this round (`m.ally_heads` empty, §3).
3. For each ally head H, only an ally with a neighbour that our move newly blocks can change: some neighbour of H is in our body after the move and was not blocked before. For those, count free neighbours before and after.

Cache it for the turn like `enemy_check`, keyed by (idx, body), with its own Map/round reset.

**Edge cases:**
- **Already boxed in:** H had 0 free neighbours before the move. Not flagged; we didn't cause it.
- **Several allies:** flagged if any one of them is boxed in.
- **Our tail moves off a tile next to H:** that tile counts as free after the move. The engine moves our tail before H plays.
- **Eating a pearl on the last step:** the tail stays (`final_body` with eat), so one more tile stays blocked.
- **H next to us but out of our 7x7 view:** not in `ally_heads`, so never flagged (we can't see it).
- **H's neighbour out of our view:** counts as free (§1).
- **H is our queen:** checked like any other ally, but the ring doesn't count as blocked for her. In practice normals can't box her in, because her ring is a wall to them.
- **H could split its way out:** still flagged. This is part of the measured ~13% that would have got out anyway.
- **Boxing in an enemy:** never flagged; enemies are not allies.
- **Empty body_tiles:** our body after the move is just [idx], as in `enemy_check`.

## 3. `Map.ally_heads` (mapping.py)

A list of ally head tiles seen this round, our own excluded. It is built in `Map.update` in the same loop as `enemy_view`: when the dragon on a tile is ours by team, not our id, and `is_head()`, its tile is appended.
- Cost: one append per ally head in view (about 2.3 on average).
- No extra cost on the first turn.

## 4. Policy field and hyperparameter

- **Policy:** a new field `avoid_boxing_allies: bool`, True for NORMAL and False for QUEEN. The queen never runs the check (user: queen untouched).
- **hyperparameters.py:** `FRIENDLY_CHECK = True`, an on/off switch like `ROUTES` / `EXPLORE`, for the A/B and as a kill switch.

## 5. Who calls it and what they do with the flag

| Caller | What changes |
|---|---|
| `pearls.find_nearest_pearl`, `pearls.find_remembered_pearl`, `routes.candidates` | The `avoid` set (first steps left out of the BFS) also takes every neighbour of the head that `friendly_check` flags. The search then finds another path or another pearl; if none, None, and the turn goes on to explore / fallback, as an enemy flag does today. |
| `explorer.explore_dir` | A candidate's first step d is rejected if `friendly_check` flags it. Order: `can_move`, `enemy_check`, `friendly_check`, `safe_check`. The unknown-portal crossing (`nxt == -2`) is not checked, since where we land can't be simulated. |
| `movement._end_ok` (all sprints: route, pearl, explore) | A sprint end that `friendly_check` flags is rejected, with the body before the last step as for `enemy_check`. `_shorter` then tries shorter sprints, k = 1 last. `sprint_steps` / `sprint` / `_shorter` / `_end_ok` get a keyword `friendly: bool = True`. |
| the chase (`normal_turn`, `attacking.chase_path` sent with `movement.sprint`) | Passes `friendly=False`: it is part of the attack, which ignores the flag. |
| `normal_turn.first_turn` | Of the legal steps `enemy_check` doesn't flag (`clear`), it keeps only the ones `friendly_check` doesn't flag if at least one is left, and picks the pearl step from those. If every clear step is friendly-flagged, it uses today's `clear` (own survival first). The rest of first_turn is unchanged. |
| `fallback.fallback_dir` | Runs today's logic first on the legal steps `friendly_check` doesn't flag. Its answer is taken only if it is a direction whose `safe_check` code is ROOM or UNKNOWN_NO_PATH. Otherwise (no unflagged step, only NO_WAY_BACK, or SPLIT), today's logic runs on all legal steps, unchanged. A friendly flag never pushes us into a worse step or into a split. |

**Not changed** (they ignore the flag):
- `attacking.kill_queen`, `attacking.find_attack`, the chase;
- `defendqueen.defend`;
- `merge.suicide_now`, `merge.walk` (walking into an ally is the point);
- distress;
- `splitting.decide` and the pocket split;
- `movement.step`'s one-step safety net and `first_safe`. dirs[0] already passed the planners' check, and the net doesn't run `enemy_check` either;
- `movement.trapped` / `last_resort`;
- everything the queen does (`queen_turn`, `defense`, `patrol`).

Pocket routes (step 2c) go through `routes.candidates` and `_end_ok`, so they are covered.

**Behaviour to expect:**
- **A dragon whose next step would box an ally in** takes another path to the same pearl if there is one, else another pearl, else explores, else the fallback. Next turn the ally has moved, and the old path is usually open again.
- **A sprint that would end boxing an ally in** is cut shorter. The intermediate tiles don't matter: the ally moves only after our whole move.
- **When every step of ours is flagged,** we still move (fallback, first_turn). Our own survival comes before the ally's.
- **The check is on our body at the end of this turn only.** It never bans tiles in the map or in path searches beyond the first step, so long routes are not bent around allies who will have moved.

## 6. Debug and logs

Under `config.DEBUG` only: `FRIENDLY <round> <idx> <ally head x,y>` each time a flag removes a step or a sprint length (from `friendly_check` when it returns True). Nothing is logged outside DEBUG.

## 7. Tests (`bots/ourbot/botv7/tests/`)

Unit tests for `friendly_check`:
- a move that takes an ally's last free neighbour: True;
- the same move when the ally had 0 free neighbours before: False;
- our tail leaving the ally's other neighbour, so it still has a way out: False;
- eating a pearl on the move keeps the tail, which closes it: True;
- a ring tile counts as blocked for a normal ally and not for our queen;
- an unseen neighbour and a `-2` portal neighbour count as free;
- QUEEN policy and `FRIENDLY_CHECK = False`: always False;
- an enemy head boxed in: False;
- the cache is reset by a new round.

Caller tests:
- the pearl search takes another first step / another pearl;
- explore rejects a flagged direction;
- `_end_ok` shortens a sprint;
- the chase ignores the flag;
- first_turn and fallback prefer an unflagged step but take a flagged one when it is the only safe one;
- fallback never turns a ROOM step into a split because of the flag.

The whole suite passes (`bots/ourbot/botv7/run_tests.sh`).

## 8. Regression (between phases; user's choice)

All plain (no `--sandbox`), at most 3 games at once, one run at a time.
1. **A/B:** branch vs botv7 main on all 16 maps × both colours × 2 repeats = 64 games.
2. **vs botv5:** 16 maps × both colours = 32 games.
3. **botv6:** skipped while botv7 main is identical to botv6 (today they differ only in `run_tests.sh` and test config). If botv7 main changes before this runs, also 32 games vs botv6.
4. **Free readout:** `lab/allycomm/analyze.py` on the A/B replays (its replay-only metrics). Box events and ally-closed deaths per 1,000 turns, branch vs main.
5. **Australia CPU test:** `lab/cpucheck/run.py` sandboxed, branch vs botv7 main, on `australia.map` (from the unswbc templates) and `help.map`, seed 1, both colours, jobs 3. It must show 0 hidden restarts and no turn over 100M; report max points per turn and first-turn max.

**Success:**
- the A/B is not worse than main (win rate ≥ 50% within noise);
- box events and ally-closed deaths drop;
- CPU is clean.

Merging is the user's call.

## 9. Commits (atomic, on the branch)

1. this spec;
2. `Map.ally_heads` + test;
3. Policy field + `FRIENDLY_CHECK` + `safety.friendly_check` + tests;
4. pearls / routes avoid sets + tests;
5. explorer + test;
6. `movement._end_ok` / `friendly` keyword + chase passes False + tests;
7. first_turn + fallback + tests;
8. module docstrings (normal_turn order note, safety);
9. results file + spec status.

Each commit keeps the suite passing.
