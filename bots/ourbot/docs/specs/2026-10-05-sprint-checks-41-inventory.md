# Working notes: sprint end checks, re-ranking and check levels (#41)

Date: 2026-10-05
Status: superseded by 2026-10-06-sprint-checks-41.md (implemented). The "Proposed" lines below were Claude's
suggestions during the design discussion, not decisions; the spec holds what was decided.

## What the user said (verbatim)

> Which all functions call movement::sprint im analyzing issue #41 in depth

> the actual info comes from routes::plan and find nearest pearl etc. include those as well

> can you tell me what end checks in stage B does it enforce for each of the path producers

> so the problem is that the information of a route being rejected becauase the stage b check failed should be
> passed over and actually that call should be taken by the callers so that they can rerank and take appropriate
> calls?

> we should do level 2; it should use some helper functions to calculate its future state and then run the checks
> on the end state as well and then rerank ..

Answers to the design questions so far:

- "How much of #41/#42 should this re-rank design include?" → **Re-rank + #41 levels** (#42 pacing stays separate).
- "Where should the check strictness live once callers pass levels?" → **Caller spec only**: each call site passes a
  full check spec; the enemy / friendly / room strictness fields leave `Policy`.
- "How far should explicit CheckSpecs reach in this branch?" → "lets explore some presets but lets explicitly discuss
  each and every case indiviually and then club the similar behaviors into presets"

> can you make a md file with this info

> take @bots/ourbot/docs/specs/decisions.md

The user's per-case decisions, verbatim from `decisions.md` (2026-10-06):

```
P1 - (E-POL and F-POL )
    P2 - #50 (to adress later) js make sure that queen does not go into pocket or fog, if its room check fails
    than it doesnt consider it.
    P3 - Add R-Pol
    P4 - seems fine
    P5 - E-Pol,F-Pol,R-Pol
    P6- fine
    P7 - A* should not be too costly this case shdnt exist
    chase path should have BFS
    Chase - E0F0R0

  also make this change that queen also outputs r0r1andr2 . and doesnt forcefully put 1-->2 masking
  S1,S2- shouldnt room be r2 .
  S3- yeah this normal queen pol it is fine.
  S4 - E0 F0 R0
  S5 - is all right
  S6 - all right
  S7 - E1 F1 R1
  S8 - all right
  S9 - all right
  S10 - all right but make sure that the queen never goes into fog
  N1 - all right
  N2 - all right , threat detection uses E2 and movement uses F0 and R0
  N3 - all right E3 is for evaluating is the trade is worth it .
  N4 - add F1
  N5 - all right
  N6 - all right
  N7 - all right
  N8 - all right
  N9 - all right
  N10 - all right
  N11 - all right
```

Answers to the follow-up questions (2026-10-06):

- Queen fog, once `_safety` stops rewriting her fog result → "That change that we are doing, mostly we are gonna
  require queen to have full room and hence pass r2 check. which is generally specified i nthe producer function
  notes that we made, in very rare cases it might not require to pass that check basically it comes before that is
  for sure 100% trapped. we moved the same functionality of checks to the producer functions which shd check it for
  queen ."
- P1 → **E+F always, keep portal**.
- S5 → **Proposal: R1 unless POCKET**.
- P7 and chase → **Delete greedy; chase as is**.

On the presets and the helper (verbatim):

> sprint should also have E+F
> helper interface  : make a helper function called checks() in which you will pass whatever checks you want and you
> can also pass the defined preset and it will return whatever that check decides. if needed for reranking the
> functin should return which check passed and which check failed. or we cna make the helper function which returns
> which checks fail.
> yes.
> yeah we havent thought abt the re-ranking loop in each producer.

- Presets (FULL / NO_ROOM / POCKET / NONE) → **yes**; S6 becomes E1 F1 (R1 for FOG routes only).
- Where the re-ranking loop lives → **A: inside each producer**.
- `checks()` evaluation → **Evaluate all** (full fail mask).
- probable with an empty plan → **Fall through, count as blocked**.
- FOG gate in `routes::plan` inside a pocket → **Yes, friendly always**.

On the first version of the spec (verbatim, 2026-10-06):

