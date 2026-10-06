# Spec: end checks in the path producers, re-ranking, and check levels (#41)

Date: 2026-10-06
Branch: `feat/sprint-checks-41` (worktree `../unsw_battlecode-sprint-checks`)
Issue: #41. Related but out of scope: #42 (move pacing into the callers), #50 (`escape_check` tests one direction).
Working notes: `2026-10-05-sprint-checks-41-inventory.md` (every call site with line numbers, today's levels, how
each decision was reached).
Status: written for review. No code yet.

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

## 0. Decisions Claude made while writing this spec (please check)

These close edge cases the conversation didn't reach. Each is marked ⚑ where it appears below.

1. **Known-portal step onto an unseen exit (§5).** Today stage A can't walk it: the exit isn't in view. Only the
   `step(dirs[0])` override sends it, with no checks. That's 0.9% of sprint calls, and those dragons died within 2
   rounds ~19% of the time, against a 3.9% baseline. Removing the override without a replacement would stop normal
   dragons from ever crossing a known portal whose exit is out of view. So stage A now turns that first step into a
   one-step end that stage B checks like any other end.
2. **Queen nearest pearl with a fogged end (§6.2):** vetoed like a dead end. Today fog under 25 tiles was vetoed and
   25+ was taken as ROOM.
3. **Queen explore first step into fog (§6.3):** refused this turn, not blacklisted. Fog isn't a dead end. Today fog
   under 25 tiles was blacklisted as a dead end for 20 rounds and 25+ was taken.
4. **The remembered-pearl first-step check and its veto are removed** (`pearls.cpp:110`). After P3 the BFS never
   uses a first step that check would refuse, so it can't fail.
5. **One-step plans are sent with `actions::move`, not `movement::step`.** `step()` re-checks `why_not` and can turn
   to another direction or the trapped ladder, which would be the override again. Stage A's rules already imply
   `why_not` passes.
6. **No `ignore_heads` in `checks()` / `plan_turn`.** Chase was its only user and is now E0.
7. **How a producer hands back the verified plan:**
   - routes: a new `Route::turn` member;
   - the pearl finders and `explore_dir`: an optional `TurnPlan*` out-parameter;
   - return types are unchanged, which keeps test churn down.
8. **Presets are keyed on `&pol == &policy::QUEEN`**, the bot's existing queen test.
9. **probable's A* runs with no node cap; the `probable::node_cap` test seam is deleted with greedy.** A* closes
   each tile once, so the old cap of `w * h` could never be hit.
10. **The normal dragon's fog fallback in `find_nearest_pearl`** is the first fogged candidate whose turn plan
    passes. Today it was the first fogged candidate, unchecked.
11. **The unlinked-portal (`-2`) one-step blind step stays unchecked**, as today. It's the portal probe's step and
    there is no end tile to check.
12. **Fallback (N11) keeps the queen's old fog rule** through a small `safety::trapped_fog` helper. N10 stays raw R1
    as today. This is the "100% trapped" exception.
13. **`ROOM_TILES`, `QUEEN_ROOM_TILES`, `QUEEN_UNSURE_EXTRA` and `QUEEN_FOG_TILES` are read at call time.** They are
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
  checks on it. If nothing passes, it tries its next candidate. A skipped candidate is not vetoed, blacklisted or
  claimed. If no candidate passes, the producer returns nothing and the turn falls through as today (route → pearl
  → explore → probable → fallback).
- **No override.** `movement::sprint` only sends a plan that passed. It never sends `step(dirs[0])`.
- **Check levels.** Enemy E0-E4, friendly F0-F1, room R0-R2. They replace nine `Policy` fields. Every check call names
  a preset or a level. `checks::checks()` returns a bitmask of every failed check.
- **Queen room = full room (R2).** Wherever she plans, the room result must be raw `ROOM`. The fog rewrite in
  `_safety` goes. Only her fallback keeps it.

