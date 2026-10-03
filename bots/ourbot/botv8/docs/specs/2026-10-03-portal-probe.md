# Spec: portal probe — sonar check before crossing a portal (botv8)

Date: 2026-10-03
Branch: `feat/botv8-portal-probe` (worktree `../unsw_battlecode-portal`), off main a062dd5 (CPU cuts merged).
Issues: #30 (portal check with sonar), the fix for #24 (our dragons collide with allies through portals). #11 closed into #16/#24/#30. Sprint question: #31.
Status: draft for the user's review. No code yet.

## What the user said (verbatim)

> yeah close it and mentioned #24 and #30 for the portal check and #16, now we also have 2 issues for portals #24 and #30 what should we do ?

> i think echo will work . and yeah ig we shd also use the spotted dragons going inside as a signal but the sonar is actually a really great poossibility of working, when we reach to a portal adjacent tile that turn we will send the sonar if we get back an kelp echo we assume it is safe to go (it is still not 100% safe) but danger level 0 then if we have echo from a dragon that is level(1) and if we recieve the other dragons sonar(2) we have confirmation that there is a bot in front and then we can move to the side instead of going insde, so only one bot would die instead of both. and if u rnt able to move to the side you will also package the information of other possible moves in the initial sonar so we will use that to have n understanding of when who should suicide and what move to take, in worst case only 1 bot shd die.

> it depends on the length and one of our risks is that a split has its tail inside, so if the dragon has an equally good non -portal move take that .. but smaller dragons of <= 3 length should go with a)

> in level 2 make sure that u have decided to go into the portal the friendly head is not still there, if the friendly head is still calculated to be there, i.e. you are moving first - u shd suicide not output any action and let the other one come outside and eat your remains.

> a)

> c)

> b)

> c) Allow it and raise a gameplay question issue on it

> a)

> u sure 1. will work out correct right ? because we can also send a sonar before dying otherwise - i wont choose it if it is fullproof without it . im still going with a)

> yes looks right, go to next section

> yeah it looks right make sure portal check is obviously not being run when the bot has nothing to do with portals or isnt planning to go in it .

> a) yes and do it in a worktree and communicate with the other claude terminal (if needed)

> yeah it works.

> a) add the intent bit

What each short answer chose:
- **Enemy echo** (`a)`): handled like level 1 (length rule below).
- **Dragons seen going into a portal** (`c)`): not used as a signal.
- **When to probe** (`b)`): every turn our head ends next to a portal edge, whether or not we plan to cross.
- **Portal steps inside a sprint** (`c) Allow it ...`): allowed and never probed; question raised as #31.
- **Measure first** (`a)`): done, `lab/portalprobe/REPORT.md`.
- **Level 1, length <= 3** (`im still going with a)`): crosses anyway.
- **Branch base** (`a)`): off main, in a worktree.
- **Revised level 2 rule** (`yeah it works.`): §2.3 below.
- **Intent bit** (`a) add the intent bit`): the probe also says whether our plan's next step goes through that portal (§3, §4.2); A uses it to predict B (§2.3).

## Why (measurement, `lab/portalprobe`, 124 botv8 ladder games: 15202 + 15578)

