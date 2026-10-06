# Spec: end checks in the path producers, re-ranking, and check levels (#41)

Date: 2026-10-06
Branch: `feat/sprint-checks-41` (worktree `../unsw_battlecode-sprint-checks`)
Issue: #41. Related but out of scope: #42 (move pacing into the callers), #50 (`escape_check` tests one direction).
Working notes: `2026-10-05-sprint-checks-41-inventory.md` (every call site with line numbers, today's levels, how
each decision was reached).
Status: implemented on feat/sprint-checks-41 (commits: `git log e453691..feat/sprint-checks-41`); measurement pending.

## Revision 2026-10-07: S5's room check reverted

Branch `fix/room-route-turn-check` (worktree `../unsw_battlecode-room-routes`), at the user's request (the last entry of
"What the user said (verbatim)"). A normal dragon's ROOM route has no room check at the turn end again, as before #41:
its sprint end gets enemy E1, friendly F1 and pacing only (`no_room(pol)`, E1 F1 R0), outside a pocket as inside one.

- **Why:** the ladder data suggests the check skips ROOM routes mid-corridor. A partial sprint can end in a spot that
  looks boxed in, because our body still lies on the tiles the route walks off next turn, although the whole route
  ends with room. Before #41 only FOG routes were room-checked at the turn end.