> make R2 ; R3 where r2 is passing 25 room tiles and is fog after that. and r3 is the current r2. Queen explore first
> step can be taken into r2
> Wdym the veto is removed? why i didnt permit that? the veto behavior should be as before only or do i not
> understand the veto behavior

- S3, the queen's explore sprint end → **R2, same as P6**.
- N9, the queen's idle step → **R2, as today**.
- P3, where the nearest-pearl search's new first-step room check goes → **Per candidate + veto** (the remembered
  search's rule).
- A pearl R3 refuses but today's queen rule (R2) accepts → **No, skip it this turn** (the veto stays as before).

From here on the spec (`2026-10-06-sprint-checks-41.md`) is the source of truth. §7 below is the earlier reading, kept
for history: its R2 (full room) is the spec's R3.

Issue #41 (verbatim, from the issue body):

> in Stage B , we pass what all checks do we want and i wanna say that we should implement levels of checks inside
> each check and pass that in as well . and ive not been asked how and what are we passing to this in any chance .

## 1. The problem

`movement::sprint` (movement.cpp:357) runs in two stages:

- **Stage A**, `sprint_steps` (movement.cpp:259). Walks `dirs` as far as this turn allows and records the body after
  each step. It stops at:
  - the free-step cap (`free_steps(L)`);
  - a tile not seen this round, our own body, an occupied tile, or a reserved tile;
  - a step outside `sprint_radius`;
  - a portal, for the queen.
  - Edge case: if step 0 goes into an unlinked portal, it returns `{d}` at once (a one-step blind sprint). The queen
    never does this.
- **Stage B**, `_shorter` + `_end_ok` (movement.cpp:313-355). Tries ends k = top, top-1, top-2
  (`SPRINT_MAX_CHECKS = 3`), then k = 1, and sends `dirs[:k]` for the first end that passes, in order:
  1. pacing: the end tile is in `targets` and has no pearl → reject;
  2. `enemy_check(end, body before the last step, ignore_heads)`;
  3. `friendly_check(end)`, only when `friendly`;
  4. `safe_check(body after k steps) == DEAD_END` → reject, only when `room_check`. `UNCERTAIN_DEAD_END` passes.

**The silent override.** When no end passes, `sprint_steps` returns `[]`, and `sprint` still sends
`step(dirs[0])` (movement.cpp:370-371). That step only gets `why_not` legality. The caller sees a non-empty result
and counts it a success, so `_claim`, `pocket_left` and the turn reason all fire for a move every stage B check
refused.

Measured on the v26 re-run bench (76 games, 481k sprint calls, verified prefix only):

- stage B empty in 0.4% of sprint calls;
- probable makes up 37.1% of those (friendly 1129, enemy 247, room 38), explore 0.2% (room);
- died within 2 rounds: probable enemy-vetoed 76.5%, explore room-vetoed 46%, baseline 3.9%.

**Pacing never fires today.** A sprint only enters tiles seen this round (`last_seen == now`). For those tiles
`Map::probable_pearl` (mapping.cpp:158) is true only if a pearl is on the tile. So every target a sprint can end on
already holds a pearl. That is #42's concern; it is out of scope here.

## 2. The design direction (agreed so far)

- **Level 2, re-rank.** Producers use a helper that computes this turn's sprint for a candidate path: k steps, and
  the body after them. They run the end checks on that state as well as their own whole-path checks. A candidate that
  fails is skipped and the next one is tried. If none pass, the producer returns nothing and the turn chain falls
  through (route → pearl → explore → probable → fallback).
- `sprint` then sends only what was verified, or returns `[]`. It no longer overrides with `step(dirs[0])`.
- **#41 levels.** Each check gets explicit levels. Every call site passes a full spec; the strictness fields leave
  `Policy`. Similar cases are grouped into presets after each one has been discussed.

Open, not yet discussed:

- The helper's exact interface (a `sprint_steps` that returns the plan plus why it failed? a separate `TurnPlan`?).
- Whether stage A's step-0 failure (the blind portal step) also returns `[]`.
- Re-rank cost: one `sprint_steps` per candidate tried, with a `safe_check` each where the room check is on.
- What becomes of the fallback rate (target ~1%) when more turns fall through.

