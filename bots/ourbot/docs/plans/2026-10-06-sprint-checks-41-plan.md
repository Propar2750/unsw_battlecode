# Sprint end checks, re-ranking and check levels (#41) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

The user, verbatim: "approved go ahead and implement" (2026-10-06, on spec d362f42).

**Goal:** Every path producer checks this turn's sprint end before choosing a candidate (re-ranking), `sprint` never
overrides a refused move, and explicit check levels (E0-E4, F0-F1, R0-R3) replace nine `Policy` fields.

**Architecture:**
- **New `checks` module:** levels, presets and the `checks()` helper.
- **`safety`:** takes levels instead of reading `Policy` and returns raw room codes.
- **`movement::plan_turn`:** computes this turn's verified sprint; `movement::sprint(ct, plan, now)` sends only that.
- **Producers** (routes, pearls, explorer, probable, chase) re-rank on an empty plan.
- **Order:** the levels refactor comes first and must not change any move; the behaviour changes come after.

**Tech Stack:** C++20 bot in `bots/ourbot/` (`*.cpp` / `*.hpp`). Tests are `bots/ourbot/tests/*.cp` / `*.hh`, built by
`bots/ourbot/tests/Makefile` into `lab/cppport/bin/tests`.

**Spec:** `bots/ourbot/docs/specs/2026-10-06-sprint-checks-41.md`. Read §0-§15 before any task. The working notes
`2026-10-05-sprint-checks-41-inventory.md` list every call site.

## Global Constraints

- **Where to work:** only in the worktree `/data/College/Competitions/unsw_battlecode-sprint-checks`, branch
  `feat/sprint-checks-41`. Never touch `/data/College/Competitions/unsw_battlecode` (other sessions use it).
- **The gate after every task:** `cd /data/College/Competitions/unsw_battlecode-sprint-checks &&
  JOBS=6 bots/ourbot/run_tests.sh`. The last line must be `<n> tests, 0 failed checks`. Baseline before Task 1:
  `1081 tests, 0 failed checks`.
- **RAM** (the box has 30 GB and crashes when full): `JOBS` ≤ 6; never two builds or test runs at once; at most 3
  games at once.
- **Commits:** one per task, with message `<area>: <what> (#41)`, a body, then
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Comments:** never edit a comment that starts with `Human: `. Match the surrounding comment density. Cite the spec
  as `spec 2026-10-06-sprint-checks-41 §N`.
- **Room codes** (`safety.hpp`): `ROOM = 0`, `UNCERTAIN_DEAD_END = 1` (fog), `DEAD_END = 2`.
- **Name clash:** inside `namespace routes`, the name `checks` is the `routes::checks` counter. Write `::checks::` there.
- **Includes:** `checks.hpp` must not include `safety.hpp` (`safety.hpp` includes `checks.hpp`).
- **Python:** `env -u PYTHONPATH /data/College/Competitions/unsw_battlecode/.venv/bin/python` (worktrees have no
  `.venv`).
- **Existing tests:**
  - in a behaviour-identical task (1-5), only call syntax may change, never an expected value;
  - in a behaviour-changing task, change an expected value only where the spec says behaviour changes, and add a
    `// #41: <why>` comment.
- **Presets are keyed on `&pol == &policy::QUEEN`** (spec ⚑8). Production code must pass the `policy::` globals, never
  a copy.

## Review Focus

1. **A producer returning nothing must not leave a stale plan behind.** `find_nearest_pearl` and
   `find_remembered_pearl` share one `TurnPlan` in the turn functions. `*turn` is written only when a result is
   returned. Test in Task 8.
2. **A copy of `policy::QUEEN` gets NORMAL levels.** Any production path that copies a `Policy` (instead of binding
   the global by reference) silently drops the queen to E1/R1. Test in Task 1; grep in Task 4.
3. **The enemy cache must not mix levels.** E1 and E4 for the same `(idx, body)` in the same turn must not share a
   cached answer. Test in Task 2.
4. **`plan_turn` on degenerate input** (head < 0, empty body, empty `dirs`) returns an empty plan with
   `FAIL_NO_STEP` and never crashes. Test in Task 6.
5. **The known-portal unseen-exit step (⚑1)** is never taken when the probe walls that direction, when the exit is our
   own body or a reserved tile, or by the queen (`cross_portals` false). Test in Task 6.

## File structure

| File | Responsibility | Tasks |
|---|---|---|
| `checks.hpp` / `checks.cpp` (new) | levels, presets, `room_tiles`, `level_code`, `room_ok`, `fail_str`, `log`, `flush_log`, `checks()` | 1, 5 |
| `safety.hpp` / `safety.cpp` | enemy / friendly / room checks take levels; raw room codes | 2, 3, 4 |
| `policy.hpp` / `policy.cpp` | 16 → 7 fields | 2, 3, 4 |
| `movement.hpp` / `movement.cpp` | `TurnPlan`, `plan_turn`, `sprint(ct, plan, now)`; old sprint API deleted in 12 | 2-4 (call sites), 6, 12 |
| `routes.hpp` / `routes.cpp` | `candidates` (P1), `plan` (P2, turn check), `Route::turn` | 2-4, 7 |
| `pearls.hpp` / `pearls.cpp` | first-step room rule, re-rank, out-param | 2-4, 8 |
| `explorer.hpp` / `explorer.cpp` | `_refusal` through `checks()`, `_take` split, re-rank, out-param | 2-4, 9 |
| `probable.hpp` / `probable.cpp` | turn check, greedy deleted | 2-4, 10 |
| `normal_turn.hpp` / `normal_turn.cpp` | chase, `_send_route`, pearl/explore calls, N5, N6 | 2-4, 7-11, 13 |
| `queen_turn.cpp` | route/pearl/explore calls, N8, N9, N10 | 2-4, 7-9 |
| `fallback.cpp`, `merge.cpp`, `defense.cpp`, `defendqueen.cpp`, `splitting.cpp` | off-path levels; merge F1 | 2-4, 13 |
| `tests/pt_checks.cp` (new) | checks module tests | 1, 2, 3, 4, 5 |
| `tests/pt_fake.hh` | `reset()` also clears `checks::log`; drop `probable::node_cap` | 1, 10 |
| `lab/sprint41/samemoves.py` (new) | same-seed move-for-move check | 5 |

---

### Task 1: `checks` module: levels, presets, room rules

**Files:**
- Create: `bots/ourbot/checks.hpp`, `bots/ourbot/checks.cpp`, `bots/ourbot/tests/pt_checks.cp`
- Modify: `bots/ourbot/tests/pt_fake.hh` (`reset()`: clear `checks::log`)

**Interfaces:**
- Consumes: `policy::Policy`, `policy::QUEEN`, `hp::ROOM_TILES`, `hp::QUEEN_ROOM_TILES`, `hp::QUEEN_FOG_TILES`,
  `safety::ROOM/UNCERTAIN_DEAD_END/DEAD_END` (in `checks.cpp` only), `PyLogLine` (`pyutil.hpp`).
- Produces: everything in the header below. Later tasks use exactly these names.

- [ ] **Step 1: Write the failing tests** (`bots/ourbot/tests/pt_checks.cp`)

```cpp
// checks module (spec docs/specs/2026-10-06-sprint-checks-41.md §3-4): levels, presets, the room rules.
#include "check.hh"
#include "checks.hpp"
#include "hyperparameters.hpp"
#include "pt_fake.hh"
#include "safety.hpp"
using namespace pt;
using checks::Enemy;
using checks::Friendly;
using checks::Room;
using checks::Spec;

PT_TEST(checks__presets_by_dragon)
{
    CHECK(checks::full(policy::NORMAL) == (Spec{Enemy::E1, Friendly::F1, Room::R1, false}));
    CHECK(checks::full(policy::QUEEN) == (Spec{Enemy::E4, Friendly::F0, Room::R3, false}));
    CHECK(checks::fog_ok(policy::NORMAL) == (Spec{Enemy::E1, Friendly::F1, Room::R1, false}));
    CHECK(checks::fog_ok(policy::QUEEN) == (Spec{Enemy::E4, Friendly::F0, Room::R2, false}));
    CHECK(checks::no_room(policy::NORMAL) == (Spec{Enemy::E1, Friendly::F1, Room::R0, false}));
    CHECK(checks::no_room(policy::QUEEN) == (Spec{Enemy::E4, Friendly::F0, Room::R0, false}));
    CHECK(checks::none() == (Spec{Enemy::E0, Friendly::F0, Room::R0, false}));
    CHECK(checks::with_portal(checks::none()) == (Spec{Enemy::E0, Friendly::F0, Room::R0, true}));
}

PT_TEST(checks__a_copy_of_the_queen_policy_gets_normal_levels)
{
    const policy::Policy copy = policy::QUEEN;   // presets key on identity (spec ⚑8)
    CHECK(checks::full(copy) == checks::full(policy::NORMAL));
}

PT_TEST(checks__room_tiles_by_level)
{
    hp::ROOM_TILES = 11;
    hp::QUEEN_ROOM_TILES = 22;
    CHECK_EQ(checks::room_tiles(Room::R0), 11);
    CHECK_EQ(checks::room_tiles(Room::R1), 11);
    CHECK_EQ(checks::room_tiles(Room::R2), 22);
    CHECK_EQ(checks::room_tiles(Room::R3), 22);
}

PT_TEST(checks__level_code_turns_fog_into_room_or_dead_end_only_at_r2)
{
    hp::QUEEN_FOG_TILES = 25;
    const int ROOM = safety::ROOM, FOG = safety::UNCERTAIN_DEAD_END, DEAD = safety::DEAD_END;
    for (Room r : {Room::R0, Room::R1, Room::R3}) CHECK_EQ(checks::level_code(r, FOG, 99), FOG);
    CHECK_EQ(checks::level_code(Room::R2, FOG, 24), DEAD);
    CHECK_EQ(checks::level_code(Room::R2, FOG, 25), ROOM);
    CHECK_EQ(checks::level_code(Room::R2, DEAD, 99), DEAD);
    CHECK_EQ(checks::level_code(Room::R2, ROOM, 0), ROOM);
}

PT_TEST(checks__room_ok_per_level)
{
    hp::QUEEN_FOG_TILES = 25;
    const int ROOM = safety::ROOM, FOG = safety::UNCERTAIN_DEAD_END, DEAD = safety::DEAD_END;
    CHECK(checks::room_ok(Room::R0, DEAD, 0));
    CHECK(checks::room_ok(Room::R1, ROOM, 0));
    CHECK(checks::room_ok(Room::R1, FOG, 0));
    CHECK(!checks::room_ok(Room::R1, DEAD, 0));
    CHECK(checks::room_ok(Room::R2, ROOM, 0));
    CHECK(!checks::room_ok(Room::R2, FOG, 24));
    CHECK(checks::room_ok(Room::R2, FOG, 25));
    CHECK(!checks::room_ok(Room::R2, DEAD, 99));
    CHECK(checks::room_ok(Room::R3, ROOM, 0));
    CHECK(!checks::room_ok(Room::R3, FOG, 99));
    CHECK(!checks::room_ok(Room::R3, DEAD, 99));
}

PT_TEST(checks__fail_str_names_the_bits_in_order)
{
    CHECK_EQ(checks::fail_str(0), std::string("ok"));
    CHECK_EQ(checks::fail_str(checks::FAIL_ROOM | checks::FAIL_ENEMY), std::string("enemy,room"));
    CHECK_EQ(checks::fail_str(checks::FAIL_FRIENDLY | checks::FAIL_PORTAL), std::string("friendly,portal"));
    CHECK_EQ(checks::fail_str(checks::FAIL_PACING | checks::FAIL_NO_STEP), std::string("pacing,no_step"));
}

PT_TEST(checks__flush_log_prints_and_empties)
{
    checks::log.push_back(PyLogLine{std::string("RERANK route"), 7, std::string("3,4")});
    const std::string out = capture([] { checks::flush_log(); });
    CHECK_EQ(out, std::string("LOG RERANK route 7 3,4\n"));
    CHECK(checks::log.empty());
}
```

- [ ] **Step 2: Run the tests to make sure they fail**

Run: `cd /data/College/Competitions/unsw_battlecode-sprint-checks && JOBS=6 bots/ourbot/run_tests.sh checks__`
Expected: build error, `checks.hpp: No such file or directory`.

- [ ] **Step 3: Write `bots/ourbot/checks.hpp`**