Per case (P = producer check, S = this turn's sprint end, N = off the sprint path):

| Case | After this change | Change from today |
|---|---|---|
| P1 route first step | E-pol, F-pol always; portal outside a pocket | friendly also inside a pocket |
| P2 route end | queen: ROOM only; normal: ROOM / POCKET / FOG as today | queen's 25+ fog end no longer passes |
| P3 pearl first step | E-pol, F-pol, portal, **R-pol** | adds the room check |
| P4 nearest-pearl end | unchanged; queen fog vetoed ⚑2 | queen fog |
| P5 remembered-pearl first step | E-pol, F-pol, R-pol through P3 | :110 check and veto removed ⚑4 |
| P6 explore first step | unchanged; queen fog refused, not blacklisted ⚑3 | queen fog |
| P7 probable greedy step | deleted | — |
| chase path | plain BFS, unchanged | — |
| S1 queen route | E4 F0 **R2** | adds the room check |
| S2 queen pearl | E4 F0 **R2** | adds the room check |
| S3 queen explore | E4 F0 R2 | raw fog fails |
| S4 chase | **E0 F0 R0** | no end checks |
| S5 normal route | E1 F1; R1 unless POCKET | ROOM routes get R1 |
| S6 pocket re-plan route | E1 **F1**; R1 for FOG routes only | friendly on |
| S7 normal pearl | E1 F1 **R1** | adds the room check |
| S8 normal explore, S9 probable | E1 F1 R1 | — |
| S10 FOG gate | merged into the route turn check; F always | friendly on in a pocket |
| N4 merge walk first step | E1 **F1**; chosen step R1 | adds the friendly check |
| N9 queen idle step | E4; raw R2 must be ROOM | queen's 25+ fog no longer passes |
| N1-N3, N5-N8, N10, N11 | explicit levels, same moves | — |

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

**Room**: `safe_check(m, body, path, now, eat, level, pol)` returns the **raw** code. `checks()` applies the pass
rule.

- `R0`: no check.
- `R1`: room search with `ROOM_TILES`. Passes unless `DEAD_END`, so fog (`UNCERTAIN_DEAD_END`) passes.
- `R2`: room search with `QUEEN_ROOM_TILES`. Passes only on `ROOM`.
- The room search itself is unchanged (safety.cpp:67):
  - it needs `max(tiles, L + ROOM_LENGTH_MARGIN)` seen tiles;
  - unseen tiles never count;
  - it returns fog when it had to skip unseen tiles, and `DEAD_END` otherwise.
- `ROOM_TILES == QUEEN_ROOM_TILES == 40` today, so R1 and R2 differ only in whether fog passes.

**Presets** (`checks::`):

| Preset | NORMAL | QUEEN | Used by |
|---|---|---|---|
| `full(pol)` | E1 F1 R1 | E4 F0 R2 | P3 (+portal), P6, S1, S2, S3, S5 ROOM/FOG, S6 FOG, S7, S8, S9, N11 |
| `no_room(pol)` | E1 F1 R0 | E4 F0 R0 | P1 (+portal outside a pocket), N4, N5 (+portal), S5 POCKET, S6 ROOM/POCKET |
| `none()` | E0 F0 R0 | E0 F0 R0 | S4 |

`with_portal(s)` turns the first-step portal check on (`safety::portal_check`, portalprobe's `avoid_dirs`).

## 4. The `checks` module (new: `checks.hpp`, `checks.cpp`)

```cpp
namespace checks {

enum class Enemy { E0, E1, E2, E3, E4 };
enum class Friendly { F0, F1 };
enum class Room { R0, R1, R2 };

struct Spec {
    Enemy enemy = Enemy::E0;
    Friendly friendly = Friendly::F0;
    Room room = Room::R0;
    bool portal = false;   // the first step must not be in portalprobe's avoid_dirs
};

Spec full(const policy::Policy& pol);      // QUEEN (by identity): E4 F0 R2, else E1 F1 R1; portal off
Spec no_room(const policy::Policy& pol);   // full(pol) with R0
Spec none();                               // E0 F0 R0
Spec with_portal(Spec s);                  // s with portal on

inline constexpr unsigned FAIL_ENEMY = 1, FAIL_FRIENDLY = 2, FAIL_PORTAL = 4, FAIL_ROOM = 8;

struct Result {
    unsigned failed = 0;   // FAIL_* bit of every check that failed
    int room_code = -1;    // the raw room code when spec.room != R0, else -1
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

bool room_ok(Room r, int code);          // R0: true; R1: code != DEAD_END; R2: code == ROOM
std::string fail_str(unsigned failed);   // "enemy,room" etc.; "ok" for 0 (DEBUG logs)

// DEBUG: RERANK lines from producers that have no Controller (routes, pearls); the turn functions print and clear
// it after the chain, as normal_turn does with explorer::ally_log.
inline std::vector<PyLogLine> log;
}  // namespace checks
```

Behaviour of `checks()`:

- **Every requested check runs**, none skipped after a failure (the user chose "evaluate all"), in this order:
  1. enemy (`spec.enemy`);
  2. friendly (`spec.friendly`);
  3. portal (`spec.portal && first_dir >= 0 && portal_check(first_dir)`);
  4. room (`safe_check(after, {}, now, false, spec.room, pol)`, failing when `!room_ok`).
- `room_code` is always filled when a room level is asked for, even after an enemy failure, so the logs see the room
  result.
- `pol` is only used for the room search's portal crossing (`cross_portals`, a movement knob).

Edge cases:

- **`end < 0`** (kelp, unlinked portal): enemy and friendly pass (both return false for `idx < 0`). The room check
  sees a body whose head is negative, gets `DEAD_END`, and R1/R2 fail. Callers don't use `checks()` for the blind
  unlinked-portal step (explore's crossing, `plan_turn`'s first-step rule). They skip checks there, as today.
- **`first_dir == -1`**: the portal check is skipped even when `spec.portal` is on.
- **Copied policies:** a `Policy` copied from QUEEN (`_replace`) isn't QUEEN by identity, so it gets NORMAL levels.
  Tests that need queen levels pass `policy::QUEEN` itself, or build a `Spec`.
- **No cache of its own.** Enemy, friendly and room keep their per-turn caches.
- **Name clash:** inside `namespace routes`, `checks` names the `routes::checks` counter. Code there writes
  `::checks::`.
- **Includes:** `checks.hpp` must not include `safety.hpp`, because `safety.hpp` includes it for the level enums.

## 5. `movement::plan_turn` and `movement::sprint`

```cpp
inline constexpr unsigned FAIL_PACING = 16, FAIL_NO_STEP = 32;   // after checks::FAIL_*

struct TurnPlan {
    std::vector<int> steps;   // this turn's directions; empty = nothing passes, send nothing
    int next_dir = -1;        // dirs[steps.size()] if the path goes on, else -1 (portalprobe's next_dir)
    unsigned failed = 0;      // steps empty: FAIL_* bits of every end tried, or FAIL_NO_STEP; else 0
};

TurnPlan plan_turn(const mapping::Map& m, const std::vector<int>& body_tiles, int head, const std::vector<int>& dirs,
                   int now, const std::set<int>& targets, const checks::Spec& spec, const policy::Policy& pol);
std::vector<int> sprint(unswbc::Controller& ct, const TurnPlan& plan);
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

- **Pacing (#42) is unchanged and still never fires.** A sprint only ends on tiles seen this round, and a target seen
  this round is only chosen when a pearl is on it (`Map::probable_pearl`).
- **Chase's `none()` spec:** every end passes, so the plan is the full stage-A walk.
- **A spec with `portal` on** fails every end when `dirs[0]` is in `avoid_dirs`. No producer turn check sets it; the
  first-step filters handle portals.

**`sprint(ct, plan)`**:

| Plan | What `sprint` does |
|---|---|
| 2+ steps | one `actions::moves` (DEBUG `SPRINT` line as today) |
| 1 step | `actions::move` of that direction ⚑5 |
| empty | sends nothing and returns `{}` |

- When it sends, it sets `portalprobe::probe.next_dir = plan.next_dir`. On an empty plan, `next_dir` stays as
  `Probe::read` left it (−1 at turn start).
- It returns the steps sent.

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

1. **End state (P2):** `code = safe_check(final, {}, now, false, full(pol).room, pol)`.
   - `ROOM` → a ROOM route (score k / steps).
   - **Queen (R2):** anything else is dropped. She never takes a POCKET or FOG route. Today a fogged end of 25+ tiles
     passed for her as ROOM.
   - **Normal (R1), unchanged:**
     - POCKET if `k >= need`, `can_split_later` and `escape_check(final, R1)` (`escape_fails` counted as today);
     - else FOG if `UNCERTAIN_DEAD_END`;
     - else dropped.
2. **Turn check (S1, S5, S6, S10).** It replaces the FOG-only gate at routes.cpp:274-279.
   `plan_turn(body, head, dirs, now, set(seq), spec, pol)` runs with the spec from this table:

   | Route | ROOM | POCKET | FOG |
   |---|---|---|---|
   | queen (S1) | E4 F0 R2 | — | — |
   | normal, not in a pocket (S5) | E1 F1 R1 | E1 F1 R0 | E1 F1 R1 |
   | normal, in a pocket (S6) | E1 F1 R0 | E1 F1 R0 | E1 F1 R1 |

   An empty plan → `RERANK route`, and the route is skipped.
3. **Best route:** chosen as today, by (kind != FOG, score, pearls). `Route` gets a new member
   `movement::TurnPlan turn`, the winning route's plan.

Edge cases:

- **More turn checks.** Every walked route that passes its end-state check now runs `plan_turn`, where today only
  FOG routes did. That's up to `ROUTE_WALKS` plans per `plan()` call.
- **The early stop is unchanged** (a non-FOG best and `est < best->score`). So when a high-scoring route is skipped
  for its turn plan, a lower-scoring one can win.
- **Counters:** `routes::checks` and `escape_fails` count as today. Turn checks don't add to them.
- **`_pocket_early_split`** uses the returned route without sending its plan: it splits instead.

### 6.2 pearls (`pearls.cpp`)

**`first_step_avoid`** (P3). A neighbour is avoided when `checks(with_portal(full(pol)), body, head, d)` fails. New:
the room check (R1 normal, R2 queen) on the body after the first step. Both pearl searches use it.

Edge cases:

- The queen's first step now needs raw `ROOM`. Next to fog she loses those first steps and finds fewer pearls.
- A first step that failed only the room check was usable for `find_nearest_pearl` today, because that function
  checks the whole path. The BFS no longer uses it.

**`find_nearest_pearl(m, head, now, body, pol, movement::TurnPlan* turn = nullptr)`**. For each candidate, in the
same BFS order as today:

1. **Whole-path end (P4):** `code = safe_check(body_after(path), {}, now, false, full(pol).room, pol)`.
   - `ROOM` → go to step 2.
   - `DEAD_END` → vetoed for `PEARL_VETO_ROUNDS`, as today.
   - `UNCERTAIN_DEAD_END`, queen → vetoed like a dead end ⚑2.
   - `UNCERTAIN_DEAD_END`, normal dragon → the first such candidate whose turn plan passes is kept as the fog fallback
     ⚑10.
2. **Turn check (S2 queen E4 F0 R2, S7 normal E1 F1 R1):** `plan_turn(path, {idx}, full(pol))`.
   - Empty → `RERANK pearl`, next candidate, no veto.
   - Otherwise → return `(idx, dist, path)` and set `*turn`.

After the loop, the normal fog fallback is returned with its plan if the body after its first step is raw `ROOM`. That
rule is unchanged. `*turn` is only written when a result is returned.

**`find_remembered_pearl(m, head, now, body, pol, movement::TurnPlan* turn = nullptr)`**:

- Its BFS uses `first_step_avoid`, so every candidate's first step already passed E, F, portal and now R. That
  satisfies P5's "E-Pol, F-Pol, R-Pol". The separate first-step check at pearls.cpp:110 and its veto are removed
  ⚑4.
- For each candidate: `plan_turn(path, {idx}, full(pol))`.
  - Empty → `RERANK remembered`, next, no veto.
  - Otherwise → return it and set `*turn`.
- Edge: today a remembered pearl whose first step failed the room check was vetoed. Now that first step is left out
  of the search and nothing is vetoed, so another first step can still reach the pearl, this turn or next.

### 6.3 explorer (`explorer.cpp`)

**`_refusal`** (P6). The order is unchanged:

1. `wall_dirs` → `STEP_PROBE`;
2. `!can_move` → `STEP_REFUSED`;
3. `portal_check` → `STEP_PROBE`;
4. for a step onto a tile, `r = checks(full(pol), body, head, d)`:
   - `FAIL_ENEMY` or `FAIL_FRIENDLY` → `STEP_REFUSED`;
   - else `FAIL_ROOM` with `DEAD_END` → `STEP_DEAD_END` (blacklisted, as today);
   - else `FAIL_ROOM` with `UNCERTAIN_DEAD_END` → `STEP_REFUSED`, no blacklist ⚑3. This only happens to the queen:
     R2 fails fog.
   - else `STEP_OK`.

An unlinked-portal step (`nbr == -2`) still gets no checks, as today. For normal dragons the result is the same as
today. Evaluate-all only adds a room search after an enemy or friendly failure.

**`explore_dir(m, body, head, now, heading, pol, movement::TurnPlan* turn = nullptr)`**:

- `_take` splits in two: `_path` (the path to a candidate, no state) and `_record` (`target = key`,
  `target_round = now`).
- For the kept target and for the list, once a candidate's first step is `STEP_OK` its path goes through
  `plan_turn(path, {}, full(pol))` (S3 queen E4 F0 R2, S8 normal E1 F1 R1).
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
  picked.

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
route:   r = routes::plan(...);                         if (r) { movement::sprint(ct, r->turn); return "route"; }
pearl:   TurnPlan plan; t = find_nearest_pearl(..., &plan)  (skipped on routes::no_pearl, as today);
         if (!t) t = find_remembered_pearl(..., &plan); if (t) { movement::sprint(ct, plan); return "pearl"; }
explore: p = explorer::explore_dir(..., &plan);         if (p) { movement::sprint(ct, plan); return "explore"; }
```

`normal_turn::execute_turn`:

- chase as in §6.5;
- route through `_send_route(ct, m, tiles, head, now, r)`. Its `friendly` parameter goes, because `r->turn` already
  used the right spec. It sends `r->turn`; claims, `pocket_left` and the `ROUTE pocket` log work as today;
- pearl, then `_claim` as today;
- explore;
- probable.

Both turn functions print and clear `checks::log` after the chain under DEBUG.

Edge: a producer that returns a result always has a non-empty plan, so a returned candidate is always sent. The
"sprint returned empty" branches go away.

## 8. Off the sprint path (N1-N11): explicit levels

| # | Site | New call | Moves |
|---|---|---|---|
| N1 | defense (queen) | `enemy_reaches(..., E4)`, `enemy_check_pre(..., E4, false)`; the reported block runs for E3+ and the portal-side block for E4 (the `POL.avoid_*` reads go); `trap_class(..., R2, pol)` | same |
| N2 | defendqueen | `reach_length(m, h, E2)` | same |
| N3 | attacking.cpp:115 | unchanged (`_report_near`) | same |
| N4 | merge `walk_dir` | first-step avoid: `checks(no_room(pol))` = E1 + **F1**; chosen step: `safe_check(R1) == DEAD_END` → no move, unchanged | first steps that box an ally are avoided |
| N5 | portal yield | `checks(with_portal(no_room(NORMAL)))` | same |
| N6 | `_in_pocket` "not trapped" | `safe_check(R1) == ROOM` | same |
| N7 | `split_trapped` | `split_trapped(m, tiles, k, now, full(pol).room, pol)` | same |
| N8 | queen `_split_safe` | `enemy_check(..., E4)` | same |
| N9 | queen `_idle` | `enemy_check(..., E4)`; `safe_check(R2) == ROOM` (raw) | fog with 25+ tiles no longer passes |
| N10 | queen `_least_risky` | `_safety(..., R1, pol)`, raw, as today's `policy::NORMAL`; enemy E4 | same |
| N11 | fallback | friendly: `full(pol).friendly` (replaces `avoid_boxing_allies`); enemy: `full(pol).enemy`; `_pick`: `_safety(..., full(pol).room, pol)`, then for R2 `trapped_fog(code, count)` ⚑12 | same |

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
int trapped_fog(int code, int count);   // fog -> count >= QUEEN_FOG_TILES ? ROOM : DEAD_END; other codes as is
```

- **Room tile count:** `QUEEN_ROOM_TILES` for R2, `ROOM_TILES` otherwise. R0 never reaches these functions live; if
  passed, it counts as R1.
- **The fog rewrite at safety.cpp:108 is deleted.** `trapped_fog` keeps the same rule for fallback only.
- **`escape_check`:** R1 lets fog with `ESCAPE_FOG_TILES`+ tiles count as a way out (today NORMAL's
  `unseen_counts_as_room`). R2 needs `ROOM` (today QUEEN's; unreachable, since the queen never plans a pocket).
- **E0 and F0:** E0 makes `enemy_check` return false at once; F0 does the same for `friendly_check`.
- **Caches:**
  - the enemy cache key replaces `pol.name` with the level, since E1 and E4 answer differently;
  - the safety cache key is unchanged (tile count, `cross_portals`, the escape fog flag). R1 and R2 can share
    entries because the cache holds raw codes.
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
  - `candidate` is the target tile `x,y`. Routes add the kind; explore adds the crossing direction when there is one.
- **Where they go:**
  - routes and pearls → `checks::log`;
  - explore → `explorer::ally_log`;
  - probable → `ct.output_log`.
- **Unchanged:** `SPRINT`, `CHASE queen`, `PROBABLE ...`, `EXPLORE ...`.

## 12. Tests (`run_tests.sh` is the gate after every commit)

New:

- **`pt_checks.cp`:**
  - each level on a board where only that level changes the answer (E0-E4, F0/F1, R0-R2);
  - `full` / `no_room` / `none` for NORMAL and QUEEN;
  - a mask with several failures, and the room code still set after an enemy failure;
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
- **routes:** queen fogged end dropped; S5 ROOM route room check; S6 friendly in a pocket; POCKET turn uses R0.
- **pearls:** P3 room on the first step; queen fog veto; remembered pearl with no :110 veto.
- **explore:** queen fog → `STEP_REFUSED`, not blacklisted; a turn-check skip doesn't reject the direction.
- **probable:** an empty plan counts as blocked, blacklist after `PROBABLE_BLOCKED_TURNS`; no greedy.
- **Other cases:** chase has no end checks; N4 friendly avoid; N9 queen raw ROOM; N11 queen `trapped_fog`.

Updated, because they encode the old API or behaviour:

- **`Policy` fields:** `pt_policy`, `test_policy`.
- **Levels and raw fog:** `pt_safety`, `test_safety`.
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
   - fallback share of turns (target ~1%);
   - deaths within 2 rounds of a sprint;
   - queen idle / fallback share and queen deaths, since R2 is stricter for her.
3. **Win/loss:** self-play A/B with ≥ 3 repeats per map and colour, then a ladder upload. The bench is biased once a
   game diverges.
4. **Timeouts:** a few sandboxed `lab/cpucheck` runs to confirm zero timeouts and hidden restarts. Routes now plan
   every walked route's turn, and `checks()` evaluates every check.

## 14. Commits (each builds and passes `run_tests.sh`)

1. `checks` module + levels in `safety` + `Policy` fields removed. Every call site passes the level that gives
   today's moves. For now, R2 keeps the old fog rewrite inside `_safety`.
2. Queen full room:
   - the rewrite is removed and `trapped_fog` is added for N11;
   - P2 (queen ROOM only), P4 (queen fog veto), P6 (fog → refused), N9 (raw ROOM).
3. movement: `plan_turn` and `sprint(TurnPlan)`, added next to the old API.
4. routes:
   - P1, S1, S5, S6, S10, `Route::turn`, `_send_route`, the queen route call;
   - `RERANK` log and `checks::log` printing.
5. pearls: P3, P4/P5 re-rank, S2, S7, and their turn calls.
6. explorer: P6 through `checks`, the `_take` split, S3, S8, and their turn calls.
7. probable: S9; greedy, TOO_COSTLY and `node_cap` deleted.
8. chase: S4.
9. movement: the old `sprint` / `sprint_steps` / `_shorter` / `_end_ok` deleted, and the override with them.
10. merge: N4 F1.
11. docs: this spec's status line.

## 15. Out of scope

- #42: pacing moves into the planners. Here it stays in `plan_turn`, unchanged, and still never fires.
- #50: `escape_check` tests only one direction.
- Checks on the unlinked-portal blind step (the portal probe's design).
- New levels for N1-N3, N5-N8, N10 and N11 beyond keeping today's moves.
- Measuring how often our segments block a pearl spawn (paused side question).