## 3. Who calls `movement::sprint`, and where the path comes from

| # | Turn function | Producer (where the path comes from) | `sprint` site | `room_check` | `targets` | Other args |
|---|---|---|---|---|---|---|
| 1 | queen `_chain` | `routes::plan(in_pocket=false, can_split_later=false)` | queen_turn.cpp:65 | FOG only (never for her) | `r->targets` | |
| 2 | queen `_chain` | `pearls::find_nearest_pearl`, then `find_remembered_pearl` | queen_turn.cpp:76 | false | `{pearl}` | |
| 3 | queen `_chain` | `explorer::explore_dir` | queen_turn.cpp:83 | true | `{}` | |
| 4 | `execute_turn` | `attacking::chase_path` (q from `enemy_queen_head`) | normal_turn.cpp:157 | true | `{}` | `ignore_heads={q}`, `friendly=false`; gated by `sprint_steps` at :155 |
| 5 | `execute_turn` → `_send_route` | `routes::plan(false, POCKET_ROUTES && _below_limit)` | normal_turn.cpp:251 (call :177) | FOG only | `r->targets` | `friendly=true` |
| 6 | `_in_pocket` → `_send_route` | `routes::plan(in_pocket=true, _below_limit)` | normal_turn.cpp:251 (call :211) | FOG only | `r->targets` | `friendly=false` |
| 7 | `execute_turn` | `find_nearest_pearl`, then `find_remembered_pearl` | normal_turn.cpp:184 | false | `{pearl}` | then `_claim` |
| 8 | `execute_turn` | `explorer::explore_dir` | normal_turn.cpp:194 | true | `{}` | |
| 9 | `probable::act` (from normal_turn.cpp:198) | `probable::pick` + `pathfinding::astar` FOUND | probable.cpp:142 | true | `{target}` | |
| — | `routes::plan` FOG gate (no move) | the route being ranked | routes.cpp:278 (`sprint_steps`) | true | `set(seq)` | `friendly=!in_pocket` |

`find_nearest_pearl` is skipped when `routes::no_pearl` is set (queen_turn.cpp:73, normal_turn.cpp:181).

Not via `sprint`: `attacking::*` and `defendqueen` build their own directions with `sprint_attack_viable` and send
them through `attacking::attack`.

### What each producer already checks

- **`routes::plan`** (routes.cpp:208)
  - `candidates` (routes.cpp:27): one BFS with a first-step avoid set, up to `PEARL_RADIUS`, at most
    `ROUTE_CANDIDATES` pearls. The avoid set: `enemy_check` always; `portal_check` and `friendly_check` only when
    not `in_pocket`. Claims are ignored when `in_pocket`.
  - `walk` simulates the body along each pearl sequence. `safe_check(final)` on the **whole-route** end:
    ROOM → ROOM route; else POCKET if `k >= need && can_split_later && escape_check`; else `UNCERTAIN_DEAD_END` → FOG
    only if `sprint_steps(room_check=true)` takes at least one step; else dropped.
  - Edge case: nothing checks the tiles between the first step and the end.