```cpp
// Check levels and presets for the end checks (spec docs/specs/2026-10-06-sprint-checks-41.md §3-4). Every enemy /
// friendly / room check names its level; the presets are the dragon's own levels. No safety.hpp include here
// (safety.hpp includes this file for the level enums).
#pragma once
#include "mapping.hpp"
#include "policy.hpp"
#include "pyutil.hpp"
#include <string>
#include <vector>

namespace checks {

// Each level includes the one before it (spec §3).
enum class Enemy { E0, E1, E2, E3, E4 };   // off, #26 length rule, all heads, + sonar reports, + portal-side tiles
enum class Friendly { F0, F1 };           // off, don't close an ally head's last open side
enum class Room { R0, R1, R2, R3 };       // off, fog passes, fog passes from QUEEN_FOG_TILES tiles, ROOM only

struct Spec {
    Enemy enemy = Enemy::E0;
    Friendly friendly = Friendly::F0;
    Room room = Room::R0;
    bool portal = false;   // the move's first step must not be one of portalprobe's avoid_dirs
    bool operator==(const Spec&) const = default;
};

Spec full(const policy::Policy& pol);      // &pol == &policy::QUEEN: E4 F0 R3; else E1 F1 R1. portal off
Spec fog_ok(const policy::Policy& pol);    // full(pol), but the queen's room is R2 (today's levels for both)
Spec no_room(const policy::Policy& pol);   // full(pol) with R0
Spec none();                               // E0 F0 R0
Spec with_portal(Spec s);                  // s with portal on

// fail bits: checks() sets the first four, movement::plan_turn adds pacing and no_step
inline constexpr unsigned FAIL_ENEMY = 1, FAIL_FRIENDLY = 2, FAIL_PORTAL = 4, FAIL_ROOM = 8;
inline constexpr unsigned FAIL_PACING = 16, FAIL_NO_STEP = 32;

// The room search's tile goal at level r: QUEEN_ROOM_TILES for R2 and R3, else ROOM_TILES (R0 counts as R1).
int room_tiles(Room r);
// The code a code-reading site sees at level r: R2 turns fog (UNCERTAIN_DEAD_END) into ROOM when count >=
// QUEEN_FOG_TILES, else DEAD_END (the queen's rule that safety used to force); every other level and code: unchanged.
int level_code(Room r, int code, int count);
// R0: true; R1: code != DEAD_END; R2: level_code(R2, code, count) == ROOM; R3: code == ROOM.
bool room_ok(Room r, int code, int count);
// "ok" for 0, else the failed checks joined by ',' in bit order: enemy, friendly, portal, room, pacing, no_step.
std::string fail_str(unsigned failed);

// DEBUG: RERANK lines from producers that have no Controller (routes, pearls). The turn functions print and clear
// it with flush_log() (same "LOG ..." format as explorer::flush_log).
inline std::vector<PyLogLine> log;
void flush_log();

}  // namespace checks
```

- [ ] **Step 4: Write `bots/ourbot/checks.cpp`**

```cpp
// checks module (spec docs/specs/2026-10-06-sprint-checks-41.md §3-4).
#include "checks.hpp"
#include "hyperparameters.hpp"
#include "safety.hpp"
#include <iostream>

namespace checks {

Spec full(const policy::Policy& pol)
{
    if (&pol == &policy::QUEEN) return Spec{Enemy::E4, Friendly::F0, Room::R3, false};
    return Spec{Enemy::E1, Friendly::F1, Room::R1, false};
}

Spec fog_ok(const policy::Policy& pol)
{
    Spec s = full(pol);
    if (s.room == Room::R3) s.room = Room::R2;
    return s;
}

Spec no_room(const policy::Policy& pol)
{
    Spec s = full(pol);
    s.room = Room::R0;
    return s;
}

Spec none() { return Spec{}; }

Spec with_portal(Spec s)
{
    s.portal = true;
    return s;
}

int room_tiles(Room r)
{
    return r == Room::R2 || r == Room::R3 ? hp::QUEEN_ROOM_TILES : hp::ROOM_TILES;
}

int level_code(Room r, int code, int count)
{
    if (r == Room::R2 && code == safety::UNCERTAIN_DEAD_END)
        return count >= hp::QUEEN_FOG_TILES ? safety::ROOM : safety::DEAD_END;
    return code;
}

bool room_ok(Room r, int code, int count)
{
    switch (r) {
        case Room::R0: return true;
        case Room::R1: return code != safety::DEAD_END;
        case Room::R2: return level_code(r, code, count) == safety::ROOM;
        case Room::R3: return code == safety::ROOM;
    }
    return false;
}

std::string fail_str(unsigned failed)
{
    if (failed == 0) return "ok";
    static const char* const NAMES[] = {"enemy", "friendly", "portal", "room", "pacing", "no_step"};
    std::string out;
    for (unsigned i = 0; i < 6; ++i)
        if (failed & (1u << i)) {
            if (!out.empty()) out += ',';
            out += NAMES[i];
        }
    return out;
}

void flush_log()
{
    for (const PyLogLine& line : log) {
        std::string out = "LOG";
        for (const PyLogItem& it : line) {
            out += ' ';
            out += std::holds_alternative<int>(it) ? std::to_string(std::get<int>(it)) : std::get<std::string>(it);
        }
        std::cout << out << '\n';
    }
    log.clear();
}

}  // namespace checks
```

- [ ] **Step 5: Clear the log between tests.** In `tests/pt_fake.hh`, add `#include "checks.hpp"` to the includes and
  `checks::log.clear();` inside `inline void reset()`, next to `explorer::reset();`.

- [ ] **Step 6: Run the tests.** Run `JOBS=6 bots/ourbot/run_tests.sh checks__`; expected: `7 tests, 0 failed checks`.
  Then run the full gate `JOBS=6 bots/ourbot/run_tests.sh`; expected: `1088 tests, 0 failed checks`.

- [ ] **Step 7: Commit**