- **16.7 portal deaths per game** (2,070; 5.8% of all our deaths), 89 of 124 games. Ally 76%, enemy 22%, own body 1%.
- **Every ally collision is a portal step**: 1,079 ally head-ons and 502 ally body hits, all through portals; 0 on plain steps.
- In **100%** of portal deaths the exit tile was already occupied when our turn started.
- The probe flags **91%** of portal deaths (own echo shows a dragon in 64%; an ally's probe heard in 50%).
- Heard an ally's probe (level 2): 1,035 crossings died, 2 survived.
- 84% of portal deaths are length 2-3. 0 were on a 2nd+ sprint step. No queen died through a portal.
- Cost of the level-1 length rule: 21 step-asides per 1,000 safe crossings.
- Messaging: 3.6% of our turns end next to a portal edge.

The re-play of the level-2 cases under the revised rule (§2.3) is in §12.

## 1. Engine facts the design rests on (`documentation/official/`)

- Dragons act **one at a time in increasing id order**. A dragon **must act every turn**; sending no action is suicide (`execution-order.md`, `death.md`).
- **Sonar** is cast after the action, from the new head, **only if the dragon is alive**. It travels straight, passes through portals, wraps, and stops at the first kelp or dragon segment. The dragon it hits reads it at the start of its next turn. No sender or team is carried (`sonar.md`). A dragon that suicides sends nothing.
- **Echoes** are counts per kind (kelp, ally, ally_head, enemy, enemy_head) summed over all sonars the dragon sent last turn, with no direction and no distance. Our own body counts as ally.
- A sonar sent into our own body (the edge behind the head) exits at the tail.
- **Moving into another dragon's head kills both**; into any other segment kills only the mover. A split is an action, so the parent's head **does not move** on a split turn.
- **A heard probe means the sender's head is on our exit now.** Every dragon acts exactly once per round in a fixed order, so between a sender's turn and its next turn every other dragon acts once. When we read its probe, the sender has not acted since sending it: its head is still on the tile the packet names. Measured: true in all 1,037 level-2 events.
- **Usually only one side hears.** The dragon that arrives second probes the one already there; the first one's probe was cast before the second arrived. The hearer ("A") is the lower id in 46% of level-2 events and the higher id in 54% (the other side reached the exit earlier the same round), so the rule must not depend on ids. The other side ("B") only has its own echo (normally `ally_head`) and can't learn what A does. B heard A's probe while approaching in 33% of events; such a packet doesn't come from B's exit tile, so §4.1 drops it.

## 2. The rule

### 2.1 Probing
- A normal dragon whose head, **after its move**, is next to one or more portal edges sends one probe through each of them, except the edge behind the head. Linked and unknown exits are both probed.
- On a probe turn it sends **nothing in the other directions**, so next turn's echoes come from the probes alone. The probe replaces our usual word (queen relay, enemy report, pearl claim, endgame STATUS) on that turn.
- Split children probe on their first turn too.
- The queen never probes, and ignores probe packets.

### 2.2 Levels (read at the start of the next turn, before any planning)
For each probed edge, using last turn's probes, this turn's echoes and the probe packets heard this turn:

| Level | When | Length <= 3 | Length >= 4 |
|---|---|---|---|
| 0 | echoes show no dragon (kelp, lost, or only our own body) | cross freely | cross freely |
| 1 | echoes show a dragon (ally, ally head, enemy, enemy head), no matching probe heard | cross freely | **avoid**: take an equally good non-portal move if one exists, else cross |
| 2 | a probe packet heard this turn came from the tile we would land on through this edge | **wall** + §2.3 | **wall** + §2.3 |

- Several probed edges: echo counts are totals, so any dragon echo makes **every** probed edge level 1. Level 2 is per edge (the packet names its tile).
- **Our queen on the exit:** if our queen's known head (`intel.board.queen_xy`, within `QUEEN_POS_MAX_AGE`) is the exit tile of a portal edge next to us, that edge is a **wall**, whatever the level.

### 2.3 Level 2: what A (the hearer) does
B's head is on our exit tile right now (§1: B hasn't acted since it sent the probe). B's packet gives B's length, B's stuck bit and B's intent bit.
**B will cross** = B is stuck, **or** B's length <= `PORTAL_SMALL_LENGTH` (3) **and** B's intent bit is set (B's plan's next step goes through this portal). That is B's own level-1 rule plus its plan; B cannot see what we do.
- The intent bit is a prediction, not a promise: B re-plans on its turn and may cross after all (§2.4).

| A's situation | A does | Result |
|---|---|---|
| B won't cross, A has a legal step | **step aside now** (a move, never a split) | nobody dies; if B crosses after all it hits A's neck and only B dies |
| B will cross, A has no legal step | **suicide** (send nothing) | A dies; B crosses into the freed tile and eats A's head pearl |
| B will cross, A shorter than B | **suicide** | the longer dragon survives and eats |
| B will cross, A as long as B or longer | **step aside now** (a move, never a split) | B crosses into A's neck and dies; the longer dragon survives |

- "Step aside" must move the head. A split leaves A's head on its tile, and B crossing into it would kill both. So whenever a level-2 peer is heard, A moves (or suicides) in step P (§5.3) and the planners don't run that turn. Measured: about 8 such turns per game.
- Several peers that will cross: decide against the longest of them.
- A has no legal step and no peer will cross: the turn goes on to the normal trapped handling (split if legal, etc.). If B crosses after all, both die (accepted risk).