- **`find_nearest_pearl`** (pearls.cpp:41)
  - BFS with `first_step_avoid` (portal, enemy, friendly), up to `PEARL_RADIUS`, claimed pearls skipped.
  - `safe_check(body_after(whole path))` (#45: every pearl on the way grows the body). ROOM → returned;
    DEAD_END → vetoed for `PEARL_VETO_ROUNDS`; the first `UNCERTAIN_DEAD_END` is kept and returned only if the
    first step alone is ROOM.
- **`find_remembered_pearl`** (pearls.cpp:81)
  - Gated by `_remembered_in_reach`. Same BFS, up to `MEMORY_PEARL_RADIUS`, pearls beyond `PEARL_RADIUS` within
    the age budget.
  - Checks only the **first step**, `safe_check(body, {step}) != DEAD_END`. Failures are vetoed. No end check.
- **`explorer::explore_dir`** (explorer.cpp:178)
  - Plain BFS (no first-step avoid), unseen tiles plus unknown portal crossings, blacklist, sticky target.
  - First step only, via `_refusal`: `wall_dirs` / `portal_check` → probe; `!can_move` → refused; enemy /
    friendly → refused; `safe_check(body, {nxt}) == DEAD_END` → dead end (blacklisted). It already re-ranks
    on a refused first step.
- **`attacking::chase_path`** (attacking.cpp:163): plain BFS to the nearest tile next to the queen's head. No checks.
- **`probable::act`** (probable.cpp:112): `pick` = nearest out-of-view pearl tile passing `rule`; `astar` with
  other dragons blocking. No checks on the path.

### Gaps between the producer checks and stage B

- **Different body.** The producer's room check is on the body after the whole path. Stage B checks the body
  after this turn's k steps. Routes (except FOG) and both pearl sprints run with `room_check = false`, so a sprint
  that stops part-way has no room check where it actually ends the turn.
- **Remembered pearl** has no room check beyond the first step anywhere.
- **Chase** and **`_in_pocket`** run without the friendly check (deliberate today).
- **Every row has the silent override** (§1).

## 4. Check levels

Today's strictness knobs, sorted into per-check ladders. Each level includes the one before it.

| Check | Levels | NORMAL today | QUEEN today | Policy fields it replaces |
|---|---|---|---|---|
| enemy | `E0` off · `E1` #26 length rule · `E2` all heads (+ `unsure_enemy_extra`, unknown-length heads assumed `4 * SPRINT_ATTACK_MAX_STEPS`) · `E3` + sonar-reported enemies · `E4` + portal-side tiles | E1 | E4 | `fear_all_enemy_heads`, `unsure_enemy_extra`, `avoid_reported_enemies`, `avoid_portal_tiles` |
| friendly | `F0` off · `F1` don't box in an ally | F1 | F0 | `avoid_boxing_allies` (plus `hp::FRIENDLY_CHECK`) |
| room | `R0` off · `R1` NORMAL (`room_tiles`, fog passes) · `R2` STRICT (`QUEEN_ROOM_TILES`, fog → ROOM / DEAD_END by `fog_room_tiles`) | R1 | R2 | `room_tiles`, `unseen_counts_as_room`, `allow_unknown_no_path`, `fog_room_tiles` |
| pacing | off / on (target set) | — | — | (#42) |

Correction (2026-10-06): the room search (`_room_search`, safety.cpp:67) never counts unseen tiles as room, for either
dragon. It only reaches seen tiles, and returns fog (`UNCERTAIN_DEAD_END`) when it had to skip unseen ones.
`unseen_counts_as_room` is read only by `escape_check` (fog with `ESCAPE_FOG_TILES`+ tiles counts as a way out), which
the queen never reaches. So R1 and R2 differ in which result passes and in the tile count, not in how unseen tiles
count. The earlier "unseen counts as room / unseen ≠ room" wording here was wrong.

Room codes were renamed on main (a03bb22) while these notes were written: `NO_WAY_BACK` → `DEAD_END`,
`UNKNOWN_NO_PATH` → `UNCERTAIN_DEAD_END`. These notes use the new names.

Two more dimensions show up at call sites and may need their own field:

- **Room result accepted ("pass on").** Most sites reject only DEAD_END; a few require ROOM (N6, N9, P4).
- **Portal step.** Several first-step filters also call `portal_check(d)`.

`#26 length rule` (safety.cpp:427): a seen enemy head counts only when **our turn-start length is greater than its
length**. Ties and longer enemies are skipped. `E2` and above skip the length test.

Policy keeps its movement-only fields: `may_split`, `may_trade`, `cross_unknown_portals`, `sprint_radius`,
`cross_portals`, `explore_ally_penalty`.

## 5. Inventory of every check call site

Each case is one decision point and may run several checks. "pol" = the dragon's policy (NORMAL or QUEEN).

### 5a. Sprint path: producer checks

| # | Case | Site | Dragon | Checked on | Today |
|---|---|---|---|---|---|
| P1 | route candidate BFS first step | routes.cpp:43-44 | both | each first-step tile | E-pol; F1 + portal only outside a pocket |
| P2 | route end state | routes.cpp:257, :265 | both | body after the whole route | R-pol: ROOM, POCKET (`escape_check`), or FOG |
| P3 | pearl BFS first step | pearls.cpp:33-34 | both | each first-step tile | E-pol, F-pol, portal |
| P4 | nearest-pearl end | pearls.cpp:64, :75 | both | body after the whole path (fog: after step 1) | R-pol, needs ROOM |
| P5 | remembered-pearl first step | pearls.cpp:110 | both | body after step 1 | R-pol, ≠ DEAD_END |
| P6 | explore first step | explorer.cpp:170-173 | both | body after step 1 | E-pol, F-pol, R-pol ≠ DEAD_END |
| P7 | probable greedy step (A* too costly) | probable.cpp:51-52 | normal | body after step 1 | E1, F1, portal, R1 ≠ DEAD_END; sent by `step()` |
| — | chase path, probable A* path | attacking.cpp:163, probable.cpp:137 | normal | — | nothing |

### 5b. Sprint path: stage B (this turn's end, `_end_ok`, movement.cpp:347-351)

| # | Sprint call | Enemy | Friendly | Room |
|---|---|---|---|---|
| S1 | queen route | E4 | F0 | R0 (FOG never happens for her) |
| S2 | queen pearl | E4 | F0 | R0 |
| S3 | queen explore | E4 | F0 | R2 |
| S4 | chase (and its `sprint_steps` pre-check) | E1, ignoring the queen's head | **F0** | R1 |
| S5 | normal route | E1 | F1 | R1 for FOG routes only |
| S6 | `_in_pocket` route | E1 | **F0** | R1 for FOG routes only |
| S7 | normal pearl | E1 | F1 | **R0** |
| S8 | normal explore | E1 | F1 | R1 |
| S9 | probable | E1 | F1 | R1 |
| S10 | FOG gate in `plan` | E-pol | F-pol unless in a pocket | R-pol |

All of them also run pacing, which never fires (§1).

### 5c. Off the sprint path

| # | Case | Site | Dragon | Today |
|---|---|---|---|---|
| N1 | queen defense: enemy reach, reports, portal side, trap class | defense.cpp:35-211 | queen | E4 pieces called directly (`reported=false` at :38); `trap_class` R2 |
| N2 | defend queen: who can reach her | defendqueen.cpp:36-37 | normal | **QUEEN** `reach_length` (E2) |
| N3 | trade attack: no reported enemy near | attacking.cpp:115 | normal | E3 piece (`_report_near`) only |
| N4 | merge walk first step | merge.cpp:68, :75 | normal | E1; R1 ≠ DEAD_END |
| N5 | portal yield | normal_turn.cpp:100-101 | normal | E1, F1, portal |
| N6 | `_in_pocket` "not trapped any more" | normal_turn.cpp:217 | normal | R1, needs ROOM |
| N7 | split child sure-trapped (#28) | splitting.cpp:29, normal_turn.cpp:240 | both | room tiles only, ≠ DEAD_END |
| N8 | queen split: head under threat | queen_turn.cpp:134 | queen | E4 |
| N9 | queen idle step | queen_turn.cpp:147-148 | queen | E4; R2, needs **ROOM** |
| N10 | queen least-risky run | queen_turn.cpp:200-202 | queen | **R1 on purpose (#34)**; E4 |
| N11 | fallback: friendly, enemy, room pick | fallback.cpp:17, :43, :60 | both | E-pol; F-pol + portal; R-pol |

Already different from their dragon's bundle today: S4, S6, N2, N10, and the "needs ROOM" sites P4, N6, N9. So the
presets will be more than NORMAL and QUEEN.

## 6. Order of discussion (proposed)

1. Sprint path, normal route: P1, P2, S5, S6.
2. Other producers: pearls (P3-P5, S2, S7), explore (P6, S3, S8), chase (S4), probable (P7, S9), queen route (S1).
3. Off the sprint path: N1-N11.
4. Club the agreed specs into presets.

First questions drafted for step 1 (not yet answered):

- **S5 normal route, this turn's end.** Today E1, F1, room only for FOG routes. A ROOM route's partial sprint can end
  the turn in a DEAD_END spot unchecked. A POCKET route deliberately ends in a pocket, so a room check on its turn
  end would re-rank pocket routes away.
  Proposed: E1 F1, R1 unless the route is POCKET.
- **P1 / P2.** Proposed: keep both. Re-ranking adds the S5 turn-end check on top.
- **S6 pocket re-plan.** Today E1, F0, room only for FOG. Proposed: keep friendly off inside a pocket.

## 7. Decisions per case (2026-10-06, Claude's reading of the user's notes; superseded by the spec)

Superseded: the room ladder is now R0-R3 (this section's R2 "full room" is the spec's R3, and the spec's R2 is the
queen's rule today), the queen's explore, idle and fallback stay on R2, and vetoes fire as before. See the spec.

Room result codes (safety.hpp:18-20): `ROOM = 0`, `UNCERTAIN_DEAD_END = 1` (fog), `DEAD_END = 2`.

**Queen room (R2).** "Full room": the raw result must be `ROOM` (0). Fog (1) and dead end (2) both fail. `_safety`'s rewrite for the queen goes (safety.cpp:108: fog under `QUEEN_FOG_TILES` (25)
tiles → 2, 25 or more → 0). The producers and stage B now apply R2 themselves.

- Today the queen does walk into fog when it has 25+ tiles, because it is reported as ROOM. After this change she
  doesn't.
- Exception: only when she is certainly trapped. N10 (least-risky run) and N11 (fallback) keep today's behaviour.
- Edge case: R2 at the explore turn end (S3) and first step (P6) fails next to fog, so the queen explores less into
  unseen space and may reach idle / fallback more often.
- Room tiles are 40 for both dragons since room-40, so R1 and R2 differ only in what they do with fog.

| Case | Decision | Change from today |
|---|---|---|
| P1 route first step | E-pol + F-pol always (in a pocket too); `portal_check` stays outside a pocket | friendly now also inside a pocket |
| P2 route end | queen: only routes whose end passes R2 (no POCKET, no FOG). #50 later | queen fog ≥ 25 tiles no longer passes |
| P3 pearl first step | E-pol, F-pol, portal, **+ R-pol** | adds the room check on the first step |
| P4 nearest-pearl end | unchanged | — (queen: R2 raw codes) |
| P5 remembered-pearl first step | E-pol, F-pol, R-pol | none: already so via `first_step_avoid` + pearls.cpp:110; :110 becomes redundant with P3 |
| P6 explore first step | unchanged | — (queen: R2) |
| P7 probable greedy step | **deleted** with the TOO_COSTLY branch; A* always finishes live (cap `w * h`) | greedy gone |
| chase path | plain BFS as today, no checks | — |
| S1, S2 queen route / pearl turn end | E4 F0 **R2** | adds the room check |
| S3 queen explore turn end | E4 F0 R2 | queen R2 raw codes |
| S4 chase turn end | **E0 F0 R0** | no end checks at all |
| S5 normal route turn end | E1 F1, **R1 unless POCKET** | ROOM routes get the room check |
| S6 `_in_pocket` route turn end | E1 **F1**, R1 for FOG only | friendly on inside a pocket |
| S7 normal pearl turn end | E1 F1 **R1** | adds the room check |
| S8, S9 | unchanged | — |
| S10 FOG gate | E-pol, **F-pol always** (in a pocket too), R-pol; the queen never gets a FOG route | friendly on inside a pocket |
| N1, N3, N5-N11 | unchanged | N9 queen idle: raw ROOM (fog 25+ no longer passes) |
| N2 defend queen | threat detection E2; the trade move F0 R0 | — |
| N4 merge walk first step | E1, R1, **+ F1** | adds the friendly check |

## 8. Related

- #42: move pacing out of sprint into the callers (out of scope here).
- #45: every room check grows on a pearl (merged).
- Paused side question: how often our segments block a pearl spawn. Ladder replays have the seed but no countdown
  events and zeroed TILE windows. Plan: check whether a local `unswbc run --seed` on the real map reproduces every
  ladder spawn, then count countdown zeros under our segments.