```bash
git add bots/ourbot/checks.hpp bots/ourbot/checks.cpp bots/ourbot/tests/pt_checks.cp bots/ourbot/tests/pt_fake.hh
git commit -m "checks: check levels, presets and room rules (#41)

New module for spec 2026-10-06-sprint-checks-41 §3-4: Enemy E0-E4, Friendly F0-F1,
Room R0-R3, the full/fog_ok/no_room/none presets keyed on the queen global,
room_tiles, level_code (R2's fog rule), room_ok, fail_str and the RERANK log.
Nothing calls it yet.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: Enemy levels replace the four enemy `Policy` fields (no move changes)

**Files:**
- Modify: `bots/ourbot/safety.hpp`, `bots/ourbot/safety.cpp`, `bots/ourbot/policy.hpp`, `bots/ourbot/policy.cpp`
- Modify call sites:
  - `routes.cpp:43`, `pearls.cpp:33`, `explorer.cpp:170`, `movement.cpp:347`, `probable.cpp:51`;
  - `normal_turn.cpp:99`, `merge.cpp:68`, `fallback.cpp:60`;
  - `queen_turn.cpp:134`, `:147`, `:202`, `defense.cpp:35`, `:38`, `:40`, `:52`, `defendqueen.cpp:36`.
- Test: `bots/ourbot/tests/pt_checks.cp` (new tests). Update every test that calls `enemy_check`, `enemy_check_pre`,
  `enemy_reaches` or `reach_length`, or names the four fields: `pt_policy.cp`, `test_policy.cp`, `test_safety.cp`,
  `pt_queen_bubble.cp`, plus whatever `grep -l "enemy_check\|enemy_reaches\|reach_length" bots/ourbot/tests/*`
  lists.

**Interfaces:**
- Consumes: `checks::Enemy`, `checks::fog_ok`, `checks::full` (Task 1).
- Produces:
  - `bool safety::enemy_check(const mapping::Map&, int idx, int now, const std::vector<int>& body_tiles,
    checks::Enemy level, const std::vector<int>& ignore_heads = {})`
  - `std::vector<Reach> safety::enemy_reaches(const mapping::Map&, int now, const std::set<int>& blocked,
    checks::Enemy level, const std::vector<int>& ignore_heads = {})`
  - `bool safety::enemy_check_pre(const mapping::Map&, int idx, int now, const std::vector<int>& body_tiles,
    const std::vector<Reach>& reaches, checks::Enemy level, bool reported = true)`
  - `std::optional<int> safety::reach_length(const mapping::Map&, int h, checks::Enemy level)`
  - `Policy` without `fear_all_enemy_heads`, `unsure_enemy_extra`, `avoid_reported_enemies`, `avoid_portal_tiles`
    (12 fields).

- [ ] **Step 1: Write the failing level tests** (append to `tests/pt_checks.cp`)

```cpp
namespace {
constexpr int NOW = 7;
// 16x16, every edge open and seen at NOW, nothing spawning; we are team 0
mapping::Map open16()
{
    mapping::Map m = see_all(blank(16, 16, NOW));
    m.my_team = 0;
    safety::clear_cache();
    enemy_length::enemies.table.clear();
    return m;
}
// an enemy head (team 1, id) on tile h, seen this round, its length known and sure
void enemy_head(mapping::Map& m, int h, int id, int length)
{
    m.occ[static_cast<std::size_t>(h)] = static_cast<int>(mapping::pack_occ(1, 1, 0, id));
    m.enemy_view.push_back(h);
    enemy_length::enemies.table.set(id, {NOW, true, length});
}
}  // namespace

PT_TEST(checks__enemy_levels_e0_e1_e2)
{
    mapping::Map m = open16();
    const int idx = m.idx(5, 5);
    enemy_head(m, m.idx(6, 5), 9, 3);                 // next to idx (east), length 3
    const std::vector<int> body = {m.idx(5, 8), m.idx(5, 7), m.idx(5, 6)};
    m.my_length = 4;                                  // #26: we are longer: E1 flags
    CHECK(!safety::enemy_check(m, idx, NOW, body, Enemy::E0));
    CHECK(safety::enemy_check(m, idx, NOW, body, Enemy::E1));
    safety::clear_cache();
    m.my_length = 3;                                  // a tie: E1 doesn't flag, E2 (all heads) does
    CHECK(!safety::enemy_check(m, idx, NOW, body, Enemy::E1));
    CHECK(safety::enemy_check(m, idx, NOW, body, Enemy::E2));
}

PT_TEST(checks__enemy_cache_does_not_mix_levels)
{
    mapping::Map m = open16();
    const int idx = m.idx(5, 5);
    enemy_head(m, m.idx(6, 5), 9, 3);
    const std::vector<int> body = {m.idx(5, 8), m.idx(5, 7), m.idx(5, 6)};
    m.my_length = 3;                                  // same idx, body and turn: E1 false, E4 true
    CHECK(!safety::enemy_check(m, idx, NOW, body, Enemy::E1));
    CHECK(safety::enemy_check(m, idx, NOW, body, Enemy::E4));
    CHECK(!safety::enemy_check(m, idx, NOW, body, Enemy::E1));
}

PT_TEST(checks__enemy_e3_adds_sonar_reports_e4_adds_portal_sides)
{
    mapping::Map m = open16();
    const int idx = m.idx(5, 5);
    const std::vector<int> body = {m.idx(5, 8), m.idx(5, 7), m.idx(5, 6)};
    m.my_length = 3;
    intel::board.reported = {m.idx(7, 5)};            // a reported enemy two tiles east: it can see and reach idx
    CHECK(!safety::enemy_check(m, idx, NOW, body, Enemy::E2));
    CHECK(safety::enemy_check(m, idx, NOW, body, Enemy::E3));
    intel::board.reported.clear();
    safety::clear_cache();
    const int side = m.idx(10, 10);
    m.set_edge(side, N, 3, 4);                        // a portal edge on side's north: a portal-side tile
    CHECK(!safety::enemy_check(m, side, NOW, body, Enemy::E3));
    CHECK(safety::enemy_check(m, side, NOW, body, Enemy::E4));
}

PT_TEST(checks__reach_length_by_level)
{
    mapping::Map m = open16();
    const int h = m.idx(3, 3);
    m.occ[static_cast<std::size_t>(h)] = static_cast<int>(mapping::pack_occ(1, 1, 0, 12));   // not in the table
    CHECK(!safety::reach_length(m, h, Enemy::E1).has_value());
    CHECK_EQ(safety::reach_length(m, h, Enemy::E2).value(), 4 * hp::SPRINT_ATTACK_MAX_STEPS);
    enemy_length::enemies.table.set(12, {NOW, false, 5});                                     // unsure, 5
    CHECK_EQ(safety::reach_length(m, h, Enemy::E1).value(), 5);
    CHECK_EQ(safety::reach_length(m, h, Enemy::E2).value(), 5 + hp::QUEEN_UNSURE_EXTRA);
}
```

`pt_checks.cp` also needs `#include "enemy_length.hpp"`, `#include "intel.hpp"`, `#include "mapping.hpp"`.

- [ ] **Step 2: Run the tests to make sure they fail.** Run `JOBS=6 bots/ourbot/run_tests.sh checks__`; expected: a
  compile error (no `enemy_check` overload takes `checks::Enemy`).

- [ ] **Step 3: Change `safety`.** In `safety.hpp`, add `#include "checks.hpp"` and change the four declarations to the
  signatures under Produces. In `safety.cpp`:

```cpp
// reach_length (was pol.fear_all_enemy_heads / pol.unsure_enemy_extra): E2+ fears every head
std::optional<int> reach_length(const mapping::Map& m, int h, checks::Enemy level)
{
    const auto& table = enemy_length::enemies.table;
    const int id = m.occ[static_cast<std::size_t>(h)] >> 5;
    const bool fear_all = level >= checks::Enemy::E2;
    if (!table.contains(id)) {
        if (fear_all) return 4 * hp::SPRINT_ATTACK_MAX_STEPS;
        return std::nullopt;
    }
    const auto& rec = table.get(id);                             // (last_seen, sure, est_length_min)
    int length = std::get<2>(rec);
    if (!std::get<1>(rec) && fear_all) length += hp::QUEEN_UNSURE_EXTRA;
    return length;
}
```

In `enemy_check` and `enemy_check_pre`, and in `enemy_reaches` (which passes `level` to `reach_length`):

| Old | New |
|---|---|
| `if (idx < 0) return false;` | `if (idx < 0 \|\| level == checks::Enemy::E0) return false;` |
| `pol.avoid_reported_enemies` | `level >= checks::Enemy::E3` |
| `pol.avoid_portal_tiles` | `level >= checks::Enemy::E4` |
| `pol.fear_all_enemy_heads` | `level >= checks::Enemy::E2` |
| `reach_length(m, h, pol)` | `reach_length(m, h, level)` |
| `EnemyKey{idx, body_tiles, pol.name, ...}` | `EnemyKey{idx, body_tiles, static_cast<int>(level), ...}` |

In `EnemyKey`, replace `std::string name; // pol.name` with `int level = 0; // checks::Enemy`, and hash `k.level` in
place of `k.name`.

`enemy_reaches` keeps returning reaches for E0 too (it has no early exit today).

- [ ] **Step 4: Remove the four fields from `Policy`.**
  - `policy.hpp`: delete `fear_all_enemy_heads`, `unsure_enemy_extra`, `avoid_reported_enemies`, `avoid_portal_tiles`
    from the struct.
  - `policy.cpp`:
    - set `N_FIELDS` to 12;
    - remove the four names from `FIELD_NAMES`;
    - renumber `field_ref`'s cases in the remaining order: `name`, `may_split`, `may_trade`, `room_tiles`,
      `unseen_counts_as_room`, `allow_unknown_no_path`, `fog_room_tiles`, `cross_unknown_portals`, `sprint_radius`,
      `cross_portals`, `avoid_boxing_allies`, `explore_ally_penalty`;
    - drop the four fields from `operator==` and `hash()`.
  - New initialisers:

```cpp
const Policy NORMAL{"NORMAL", true, true, hp::ROOM_TILES, true, true, 0, true,
                    unswbc::Constants::VISION_RADIUS, true, true, hp::EXPLORE_ALLY_PENALTY};
const Policy QUEEN{"QUEEN", true, false, hp::QUEEN_ROOM_TILES, false, false, hp::QUEEN_FOG_TILES, false,
                   hp::QUEEN_SPRINT_RADIUS, false, false, 0};
```

  The aggregate order is the struct order; check the queen's `avoid_boxing_allies` stays `false` and NORMAL's
  `true`.

- [ ] **Step 5: Update the call sites, each to the level that dragon uses today.**

| Site | New level argument |
|---|---|
| `routes.cpp:43` `candidates` | `::checks::fog_ok(pol).enemy` |
| `pearls.cpp:33` `first_step_avoid` | `checks::fog_ok(pol).enemy` |
| `explorer.cpp:170` `_refusal` | `checks::fog_ok(pol).enemy` |
| `movement.cpp:347` `_end_ok` | `checks::fog_ok(pol).enemy` (keeps `ignore_heads`) |
| `fallback.cpp:60` `_decide` | `checks::fog_ok(pol).enemy` |
| `probable.cpp:51` `greedy` | `checks::Enemy::E1` |
| `normal_turn.cpp:99` `_portal_yield` | `checks::Enemy::E1` |
| `merge.cpp:68` `walk_dir` | `checks::Enemy::E1` |
| `queen_turn.cpp:134` `_split_safe` | `checks::Enemy::E4` |
| `queen_turn.cpp:147` `_idle` | `checks::Enemy::E4` |
| `queen_turn.cpp:202` `_least_risky` | `checks::Enemy::E4` |
| `defense.cpp:35` `enemy_reaches` | `checks::Enemy::E4` |
| `defense.cpp:38` `enemy_check_pre(..., reaches, ..., false)` | `checks::Enemy::E4` |
| `defense.cpp:40` `if (POL.avoid_reported_enemies)` | `if (checks::Enemy::E4 >= checks::Enemy::E3)`, i.e. always: keep the block, drop the condition, comment `// E4: sonar reports count (spec §8 N1)` |
| `defense.cpp:52` `if (POL.avoid_portal_tiles)` | the same: keep the block, drop the condition, comment `// E4: portal-side tiles count (spec §8 N1)` |
| `defendqueen.cpp:36` `reach_length(m, h, policy::QUEEN)` | `safety::reach_length(m, h, checks::Enemy::E2)` |

  Then `grep -n "fear_all_enemy_heads\|unsure_enemy_extra\|avoid_reported_enemies\|avoid_portal_tiles"
  bots/ourbot/*.cpp bots/ourbot/*.hpp` must print nothing.

- [ ] **Step 6: Update the existing tests (syntax only).**
  - **Calls:** every `enemy_check(..., NORMAL...)` becomes `..., checks::Enemy::E1...`, and every `QUEEN` one
    becomes `checks::Enemy::E4`. The same goes for `enemy_check_pre`, `enemy_reaches` and `reach_length`.
  - **Policy copies:** a test that built a tweaked policy (e.g. `pt_queen_bubble.cp:145`
    `QUEEN._replace({{"avoid_portal_tiles", false}})`) passes the matching level instead: here
    `checks::Enemy::E3`. If that test passed the copy to a whole turn or producer (not to `enemy_check`), call the
    level-taking function the test is really about, keeping its intent, and add `// #41: levels replace the policy
    field`.
  - **Policy tests:** `pt_policy.cp` / `test_policy.cp` get the new 12-field order, `init` arity, `repr` and
    `_replace` names.

- [ ] **Step 7: Run the gate.** Run `JOBS=6 bots/ourbot/run_tests.sh`; expected: `1092 tests, 0 failed checks`
  (1088 + 4 new).

- [ ] **Step 8: Commit**

```bash
git add -A bots/ourbot
git commit -m "safety: enemy levels E0-E4 replace the four enemy policy fields (#41)

enemy_check, enemy_check_pre, enemy_reaches and reach_length take checks::Enemy
(spec 2026-10-06-sprint-checks-41 §3, §9). Each call site passes the level its
dragon uses today (NORMAL E1, QUEEN E4, defendqueen E2), so no move changes. The
enemy cache keys on the level instead of the policy name.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: Friendly levels replace `avoid_boxing_allies` (no move changes)

**Files:**
- Modify: `safety.hpp`, `safety.cpp`, `policy.hpp`, `policy.cpp`
- Modify call sites:
  - `routes.cpp:44`, `pearls.cpp:34`, `explorer.cpp:171`, `movement.cpp:349`, `probable.cpp:51`;
  - `normal_turn.cpp:100`, `fallback.cpp:38` and `:43`.
- Test: `tests/pt_checks.cp` (new tests). Update the existing tests that call `friendly_check` or name
  `avoid_boxing_allies`: `test_safety.cp`, `pt_friendly_check.cp`, `pt_policy.cp`, `test_policy.cp`, and any other
  file `grep` finds.

**Interfaces:**
- Produces: `bool safety::friendly_check(const mapping::Map&, int idx, int now, const std::vector<int>& body_tiles,
  checks::Friendly level)`. `Policy` has 11 fields.

- [ ] **Step 1: Write the failing test** (append to `tests/pt_checks.cp`)

```cpp
PT_TEST(checks__friendly_levels)
{
    mapping::Map m = open16();
    const int H = m.idx(5, 5);
    m.occ[static_cast<std::size_t>(H)] = static_cast<int>(mapping::pack_occ(0, 1, 0, 7));   // an ally head
    for (int d = 0; d < 3; ++d) m.set_edge(H, d, 2, -1);       // kelp N, E, S: west is its last free side
    m.ally_heads = {H};
    const std::vector<int> body = {m.idx(2, 5), m.idx(3, 5)};
    CHECK(!safety::friendly_check(m, m.idx(4, 5), NOW, body, Friendly::F0));
    CHECK(safety::friendly_check(m, m.idx(4, 5), NOW, body, Friendly::F1));
    hp::FRIENDLY_CHECK = false;                                 // the master switch still wins
    safety::clear_cache();
    CHECK(!safety::friendly_check(m, m.idx(4, 5), NOW, body, Friendly::F1));
}
```

- [ ] **Step 2: Run it to see it fail.** Run `JOBS=6 bots/ourbot/run_tests.sh checks__friendly`; expected: a compile
  error.

- [ ] **Step 3: Change `friendly_check`.** In `safety.cpp`, its first line becomes
  `if (level == checks::Friendly::F0 || !hp::FRIENDLY_CHECK || idx < 0 || m.ally_heads.empty()) return false;`.
  Update the declaration in `safety.hpp`.

- [ ] **Step 4: Remove `avoid_boxing_allies` from `Policy`.** Do it in the struct, `N_FIELDS` (11), `FIELD_NAMES`,
  `field_ref`, `==`, `hash` and both initialisers:

```cpp
const Policy NORMAL{"NORMAL", true, true, hp::ROOM_TILES, true, true, 0, true,
                    unswbc::Constants::VISION_RADIUS, true, hp::EXPLORE_ALLY_PENALTY};
const Policy QUEEN{"QUEEN", true, false, hp::QUEEN_ROOM_TILES, false, false, hp::QUEEN_FOG_TILES, false,
                   hp::QUEEN_SPRINT_RADIUS, false, 0};
```

- [ ] **Step 5: Update the call sites.**

| Site | New argument / code |
|---|---|
| `routes.cpp:44` `candidates` | `(friendly && safety::friendly_check(m, n, now, body_tiles, ::checks::fog_ok(pol).friendly))` |
| `pearls.cpp:34` | `checks::fog_ok(pol).friendly` |
| `explorer.cpp:171` | `checks::fog_ok(pol).friendly` |
| `movement.cpp:349` `_end_ok` | `friendly && safety::friendly_check(m, end, now, before, checks::fog_ok(pol).friendly)` |
| `probable.cpp:51` | `checks::Friendly::F1` |
| `normal_turn.cpp:100` | `checks::Friendly::F1` |
| `fallback.cpp:38` `if (pol.avoid_boxing_allies)` | `if (checks::fog_ok(pol).friendly == checks::Friendly::F1)` |
| `fallback.cpp:43` | `checks::fog_ok(pol).friendly` |

  Then grep for `avoid_boxing_allies` in `bots/ourbot/*.cpp` / `*.hpp`; it must find nothing.

- [ ] **Step 6: Update the existing tests (syntax only).**
  - `friendly_check(..., NORMAL)` becomes `checks::Friendly::F1`; `friendly_check(..., QUEEN)` becomes
    `checks::Friendly::F0`.
  - The policy tests get the 11-field order.

- [ ] **Step 7: Run the gate.** Run `JOBS=6 bots/ourbot/run_tests.sh`; expected: `1093 tests, 0 failed checks`.

- [ ] **Step 8: Commit** with message `safety: friendly levels F0-F1 replace avoid_boxing_allies (#41)`. Write a body
  in Task 2's style, ending with the Co-Authored-By line.

---

### Task 4: Room levels replace the four room fields; `safety` returns raw codes (no move changes)

**Files:**
- Modify: `safety.hpp`, `safety.cpp`, `policy.hpp`, `policy.cpp`
- Modify call sites:
  - `routes.cpp:257`, `:265`, `pearls.cpp:64`, `:75`, `:110`, `explorer.cpp:173`, `movement.cpp:351`;
  - `probable.cpp:52`, `fallback.cpp:17`, `merge.cpp:75`, `normal_turn.cpp:214`, `:237`;
  - `queen_turn.cpp:148`, `:200`, `splitting.cpp:29`, `defense.cpp:211`.
- Test: `tests/pt_checks.cp`. Update every test that calls `safe_check`, `_safety`, `_raw`, `trap_class`,
  `escape_check` or `split_trapped`, or that names `room_tiles`, `unseen_counts_as_room`, `allow_unknown_no_path` or
  `fog_room_tiles`:
  - `pt_safety.cp`, `test_safety.cp`, `pt_explore.cp`, `pt_fallback.cp`;
  - `pt_defense.cp`, `test_defense.cp`, `pt_queen_bubble.cp`, `pt_queen_survival.cp`;
  - `pt_policy.cp`, `test_policy.cp`, and whatever else `grep` lists.

**Interfaces:**
- Produces (all codes raw; nothing rewrites fog any more):
  - `std::tuple<int,int> safety::_safety(const Map&, const std::vector<int>& body, const std::vector<int>& path,
    int now, bool eat, checks::Room level, const policy::Policy& pol)`
  - `int safety::safe_check(const Map&, body, path, int now, bool eat, checks::Room level, const policy::Policy&
    pol)`
  - `std::tuple<int,int> safety::_raw(const Map&, const std::vector<int>& final, int now, checks::Room level,
    const policy::Policy& pol)`
  - `std::tuple<int,int> safety::trap_class(const Map&, body, int now, checks::Room level, const policy::Policy&
    pol)`
  - `bool safety::escape_check(const Map&, final, int now, checks::Room level, const policy::Policy& pol)`
  - `bool safety::split_trapped(const Map&, tiles, int k, int now, checks::Room level, const policy::Policy& pol)`
  - `pol` is only read for `pol.cross_portals`.
  - `Policy` is down to its 7 fields: `name`, `may_split`, `may_trade`, `cross_unknown_portals`, `sprint_radius`,
    `cross_portals`, `explore_ally_penalty`.

- [ ] **Step 1: Write the failing tests** (append to `tests/pt_checks.cp`)

```cpp
PT_TEST(checks__safety_returns_raw_fog_for_every_level)
{
    // a 3-tile seen corridor, then edges never seen: fewer tiles than any goal, unseen skipped -> fog
    mapping::Map m = blank(16, 16, NOW);          // nothing seen: edges 0
    for (int x = 2; x <= 5; ++x) m.set_edge(m.idx(x, 5), E, 1, -1);
    const std::vector<int> body = {m.idx(2, 5), m.idx(3, 5)};
    safety::clear_cache();
    for (Room r : {Room::R1, Room::R2, Room::R3})
        CHECK_EQ(safety::safe_check(m, body, {m.idx(4, 5)}, NOW, false, r, policy::QUEEN),
                 safety::UNCERTAIN_DEAD_END);
}

PT_TEST(checks__room_tile_goal_follows_the_level)
{
    mapping::Map m = see_all(blank(10, 10, NOW));   // 100 open tiles, every edge seen
    const std::vector<int> body = {m.idx(2, 5), m.idx(3, 5)};
    hp::ROOM_TILES = 1000;                          // R1's goal can't be met: DEAD_END
    hp::QUEEN_ROOM_TILES = 20;                      // R2 / R3's can: ROOM
    hp::TRAIL_GAP = 1000;                           // no trail back round our own body counts as room
    safety::clear_cache();
    CHECK_EQ(safety::safe_check(m, body, {m.idx(4, 5)}, NOW, false, Room::R1, policy::NORMAL), safety::DEAD_END);
    CHECK_EQ(safety::safe_check(m, body, {m.idx(4, 5)}, NOW, false, Room::R3, policy::NORMAL), safety::ROOM);
}
```

- [ ] **Step 2: Run them to see them fail.** Run `JOBS=6 bots/ourbot/run_tests.sh checks__`; expected: compile
  errors.

- [ ] **Step 3: Change `safety.cpp`.**
  - `_safety`: drop the fog rewrite (safety.cpp:108-109) and pass the level on:

```cpp
std::tuple<int, int> _safety(const mapping::Map& m, const std::vector<int>& body_tiles,
                             const std::vector<int>& path_tiles, int now, bool eat, checks::Room level,
                             const policy::Policy& pol)
{
    if (body_tiles.empty()) return {DEAD_END, 0};
    return _raw(m, final_body(body_tiles, path_tiles, eat), now, level, pol);   // raw: the level's pass rule is the caller's
}
```

  - `_raw` uses `const int room = checks::room_tiles(level);` in place of `pol.room_tiles`, for `key.room_tiles` and
    the `_room_search` call.
  - `trap_class` and `safe_check` pass `level` through.
  - `escape_check`: `key.room_tiles = checks::room_tiles(level);`,
    `key.unseen_counts_as_room = level == checks::Room::R1;`, and the result line becomes
    `res = code == ROOM || (level == checks::Room::R1 && code == UNCERTAIN_DEAD_END && count >= hp::ESCAPE_FOG_TILES);`.
  - `split_trapped`: `checks::room_tiles(level)` in place of `pol.room_tiles`.
  - In `safety.hpp`, update the comments on the cache key (`room_tiles` is now the level's goal) and on `_safety`
    (raw codes).

- [ ] **Step 4: Remove the four room fields from `Policy`.** That leaves 7 fields. New initialisers:

```cpp
const Policy NORMAL{"NORMAL", true, true, true, unswbc::Constants::VISION_RADIUS, true, hp::EXPLORE_ALLY_PENALTY};
const Policy QUEEN{"QUEEN", true, false, false, hp::QUEEN_SPRINT_RADIUS, false, 0};
```

  `N_FIELDS = 7`. Order: `name`, `may_split`, `may_trade`, `cross_unknown_portals`, `sprint_radius`, `cross_portals`,
  `explore_ally_penalty`. Update the comment on top of `policy.cpp`.

- [ ] **Step 5: Update the call sites so every move stays the same.** Where a site reads codes, the queen's sites
  apply R2 through `checks::level_code`. That is exactly the rewrite `_safety` used to force.

| Site | New code |
|---|---|
| `routes.cpp:257` `plan` | `const ::checks::Room rl = ::checks::fog_ok(pol).room; const auto [raw, cnt] = safety::_safety(m, final, {}, now, false, rl, pol); const int code = ::checks::level_code(rl, raw, cnt);` |
| `routes.cpp:265` | `safety::escape_check(m, final, now, ::checks::fog_ok(pol).room, pol)` |
| `pearls.cpp:64` | `(code, cnt) = _safety(m, body_after(...), {}, now, false, rl, pol); code = level_code(rl, code, cnt)` with `rl = checks::fog_ok(pol).room` |
| `pearls.cpp:75` | the same pattern, then `== safety::ROOM` |
| `pearls.cpp:110` | the same pattern on `(body_tiles, {step}, now, pearl[step] != 0)`, then `!= safety::DEAD_END` |
| `explorer.cpp:173` | the same pattern, then `== safety::DEAD_END` |
| `movement.cpp:351` `_end_ok` | `room_check && level_code(rl, _safety(m, final, {}, now, false, rl, pol)) == DEAD_END` with `rl = checks::fog_ok(pol).room` |
| `probable.cpp:52` | `safety::safe_check(..., checks::Room::R1, POL) == safety::DEAD_END` |
| `fallback.cpp:17` `_pick` | `const checks::Room rl = checks::fog_ok(pol).room; auto [code, room] = safety::_safety(m, body_tiles, {nxt}, now, py_at(m.pearl, nxt) != 0, rl, pol); code = checks::level_code(rl, code, room);` |
| `merge.cpp:75` | `safety::safe_check(..., checks::Room::R1, pol) == safety::DEAD_END` |
| `normal_turn.cpp:214` `_in_pocket` | `safety::safe_check(m, tiles, {}, now, false, checks::Room::R1, POL) == safety::ROOM` |
| `normal_turn.cpp:237` | `safety::split_trapped(m, tiles, child, now, checks::fog_ok(POL).room, POL)` |
| `splitting.cpp:29` | `safety::split_trapped(m, tiles, k, now, checks::fog_ok(pol).room, pol)` |
| `queen_turn.cpp:148` `_idle` | `const auto [code, cnt] = safety::_safety(m, tiles, {n}, now, py_at(pearl, n) != 0, checks::Room::R2, POL); if (!checks::room_ok(checks::Room::R2, code, cnt)) continue;` |
| `queen_turn.cpp:200` `_least_risky` | `safety::_safety(m, tiles, {nxt}, now, py_at(pearl, nxt) != 0, checks::Room::R1, policy::NORMAL)`. Keep `policy::NORMAL` as the pol: today it sets the room search's `cross_portals` to true, and that must not change. Comment: `// #34: NORMAL's room rule and portal crossing, on purpose` |
| `defense.cpp:211` | `safety::trap_class(m, std::get<2>(end), now, checks::Room::R3, POL)` (raw codes as today; R3 only gives `QUEEN_ROOM_TILES`) |

  Then `grep -n "room_tiles\|unseen_counts_as_room\|allow_unknown_no_path\|fog_room_tiles" bots/ourbot/*.cpp
  bots/ourbot/*.hpp` must list only `checks.cpp`'s `room_tiles` function and the `SafetyKey` field.

- [ ] **Step 6: Update the existing tests.**
  - **Syntax:** every `safe_check` / `_safety` / `_raw` / `trap_class` / `escape_check` / `split_trapped` call gains
    its level: `checks::Room::R1` with `NORMAL`, `checks::Room::R2` with `QUEEN`.
  - **Tests that relied on the queen's rewrite:** if a test asserts on the code of a `QUEEN` call and the old rewrite
    changed it (fog → ROOM / DEAD_END), assert on `checks::level_code(checks::Room::R2, code, count)` (use `_safety`
    to get the count).
  - **Policy tweaks become hp tweaks:**
    - `NORMAL._replace({{"room_tiles", X}})` becomes `hp::ROOM_TILES = X;` (`PT_TEST` resets `hp`), with the call at
      `checks::Room::R1`;
    - a `QUEEN` `room_tiles` read becomes `hp::QUEEN_ROOM_TILES`;
    - `pt_queen_bubble.cp:250` `NORMAL._replace({{"room_tiles", QUEEN.room_tiles}})` becomes level
      `checks::Room::R2` or `R3` with `NORMAL` (same tile goal, NORMAL's portal crossing).
  - **`pt_explore.cp`'s `no_room()` helper** (lines 83-94):
    - Replace its body with `hp::ROOM_TILES = 1000; hp::TRAIL_GAP = 1000; return policy::NORMAL;` and keep the return
      type `const policy::Policy&`.
    - Tests that use it with fog nearby expected fog to count as a dead end. Under R1, fog passes. For each such
      test, read its comment and keep its intent: either make the relevant edges seen (`see_all`, or set the edge
      codes), so the room search gives `DEAD_END` and not fog, or assert the fog outcome R1 now gives. Add
      `// #41: R1 lets fog pass; the board is fully seen so the step is a sure dead end` (or similar).
    - `explore__test_unknown_no_path_is_accepted` keeps its meaning: R1 accepts fog.
  - **Cache-key tests** (`pt_queen_survival.cp:117`, `pt_defense.cp:72`, `test_defense.cp:32`) build a `SafetyKey`
    with `key.room_tiles = defense::POL.room_tiles;`. Make that `key.room_tiles = checks::room_tiles(checks::Room::R3);`.
  - **Policy tests:** 7-field order.

- [ ] **Step 7: Check that no production code copies a `Policy`.** Run
  `grep -n "policy::Policy [a-z_]* = \|Policy p = \|_replace(" bots/ourbot/*.cpp bots/ourbot/*.hpp`. It may only
  list `policy.cpp` itself. A production copy would get NORMAL levels from the presets (Review Focus 2).

- [ ] **Step 8: Run the gate.** Run `JOBS=6 bots/ourbot/run_tests.sh`; expected: `1095 tests, 0 failed checks`.

- [ ] **Step 9: Commit** with message
  `safety: room levels R0-R3 replace the four room policy fields, raw codes (#41)`. The body says the queen's sites
  apply R2 through `checks::level_code` and that no move changes.

---

### Task 5: `checks()`, the same-seed move check, and the level-1 review

**Files:**
- Modify: `checks.hpp`, `checks.cpp`, `tests/pt_checks.cp`
- Create: `lab/sprint41/samemoves.py`

**Interfaces:**
- Produces:

```cpp
struct Result {
    unsigned failed = 0;   // FAIL_* bit of every check that failed
    int room_code = -1;    // raw room code when spec.room != R0, else -1
    int room_count = 0;    // tiles the room search reached (with room_code)
    bool ok() const { return failed == 0; }
};
Result checks(const mapping::Map& m, const Spec& spec, int end, const std::vector<int>& before,
              const std::vector<int>& after, int first_dir, int now, const policy::Policy& pol);
Result checks(const mapping::Map& m, const Spec& spec, const std::vector<int>& body, int head, int d, int now,
              const policy::Policy& pol);
```

- [ ] **Step 1: Write the failing tests** (append to `tests/pt_checks.cp`)

```cpp
PT_TEST(checks__checks_evaluates_every_requested_check)
{
    mapping::Map m = open16();
    hp::ROOM_TILES = 1000;                            // R1 fails on this fully seen 16x16 board
    hp::TRAIL_GAP = 1000;
    const int head = m.idx(5, 6);
    const std::vector<int> body = {m.idx(5, 8), m.idx(5, 7), head};
    enemy_head(m, m.idx(5, 4), 9, 1);                 // a length-1 head next to (5, 5), the step's end
    m.my_length = 3;
    const Spec all{Enemy::E1, Friendly::F1, Room::R1, false};
    const checks::Result r = checks::checks(m, all, body, head, N, NOW, policy::NORMAL);
    CHECK_EQ(r.failed, checks::FAIL_ENEMY | checks::FAIL_ROOM);   // the room check ran after the enemy failure
    CHECK_EQ(r.room_code, safety::DEAD_END);
    CHECK(r.room_count > 0);
}

PT_TEST(checks__checks_portal_only_on_a_first_step_and_room_off_gives_minus_one)
{
    mapping::Map m = open16();
    const int head = m.idx(5, 6);
    const std::vector<int> body = {m.idx(5, 8), m.idx(5, 7), head};
    portalprobe::probe.avoid_dirs = {N};
    const Spec portal_only = checks::with_portal(checks::none());
    CHECK_EQ(checks::checks(m, portal_only, body, head, N, NOW, policy::NORMAL).failed, checks::FAIL_PORTAL);
    const std::vector<int> after = safety::final_body(body, {m.idx(5, 5)}, false);
    CHECK_EQ(checks::checks(m, portal_only, m.idx(5, 5), body, after, -1, NOW, policy::NORMAL).failed, 0u);
    CHECK_EQ(checks::checks(m, portal_only, body, head, N, NOW, policy::NORMAL).room_code, -1);
}

PT_TEST(checks__checks_negative_end_fails_room_only)
{
    mapping::Map m = open16();
    const int head = m.idx(5, 6);
    m.set_edge(head, N, 2, -1);                       // kelp north: nbr -1
    const std::vector<int> body = {m.idx(5, 8), m.idx(5, 7), head};
    const Spec s{Enemy::E4, Friendly::F1, Room::R1, false};
    CHECK_EQ(checks::checks(m, s, body, head, N, NOW, policy::NORMAL).failed, checks::FAIL_ROOM);
}

PT_TEST(checks__one_step_overload_grows_on_a_pearl)
{
    mapping::Map m = open16();
    const int head = m.idx(5, 6);
    const std::vector<int> body = {m.idx(5, 8), m.idx(5, 7), head};
    m.pearl[static_cast<std::size_t>(m.idx(5, 5))] = 1;
    // the one-step state is final_body(body, {end}, eat = pearl on end): the tail stays
    const auto [code, count] = safety::_safety(m, body, {m.idx(5, 5)}, NOW, true, Room::R1, policy::NORMAL);
    const checks::Result r = checks::checks(m, Spec{Enemy::E0, Friendly::F0, Room::R1, false}, body, head, N, NOW,
                                            policy::NORMAL);
    CHECK_EQ(r.room_code, code);
    CHECK_EQ(r.room_count, count);
}
```

  Add `#include "portalprobe.hpp"` to `pt_checks.cp`.

- [ ] **Step 2: Run them to see them fail.** Run `JOBS=6 bots/ourbot/run_tests.sh checks__checks`; expected: a
  compile error.

- [ ] **Step 3: Implement** (`checks.hpp` declarations as above; `checks.cpp`)

```cpp
Result checks(const mapping::Map& m, const Spec& spec, int end, const std::vector<int>& before,
              const std::vector<int>& after, int first_dir, int now, const policy::Policy& pol)
{
    Result r;   // every requested check runs, none skipped after a failure (spec §4)
    if (safety::enemy_check(m, end, now, before, spec.enemy)) r.failed |= FAIL_ENEMY;
    if (safety::friendly_check(m, end, now, before, spec.friendly)) r.failed |= FAIL_FRIENDLY;
    if (spec.portal && first_dir >= 0 && safety::portal_check(first_dir)) r.failed |= FAIL_PORTAL;
    if (spec.room != Room::R0) {
        const auto [code, count] = safety::_safety(m, after, {}, now, false, spec.room, pol);
        r.room_code = code;
        r.room_count = count;
        if (!room_ok(spec.room, code, count)) r.failed |= FAIL_ROOM;
    }
    return r;
}

Result checks(const mapping::Map& m, const Spec& spec, const std::vector<int>& body, int head, int d, int now,
              const policy::Policy& pol)
{
    const int end = py_at(m.nbr, head * 4 + d);
    const bool eat = end >= 0 && m.pearl[static_cast<std::size_t>(end)] != 0;   // #45: a pearl keeps the tail
    const std::vector<int> after = safety::final_body(body, {end}, eat);       // a negative end: room says DEAD_END
    return checks(m, spec, end, body, after, d, now, pol);
}
```

- [ ] **Step 4: Run the gate.** Run `JOBS=6 bots/ourbot/run_tests.sh`; expected: `1099 tests, 0 failed checks`.

- [ ] **Step 5: Write `lab/sprint41/samemoves.py`**

```python
"""Same-seed move check for #41 (plan 2026-10-06-sprint-checks-41 Task 5).

usage: env -u PYTHONPATH .venv/bin/python lab/sprint41/samemoves.py <bot A dir> <bot B dir> <out dir> <map>...
Plays A vs A and B vs B with --seed 1 on every map, one game at a time, and compares every dragon_action.
Prints one line per map: SAME <n actions>, or DIFF with the first (round, dragon) whose action differs.
"""
import gzip, os, shutil, subprocess, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
from tools.replayview.decode import decode

U = shutil.which("unswbc")
ENV = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "FORCE_COLOR", "CLICOLOR_FORCE")}

def actions(bot, mp, out):
    subprocess.run([U, "run", mp, bot, bot, "--seed", "1", "-o", out], env=ENV, cwd=ROOT,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3600, check=True)
    data = open(out, "rb").read()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    m = decode(data)
    return [(r.round, e.id, repr(e.action)) for r in m.rounds for e in r.events if e.type == "dragon_action"]

a_bot, b_bot, out_dir = (os.path.abspath(p) for p in sys.argv[1:4])
os.makedirs(out_dir, exist_ok=True)
for mp in sys.argv[4:]:
    stem = os.path.splitext(os.path.basename(mp))[0]
    a = actions(a_bot, mp, os.path.join(out_dir, stem + "_a.replay"))
    b = actions(b_bot, mp, os.path.join(out_dir, stem + "_b.replay"))
    if a == b:
        print(stem, "SAME", len(a), flush=True)
        continue
    i = next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    print(stem, "DIFF at", a[i] if i < len(a) else None, "vs", b[i] if i < len(b) else None, flush=True)
```

- [ ] **Step 6: Run the same-seed check against the branch's base commit.**

```bash
cd /data/College/Competitions/unsw_battlecode-sprint-checks
S=/tmp/claude-1000/-data-College-Competitions-unsw-battlecode/c3805b0c-dd12-4e21-a30b-d70837fa888c/scratchpad
rm -rf $S/base && mkdir -p $S/base && git archive e453691 bots/ourbot | tar -x -C $S/base
env -u PYTHONPATH /data/College/Competitions/unsw_battlecode/.venv/bin/python lab/sprint41/samemoves.py \
  $S/base/bots/ourbot bots/ourbot $S/samemoves \
  arena/ladder/default.map arena/ladder/devil.map arena/ladder/portals.map arena/ladder/trauma.map \
  arena/ladder/schooltime.map
```

  Expected: five lines, each `<map> SAME <n>`. A `DIFF` means Tasks 2-5 changed a move. Find the call site whose level
  doesn't match today's, fix it, re-run the gate and this check, then commit.

- [ ] **Step 7: Commit**

```bash
git add bots/ourbot/checks.hpp bots/ourbot/checks.cpp bots/ourbot/tests/pt_checks.cp lab/sprint41/samemoves.py
git commit -m "checks: checks() runs every requested check and returns the fail mask (#41)

Two overloads: an end state (end, body before, body after, first dir) and one
step from the head. Nothing calls it yet. lab/sprint41/samemoves.py checks the
levels refactor (Tasks 2-4) move for move against e453691: SAME on 5 ladder maps.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: `movement::plan_turn` and `sprint(ct, plan, now)` next to the old API

**Files:**
- Modify: `movement.hpp`, `movement.cpp`
- Test: `tests/pt_movement.cp` (append)

**Interfaces:**
- Consumes: `checks::Spec`, `checks::checks()`, `checks::FAIL_*` (Tasks 1, 5).
- Produces:

```cpp
struct TurnPlan {
    std::vector<int> steps;   // this turn's directions; empty = nothing passes, send nothing
    int next_dir = -1;        // dirs[steps.size()] if the path goes on, else -1 (portalprobe's next_dir)
    unsigned failed = 0;      // steps empty: checks::FAIL_* bits of every end tried, or FAIL_NO_STEP; else 0
};
TurnPlan plan_turn(const mapping::Map& m, const std::vector<int>& body_tiles, int head, const std::vector<int>& dirs,
                   int now, const std::set<int>& targets, const checks::Spec& spec, const policy::Policy& pol);
std::vector<int> sprint(unswbc::Controller& ct, const TurnPlan& plan, int now);   // `now` only for the SPRINT log
```

- [ ] **Step 1: Write the failing tests** (append to `tests/pt_movement.cp`; it already has `open_board`, `column`,
  `NOW`, `N`/`E`, `FakeCt`)

```cpp
// --- #41 plan_turn / sprint(plan) (spec 2026-10-06-sprint-checks-41 §5) ---
namespace {
movement::TurnPlan plan(const mapping::Map& m, const Ints& body, const Ints& dirs,
                        const checks::Spec& spec = checks::none(), const std::set<int>& targets = {})
{
    return movement::plan_turn(m, body, body.back(), dirs, NOW, targets, spec, NORMAL);
}
}  // namespace

PT_TEST(movement__plan_turn_takes_the_free_steps_with_no_checks)
{
    auto m = open_board();
    const auto p = plan(m, column(m, 9), {N, N, N, N, N});
    CHECK_EQ(p.steps, (Ints{N, N, N}));
    CHECK_EQ(p.next_dir, N);
    CHECK_EQ(p.failed, 0u);
}

PT_TEST(movement__plan_turn_degenerate_input_is_an_empty_plan)
{
    auto m = open_board();
    const Ints body = column(m, 9);
    CHECK(movement::plan_turn(m, body, -1, {N}, NOW, {}, checks::none(), NORMAL).steps.empty());
    CHECK_EQ(movement::plan_turn(m, body, -1, {N}, NOW, {}, checks::none(), NORMAL).failed, checks::FAIL_NO_STEP);
    CHECK_EQ(plan(m, body, {}).failed, checks::FAIL_NO_STEP);
    CHECK_EQ(movement::plan_turn(m, {}, body.back(), {N}, NOW, {}, checks::none(), NORMAL).failed,
             checks::FAIL_NO_STEP);
    m.set_edge(m.idx(5, 7), N, 2, -1);               // first step is kelp: stage A walks nothing
    CHECK_EQ(plan(m, body, {N, N}).failed, checks::FAIL_NO_STEP);
}

PT_TEST(movement__plan_turn_shortens_to_an_end_that_passes)
{
    auto m = open_board();
    const Ints body = column(m, 9);                  // head (5, 7), 3 free steps
    // an enemy head (length 1) at (4, 4), next to (5, 4), the 3-step end: E1 flags it; (5, 5), the 2-step end,
    // is diagonal to it and clear (a length-1 head reaches one tile)
    m.occ[static_cast<std::size_t>(m.idx(4, 4))] = static_cast<int>(mapping::pack_occ(1, 1, 0, 9));
    m.enemy_view.push_back(m.idx(4, 4));
    enemy_length::enemies.table.set(9, {NOW, true, 1});
    m.my_length = 9;
    const auto p = plan(m, body, {N, N, N}, checks::no_room(NORMAL));
    CHECK_EQ(p.steps, (Ints{N, N}));
    CHECK_EQ(p.next_dir, N);
}

PT_TEST(movement__plan_turn_no_end_passes_reports_every_reason)
{
    auto m = open_board();
    const Ints body = column(m, 4);                  // 1 free step
    hp::ROOM_TILES = 100000;                         // R1 fails everywhere on a fully seen board
    hp::TRAIL_GAP = 100000;
    const auto p = plan(m, body, {N}, checks::full(NORMAL));
    CHECK(p.steps.empty());
    CHECK_EQ(p.failed, checks::FAIL_ROOM);
}

PT_TEST(movement__plan_turn_known_portal_onto_an_unseen_exit_is_a_checked_one_step_end)
{
    auto m = open_board();
    const Ints body = column(m, 9);                  // head (5, 7)
    const int exit = m.idx(15, 15);
    m.set_edge(m.idx(5, 7), N, 3, 4);                // a known portal north of the head ...
    m.nbr[static_cast<std::size_t>(m.idx(5, 7) * 4 + N)] = exit;
    m.last_seen[static_cast<std::size_t>(exit)] = NOW - 3;   // ... onto an exit not seen this round
    CHECK_EQ(plan(m, body, {N, N, N}).steps, (Ints{N}));
    // the probe walls it: not taken
    portalprobe::probe.wall_dirs = {N};
    CHECK_EQ(plan(m, body, {N, N, N}).failed, checks::FAIL_NO_STEP);
    portalprobe::probe.wall_dirs.clear();
    // reserved exit: not taken
    m.reserved = {exit};
    CHECK_EQ(plan(m, body, {N, N, N}).failed, checks::FAIL_NO_STEP);
    m.reserved.clear();
    // the queen never crosses a portal
    CHECK(movement::plan_turn(m, body, body.back(), {N}, NOW, {}, checks::none(), QUEEN).steps.empty());
}

PT_TEST(movement__plan_turn_unlinked_portal_first_step_is_unchecked)
{
    auto m = open_board();
    const Ints body = column(m, 9);
    m.set_edge(m.idx(5, 7), N, 3, 4);
    m.nbr[static_cast<std::size_t>(m.idx(5, 7) * 4 + N)] = -2;
    hp::ROOM_TILES = 100000;                         // a room check would fail; the blind step has none
    const auto p = plan(m, body, {N, E}, checks::full(NORMAL));
    CHECK_EQ(p.steps, (Ints{N}));
    CHECK_EQ(p.next_dir, E);
}

PT_TEST(movement__sprint_plan_sends_the_steps_or_nothing)
{
    auto m = open_board();
    FakeCt ct(20, 20, {5, 7});
    actions::take();
    movement::TurnPlan p;
    p.steps = {N, N};
    p.next_dir = E;
    CHECK_EQ(movement::sprint(ct, p, NOW), (Ints{N, N}));
    auto a = actions::take();
    CHECK(a && a->kind == "move" && a->dirs.size() == 2u);
    CHECK_EQ(portalprobe::probe.next_dir, E);
    p.steps = {W};                                   // one step: sent as it is, never redirected
    p.next_dir = -1;
    CHECK_EQ(movement::sprint(ct, p, NOW), (Ints{W}));
    a = actions::take();
    CHECK(a && a->kind == "move" && a->dirs.size() == 1u);
    CHECK(movement::sprint(ct, movement::TurnPlan{}, NOW).empty());   // empty plan: nothing sent
    CHECK(!actions::take().has_value());
}
```

  Add `#include "checks.hpp"` and `#include "actions.hpp"` to `pt_movement.cp` if they're missing. If `Map::nbr`
  isn't writable as shown, set the link through the same helper `pt_portalprobe.cp` uses for linked portals.

- [ ] **Step 2: Run them to see them fail.** Run `JOBS=6 bots/ourbot/run_tests.sh movement__plan_turn`; expected: a
  compile error.

- [ ] **Step 3: Implement in `movement.cpp`.** Put it after the old `sprint`, and leave the old API alone.

```cpp
// Spec 2026-10-06-sprint-checks-41 §5. Stage A as sprint_steps, plus the known-portal blind first step (⚑1); stage B
// tries the ends of _shorter's order with pacing + checks::checks; nothing is sent.
TurnPlan plan_turn(const mapping::Map& m, const std::vector<int>& body_tiles, int head, const std::vector<int>& dirs,
                   int now, const std::set<int>& targets, const checks::Spec& spec, const policy::Policy& pol)
{
    TurnPlan plan;
    if (head < 0 || dirs.empty() || body_tiles.empty()) {
        plan.failed = checks::FAIL_NO_STEP;
        return plan;
    }
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& edge = m.edge;
    const std::vector<int>& occ = m.occ;
    const std::vector<int>& last_seen = m.last_seen;
    const std::vector<int>& pearl = m.pearl;
    const std::set<int>& reserved = m.reserved;
    const int w = m.w, h = m.h, r = pol.sprint_radius;
    const bool bubble = r < unswbc::Constants::VISION_RADIUS;
    const bool no_portals = !pol.cross_portals;
    if (w == 0) throw std::domain_error("divmod(head, 0)");
    const int hy = head / w, hx = head % w;
    const int cap = std::min(static_cast<int>(dirs.size()), pathfinding::free_steps(static_cast<int>(body_tiles.size())));
    std::vector<int> body = body_tiles;
    std::vector<std::vector<int>> bodies;             // bodies[i]: our body after step i + 1
    int cur = head;
    for (int i = 0; i < cap; ++i) {
        const int d = dirs[static_cast<std::size_t>(i)];
        const int slot = cur * 4 + d;
        const int nxt = py_at(nbr, slot);
        if (no_portals && py_at(edge, slot) == 3) break;   // the queen never crosses a portal
        if (nxt == -2 && i == 0) {                    // unlinked portal: the probe's blind step, no checks
            if (pol.cross_unknown_portals && !portalprobe::probe.wall_dirs.count(d) && slot != m.self_wall) {
                plan.steps = {d};
                plan.next_dir = dirs.size() >= 2 ? dirs[1] : -1;
            } else {
                plan.failed = checks::FAIL_NO_STEP;
            }
            return plan;
        }
        // ⚑1: the first step through a known portal onto an exit not seen this round is a one-step end
        const bool blind = i == 0 && nxt >= 0 && py_at(edge, slot) == 3
                           && last_seen[static_cast<std::size_t>(nxt)] != now;
        if (blind) {
            if (portalprobe::probe.wall_dirs.count(d) || std::find(body.begin(), body.end(), nxt) != body.end()
                || reserved.count(nxt))
                break;                                // a remembered dragon on the exit doesn't block (why_not)
        } else if (nxt < 0 || (i != 0 && py_at(edge, slot) == 0) || last_seen[static_cast<std::size_t>(nxt)] != now
                   || std::find(body.begin(), body.end(), nxt) != body.end() || occ[static_cast<std::size_t>(nxt)]
                   || reserved.count(nxt)) {
            break;
        }
        if (bubble) {
            const int ny = nxt / w, nx = nxt % w;
            const int dx = py_mod(nx - hx, w), dy = py_mod(ny - hy, h);
            if ((dx > r && w - dx > r) || (dy > r && h - dy > r)) break;
        }
        std::vector<int> next = body;
        next.push_back(nxt);
        if (!pearl[static_cast<std::size_t>(nxt)]) next.erase(next.begin());
        body = std::move(next);
        bodies.push_back(body);
        cur = nxt;
        if (blind) break;                             // nothing past an unseen exit is walked
    }
    const int top = static_cast<int>(bodies.size());
    if (top < 1) {
        plan.failed = checks::FAIL_NO_STEP;
        return plan;
    }
    std::vector<int> ks;                              // _shorter's order: top .. max(top - SPRINT_MAX_CHECKS, 0) + 1, then 1
    for (int k = top; k > std::max(top - hp::SPRINT_MAX_CHECKS, 0); --k) ks.push_back(k);
    if (py_at(ks, -1) != 1) ks.push_back(1);          // empty ks (SPRINT_MAX_CHECKS <= 0) throws, as _shorter did
    unsigned failed = 0;
    for (int k : ks) {
        const std::vector<int>& after = bodies[static_cast<std::size_t>(k - 1)];
        const std::vector<int>& before = k >= 2 ? bodies[static_cast<std::size_t>(k - 2)] : body_tiles;
        const int end = after.back();
        unsigned f = checks::checks(m, spec, end, before, after, dirs[0], now, pol).failed;
        if (targets.count(end) && !py_at(pearl, end)) f |= checks::FAIL_PACING;   // pace: no unspawned target end
        if (f == 0) {
            plan.steps.assign(dirs.begin(), dirs.begin() + k);
            plan.next_dir = k < static_cast<int>(dirs.size()) ? dirs[static_cast<std::size_t>(k)] : -1;
            return plan;
        }
        failed |= f;
    }
    plan.failed = failed;
    return plan;
}

// Spec §5: sends only the plan's steps; one step goes out as it is (never redirected, ⚑5); an empty plan sends nothing.
std::vector<int> sprint(unswbc::Controller& ct, const TurnPlan& plan, int now)
{
    if (plan.steps.empty()) return {};
    if (plan.steps.size() >= 2) {
        if (config::DEBUG) ct.output_log("SPRINT", now, py_str(plan.steps));
        std::vector<unswbc::Direction> ds;
        for (int d : plan.steps) ds.push_back(py_at(DIRS, d));
        actions::moves(ct, ds);
    } else {
        actions::move(ct, py_at(DIRS, plan.steps[0]));
    }
    portalprobe::probe.next_dir = plan.next_dir;
    return plan.steps;
}
```

  In `movement.hpp`, add `#include "checks.hpp"`, the `TurnPlan` struct and the two declarations, with a comment
  that points to spec §5.

- [ ] **Step 4: Run the gate.** Run `JOBS=6 bots/ourbot/run_tests.sh`; expected: `1106 tests, 0 failed checks`.

- [ ] **Step 5: Commit** with message
  `movement: plan_turn and sprint(plan) - only verified steps are sent (#41)`. The body says the old API stays until
  Task 12.

---

### Task 7: routes re-rank on this turn's plan (P1, P2, S1, S5, S6, S10)

**Files:**
- Modify: `routes.hpp`, `routes.cpp`, `normal_turn.hpp`, `normal_turn.cpp`, `queen_turn.cpp`
- Test: `tests/pt_routes.cp`, `tests/pt_normal_turn.cp`, `tests/test_normal_turn.cp`, `tests/pt_friendly_check.cp`,
  `tests/pt_pearl_claims.cp`

**Interfaces:**
- Consumes: `movement::plan_turn`, `movement::TurnPlan`, `movement::sprint(ct, plan, now)`, `::checks::full`,
  `::checks::no_room`, `::checks::log`, `::checks::flush_log`, `::checks::fail_str`.
- Produces:
  - `routes::Route` gains `movement::TurnPlan turn;`, the winning route's verified plan.
  - `routes::candidates(m, head, now, body, pol, bool portal = true, bool claims = true)`, renamed from `friendly`.
  - `bool normal_turn::_send_route(unswbc::Controller& ct, int now, const std::optional<routes::Route>& r)`.

- [ ] **Step 1: Write the failing tests** (append to `tests/pt_routes.cp`; build boards with the file's existing
  helpers)
  - `routes__41_queen_never_takes_a_fogged_end`: the queen's (`policy::QUEEN`) only route ends in fog with 25+ tiles,
    an end today's R2 accepted. Expect `plan(...)` to return `nullopt` for the queen. The same board with NORMAL
    gives a ROOM or FOG route.
  - `routes__41_room_route_turn_end_needs_room`: a normal dragon, a 1-pearl ROOM route whose sprint this turn would
    end in a dead end (a 3-tile kelp pocket on the way, the pearl beyond it). Expect that route skipped: `plan`
    returns another route, or `nullopt` if it was the only one. `routes::checks` (the counter) is unchanged by the
    skip.
  - `routes__41_pocket_route_turn_has_no_room_check`: a POCKET route (`can_split_later` true, `k >= need`,
    `escape_check` true) whose turn end is inside the pocket. Expect it returned, with `r->turn.steps` not empty.
  - `routes__41_friendly_checked_inside_a_pocket`: `in_pocket` true, and the only first step closes an ally head's
    last side. Expect `nullopt` (P1 avoids it). Today it returned a route.
  - `routes__41_returned_route_carries_its_plan`: on any open board, `r->turn.steps` is a prefix of `r->path` and
    `!r->turn.steps.empty()`.
  - `normal_turn__41_send_route_sends_the_plan`: `_send_route(ct, NOW, r)` with a hand-built Route whose
    `turn.steps = {E}` sends `MOVE E`, claims `r.targets[0]` and sets `pocket_left` as today.

- [ ] **Step 2: Run them to see them fail.** Run `JOBS=6 bots/ourbot/run_tests.sh routes__41`; they fail (compile
  error on `turn`, or wrong results).

- [ ] **Step 3: Implement.**
  - **`routes.hpp`:** `#include "movement.hpp"`; add `movement::TurnPlan turn;  // this turn's verified sprint along
    path (spec §6.1)` to `Route`; rename `candidates`' parameter `friendly` to `portal` and update its comment.
  - **`candidates`:** build the avoid set with

```cpp
::checks::Spec first = ::checks::no_room(pol);   // P1: enemy + friendly always (spec §6.1)
first.portal = portal;                          // portal_check only outside a pocket
for (int k = lo; k < hi; ++k) {
    const int d = k - lo;
    const int n = m.nbr[static_cast<std::size_t>(k)];
    if (!::checks::checks(m, first, body_tiles, head, d, now, pol).ok()) avoid.insert(n);
}
```

  - **`plan`** calls `candidates(m, head, now, body_tiles, pol, !in_pocket, !in_pocket)`. In the walk loop, replace
    lines 251-293 with:

```cpp
const ::checks::Spec full = ::checks::full(pol);
...   // (once, before the loop)
const auto [code, count] = safety::_safety(m, final, {}, now, false, full.room, pol);   // raw (spec §6.1)
int kind = ROOM;
double score = 0.0;
if (code == safety::ROOM) {
    if (steps == 0) throw std::domain_error("ZeroDivisionError: division by zero");
    score = static_cast<double>(k) / static_cast<double>(steps);
} else if (full.room == ::checks::Room::R3) {
    continue;   // the queen: no POCKET or FOG route (P2)
} else {
    bool pocket = false;
    if (k >= need && can_split_later) {
        pocket = safety::escape_check(m, final, now, full.room, pol);
        if (!pocket) escape_fails += isnew ? 1 : 0;
    }
    if (pocket) {
        kind = POCKET;
        score = static_cast<double>(k - 2) / static_cast<double>(steps + 1);
    } else if (code == safety::UNCERTAIN_DEAD_END) {
        if (steps == 0) throw std::domain_error("ZeroDivisionError: division by zero");
        kind = FOG;
        score = static_cast<double>(k) / static_cast<double>(steps);
    } else {
        continue;   // DEAD_END, and not a pocket
    }
}
if (best && !(std::make_tuple(kind != FOG, score, k) > std::make_tuple(best->kind != FOG, best->score, best->pearls)))
    continue;   // not better: no turn plan needed
// S1 / S5 / S6 / S10: this turn's sprint must pass; a POCKET route, and a ROOM route inside a pocket, skip room
const bool no_room = kind == POCKET || (kind == ROOM && in_pocket);
std::vector<int> path = route_dirs();
movement::TurnPlan turn = movement::plan_turn(m, body_tiles, head, path, now, std::set<int>(seq.begin(), seq.end()),
                                              no_room ? ::checks::no_room(pol) : full, pol);
if (turn.steps.empty()) {
    if (config::DEBUG)
        ::checks::log.push_back(PyLogLine{std::string("RERANK route"), now,
                                          std::to_string(seq[0] % m.w) + "," + std::to_string(seq[0] / m.w),
                                          std::string(kind == ROOM ? "ROOM" : kind == POCKET ? "POCKET" : "FOG"),
                                          ::checks::fail_str(turn.failed)});
    continue;
}
best = Route(std::move(path), seq, kind, k, steps, final, score);
best->turn = std::move(turn);
```

  `escape_check` here gets `full.room`. For normal dragons that is R1, the same as before. The queen never reaches
  it. Add `#include "config.hpp"` to `routes.cpp`. The `kind` for the queen is ROOM only.

  - **`normal_turn`:** `_send_route(ct, now, r)` is

```cpp
bool _send_route(unswbc::Controller& ct, int now, const std::optional<routes::Route>& r)
{
    if (!r.has_value()) return false;
    movement::sprint(ct, r->turn, now);   // plan() only returns a route whose plan passed (spec §6.1)
    _claim_route(*r);
    ...   // pocket_left and the ROUTE pocket log as today
    return true;
}
```

    The two callers become `_send_route(ct, now, r)` (`normal_turn.cpp:177` and `:212`). Update the declaration in
    `normal_turn.hpp`. Add `if (config::DEBUG) ::checks::flush_log();` right after each `routes::plan` call in
    `execute_turn` and `_in_pocket`.
  - **`queen_turn`:** the route block becomes

```cpp
const std::optional<routes::Route> r = routes::plan(m, head, now, tiles, false, false, POL);
if (config::DEBUG) ::checks::flush_log();
if (r.has_value()) {
    movement::sprint(ct, r->turn, now);   // R3 end, turn plan E4 F0 R3 (spec §6.1)
    return "route";
}
```

- [ ] **Step 4: Update the existing route tests.**
  - `pt_routes.cp`, `pt_friendly_check.cp`, `pt_pearl_claims.cp`: `candidates(..., friendly...)` keeps working
    positionally. Re-read each call's intent: the flag now means "portal_check on".
  - Expected values change only where §2 says so:
    - the queen's fogged route end;
    - a ROOM route's turn end with room;
    - friendly inside a pocket.
  - `_send_route` callers in `pt_normal_turn.cp` / `test_normal_turn.cp` use the new signature.

- [ ] **Step 5: Run the gate.** Run `JOBS=6 bots/ourbot/run_tests.sh`; expected: all pass, 6 more tests.

- [ ] **Step 6: Commit** with message `routes: re-rank on this turn's sprint plan; queen routes need full room (#41)`.

---

### Task 8: pearls: the first-step room rule, re-ranking, out-param (P3, P4, P5, S2, S7)

**Files:**
- Modify: `pearls.hpp`, `pearls.cpp`, `normal_turn.cpp`, `queen_turn.cpp`
- Test: `tests/pt_pearls.cp`, `tests/pt_pearl_veto.cp`, `tests/pt_pearl_claims.cp`

**Interfaces:**
- Produces:
  - `PearlResult find_nearest_pearl(m, head, now, body, pol, movement::TurnPlan* turn = nullptr)`
  - `PearlResult find_remembered_pearl(m, head, now, body, pol, movement::TurnPlan* turn = nullptr)`
  - `*turn` is written only when a result is returned.

- [ ] **Step 1: Write the failing tests** (`tests/pt_pearls.cp` and `tests/pt_pearl_veto.cp`; use their board helpers)
  - `pearls__41_nearest_vetoes_a_pearl_behind_a_dead_end_first_step`: a normal dragon, its only pearl candidate
    reached through a first step whose one-step body is `DEAD_END`. Expect `nullopt` and `pearls::veto` holding the
    pearl until `now + PEARL_VETO_ROUNDS`.
  - `pearls__41_remembered_veto_as_before`: the remembered search's existing veto test(s) still pass unchanged (no
    edit to their expectations).
  - `pearls__41_queen_big_fog_is_skipped_not_vetoed`:
    - The queen's first step leads into fog with ≥ 25 tiles (R2 passes, R3 fails). Expect no result and `veto`
      empty.
    - The same with fog of < 25 tiles: expect the pearl vetoed.
    - Cover both the first-step rule and the whole-path end (P4).
  - `pearls__41_turn_check_failure_skips_without_veto`: a normal dragon, two candidates. The nearer one's path is
    fine, but this turn's sprint end is next to a length-1 enemy head (E1 flags it). Expect the farther candidate
    returned, and the nearer one not in `veto`.
  - `pearls__41_turn_out_param_only_written_on_success`: pass `&plan` with `plan.steps = {W}` preset, on a board with
    no pearl. Expect `nullopt` and `plan.steps == {W}` (untouched). On success, `plan.steps` is a non-empty prefix of
    the returned path.
  - `pearls__41_nearest_pearl_turn_end_has_room_now`: S7. A normal dragon whose sprint toward the pearl would end the
    turn in a dead end (its own body behind it, kelp around the 2-step end), while the whole path to the pearl has
    room. Expect that candidate skipped.

- [ ] **Step 2: Run them to see them fail.**

- [ ] **Step 3: Implement** (`pearls.cpp`)
  - **`first_step_avoid`** stays `with_portal(no_room(pol))` (enemy, friendly, portal), now through `checks()`:

```cpp
const checks::Spec first = checks::with_portal(checks::no_room(pol));   // P3: room is per candidate (spec §6.2)
for (int k = lo; k < hi; ++k) {
    const int d = k - lo;
    const int n = m.nbr[static_cast<std::size_t>(k)];
    if (!checks::checks(m, first, body_tiles, head, d, now, pol).ok()) avoid.insert(n);
}
```

  - **The first-step room rule** (spec §6.2 table), in the unnamed namespace:

```cpp
// GO: take the candidate; VETO: today's rule refuses its first step (veto it, as pearls.cpp:114 did);
// SKIP: only R3 refuses it (the queen's fog with QUEEN_FOG_TILES+ tiles): skip this turn, no veto.
enum class First { GO, VETO, SKIP };
First first_step(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int d, int now,
                 const policy::Policy& pol)
{
    const checks::Spec room_only{checks::Enemy::E0, checks::Friendly::F0, checks::full(pol).room, false};
    const checks::Result r = checks::checks(m, room_only, body_tiles, head, d, now, pol);
    if (r.ok()) return First::GO;
    if (!checks::room_ok(checks::fog_ok(pol).room, r.room_code, r.room_count)) return First::VETO;
    return First::SKIP;
}
```

  - **`find_nearest_pearl`'s loop**, cached per first direction as `std::map<int, First>`:

```cpp
const checks::Spec full = checks::full(pol);
const checks::Room veto_level = checks::fog_ok(pol).room;
...
for (int idx : cands) {
    const int d = s->first.get(idx);
    if (!rule.count(d)) rule[d] = first_step(m, body_tiles, head, d, now, pol);
    if (rule[d] == First::VETO) { veto.set(idx, until); continue; }
    if (rule[d] == First::SKIP) continue;
    const std::vector<int> path = s->path_tiles(idx).value();
    const auto [code, count] = safety::_safety(m, safety::body_after(m, body_tiles, path, now), {}, now, false,
                                               full.room, pol);
    if (code == safety::ROOM) {
        const std::vector<int> dirs = s->path(idx).value();
        movement::TurnPlan plan = movement::plan_turn(m, body_tiles, head, dirs, now, {idx}, full, pol);
        if (!plan.steps.empty()) {
            if (turn) *turn = std::move(plan);
            return std::make_tuple(idx, s->dist.get(idx), dirs);
        }
        if (config::DEBUG) checks::log.push_back(PyLogLine{std::string("RERANK pearl"), now, _xy(m, idx),
                                                           checks::fail_str(plan.failed)});
        continue;   // no veto (spec §6.2)
    }
    if (!checks::room_ok(full.room, code, count)) {   // DEAD_END (both), or the queen's fog
        if (!checks::room_ok(veto_level, code, count)) veto.set(idx, until);   // today's rule refuses: veto
        continue;                                                              // the queen's big fog: skip
    }
    // a normal dragon's fog: the fallback, the first one whose turn plan passes (⚑10)
    if (!unknown.has_value()) {
        const std::vector<int> dirs = s->path(idx).value();
        movement::TurnPlan plan = movement::plan_turn(m, body_tiles, head, dirs, now, {idx}, full, pol);
        if (!plan.steps.empty()) unknown = Unknown{idx, path, dirs, std::move(plan)};
    }
}
if (unknown.has_value()) {   // its first step must be ROOM (unchanged rule)
    const std::vector<int> first(unknown->path.begin(), unknown->path.begin() + std::min<std::size_t>(1, unknown->path.size()));
    if (std::get<0>(safety::_safety(m, safety::body_after(m, body_tiles, first, now), {}, now, false, full.room, pol))
        == safety::ROOM) {
        if (turn) *turn = std::move(unknown->plan);
        return std::make_tuple(unknown->idx, s->dist.get(unknown->idx), unknown->dirs);
    }
}
return std::nullopt;
```

    Here `Unknown` is a small local struct `{int idx; std::vector<int> path; std::vector<int> dirs;
    movement::TurnPlan plan;}`, `_xy` gives `"x,y"` as in `explorer.cpp`, and `rule` is `std::map<int, First>`.
  - **`find_remembered_pearl`'s loop:**

```cpp
for (int idx : cands) {
    const int d = s->first.get(idx);
    if (!rule.count(d)) rule[d] = first_step(m, body_tiles, head, d, now, pol);
    if (rule[d] == First::VETO) { veto.set(idx, until); continue; }   // refused: don't circle back (as before)
    if (rule[d] == First::SKIP) continue;
    const std::vector<int> dirs = s->path(idx).value();
    movement::TurnPlan plan = movement::plan_turn(m, body_tiles, head, dirs, now, {idx}, checks::full(pol), pol);
    if (plan.steps.empty()) {
        if (config::DEBUG) checks::log.push_back(PyLogLine{std::string("RERANK remembered"), now, _xy(m, idx),
                                                           checks::fail_str(plan.failed)});
        continue;
    }
    if (turn) *turn = std::move(plan);
    return std::make_tuple(idx, s->dist.get(idx), dirs);
}
return std::nullopt;
```

  - **Turn functions:**
    - `queen_turn` (pearl block):
      ```cpp
      movement::TurnPlan plan; pearls::PearlResult t;
      if (!(hp::ROUTES && routes::no_pearl)) t = pearls::find_nearest_pearl(m, head, now, tiles, POL, &plan);
      if (!t.has_value()) t = pearls::find_remembered_pearl(m, head, now, tiles, POL, &plan);
      if (config::DEBUG) ::checks::flush_log();
      if (t.has_value()) { movement::sprint(ct, plan, now); return "pearl"; }
      ```
    - `normal_turn`: the same, keeping `_claim(std::get<0>(*t));` before `return "pearl";`.

- [ ] **Step 4: Update the existing pearl tests.** Only the cases §2 changes:
  - nearest-search first-step vetoes;
  - turn-end room for pearl sprints (S7);
  - the queen's fog.

  Keep every remembered-veto expectation as it is.

- [ ] **Step 5: Run the gate.** Run `JOBS=6 bots/ourbot/run_tests.sh`; expected: all pass.

- [ ] **Step 6: Commit** with message
  `pearls: first-step room rule with the veto as before, re-rank on the turn plan (#41)`.

---

### Task 9: explorer: `_refusal` through `checks()`, re-ranking, out-param (P6, S3, S8)

**Files:**
- Modify: `explorer.hpp`, `explorer.cpp`, `normal_turn.cpp`, `queen_turn.cpp`
- Test: `tests/pt_explore.cp`, `tests/test_explore_target.cp`, `tests/test_explorer.cp`

**Interfaces:**
- Produces: `std::optional<std::vector<int>> explore_dir(m, body, head, now, heading, pol, movement::TurnPlan* turn =
  nullptr)`. `*turn` is written only on a returned path.

- [ ] **Step 1: Write the failing tests** (`tests/pt_explore.cp`)
  - `explore__41_turn_plan_failure_skips_without_blacklist`:
    - The best candidate's first step is OK, but this turn's sprint end along its path is next to a length-1 enemy
      head.
    - A second candidate goes through the same first direction with a clear end.
    - Expect the second candidate returned, `explorer::blacklist` empty, and `explorer::target` equal to the second
      candidate.
  - `explore__41_queen_refusal_is_r2_as_today`:
    - The queen's first step into fog with ≥ 25 tiles is `STEP_OK`.
    - Into fog with < 25 tiles it is `STEP_DEAD_END`, blacklisted as today.
  - `explore__41_kept_target_failing_its_plan_falls_to_the_list`: last round's target fails its turn plan. Expect a
    list candidate returned, the kept target not blacklisted, and its direction not rejected.
  - `explore__41_out_param_only_on_success`: as in Task 8.

- [ ] **Step 2: Run them to see them fail.**

- [ ] **Step 3: Implement.**
  - **`_refusal`** (spec §6.3):

```cpp
if (nxt == -2) return STEP_OK;                                   // a crossing: no safety checks
const checks::Result r = checks::checks(m, checks::fog_ok(pol), body_tiles, head, d, now, pol);
if (r.failed & (checks::FAIL_ENEMY | checks::FAIL_FRIENDLY)) return STEP_REFUSED;
if (r.failed & checks::FAIL_ROOM) return STEP_DEAD_END;          // R1: DEAD_END; the queen's R2: also fog < 25
return STEP_OK;
```

  - **Split `_take`:** `std::vector<int> _path(const pathfinding::Search* s, int idx, int cross, int head)` (no state)
    and `void _record(int idx, int cross, int now)` (sets `target`, `target_round`).
  - **In `explore_dir`**, both places that returned `_take(...)` become `if (auto p = _try(...)) return p;`, using
    this helper in the unnamed namespace:

```cpp
// Spec §6.3: a candidate whose first step is STEP_OK goes out only if this turn's sprint along its path passes
// (fog_ok: the queen's R2); an empty plan skips it this turn (no blacklist, its first direction not rejected).
std::optional<std::vector<int>> _try(const mapping::Map& m, const std::vector<int>& body_tiles, const pathfinding::Search* s,
                                     int idx, int cross, int head, int now, const policy::Policy& pol,
                                     movement::TurnPlan* turn)
{
    std::vector<int> path = _path(s, idx, cross, head);
    movement::TurnPlan plan = movement::plan_turn(m, body_tiles, head, path, now, {}, checks::fog_ok(pol), pol);
    if (plan.steps.empty()) {
        if (config::DEBUG)
            ally_log.push_back(PyLogLine{PyLogItem(std::string("RERANK explore")), PyLogItem(now), PyLogItem(_xy(m, idx)),
                                         PyLogItem(cross), PyLogItem(checks::fail_str(plan.failed))});
        return std::nullopt;
    }
    _record(idx, cross, now);
    if (turn) *turn = std::move(plan);
    return path;
}
```

    For the kept target: on `std::nullopt` from `_try`, fall through to the list without adding `kd` to `rejected`.
    In the list loop: on `std::nullopt`, `continue` (no `_blacklist_dir`, no `rejected.insert`).
  - **Turn functions:** the explore blocks pass `&plan` and call `movement::sprint(ct, plan, now)` when
    `p.has_value()`.

- [ ] **Step 4: Update the existing explore tests.** Only where §2 says behaviour changes. P6 is unchanged, so the
  queen's explore tests should still pass as they are.

- [ ] **Step 5: Run the gate.**

- [ ] **Step 6: Commit** with message
  `explorer: _refusal through checks(fog_ok), re-rank on the turn plan (#41)`.

---

### Task 10: probable: turn check, greedy deleted (S9, P7)

**Files:**
- Modify: `probable.hpp`, `probable.cpp`, `tests/pt_fake.hh`
- Test: `tests/pt_probable.cp`, `tests/test_eat_pearl.cp`, `tests/pt_pathfinding.cp` (only if it uses
  `probable::node_cap`)

- [ ] **Step 1: Write the failing tests** (`tests/pt_probable.cp`)
  - `probable__41_empty_plan_counts_as_blocked`:
    - A FOUND path whose sprint end is next to a length-1 enemy head.
    - Expect `act` to return false, nothing sent, and `probable::blocked == 1`.
    - After `PROBABLE_BLOCKED_TURNS` runs in a row, the target is in `probable::blacklist`.
  - `probable__41_found_and_plan_ok_sends_and_resets_blocked`: `blocked` preset to 2, a clear path. Expect a move
    sent and `blocked == 0`.

- [ ] **Step 2: Run them to see them fail.**

- [ ] **Step 3: Implement** (`probable.cpp`)
  - Delete `greedy()` and its comment, delete `node_cap` from `probable.hpp`, and call `pathfinding::astar(m, head,
    target, now, 0, -1)` and `pathfinding::astar(m, head, t, now, 0, -1, true)`. A* closes each tile once, so a cap
    of `w * h` never bit (⚑9).
  - The FOUND branch:

```cpp
if (code == pathfinding::FOUND) {
    // S9 (spec §6.4): this turn's sprint must pass full(NORMAL) = E1 F1 R1; else it counts as blocked
    const movement::TurnPlan plan = movement::plan_turn(m, body_tiles, head, path.value(), now, {target},
                                                        checks::full(POL), POL);
    if (!plan.steps.empty()) {
        blocked = 0;
        movement::sprint(ct, plan, now);
        return true;
    }
    blocked += 1;
    if (config::DEBUG) {
        ct.output_log("RERANK probable", now, target, checks::fail_str(plan.failed));
        ct.output_log("PROBABLE blocked", target, blocked);
    }
    if (blocked >= hp::PROBABLE_BLOCKED_TURNS) blacklist_target(ct, target, now);
    return false;
}
```

  - After the UNREACHABLE branch, `return false;  // TOO_COSTLY: unreachable without a node cap`.
  - Update the `act` comment in `probable.hpp`.
  - In `pt_fake.hh`'s `reset()`, drop the `probable::node_cap` reset line.

- [ ] **Step 4: Delete or port the greedy / `node_cap` / TOO_COSTLY tests.** These are in `pt_probable.cp`,
  `test_eat_pearl.cp` and `pt_fake.hh`. Delete a test only when its whole subject is greedy, and note it in the commit
  body.

- [ ] **Step 5: Run the gate.**

- [ ] **Step 6: Commit** with message
  `probable: turn check on the A* path, empty plan counts as blocked, greedy deleted (#41)`.

---

### Task 11: chase sprints with no end checks (S4)

**Files:**
- Modify: `normal_turn.cpp:151-160`
- Test: `tests/pt_normal_turn.cp`

- [ ] **Step 1: Write the failing test.** `normal_turn__41_chase_has_no_end_checks`:
  - An enemy queen (`id 0` or `1`, team 1) seen two tiles away, plus another length-1 enemy head next to the chase
    path's end.
  - The normal dragon chases anyway. Expect a `MOVE` toward the queen and the turn reason `"chase"`.

- [ ] **Step 2: Implement**

```cpp
const int q = attacking::enemy_queen_head(m, now);
if (q >= 0 && !tiles.empty()) {
    const auto path = attacking::chase_path(m, head, now, q);
    if (path.has_value() && !path->empty()) {
        // S4 (spec §6.5): no end checks, so only stage A (legality, free steps) limits the chase
        const movement::TurnPlan plan = movement::plan_turn(m, tiles, head, *path, now, {}, checks::none(), POL);
        if (!plan.steps.empty()) {
            if (config::DEBUG) ct.output_log("CHASE queen", now, q, path->size());
            movement::sprint(ct, plan, now);
            return "chase";
        }
    }
}
```

- [ ] **Step 3: Run the gate.** Update any chase test whose expectation relied on the old enemy, room or `ignore_heads`
  end checks, adding a `// #41:` comment.

- [ ] **Step 4: Commit** with message `normal_turn: chase sprints with no end checks (#41)`.

---

### Task 12: delete the old sprint API and the `step(dirs[0])` override

**Files:**
- Modify: `movement.hpp`, `movement.cpp`
- Test: port the remaining old-API tests in `pt_movement.cp`, `test_movement.cp`, `test_neck.cp`,
  `pt_queen_policy.cp`, `pt_friendly_check.cp`, `pt_portalprobe.cp`, `pt_queen_bubble.cp`, `pt_queen_survival.cp`,
  `pt_routes.cp`

- [ ] **Step 1: Find what's left.**
  `grep -n "sprint_steps\|_shorter\|_end_ok\|movement::sprint(ct, m," bots/ourbot/*.cpp` must list only
  `movement.cpp` itself. A hit elsewhere is a missed producer; finish it first.

- [ ] **Step 2: Delete them.** Remove `sprint_steps`, `_shorter`, `_end_ok` and the old `sprint` (with the
  `step(dirs[0])` override) from `movement.cpp` and `movement.hpp`. Update the file comment on top of
  `movement.hpp`.

- [ ] **Step 3: Port the tests.**
  - **A test of the old stage A behaviour** becomes `plan_turn(..., checks::none(), ...)` with the same expected
    steps.
  - **A test of an old end check** becomes the matching `Spec`: the old `room_check` → `full`, `friendly=false` →
    `Friendly::F0`. Expect the same steps.
  - **`movement__test_sprint_with_no_passing_prefix_falls_back_to_step`** tests the override. Rewrite it as
    `movement__41_no_passing_end_sends_nothing`: `plan_turn` is empty, `sprint(ct, plan, NOW)` returns `{}` and
    `actions::take()` is empty.

- [ ] **Step 4: Run the gate.**

- [ ] **Step 5: Commit** with message `movement: old sprint API and the step(dirs[0]) override deleted (#41)`.

---

### Task 13: off-path first steps through `checks()` (N4 merge F1, N5 portal yield)

**Files:**
- Modify: `merge.cpp:63-70`, `normal_turn.cpp:95-104`
- Test: `tests/pt_merge.cp`

- [ ] **Step 1: Write the failing test.** `merge__41_walk_avoids_a_first_step_that_boxes_an_ally`:
  - The shortest first step toward the merge target closes an ally head's last open side; another first step is
    open.
  - Expect `walk_dir` to return the other direction (today it returned the boxing one).

- [ ] **Step 2: Implement.**
  - **`merge::walk_dir`:**

```cpp
const checks::Spec first = checks::no_room(pol);   // N4 (spec §8): enemy E1 + friendly F1
for (int i = hb; i < hb + 4; ++i) {
    const int n = py_at(m.nbr, i);
    if (!checks::checks(m, first, body_tiles, head, i - hb, now, pol).ok()) avoid.insert(n);
}
```

    The chosen step's `safe_check(..., checks::Room::R1, pol) == DEAD_END` stays.
  - **`_portal_yield`:** the pick condition becomes
    `checks::checks(m, checks::with_portal(checks::no_room(POL)), tiles, head, d, now, POL).ok()`. That is the same
    check (portal, E1, F1).

- [ ] **Step 3: Run the gate.**

- [ ] **Step 4: Commit** with message `merge: first steps that box an ally are avoided (#41)`.

---

### Task 14: final verification and docs

- [ ] **Step 1: Run the full gate.** `JOBS=6 bots/ourbot/run_tests.sh` must end with `0 failed checks`.
- [ ] **Step 2: Grep for leftovers.**
  `grep -rn "allow_unknown_no_path\|fog_room_tiles\|avoid_boxing_allies\|fear_all_enemy_heads\|sprint_steps\|greedy("
  bots/ourbot/*.cpp bots/ourbot/*.hpp` must print nothing.
- [ ] **Step 3: Run a smoke game.** Play `default` and `portals` with `unswbc run arena/ladder/<map>.map bots/ourbot
  bots/ourbot --seed 1 -o <scratch>` and check both finish with no crash or timeout line.
- [ ] **Step 4: Update the spec's status line.** It becomes `Status: implemented on feat/sprint-checks-41 (commits
  <first>..<last>); measurement pending.`
- [ ] **Step 5: Commit** with message `docs: #41 spec status - implemented (#41)`.