- **Unchanged:** the queen's ROOM routes keep E4 F0 R3 (S1, the user's explicit choice); FOG routes keep R1 (S10); a
  POCKET route and a ROOM route inside a pocket keep R0 (S5 POCKET, S6); P2 (the route's end-state check) and every
  other case.
- **Where:** `routes::plan` (`no_room` also for a ROOM route when `&pol != &policy::QUEEN`). §2's S5 row, §3's presets
  and §6.1's turn table carry the revised rule. The rest of the text was written before the revision.

## What the user said (verbatim)

Issue #41:

> in Stage B , we pass what all checks do we want and i wanna say that we should implement levels of checks inside
> each check and pass that in as well . and ive not been asked how and what are we passing to this in any chance .

In this session, in order:

> Which all functions call movement::sprint im analyzing issue #41 in depth

> the actual info comes from routes::plan and find nearest pearl etc. include those as well

> what is targets {}

> wait so what happens if u stop before it and it is spawning next turn;

> measure it on the ladder replays (but udk the pearl spawn timing so how will u ? )

> can you tell me what end checks in stage B does it enforce for each of the path producers

> so the problem is that the information of a route being rejected becauase the stage b check failed should be
> passed over and actually that call should be taken by the callers so that they can rerank and take appropriate
> calls?

> we should do level 2; it should use some helper functions to calculate its future state and then run the checks
> on the end state as well and then rerank ..

- "How much of #41/#42 should this re-rank design include?" → **Re-rank + #41 levels**.
- "Where should the check strictness live once callers pass levels?" → **Caller spec only**.
- "How far should explicit CheckSpecs reach in this branch?" → "lets explore some presets but lets explicitly
  discuss each and every case indiviually and then club the similar behaviors into presets"

> can you make a md file with this info

> take @bots/ourbot/docs/specs/decisions.md

`decisions.md` (committed on main, e453691):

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

- Queen fog, once `_safety` stops rewriting her fog result → "That change that we are doing, mostly we are gonna
  require queen to have full room and hence pass r2 check. which is generally specified i nthe producer function
  notes that we made, in very rare cases it might not require to pass that check basically it comes before that is
  for sure 100% trapped. we moved the same functionality of checks to the producer functions which shd check it for
  queen ."
- P1 → **E+F always, keep portal**.
- S5 → **Proposal: R1 unless POCKET**.
- P7 and chase → **Delete greedy; chase as is**.

> sprint should also have E+F
> helper interface  : make a helper function called checks() in which you will pass whatever checks you want and you
> can also pass the defined preset and it will return whatever that check decides. if needed for reranking the
> functin should return which check passed and which check failed. or we cna make the helper function which returns
> which checks fail.
> yes.
> yeah we havent thought abt the re-ranking loop in each producer.

- Where the re-ranking loop lives → **A: inside each producer**.
- `checks()` evaluation → **Evaluate all** (full fail mask).
- probable with an empty plan → **Fall through, count as blocked**.
- FOG gate in `routes::plan` inside a pocket → **Yes, friendly always**.

> good work go ahead and write the spec

On the first version of this spec:

> make R2 ; R3 where r2 is passing 25 room tiles and is fog after that. and r3 is the current r2. Queen explore first
> step can be taken into r2
> Wdym the veto is removed? why i didnt permit that? the veto behavior should be as before only or do i not
> understand the veto behavior

- S3, the queen's explore sprint end → **R2, same as P6**.
- N9, the queen's idle step → **R2, as today**.
- P3, where the nearest-pearl search's new first-step room check goes → **Per candidate + veto**: the rule the
  remembered search uses today.
- A pearl that R3 refuses but today's queen rule (R2) accepts → **No, skip it this turn**: the veto stays as before.

On 2026-10-07:

> Change the Room routes check to the pre change era.

## 0. Decisions Claude made while writing this spec (please check)

**Settled by the user on 2026-10-06; no longer open:**

- old ⚑2 (queen nearest pearl with a fogged end);
- old ⚑3 (queen explore first step into fog);
- old ⚑4 (the remembered-pearl veto: withdrawn, the veto stays as before);
- old ⚑12 (`trapped_fog`: it's now the R2 level).

**Still open.** These close edge cases the conversation didn't reach. Each is marked ⚑ where it appears below.
All of them were implemented as written and are now for review on the ladder.

- **⚑1. Known-portal step onto an unseen exit (§5).** Today stage A can't walk it: the exit isn't in view. Only the
   `step(dirs[0])` override sends it, with no checks. That's 0.9% of sprint calls, and those dragons died within 2
   rounds ~19% of the time, against a 3.9% baseline. Removing the override without a replacement would stop normal
   dragons from ever crossing a known portal whose exit is out of view. So stage A now turns that first step into a
   one-step end that stage B checks like any other end.
- **⚑5. One-step plans are sent with `actions::move`, not `movement::step`.** `step()` re-checks `why_not` and can turn
   to another direction or the trapped ladder, which would be the override again. Stage A's rules already imply
   `why_not` passes.
- **⚑6. No `ignore_heads` in `checks()` / `plan_turn`.** Chase was its only user and is now E0.
- **⚑7. How a producer hands back the verified plan:**
   - routes: a new `Route::turn` member;
   - the pearl finders and `explore_dir`: an optional `TurnPlan*` out-parameter;
   - return types are unchanged, which keeps test churn down.
- **⚑8. Presets are keyed on `&pol == &policy::QUEEN`**, the bot's existing queen test.
- **⚑9. probable's A* runs with no node cap; the `probable::node_cap` test seam is deleted with greedy.** A* closes
   each tile once, so the old cap of `w * h` could never be hit.
- **⚑10. The normal dragon's fog fallback in `find_nearest_pearl`** is the first fogged candidate whose turn plan
    passes. Today it was the first fogged candidate, unchecked.
- **⚑11. The unlinked-portal (`-2`) one-step blind step stays unchecked**, as today. It's the portal probe's step and
    there is no end tile to check.
- **⚑13. `ROOM_TILES`, `QUEEN_ROOM_TILES`, `QUEEN_UNSURE_EXTRA` and `QUEEN_FOG_TILES` are read at call time.** They are
    no longer copied into `Policy` at start-up. Only tests change them, and `pt_fake`'s `reset()` puts them back.

## 1. The problem

`movement::sprint` (movement.cpp:357) runs two stages:

- **Stage A** (`sprint_steps`) walks the path as far as this turn allows.
- **Stage B** (`_shorter` / `_end_ok`) tries ends k = top, top-1, top-2, then 1, with pacing, `enemy_check`,
  `friendly_check` (if `friendly`) and the room check (if `room_check`).

When no end passes, `sprint` still sends `step(dirs[0])` (movement.cpp:374), which only checks the step is legal. The
caller counts that as a success, so `_claim`, the pocket tag and the turn reason all fire for a move the checks
refused.

v26 re-run bench (76 games, 481k sprint calls, verified prefix):

- stage B rejected every end in 0.4% of sprint calls;
- probable made up 37% of those (friendly 1129, enemy 247, room 38);
- died within 2 rounds: probable enemy-vetoed 76.5%, explore room-vetoed 46%, against a baseline of 3.9%.

On top of that, the producers check different bodies from stage B:

- a route or nearest-pearl producer checks room on the body after the **whole** path;
- stage B checks the body after **this turn's** k steps, and with `room_check = false` for routes (except FOG) and
  both pearl sprints;
- so a sprint that stops part-way has no room check where it actually ends the turn.

## 2. What changes, in short

- **Re-ranking.** Each producer computes this turn's sprint for a candidate (`movement::plan_turn`) and runs the end
  checks on it. If nothing passes, it tries its next candidate. If no candidate passes, the producer returns nothing
  and the turn falls through as today (route → pearl → explore → probable → fallback).
- **No override.** `movement::sprint` only sends a plan that passed. It never sends `step(dirs[0])`.
- **Check levels.** Enemy E0-E4, friendly F0-F1, room R0-R3. They replace nine `Policy` fields. Every check call names
  a preset or a level. `checks::checks()` returns a bitmask of every failed check.
- **No forced masking.** `safety` returns raw room codes. The level decides what passes.
- **Queen room levels:**
  - **R3** (full room) where she plans routes and pearls;
  - **R2** (today's rule: fog passes once the search has reached 25+ tiles) for explore, idle and fallback.
- **Vetoes and blacklists fire exactly as today.**
  - Where R3 refuses something today's queen rule (R2) accepted (fog with 25+ tiles), the candidate is only skipped
    this turn.
  - A candidate skipped because its turn plan is empty is never vetoed, blacklisted or claimed.

Per case (P = producer check, S = this turn's sprint end, N = off the sprint path):

| Case | After this change | Change from today |
|---|---|---|
| P1 route first step | E-pol, F-pol always; portal outside a pocket | friendly also inside a pocket |
| P2 route end | queen: R3 (ROOM only); normal: ROOM / POCKET / FOG as today | queen's 25+ fog end no longer passes |
| P3 pearl first step | BFS filter as today (E-pol, F-pol, portal); **new**: room on each nearest-pearl candidate's first step, vetoed on failure, the remembered search's rule | the nearest search gets the check and its veto |
| P4 nearest-pearl end | normal: unchanged; queen: R3, and a 25+ fog end is skipped this turn, not vetoed | queen big fog |
| P5 remembered-pearl first step | the check at pearls.cpp:110 and its veto, as today; queen: R3, big fog skipped, not vetoed | queen big fog |
| P6 explore first step | unchanged (queen R2 = today's rule, blacklist as today) | — |
| P7 probable greedy step | deleted | — |
| chase path | plain BFS, unchanged | — |
| S1 queen route | E4 F0 **R3** | adds the room check |
| S2 queen pearl | E4 F0 **R3** | adds the room check |
| S3 queen explore | E4 F0 R2 | — (today's rule) |
| S4 chase | **E0 F0 R0** | no end checks |
| S5 normal route | E1 F1; R1 for FOG routes only | — (the ROOM routes' R1 was reverted on 2026-10-07, see the Revision note) |
| S6 pocket re-plan route | E1 **F1**; R1 for FOG routes only | friendly on |
| S7 normal pearl | E1 F1 **R1** | adds the room check |
| S8 normal explore, S9 probable | E1 F1 R1 | — |
| S10 FOG gate | merged into the route turn check; F always | friendly on in a pocket |
| N4 merge walk first step | E1 **F1**; chosen step R1 | adds the friendly check |
| N1-N3, N5-N11 | explicit levels, same moves | — |

## 3. Check levels

Each level includes the one before it.

**Enemy**: `enemy_check(m, idx, now, before, level)`, where `before` is the body before the step.

- `E0`: never flags.
- `E1`: an enemy head seen this round flags the tile if it can reach it (`_can_reach`) and our turn-start length is
  **greater** than its length (#26, safety.cpp:430). Only heads in the enemy-length table count. An unsure length
  is used as it is.
- `E2`: as E1 without the length test, so every seen head counts. A head not in the table counts with reach length
  `4 * SPRINT_ATTACK_MAX_STEPS`. An unsure length gets `+ QUEEN_UNSURE_EXTRA`. (Today `fear_all_enemy_heads` +
  `unsure_enemy_extra`.)
- `E3`: E2 + sonar reports: a reported enemy near the tile that could reach it (`_report_near` + `reported_danger`).
  (Today `avoid_reported_enemies`.)
- `E4`: E3 + portal-side tiles (`portal_side`). (Today `avoid_portal_tiles`.)

**Friendly**: `friendly_check(m, idx, now, before, level)`.

- `F0`: never flags.
- `F1`: today's rule: the end would close the last open neighbour of an ally head. `hp::FRIENDLY_CHECK` stays as a
  master switch.

**Room**: `_safety` / `safe_check` return the **raw** code, and the count of tiles the search reached. `checks()`
applies the pass rule. The room search itself is unchanged (safety.cpp:67): it needs `max(tiles,
L + ROOM_LENGTH_MARGIN)` seen tiles; unseen tiles never count; it returns fog (`UNCERTAIN_DEAD_END`) when it had to
skip unseen tiles, and `DEAD_END` otherwise.

| Level | Tile count | Passes when | Today |
|---|---|---|---|
| `R0` | — | always (no check) | — |
| `R1` | `ROOM_TILES` | anything but `DEAD_END` (fog passes) | normal dragons |
| `R2` | `QUEEN_ROOM_TILES` | `ROOM`, or fog once the search reached **`QUEEN_FOG_TILES` (25)+ tiles** | the queen's rule: the rewrite at safety.cpp:108, now a level |
| `R3` | `QUEEN_ROOM_TILES` | `ROOM` only | new: full room |

`ROOM_TILES == QUEEN_ROOM_TILES == 40` today.

**Presets** (`checks::`):

| Preset | NORMAL | QUEEN | Used by |
|---|---|---|---|
| `full(pol)` | E1 F1 R1 | E4 F0 R3 | S1, S2, S5 FOG, S6 FOG, S7, S9; the level a route end (P2) or a pearl (P3-P5) must pass to be taken |
| `fog_ok(pol)` | E1 F1 R1 | E4 F0 R2 | P6, S3, S8, N9, N11; the level whose failure vetoes a pearl (P3-P5) |
| `no_room(pol)` | E1 F1 R0 | E4 F0 R0 | P1 (+portal outside a pocket), the pearl BFS filter (+portal), N4, N5 (+portal), S5 ROOM/POCKET, S6 ROOM/POCKET |
| `none()` | E0 F0 R0 | E0 F0 R0 | S4 |

- For normal dragons, `full` and `fog_ok` are the same.
- `with_portal(s)` turns the first-step portal check on (`safety::portal_check`, portalprobe's `avoid_dirs`).
- A normal dragon's ROOM route (S5) moved from `full` to `no_room` on 2026-10-07 (see the Revision note at the top). The
  queen's ROOM route (S1) is still `full`.

## 4. The `checks` module (new: `checks.hpp`, `checks.cpp`)

```cpp
namespace checks {

enum class Enemy { E0, E1, E2, E3, E4 };
enum class Friendly { F0, F1 };
enum class Room { R0, R1, R2, R3 };

struct Spec {
    Enemy enemy = Enemy::E0;
    Friendly friendly = Friendly::F0;
    Room room = Room::R0;
    bool portal = false;   // the first step must not be in portalprobe's avoid_dirs
};

Spec full(const policy::Policy& pol);      // QUEEN (by identity): E4 F0 R3, else E1 F1 R1; portal off
Spec fog_ok(const policy::Policy& pol);    // full(pol), but the queen's room is R2
Spec no_room(const policy::Policy& pol);   // full(pol) with R0
Spec none();                               // E0 F0 R0
Spec with_portal(Spec s);                  // s with portal on

inline constexpr unsigned FAIL_ENEMY = 1, FAIL_FRIENDLY = 2, FAIL_PORTAL = 4, FAIL_ROOM = 8;
inline constexpr unsigned FAIL_PACING = 16, FAIL_NO_STEP = 32;   // set by movement::plan_turn (§5), not by checks()

struct Result {
    unsigned failed = 0;   // FAIL_* bit of every check that failed
    int room_code = -1;    // the raw room code when spec.room != R0, else -1
    int room_count = 0;    // tiles the room search reached (with room_code)
    bool ok() const { return failed == 0; }
};

// An end state: our head ends on `end`; `before` = our body before the last step, `after` = after it (tail
// first). first_dir = the move's first step from the head, or -1 (then no portal check).
Result checks(const mapping::Map& m, const Spec& spec, int end, const std::vector<int>& before,
              const std::vector<int>& after, int first_dir, int now, const policy::Policy& pol);
// One step from head in direction d: end = m.nbr[head * 4 + d], before = body, after = body + [end] minus the tail
// unless a pearl is on end (#45), first_dir = d.
Result checks(const mapping::Map& m, const Spec& spec, const std::vector<int>& body, int head, int d, int now,
              const policy::Policy& pol);

// The code a code-reading site sees at level r: R2 turns fog into ROOM (25+ tiles) or DEAD_END (fewer), as
// today's queen rewrite did; every other level returns the raw code.
int level_code(Room r, int code, int count);
bool room_ok(Room r, int code, int count);   // R0: true; R1: code != DEAD_END; R2: level_code == ROOM; R3: code == ROOM
std::string fail_str(unsigned failed);       // "enemy,room" etc.; "ok" for 0 (DEBUG logs)

// DEBUG: RERANK lines from producers that have no Controller (routes, pearls); the turn functions print and clear
// it with flush_log() right after each routes / pearl producer call (§7), as explorer::flush_log does for ally_log.
inline std::vector<PyLogLine> log;
void flush_log();
}  // namespace checks
```

Behaviour of `checks()`:

- **Every requested check runs**, none skipped after a failure (the user chose "evaluate all"), in this order:
  1. enemy (`spec.enemy`);
  2. friendly (`spec.friendly`);
  3. portal (`spec.portal && first_dir >= 0 && portal_check(first_dir)`);
  4. room (`_safety(after, {}, now, false, spec.room, pol)`, failing when `!room_ok`).
- `room_code` / `room_count` are always filled when a room level is asked for, even after an enemy failure. A caller
  can then test a second level on the same result without searching again: R2 and R3 share a tile count.
- `pol` is only used for the room search's portal crossing (`cross_portals`, a movement knob).

Edge cases:

- **`end < 0`** (kelp, unlinked portal): enemy and friendly pass (both return false for `idx < 0`). The room check
  sees a body whose head is negative, gets `DEAD_END`, and R1-R3 fail. Callers don't use `checks()` for the blind
  unlinked-portal step (explore's crossing, `plan_turn`'s first-step rule). They skip checks there, as today.
- **One-step overload with `head < 0`** (an unknown head): `end = -1`, so the `end < 0` rule above applies. It never
  reads `m.nbr[head * 4 + d]`, which would wrap to another tile. No live caller passes one.
- **`first_dir == -1`**: the portal check is skipped even when `spec.portal` is on.
- **Copied policies:** a `Policy` copied from QUEEN (`_replace`) isn't QUEEN by identity, so it gets NORMAL levels.
  Tests that need queen levels pass `policy::QUEEN` itself, or build a `Spec`.
- **No cache of its own.** Enemy, friendly and room keep their per-turn caches.
- **Name clash:** inside `namespace routes`, `checks` names the `routes::checks` counter. Code there writes
  `::checks::`.
- **Includes:** `checks.hpp` must not include `safety.hpp`, because `safety.hpp` includes it for the level enums.

## 5. `movement::plan_turn` and `movement::sprint`

```cpp
// FAIL_PACING = 16 and FAIL_NO_STEP = 32 live in checks.hpp with the other FAIL_* bits (§4).

struct TurnPlan {
    std::vector<int> steps;   // this turn's directions; empty = nothing passes, send nothing
    int next_dir = -1;        // dirs[steps.size()] if the path goes on, else -1 (portalprobe's next_dir)
    unsigned failed = 0;      // steps empty: FAIL_* bits of every end tried, or FAIL_NO_STEP; else 0
};

TurnPlan plan_turn(const mapping::Map& m, const std::vector<int>& body_tiles, int head, const std::vector<int>& dirs,
                   int now, const std::set<int>& targets, const checks::Spec& spec, const policy::Policy& pol);
std::vector<int> sprint(unswbc::Controller& ct, const TurnPlan& plan, int now);   // now: the DEBUG SPRINT line
```

**`plan_turn`** computes the future state, the user's helper. It doesn't send anything or change any state except the
per-turn caches.

Stage A walks `dirs` from the head for at most `min(len(dirs), free_steps(L))` steps. It builds the body after each
step, growing it on a pearl. It stops **before** a step that:

- crosses a portal edge when `pol.cross_portals` is false (the queen);
- lands on kelp, a tile not seen this round, our own body, an occupied tile or a reserved tile;
- uses an edge never seen (edge code 0), on any step after the first;
- leaves `pol.sprint_radius` (wrapped Chebyshev from the start head: the queen's bubble).

The first step has two exceptions:

- **Unlinked portal (`nbr == -2`), unchanged.** The plan is that single step with no checks: the portal probe's blind
  step. It needs `pol.cross_unknown_portals`, `d` not in the probe's `wall_dirs`, and the slot not `m.self_wall`.
  Otherwise the plan is empty with `FAIL_NO_STEP`. The queen never takes it.
- **Known portal onto a tile not seen this round (edge 3, `nxt >= 0`, `last_seen[nxt] != now`). ⚑1, new.**
  - It needs `pol.cross_portals`, `d` not in `wall_dirs`, and `nxt` not our body and not reserved.
  - A remembered dragon on the exit does not block it, as in `why_not` (only dragons seen this round do).
  - The step becomes a one-step end that stage B checks like any other end. Nothing past it is walked.

Stage B tries ends k = top, top-1, …, `max(top - SPRINT_MAX_CHECKS, 0) + 1`, then 1. That's the same order as today;
top is the number of steps stage A walked. An end passes when:

1. **pacing:** the end tile is not in `targets`, or a pearl is on it now (else `FAIL_PACING`); and
2. **`checks::checks`** passes, with `end` = the tile after k steps, `before` = the body after k−1 steps (the start
   body when k = 1), `after` = the body after k steps, and `first_dir = dirs[0]`.

What it returns:

- **An end passes:** the first passing end gives `steps = dirs[:k]` and `next_dir = dirs[k]` (or −1 at the end of
  the path).
- **No end passes:** `steps` is empty and `failed` is the OR of every tried end's bits.
- **Stage A walks nothing** (also head < 0, an empty body, empty `dirs`): `failed = FAIL_NO_STEP`.

Edge cases:

- **Pacing (#42) is unchanged. It shortens a sprint, and it can empty a plan only at ⚑1's blind end.** An end whose
  tile is a target with no pearl on it fails `FAIL_PACING`.
  - Pacing can fire on any end k >= 2. A target chosen by `probable_pearl` for an estimated arrival may have no pearl
    yet (as before #41), so that end fails and the sprint shortens to the next end.
  - It can empty a plan only at ⚑1's blind end, a single-step plan. The exit is a tile not seen this round: when it is
    a target with no pearl remembered on it, the one end fails `FAIL_PACING`. The plan is then empty and the candidate
    is skipped this turn like any other. We don't end a turn on a target tile whose pearl we can't see.
  - An ordinary end k = 1 always passes: its tile is next to the head, so it is seen this round, and `probable_pearl`
    only picks it as a target when a pearl is on it.
  - `movement__41_plan_turn_ends_are_top_down_then_one` asserts `FAIL_PACING` on a k = 2 end that fails pacing.
- **Chase's `none()` spec:** every end passes, so the plan is the full stage-A walk.
- **A spec with `portal` on** fails every end when `dirs[0]` is in `avoid_dirs`. No producer turn check sets it; the
  first-step filters handle portals.

**`sprint(ct, plan, now)`**:

| Plan | What `sprint` does |
|---|---|
| 2+ steps | one `actions::moves` (DEBUG `SPRINT` line as today) |
| 1 step | `actions::move` of that direction ⚑5 |
| empty | sends nothing and returns `{}` |

- When it sends, it sets `portalprobe::probe.next_dir = plan.next_dir`. On an empty plan, `next_dir` stays as
  `Probe::read` left it (−1 at turn start).
- It returns the steps sent.
- `now` is only for the DEBUG `SPRINT` line (`SPRINT now [dirs]`, as today).

**Deleted:** `sprint_steps`, `_shorter`, `_end_ok` and the old `sprint` (movement.cpp:259-377), together with the
`step(dirs[0])` override.

## 6. Producers

The general rule (option A, inside each producer):

- For the candidate it would return, the producer runs `plan_turn` with the preset below. If the plan is empty, it
  moves to its next candidate. A skipped candidate is not vetoed, blacklisted or claimed.
- With DEBUG on, a skipped candidate logs `RERANK <producer> <candidate> <fail_str>`.
- When a candidate passes, the producer hands back its plan with the path.
- When none passes, it returns nothing.

### 6.1 routes (`routes.cpp`)

**`candidates(m, head, now, body, pol, portal = true, claims = true)`** (P1). A neighbour of the head is avoided as a
first step when `checks(spec, body, head, d)` fails, where `spec = no_room(pol)` with `portal` on when `portal` is
set.

- The `friendly` parameter is renamed `portal`. It now only switches `portal_check`, which is on outside a pocket.
- Friendly is checked inside a pocket too. Today it was off when `in_pocket`.
- Everything else is unchanged: the BFS, `PEARL_RADIUS`, `ROUTE_CANDIDATES`, claims, `probable_pearl`.

**`plan()`**: for each walked route, after the existing dedupe and counters:

1. **End state (P2):** `code = safe_check(final, {}, now, false, full(pol).room, pol)`, raw.
   - `ROOM` → a ROOM route (score k / steps).
   - **Queen (R3):** anything else is dropped. She never takes a POCKET or FOG route. Today a fogged end of 25+ tiles
     passed for her as ROOM.
   - **Normal (R1), unchanged:**
     - POCKET if `k >= need`, `can_split_later` and `escape_check(final, R1)` (`escape_fails` counted as today);
     - else FOG if `UNCERTAIN_DEAD_END`;
     - else dropped.
2. **Turn check (S1, S5, S6, S10).** It replaces the FOG-only gate at routes.cpp:274-279.
   `plan_turn(body, head, dirs, now, set(seq), spec, pol)` runs with the spec from this table:

   | Route | ROOM | POCKET | FOG |
   |---|---|---|---|
   | queen (S1) | E4 F0 R3 | — | — |
   | normal, not in a pocket (S5) | E1 F1 R0 | E1 F1 R0 | E1 F1 R1 |
   | normal, in a pocket (S6) | E1 F1 R0 | E1 F1 R0 | E1 F1 R1 |

   S5's ROOM cell was R1 until 2026-10-07 (see the Revision note at the top). A ROOM route has a room check only for
   the queen (S1).

   An empty plan → `RERANK route`, and the route is skipped.

   The plan is computed only for a route that would replace the current best: a route that isn't better can't win, so
   the result is the same. `RERANK route` lines count only those routes.
3. **Best route:** chosen as today, by (kind != FOG, score, pearls). `Route` gets a new member
   `movement::TurnPlan turn`, the winning route's plan.

Edge cases:

- **More turn checks.** Every walked route that passes its end-state check and would replace the current best now runs
  `plan_turn`, where today only FOG routes did. That's up to `ROUTE_WALKS` plans per `plan()` call.
- **The early stop is unchanged** (a non-FOG best and `est < best->score`). So when a high-scoring route is skipped
  for its turn plan, a lower-scoring one can win.
- **Counters:** `routes::checks` and `escape_fails` count as today. Turn checks don't add to them.
- **`_pocket_early_split`** uses the returned route without sending its plan: it splits instead.

### 6.2 pearls (`pearls.cpp`)

What the veto is (unchanged by this spec):

- `pearls::veto` maps a pearl tile to the last round it is refused (`PEARL_VETO_ROUNDS` = 20).
- It is written in two places:
  - `find_nearest_pearl` vetoes a pearl whose whole path ends in a dead end (pearls.cpp:67). This is #21: it stopped
    the circling where the nearest search refused a pocket pearl and the remembered search took it.
  - `find_remembered_pearl` vetoes a pearl whose first step is a dead end (pearls.cpp:114). This is the Portals
    follow-up the user chose: the dead-end corridor at x=15.
- It is read by the remembered search (pearls.cpp:99), its reach pre-check (pearls.cpp:130) and probable's target
  filter (probable.cpp:75).

**`first_step_avoid`**: unchanged, `with_portal(no_room(pol))` (enemy, friendly, portal). Both searches' BFS use it,
as today. The room check does **not** go into this shared filter. If it did, the remembered search would never see a
pearl behind a dead-end first step, and its veto (pearls.cpp:114) could never fire.

**The first-step room rule** (P3 for the nearest search, P5 for the remembered search). It applies to a candidate's
BFS first step: the body after that step, growing on a pearl (#45). The outcome is cached per first direction, as
pearls.cpp:104-114 does today. One `checks()` call, with room only at `full(pol).room`, gives:

| Outcome | Normal (R1) | Queen | What happens |
|---|---|---|---|
| passes `full(pol).room` | not `DEAD_END` | R3: `ROOM` | go on with this candidate |
| fails `fog_ok(pol).room` too | `DEAD_END` | R2 fails: `DEAD_END`, or fog under 25 tiles | **veto** for `PEARL_VETO_ROUNDS`, next candidate (today's rule) |
| fails only `full(pol).room` | never | fog with 25+ tiles | never taken, **no first-step veto**, next candidate (the nearest search still runs its whole-path veto check on it first, below) |

- For the remembered search this is exactly today's check and veto, with the queen's big-fog case now skipped.
- For the nearest search it is new (the user's P3).

**`find_nearest_pearl(m, head, now, body, pol, movement::TurnPlan* turn = nullptr)`**. For each candidate, in the
same BFS order as today:

1. **The first-step room rule** above. A candidate it skips (the queen's 25+ fog) still goes on to step 2, but is never
   taken: step 2 vetoes it when its whole-path end fails today's rule (`fog_ok(pol).room`: `DEAD_END`, or fog under 25
   tiles), as today's search did, and otherwise skips it with no veto.
2. **Whole-path end (P4):** `(code, count) = _safety(body_after(path), {}, now, false, full(pol).room, pol)`, raw.
   - `ROOM` → go to step 3.
   - `DEAD_END` → vetoed for `PEARL_VETO_ROUNDS`, as today.
   - Fog, queen:
     - under 25 tiles → vetoed (today's rule called it `DEAD_END`);
     - 25+ tiles → skipped this turn, no veto (R3 refuses it, today's rule took it).
   - Fog, normal dragon → the fog fallback, as today. It is the first such candidate whose turn plan passes ⚑10.
3. **Turn check (S2 queen E4 F0 R3, S7 normal E1 F1 R1):** `plan_turn(path, {idx}, full(pol))`.
   - Empty → `RERANK pearl`, next candidate, no veto.
   - Otherwise → return `(idx, dist, path)` and set `*turn`.

After the loop, the normal fog fallback is returned with its plan if the body after its first step is raw `ROOM`. That
rule is unchanged. `*turn` is only written when a result is returned.

**`find_remembered_pearl(m, head, now, body, pol, movement::TurnPlan* turn = nullptr)`**. For each candidate:

1. The first-step room rule above (P5, today's check and veto).
2. `plan_turn(path, {idx}, full(pol))`.
   - Empty → `RERANK remembered`, next candidate, no veto.
   - Otherwise → return it and set `*turn`.

Edge cases:

- **Per-candidate, not per-search.** A pearl is vetoed by its own BFS first step, even if another first step could
  reach it. That's today's remembered-search behaviour, and the nearest search now does the same.
- **Nearest-search vetoes:** a nearest-search candidate whose first step is a dead end is now vetoed at the first step.
  Today it was usually vetoed a moment later by its whole-path check, since that end is usually a dead end too.

### 6.3 explorer (`explorer.cpp`)

**`_refusal`** (P6), unchanged in behaviour. The order is the same:

1. `wall_dirs` → `STEP_PROBE`;
2. `!can_move` → `STEP_REFUSED`;
3. `portal_check` → `STEP_PROBE`;
4. for a step onto a tile, `r = checks(fog_ok(pol), body, head, d)`:
   - `FAIL_ENEMY` or `FAIL_FRIENDLY` → `STEP_REFUSED`;
   - else `FAIL_ROOM` → `STEP_DEAD_END` (blacklisted, as today);
   - else `STEP_OK`.

For the queen, `fog_ok` is R2, so she fails exactly what today's rewrite called `DEAD_END`: a dead end, or fog under
25 tiles. An unlinked-portal step (`nbr == -2`) still gets no checks, as today. Evaluate-all only adds a room search
after an enemy or friendly failure.

**`explore_dir(m, body, head, now, heading, pol, movement::TurnPlan* turn = nullptr)`**:

- `_take` splits in two: `_path` (the path to a candidate, no state) and `_record` (`target = key`,
  `target_round = now`).
- For the kept target and for the list, once a candidate's first step is `STEP_OK` its path goes through
  `plan_turn(path, {}, fog_ok(pol))` (S3 queen E4 F0 R2, S8 normal E1 F1 R1).
  - **Non-empty:** `_record`, set `*turn`, return the path.
  - **Empty:** `RERANK explore` goes into `ally_log` (normal_turn prints it; the queen's `flush_log` prints it), and
    the candidate is skipped this turn.
    - It is not blacklisted, and its first direction is **not** added to `rejected`: another candidate through the
      same first step may pass.
    - A skipped kept target falls through to the list. B.3's "first step counts as refused" applies only to
      first-step refusals.

Edge cases:

- A skipped candidate still uses one of `EXPLORE_TRIES`.
- A crossing candidate on the head tile (path = `[cross]`, an unlinked portal) gets the blind one-step plan with no
  checks, as today.
- The recorded target is still the candidate explore returned last.

### 6.4 probable (`probable.cpp`)

**`act()`**: one A* per run, with no node cap ⚑9.

- **FOUND:** `plan = plan_turn(path, {target}, full(NORMAL))` (S9: E1 F1 R1).
  - **Non-empty:** `blocked = 0`, `sprint(plan)`, return true.
  - **Empty** (the user's choice: fall through, count as blocked):
    1. `blocked += 1`;
    2. DEBUG `PROBABLE blocked <t> <blocked>`;
    3. `blacklist_target` once `blocked >= PROBABLE_BLOCKED_TURNS`;
    4. return false, so the turn goes to fallback.
- **UNREACHABLE:** unchanged. Cut off by walls → blacklisted at once; cut off by dragons → `blocked += 1`.
- **Deleted:** `greedy()` (P7), the TOO_COSTLY branch, and the `node_cap` test seam.
- Edge: `blocked` now also counts "path found, but this turn's move fails the checks". It shares
  `PROBABLE_BLOCKED_TURNS` with "cut off by dragons". `blocked` still resets on a sent move and when a new target is
  picked. A vetoed pearl tile (`pearls::veto`) is still skipped by `pick` (`excluded`), unchanged.
- Edge: pacing (§5) can empty the plan here. A known portal whose exit is the target is ⚑1's one-step blind end, and
  `{target}` paces it while no pearl is remembered on the exit, so it counts as blocked like any empty plan. Once a
  pearl is known on the exit, the same step is sent.

### 6.5 chase (`normal_turn.cpp`)

- The path is `attacking::chase_path(...)`, unchanged: a plain BFS with no checks.
- `plan = plan_turn(path, {}, none())` (S4: E0 F0 R0).
- A non-empty plan → `CHASE queen` log, `sprint(plan)`, return `"chase"`.
- The `sprint_steps` pre-check (normal_turn.cpp:155) and `ignore_heads` go.
- Edge (the user's choice): there are no end checks. The chase takes the whole stage-A walk and may end next to
  another enemy head or in a dead end. Only stage A (legality, free steps) limits it.

## 7. Turn functions

`queen_turn::_chain`:

```
route:   r = routes::plan(...);                         if (r) { movement::sprint(ct, r->turn, now); return "route"; }
pearl:   TurnPlan plan; t = find_nearest_pearl(..., &plan)  (skipped on routes::no_pearl, as today);
         if (!t) t = find_remembered_pearl(..., &plan); if (t) { movement::sprint(ct, plan, now); return "pearl"; }
explore: p = explorer::explore_dir(..., &plan);         if (p) { movement::sprint(ct, plan, now); return "explore"; }
```

`normal_turn::execute_turn`:

- chase as in §6.5;
- route through `_send_route(ct, now, r)`. Its `m`, `tiles`, `head` and `friendly` parameters go: they only fed the
  old stage A and checks, and `r->turn` already used the right spec. It sends `r->turn`; claims, `pocket_left` and the
  `ROUTE pocket` log work as today;
- pearl, then `_claim` as today;
- explore;
- probable.

Under DEBUG both turn functions print and clear `checks::log` (`checks::flush_log()`) right after each routes / pearl
producer call, not once after the chain: after `routes::plan` (`_in_pocket`'s call too), and once after the nearest and
remembered pearl searches.

Edge: a producer that returns a result always has a non-empty plan, so a returned candidate is always sent. The
"sprint returned empty" branches go away. `_send_route` still refuses an empty plan, as it refuses `nullopt`: it returns
false and sends, claims and tags nothing (`pocket_left` stays as it was), so a hand-built route can't claim a pearl it
won't walk.

## 8. Off the sprint path (N1-N11): explicit levels

| # | Site | New call | Moves |
|---|---|---|---|
| N1 | defense (queen) | `enemy_reaches(..., E4)`, `enemy_check_pre(..., E4, false)`; the reported block runs for E3+ and the portal-side block for E4 (the `POL.avoid_*` reads go); `trap_class(..., R3, pol)` (raw codes as today; only the tile count matters) | same |
| N2 | defendqueen | `reach_length(m, h, E2)` | same |
| N3 | attacking.cpp:115 | unchanged (`_report_near`) | same |
| N4 | merge `walk_dir` | first-step avoid: `checks(no_room(pol))` = E1 + **F1**; chosen step: `safe_check(R1) == DEAD_END` → no move, unchanged | first steps that box an ally are avoided |
| N5 | portal yield | `checks(with_portal(no_room(NORMAL)))` | same |
| N6 | `_in_pocket` "not trapped" | `safe_check(R1) == ROOM` | same |
| N7 | `split_trapped` | `split_trapped(m, tiles, k, now, fog_ok(pol).room, pol)` (only the tile count is used, as today; the same count as `full`) | same |
| N8 | queen `_split_safe` | `enemy_check(..., E4)` | same |
| N9 | queen `_idle` | `enemy_check(..., E4)`; room passes `fog_ok(QUEEN).room` = R2 | same (today's rule) |
| N10 | queen `_least_risky` | `_safety(..., R1, pol)`, raw, as today's `policy::NORMAL`; enemy E4 | same |
| N11 | fallback | friendly: `fog_ok(pol).friendly` (replaces `avoid_boxing_allies`); enemy: `fog_ok(pol).enemy`; `_pick`: `_safety(..., fog_ok(pol).room, pol)`, then `level_code(fog_ok(pol).room, code, count)` (the queen's R2 = today's rule) | same |

N4 edge case: when every first step toward the merge target is avoided, `astar_toward` returns −1. There's no merge
move that turn, and the turn falls through as today.

## 9. safety changes (`safety.hpp` / `safety.cpp`)

```cpp
bool enemy_check(m, idx, now, body_tiles, checks::Enemy level, ignore_heads = {});
bool enemy_check_pre(m, idx, now, body_tiles, reaches, checks::Enemy level, bool reported);
std::vector<Reach> enemy_reaches(m, now, blocked, checks::Enemy level, ignore_heads = {});
std::optional<int> reach_length(m, h, checks::Enemy level);
bool friendly_check(m, idx, now, body_tiles, checks::Friendly level);
std::tuple<int, int> _safety(m, body, path, now, eat, checks::Room level, pol);   // raw (code, count)
int safe_check(m, body, path, now, eat, checks::Room level, pol);                // raw code
std::tuple<int, int> trap_class(m, body, now, checks::Room level, pol);
bool escape_check(m, final, now, checks::Room level, pol);
bool split_trapped(m, tiles, k, now, checks::Room level, pol);
```

- **Room tile count:** `ROOM_TILES` for R1, `QUEEN_ROOM_TILES` for R2 and R3. R0 never reaches these functions live;
  if passed, it counts as R1.
- **The fog rewrite at safety.cpp:108 is deleted.** `safety` always returns raw codes. R2's rule lives in
  `checks::level_code` / `room_ok` and applies only where a site asks for R2.
- **`escape_check`:** R1 lets fog with `ESCAPE_FOG_TILES`+ tiles count as a way out (today NORMAL's
  `unseen_counts_as_room`). R2 and R3 need `ROOM` (today QUEEN's; unreachable, since the queen never plans a pocket).
- **E0 and F0:** E0 makes `enemy_check` return false at once; F0 does the same for `friendly_check`.
- **Caches:**
  - the enemy cache key replaces `pol.name` with the level, since E1 and E4 answer differently;
  - the safety cache key is unchanged (tile count, `cross_portals`, the escape fog flag). Levels that share a tile
    count can share entries, because the cache holds raw codes.
- `ignore_heads` stays on `enemy_check`, but no live caller passes it after S4 ⚑6.

## 10. Policy (`policy.hpp` / `policy.cpp`)

- **Removed (9 fields):** `room_tiles`, `unseen_counts_as_room`, `allow_unknown_no_path`, `fog_room_tiles`,
  `fear_all_enemy_heads`, `unsure_enemy_extra`, `avoid_reported_enemies`, `avoid_portal_tiles`,
  `avoid_boxing_allies`.
- **Kept (7):** `name`, `may_split`, `may_trade`, `cross_unknown_portals`, `sprint_radius`, `cross_portals`,
  `explore_ally_penalty`.
- **Updated to match:** the field table, `init` (16 → 7 values), `_replace`, `==`, `hash` and `repr`.
- **Hyperparameters:** the four that fed the removed fields are now read at call time ⚑13.

## 11. DEBUG logs

- **New line:** `RERANK <producer> <now> <candidate> <fail_str>`, one per skipped candidate.
  - `producer` is one of `route`, `pearl`, `remembered`, `explore`, `probable`.
  - `candidate` is the target tile `x,y`. Routes add the kind; explore always adds the crossing field (`-1` when there
    is none).
- **The queen's R3 refusals**, so §13 can count them. The fourth field is the literal `r3` where the other lines have a
  kind or `<fail_str>`:
  - `RERANK route <now> <x,y> r3 <raw room code>`: a walked route whose end state is not ROOM, dropped at P2 (§6.1);
    `<x,y>` is its first target. The raw code is 1 (fog) or 2 (dead end), so fog ends (today's R2 took those with 25+
    tiles) can be told from dead ends.
  - `RERANK pearl <now> <x,y> r3`: a nearest-search candidate that R3 alone refuses, skipped with no veto (§6.2): its
    first step is fog with 25+ tiles (`SKIP`), or its whole path ends in fog with 25+ tiles. A candidate today's rule
    also refuses is vetoed instead and logs nothing.
  - `RERANK remembered <now> <x,y> r3`: a remembered-search candidate whose first step is fog with 25+ tiles (`SKIP`),
    skipped with no veto.
- **Where they go:**
  - routes and pearls → `checks::log`;
  - explore → `explorer::ally_log`;
  - probable → `ct.output_log`.
- **Unchanged:** `SPRINT`, `CHASE queen`, `PROBABLE ...`, `EXPLORE ...`, with one fix: `EXPLORE keep` is logged only when
  the kept target is taken. A kept target whose turn plan is empty logs `RERANK explore` and no `keep`.

## 12. Tests (`run_tests.sh` is the gate after every commit)

New:

- **`pt_checks.cp`:**
  - each level on a board where only that level changes the answer (E0-E4, F0/F1, R0-R3);
  - the R2 boundary: fog at 24 tiles fails, at 25 passes;
  - `level_code` / `room_ok` for every level and code;
  - `full` / `fog_ok` / `no_room` / `none` for NORMAL and QUEEN;
  - a mask with several failures, and the room code and count still set after an enemy failure;
  - `end < 0`; `first_dir == -1` skips the portal check;
  - the one-step overload grows the body on a pearl.
- **`plan_turn`:**
  - the stage-A cases that were in the old `sprint_steps` tests;
  - the known-portal unseen-exit step, checked: passes, and fails on an enemy;
  - the unlinked-portal step, unchecked;
  - stage B order and shortening; the `failed` bits; `FAIL_NO_STEP`; pacing.
- **`sprint(plan)`:** 2+ steps → one `moves`; 1 step → `move` with no redirect; empty → nothing sent; `next_dir`.
- **Each producer:**
  - a candidate whose plan fails is skipped and the next one returned;
  - no veto, blacklist or claim on the skipped one;
  - the handed-back plan equals `plan_turn`'s.
- **routes:** queen fogged end dropped; the queen's ROOM route turn needs room (S1) while a normal dragon's has no room
  check (S5, reverted 2026-10-07); S6 friendly in a pocket; POCKET turn uses R0.
- **pearls:**
  - the first-step rule's three outcomes, for both searches and both dragons;
  - the nearest search vetoes a pearl behind a dead-end first step;
  - the remembered search's veto as today (its existing tests keep passing);
  - the queen's big fog skipped without a veto (first step and whole path); her small fog vetoed as today.
- **probable:** an empty plan counts as blocked, blacklist after `PROBABLE_BLOCKED_TURNS`; no greedy.
- **Other cases:** chase has no end checks; N4 friendly avoid; explore, N9 and N11 for the queen as today (their
  existing tests keep passing).

Updated, because they encode the old API or behaviour:

- **`Policy` fields:** `pt_policy`, `test_policy`.
- **Levels and raw codes:** `pt_safety`, `test_safety`.
- **Fog through `Policy`:** `pt_explore` (fog policies built with `allow_unknown_no_path` / `fog_room_tiles`).
- **`room_tiles` and the cache key:**
  - `pt_fallback`, which moves to `hp::ROOM_TILES`;
  - `pt_defense`, `test_defense`, `pt_queen_survival`;
  - `pt_queen_bubble` (`avoid_portal_tiles` and `room_tiles`).
- **Sprint API:** `pt_movement`, `test_movement`, `test_neck`, `pt_queen_policy`, `pt_friendly_check`,
  `pt_portalprobe`, `pt_routes`.
- **`candidates()`:** `pt_pearl_claims`, `pt_routes`, `pt_friendly_check`.
- **`_send_route`:** `pt_normal_turn`, `test_normal_turn`.
- **greedy / `node_cap` / TOO_COSTLY:** `pt_probable`, `test_eat_pearl`, `pt_fake.hh` (`node_cap` reset),
  `pt_pathfinding` (if it uses probable's seam).

## 13. How we judge it

1. **Commit 1 (levels refactor) must not change moves.** Same-seed move-for-move diff against main on the arena maps.
2. **Re-run bench** (`lab/ladder_review/rerun_all.py`): DEBUG builds of main and the branch on the newest ladder
   games, verified prefix only. Measure:
   - moves sent after stage B rejected every end: 0.4% of sprint calls today, **0** after (no code path left);
   - `RERANK` lines per producer and reason, and how often a whole behaviour still falls through;
   - vetoes written per game, which should stay close to main's;
   - fallback share of turns (target ~1%);
   - deaths within 2 rounds of a sprint;
   - queen idle / fallback share and queen deaths, since R3 is stricter for her routes and pearls.
3. **Win/loss:** self-play A/B with ≥ 3 repeats per map and colour, then a ladder upload. The bench is biased once a
   game diverges.
4. **Timeouts:** a few sandboxed `lab/cpucheck` runs to confirm zero timeouts and hidden restarts. Routes now plan
   every walked route's turn, and `checks()` evaluates every check.

## 14. Commits (each builds and passes `run_tests.sh`)

The commits as made are on the branch (`git log e453691..feat/sprint-checks-41`); this list is the plan's order.

1. `checks` module + levels R0-R3 in `safety` + `Policy` fields removed. Every call site passes the level that gives
   today's moves: the queen's sites use R2, with `level_code` where a site reads codes. No change in moves.
2. movement: `plan_turn` and `sprint(TurnPlan)`, added next to the old API.
3. routes:
   - P1, P2 (queen R3), S1, S5, S6, S10, `Route::turn`, `_send_route`, the queen route call;
   - `RERANK` log and `checks::log` printing.
4. pearls:
   - the first-step room rule for both searches (P3, P5), P4 (queen R3);
   - vetoes as today, the queen's big fog skipped;
   - S2, S7, and their turn calls.
5. explorer: `_refusal` through `checks(fog_ok)`, the `_take` split, S3, S8, and their turn calls.
6. probable: S9; greedy, TOO_COSTLY and `node_cap` deleted.
7. chase: S4.
8. movement: the old `sprint` / `sprint_steps` / `_shorter` / `_end_ok` deleted, and the override with them.
9. merge: N4 F1.
10. docs: this spec's status line.

## 15. Out of scope

- #42: pacing moves into the planners. Here it stays in `plan_turn`, unchanged: it can fire on any end k >= 2 and
  shortens the sprint, and it can empty a plan only at ⚑1's blind end (§5).
- #50: `escape_check` tests only one direction.
- Checks on the unlinked-portal blind step (the portal probe's design).
- New levels for N1-N3, N5-N8, N10 and N11 beyond keeping today's moves.
- Measuring how often our segments block a pearl spawn (paused side question).