### 2.4 What is not covered
- Portal steps on the 2nd+ step of a sprint are never probed (#31). Measured: 0 deaths, 9 of 17,063 safe crossings.
- Dragons arriving at the exit from the side, off the ray line (17% ally, 4% enemy of portal deaths), are only caught if they are on the line when we probe.
- B's side: the second arriver only has its echo, so a small B still crosses into A's neck when A steps aside. §2.3 makes sure that is then the shorter dragon.
- Dragons seen walking into a portal are not used (user: `c)`).

## 3. The packet (`communication.py`)

Type 7 `PORTAL_PROBE` (the last free type), same frame as every other word (3-bit type, 55-bit payload, 6-bit check):

    type 7 PORTAL_PROBE  x 6, y 6, length 10, stuck 1,     "my head is on (x, y), I am this long,
                         intent 1                          every non-portal step from here is blocked (stuck),
                                                          my plan's next step goes through this portal (intent)"

- `encode_probe(x, y, length, stuck, intent)`; `decode` returns `(TYPE_PORTAL_PROBE, x, y, length, stuck, intent)`.
- Length is capped at `MAX_LENGTH` (1023), like STATUS.
- The check rule and garbage handling are unchanged; type 7 becomes valid (a random word now passes a little more often; a false probe only makes one portal edge a wall for one turn).

## 4. `portalprobe.py` (new module; one instance per process, `probe`, like `intel.board`)

State kept between turns (per process):
- `sent`: the directions probed last turn and the head they were sent from (empty if last turn sent no probe);
- `self_expected`: how many of last turn's probes are expected to hit our own body (§4.3).

Per-turn results (rebuilt by `read`, empty by default):
- `wall_dirs`: directions from our head that are a wall this turn;
- `avoid_dirs`: directions to avoid this turn (level 1, length >= 4);
- `peers`: level-2 packets matched to an edge: `(d, length, stuck, intent)`.

### 4.1 `read(ct, m, now, pol)` — main.py, right after `intel.board.update`
- Returns at once (sets stay empty) unless `PORTAL_PROBE` is on, `pol` is NORMAL, and either `sent` is non-empty or `intel.board.probes` (packets heard this turn) is non-empty.
- Probe packets: each `(x, y, length, stuck, intent)` is matched to a portal edge d next to our head whose exit is tile (x, y). A packet that matches nothing is dropped (it hit our body, not our head, or came from elsewhere).
  - Unknown exit (`nbr == -2`): if exactly one unknown-exit portal edge is next to our head and the packet matched no known exit, that edge becomes a **wall only** (not a peer: we can't tell the packet came from our exit and not from a ray that hit our body, so it never triggers a step-P suicide). Plan amendment, 2026-10-03.
- Echoes (`ct.get_sonar_echoes()`), only if `sent` is non-empty and our head is still the head we probed from: `dragons = ally + ally_head + enemy + enemy_head - self_expected` (floored at 0). `dragons > 0` -> level 1 for every edge in `sent`.
- Level 2 edges -> `wall_dirs`; queen on an exit -> `wall_dirs`; level 1 edges with our length >= 4 (`ct.get_length() > PORTAL_SMALL_LENGTH`) -> `avoid_dirs` (minus walls).
- Known exit tiles of `wall_dirs` are added to `m.reserved` for this turn (a new set; `intel.board.update` rebuilds it every turn).
- `sent` and `self_expected` are cleared at the end of `read`.

### 4.2 `send(ct, m, body, now, pol) -> bool` — main.py, in place of `intel.board.send` when it returns True
- Returns False at once unless `PORTAL_PROBE` is on, `pol` is NORMAL, and the predicted head (`body.predicted[-1]`) is known.
- Probe directions: every d with `m.edge[head*4 + d] == 3` (portal), except the edge behind the head (`d == (heading + 2) & 3`, heading after the move). None -> return False: `intel.board.send` runs as today.
- Otherwise: one `PORTAL_PROBE` word (our predicted head, our length after the move, the stuck bit, the intent bit for that direction) is sent in each probe direction, nothing else; `sent` and `self_expected` are stored; return True.
- **Intent bit:** 1 for direction d if `movement.next_dir == d`. `movement.sprint` sets `next_dir` to the first direction of the planned path it did **not** send this turn (`dirs[len(sent)]`), and -1 when it sent the whole path, sent nothing, or `step()` replaced the direction. Every turn starts with `next_dir = -1` (main.py, before the planner), so a turn without a path-based move (first turn, fallback, trapped, split, attack, step P) has no intent. Pearls, routes, explore and the chase send through `sprint`, so they set it. The merge walk moves with `movement.step`, not `sprint`, so a merge-walk turn sends intent 0.
- **Stuck bit:** 1 if no non-portal direction from the predicted head leads to a tile that is `>= 0`, not in the predicted body except its tail (the tail moves), not in `m.reserved`, and not occupied by a dragon seen this round. A 1-step guess about next turn.
- **Edge behind the head:** the direction whose `m.nbr` is the predicted neck (`predicted[-2]`), which also covers a neck across a portal.

### 4.3 Own-body echo (`self_expected`)
For each probe direction, walk the ray from the predicted head over `m.nbr` (straight on, through linked portals, wrapping), for at most `w + h` tiles:
- stop at kelp (`-1`) or an unknown exit (`-2`): nothing expected;
- stop at a tile with a dragon seen this round, or not seen this round: nothing expected (we can't know what is there);
- reach a tile of our predicted body: expect one `ally` echo.

Measured: own-body probes were 3 of 2,070 portal deaths, so this is cheap insurance, not a big effect.

## 5. Where it takes effect

### 5.1 Walls: `movement.why_not` + `m.reserved`
- `movement.why_not(m, head, d, now, pol=)` returns `"portal"` when `d in portalprobe.probe.wall_dirs` (one emptiness test first). So `can_move`, `first_turn`, the fallback, `movement.trapped` and `last_resort` all refuse the step.
- Known exit tiles are in `m.reserved`, so BFS, route and room searches and sprint steps refuse them too. This covers every turn step, attacks, the queen chase and pockets included.

### 5.2 Avoid: `safety.portal_check(d) -> bool`
- `d in portalprobe.probe.avoid_dirs`; False at once when the set is empty.
- Called next to `friendly_check` at the first-step filters, with the same meaning ("skip this first step if anything else exists, else still take it"):
  - `pearls.find_nearest_pearl` and `pearls.find_remembered_pearl` (`avoid` sets), `routes.plan` (`avoid` set): these build `avoid` from the 4 neighbours; the comprehension iterates directions so `portal_check(d)` can be asked;
  - `explorer.explore_dir`: a candidate direction with `portal_check(d)` is rejected (this also covers unknown exits, which the explorer crosses);
  - `normal_turn.first_turn` and `fallback.fallback_dir`: prefer directions without the flag, take a flagged one if it is the only option.
- Attacks, the queen chase, defendqueen, pockets (2c) and the merge walk ignore `avoid` (as they ignore `friendly_check`). Walls still apply to them.

### 5.3 Step P in `normal_turn.execute_turn`
After distress (D) and the endgame suicide (E), before the first turn (0) and everything else. Runs only when `portalprobe.probe.peers` is non-empty:
1. `crossing` = the peers that will cross (stuck, or length <= `PORTAL_SMALL_LENGTH` with the intent bit).
2. `legal` = directions with `movement.can_move` (walls already refused).
3. `crossing` non-empty and (no legal step, or our length < the longest crossing peer's length) -> send nothing, return `"portal-suicide"`.
4. No legal step (so `crossing` is empty) -> go on with the turn (walls in place; the trapped handling decides).
5. Otherwise step aside now: the first of `legal` (heading order, as in `first_turn`) that `safety.enemy_check` doesn't flag and `safety.friendly_check` doesn't flag; else the first of `legal`. `actions.move`, return `"portal-aside"`.

## 6. Cost: nothing runs when portals don't matter (user's requirement)

| Piece | Does work only when | Otherwise |
|---|---|---|
| `portalprobe.send` | the predicted head is next to a portal edge (4 edge lookups) | returns False; `intel.board.send` sends as today |
| `portalprobe.read` | we probed last turn, or a probe packet arrived | returns; sets stay empty |
| `safety.portal_check` | `avoid_dirs` non-empty | one emptiness test |
| `why_not` wall test | `wall_dirs` non-empty | one emptiness test |
| step P | a level-2 peer was heard | one emptiness test |
| `movement.next_dir` | a sprint sent part of a path | one assignment per turn |

The one cost kept by choice is the probe itself: a dragon next to a portal probes even when it is not going in (user: `b)`), so the dragon across can hear it.

## 7. Behaviour walkthrough (normal dragon)

- **Nowhere near a portal:** identical to today (same word sent in all 4 directions, no checks).
- **Walking past a portal, not crossing:** probes instead of its usual word for that turn; next turn's read finds level 0/1 and sets `avoid`/`wall`, which no planner consults since none plans that step.
- **Level 0:** crosses as today.
- **Level 1, length <= 3:** crosses as today. **Length >= 4:** pearls/routes/explorer skip the portal first step if another plan exists; first_turn and the fallback prefer another step; if nothing else is possible it still crosses.
- **Level 2:** the portal is a wall. Step P suicides or steps aside per §2.3 (it always acts, so the planners don't run that turn).
- **Endgame merge (E) and distress (D):** run before step P, unchanged. A probe turn in the endgame sends no STATUS that turn.
- **Split turns:** a split leaves the head in place; step P never splits while a level-2 peer is heard (it moves or suicides).
- **Our queen:** never probes, never reads; her exit tile is a wall for normals next to that portal. Her last-resort crossing (`movement.portal_step` in `_trapped`, queen-survival spec §2) is unchanged: `wall_dirs` is always empty in her process.

## 8. Hyperparameters and debug

- `PORTAL_PROBE = True`: the whole feature. False -> `read`/`send`/`portal_check`/step P/wall test all return at once and the bot sends and moves exactly as before.
- `PORTAL_SMALL_LENGTH = 3`: level 1 crosses anyway at this length or below; also "B will cross".
- DEBUG logs (main.py collects them like `friendly_log`):
  - `PORTAL <round> <d> L<level> echo=<kelp,ally,ally_head,enemy,enemy_head> self=<n>` per probed edge;
  - `PORTAL peer <round> <d> <x,y> len=<n> stuck=<0/1>` per matched packet;
  - `TURN ... portal-suicide` / `portal-aside` from step P.

## 9. Tests (`bots/ourbot/botv8/tests/`)

- **Packet:** `encode_probe`/`decode` round trip, length cap, type 7 accepted, bad check rejected, other types unchanged.
- **intel:** `PORTAL_PROBE` words go to `intel.board.probes` and nowhere else; the queen ignores them.
- **read:** level 0 (kelp echo), level 1 (ally, ally head, enemy, enemy head echoes), own-body echo subtracted, several edges -> all level 1, length <= 3 -> no avoid, level 2 via a matching packet, non-matching packet dropped, unknown-exit matching, queen on exit -> wall, walls added to `m.reserved`, early return when nothing was sent and nothing heard.
- **send:** no portal next to the predicted head -> False and no sonar; portal edges -> one probe per edge, none behind, nothing in other directions; stuck bit both ways; intent bit set only on the edge `movement.next_dir` names; queen -> False.
- **movement.next_dir:** whole path sent -> -1; prefix sent -> the next direction; `step()` replaced the direction -> -1; nothing sent -> -1.
- **Step P:** each row of §2.3 (stuck, short + intent, short without intent, long), several peers (longest crossing peer decides), never splits while a peer is heard, no peers -> no effect.
- **Switch off:** with `PORTAL_PROBE = False`, `read`/`send`/`portal_check` do nothing and the wall test never fires.

## 10. Regression

1. **Switch off = no change:** same-seed `unswbc run -v --seed N` logs identical to main on several maps with `PORTAL_PROBE = False`.
2. **Local A/B (switch on vs off)** on the ladder maps with portals (Portals, Islands, Schooltime, Default, Australia, Slithery Fight, Queen Of Spades, Maze): at least 3 repeats per map and colour, at most 3 games at once. `lab/portalprobe/analyze.py` on those replays: portal deaths per game (ally/enemy), double deaths, suicides, step-asides, probe turns; win rate with CI.
3. **CPU:** a few sandboxed `lab/cpucheck` games on portal maps: no hidden restarts, no turn over 100M.
4. **Ladder (after merge, user uploads):** `lab/portalprobe` on the new ladder games vs the 124-game baseline.

## 11. Commits (atomic, on the branch)

1. this spec;
2. `communication`: `PORTAL_PROBE` packet + tests;
3. `intel`: collect probe packets (`board.probes`), queen ignores + tests;
4. `hyperparameters` + `portalprobe.py` (`read`, `send`, own-body trace) + tests;
5. `movement.next_dir` (set by `sprint`) + tests; `main.py`: reset `next_dir`, `read` after `intel.board.update`, `send` before `intel.board.send`;
6. `movement.why_not` wall test (+ `m.reserved` walls from `read`) + tests;
7. `safety.portal_check` + call sites (pearls, routes, explorer, first_turn, fallback) + tests;
8. `normal_turn` step P + tests;
9. regression results in §12 of this spec.

## 12. Re-play of the level-2 cases (`lab/portalprobe/analyze_v2.py --first124`, `out_v2_first124.txt`)

Same 124 games. Not a re-simulation: B's reaction is played with a 1-step check on the board at the start of A's turn; "B crosses" uses B's level-1 rule (length <= 3 or stuck).

| earlier rule (A steps aside if it can) | n | revised rule (§2.3) | n |
|---|---|---|---|
| A aside, B crosses -> B dies | 578 | A stuck -> A suicides | 350 |
| A suicides, B crosses and eats | 332 | A >= B: A aside, B dies | 388 |
| A suicides, B steps aside | 18 | A shorter -> A suicides | 190 |
| both step aside | 107 | both step aside | 107 |
| B already dead | 2 | B already dead | 2 |
| **our deaths (now 2,070)** | **928** | **our deaths** | **928** |

- Both rules lose the same number; the revised rule keeps the **longer** dragon: survivor longer 425 vs 235, mean length of the dead 2.59 vs 2.86. The 104 cases where the survivor is shorter are a stuck A.
- **All portal collisions:** our deaths 3,149 (25.4 per game) now -> 1,859 (15.0 per game) under either rule. If B crossed only when it was facing the portal, 1,412 (11.4 per game). Only 26% of Bs were facing the portal, so "B will cross" over-predicts.
- The earlier report's 1,281 assumed a step-aside saved both dragons; playing B out gives 1,859.
- Same pattern on all 271 botv8 ladder games now downloaded (`out_v2_all.txt`).

## 13. Results (2026-10-03, branch HEAD 96183a4)

- **Tests:** 889 pass. **Switch off = main:** same-seed logs identical to main on portals, islands, schooltime and devil (seed 7).
- **Local A/B, probe on vs probe off** (same code, `PORTAL_PROBE` True/False), 3 repeats x both colours, 0 errors (`arena/results/20261003-171612-portal-ab-ladder`, `20261003-172155-portal-ab-maps`):

| map | probe on wins |
|---|---|
| portals | 3/6 |
| schooltime | 5/6 |
| default | 4/6 |
| slithery_fight | 4/6 |
| queen_of_spades | 5/6 |
| islands | 4/6 |
| australia | 3/6 |
| **total** | **28/42 = 66.7% (Wilson 95% CI 51.7-79.1%)** |

- **Portal deaths on those replays** (`lab/portalprobe/analyze.py`, 42 games per arm): 48.1 -> 37.0 per game; ally head-on double deaths 981 -> 72; ally body hits 467 -> 992 (the designed trade: one dragon dies instead of two); enemy collisions 542 -> 445.
- **Step-P suicides** (2 DEBUG games on portals, 74 suicides, 5 step-asides): 65 had no legal step left (only the walled portal edges), 9 were shorter than a stuck peer; mostly our length 2-4 against short peers with intent.
- **CPU (sandboxed, lab/cpucheck):** portals max 67.6M, 0 hidden restarts. Schooltime: probe on 5 hidden restarts (one dragon, rounds 436-442, one game), probe off 3; max 96.8M vs 97.6M; no turn over 100M in either arm. Late-game restarts exist on main too (see the botv8 CPU notes); not attributed to the probe.
- Local wins don't predict the ladder; the deciding check is the ladder re-run of `lab/portalprobe` after upload (§10.4).
