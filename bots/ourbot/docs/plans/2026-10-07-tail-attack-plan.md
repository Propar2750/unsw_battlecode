# Tail Attack Implementation Plan

> What the user said (verbatim): "im thinking of implementing a tail attack in attack it will be planned in the normal attack function only considering if you split and then if your tail can attack the enemy head, you will do that. you will try all the possible split possibilities from the smallest to the largest and the smallest that gets accepted is taken . this also makes it more oppoortunistic since now you are only spending the tail at killing it + there is definitely a friendly dragon nearby to pickup the remains. So the smallest that is viable can possibly be longer than the enemy snake itself."
> On the spec: "yeah go ahead."

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A normal dragon splits off the smallest tail whose child can ram a seen enemy head, and tells the child (or relies on its own find_attack) to do it.

**Architecture:** `attacking::find_tail` picks (k, E) on the parent; `normal_turn` splits and records a `childtask::outgoing` order; `childtask::send` adds the order to the TASK word it already sends on the split turn; `childtask::receive` stores the heard order; the child's `normal_turn` sprints into E (found by id) right after its `kill_queen`.

**Tech Stack:** C++ bot in `bots/ourbot/`, tests `bots/ourbot/tests/pt_*.cp` with `check.hh` / `pt_fake.hh` / `pt_trapboard.hh`.

**Spec:** `bots/ourbot/docs/specs/2026-10-07-tail-attack.md` (read it first). Engine facts: `documentation/official/splitting.md`, `execution-order.md`. Child task (merged 0966f73): `bots/ourbot/docs/specs/2026-10-06-child-task.md`, `bots/ourbot/childtask.hpp`.

## Global Constraints

- Work only in the worktree `/data/College/Competitions/unsw_battlecode-tail-attack` (branch `feat/tail-attack`). Never switch branches in the main checkout (other sessions use it).
- Only `bots/ourbot/` changes. Never edit a comment that starts with `Human: `.
- Atomic commits, one per task step that says Commit; end every message with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Test gate: `bots/ourbot/run_tests.sh` (all tests) must pass at the end of every task; `bots/ourbot/run_tests.sh <substring>` runs a subset. Run from the worktree root.
- Match the surrounding code: comments cite the spec section (`spec 2026-10-07-tail-attack §N`), DEBUG lines via `ct.output_log` behind `config::DEBUG`.
- Switch: `hp::TAIL_ATTACK` (true). Off = today's behaviour exactly.
- The queen never tail-attacks (only `normal_turn` calls `find_tail`).
- Payoff formula exactly: `b + (b + 1) / 2 + (a + 1) / 2 - k > 0` (b = parent's `est_length_min` of E, a = `hit_length` of the child's sprint).
- TASK word layout after child-task's fields: `atk` 1 bit (43), `ax` 6 (42..37), `ay` 6 (36..31), `aid` 16 (30..15); bits 14..6 zero.

## Review Focus

- Maps narrower or shorter than 7: the child's 7x7 window wraps onto itself; each tile must count once (Task 3 test `attacking__test_child_sure_counts_each_tile_once_on_a_small_map`).
- An unknown own tile (-1) inside the would-be child: that k is skipped, never a crash (Task 2 test `attacking__test_child_sprint_unknown_child_tile`).
- A sprint that would pass through the parent's own tiles (occ 0 on the map): rejected (Task 2 test `attacking__test_child_sprint_not_through_the_parent`).
- An order heard but E not in view / not reachable on the child's turn: normal turn, never a stuck turn (Task 5 tests).
- A stale outgoing order (set in an earlier round): never sent (Task 4 test `childtask__send_carries_the_tail_order_this_round_only`).

---

### Task 1: TASK word gains the attack fields (`communication`)

**Files:**
- Modify: `bots/ourbot/communication.hpp` (encode_task decl ~line 55-57, `TaskMsg` ~line 70, payload comment line 10-11)
- Modify: `bots/ourbot/communication.cpp:101-104` (encode_task), `:149-150` (decode TYPE_TASK)
- Test: `bots/ourbot/tests/pt_communication.cp` (append after `communication__test_task_layout_and_unused_bits_zero`)

**Interfaces:**
- Produces: `std::uint64_t communication::encode_task(int mask, bool has, int x, int y, bool atk = false, int ax = 0, int ay = 0, int aid = 0);`
  `struct TaskMsg { int mask; bool has; int x, y; bool atk = false; int ax = 0, ay = 0, aid = 0; };`

- [ ] **Step 1: Write the failing tests** (append to `pt_communication.cp`)

```cpp
// --- tail attack (spec 2026-10-07-tail-attack §4, C++ only): the TASK word's attack order ---

PT_TEST(communication__test_task_attack_fields_round_trip)
{
    auto t = dec<comm::TaskMsg>(comm::encode_task(0b101, true, 7, 3, true, 63, 0, 65535));
    CHECK_EQ(t.mask, 0b101);
    CHECK(t.has);
    CHECK_EQ(t.x, 7);
    CHECK_EQ(t.y, 3);
    CHECK(t.atk);
    CHECK_EQ(t.ax, 63);
    CHECK_EQ(t.ay, 0);
    CHECK_EQ(t.aid, 65535);
    t = dec<comm::TaskMsg>(comm::encode_task(0b111, false, 9, 9, false, 5, 5, 5));   // atk 0: ax = ay = aid = 0
    CHECK(!t.has);
    CHECK(!t.atk);
    CHECK_EQ(t.ax, 0);
    CHECK_EQ(t.ay, 0);
    CHECK_EQ(t.aid, 0);
    t = dec<comm::TaskMsg>(comm::encode_task(0b010, true, 1, 2));   // child-task's call: no order
    CHECK(!t.atk);
    CHECK_EQ(task_t(comm::encode_task(0b010, true, 1, 2)), (TaskT{0b010, true, 1, 2}));
}

PT_TEST(communication__test_task_attack_layout_and_unused_bits_zero)
{
    const u64 w = comm::encode_task(0b101, true, 63, 63, true, 63, 63, 0xFFFF);
    CHECK_EQ(w >> 43 & 1, u64{1});          // atk 43
    CHECK_EQ(w >> 37 & 0x3F, u64{63});      // ax 42..37
    CHECK_EQ(w >> 31 & 0x3F, u64{63});      // ay 36..31
    CHECK_EQ(w >> 15 & 0xFFFF, u64{0xFFFF});   // aid 30..15
    CHECK_EQ(w & ((ONE << 15) - 1) & ~u64{0x3F}, u64{0});   // 14..6 zero
    for (int bit = 0; bit < 64; ++bit) CHECK(rejected(w ^ (ONE << bit)));
}
```

- [ ] **Step 2: Run them to see them fail**

Run: `bots/ourbot/run_tests.sh communication__test_task_attack`
Expected: compile error (`encode_task` takes 4 arguments, `TaskMsg` has no `atk`).

- [ ] **Step 3: Implement**

`communication.hpp`: replace the encode_task comment + declaration and `TaskMsg`:

```cpp
// Spec 2026-10-06-child-task §1: mask (3 bits: symmetry candidates, bit c = symmetry id c), has (1), x (6), y (6).
// mask is masked to 3 bits, x and y to 6. has = false sends x = y = 0 whatever x and y are (no target).
// Spec 2026-10-07-tail-attack §4: then atk (1), ax (6), ay (6), aid (16): the tail-attack order (E's head at plan
// time and E's id). atk = false sends ax = ay = aid = 0.
std::uint64_t encode_task(int mask, bool has, int x, int y, bool atk = false, int ax = 0, int ay = 0, int aid = 0);
```

```cpp
struct TaskMsg { int mask; bool has; int x, y; bool atk = false; int ax = 0, ay = 0, aid = 0; };   // (8, ...), C++ only
```

Update the payload-bits comment at the top of `communication.hpp` from `TASK 16` to `TASK 45`.

`communication.cpp`:

```cpp
std::uint64_t encode_task(int mask, bool has, int x, int y, bool atk, int ax, int ay, int aid)
{
    return _seal(TYPE_TASK, {{mask, 3}, {has ? 1 : 0, 1}, {has ? x : 0, 6}, {has ? y : 0, 6},
                             {atk ? 1 : 0, 1}, {atk ? ax : 0, 6}, {atk ? ay : 0, 6}, {atk ? aid : 0, 16}});
}
```

```cpp
        case TYPE_TASK:
            return Decoded{TaskMsg{static_cast<int>((word >> 57) & 7), ((word >> 56) & 1) != 0, f6(50), f6(44),
                                   ((word >> 43) & 1) != 0, f6(37), f6(31), static_cast<int>((word >> 15) & 0xFFFF)}};
```

- [ ] **Step 4: Run the tests**

Run: `bots/ourbot/run_tests.sh communication__` then `bots/ourbot/run_tests.sh`
Expected: all pass (the existing `communication__test_task_layout_and_unused_bits_zero` still passes: a no-order word has bits 43..6 zero).

- [ ] **Step 5: Commit**

```bash
git add bots/ourbot/communication.hpp bots/ourbot/communication.cpp bots/ourbot/tests/pt_communication.cp
git commit -m "communication: TASK word gains the tail-attack order (atk, ax, ay, aid)"
```

---

### Task 2: the child's sprint (`attacking::child_body`, `child_sprint`)

**Files:**
- Modify: `bots/ourbot/attacking.hpp`, `bots/ourbot/attacking.cpp` (refactor `sprint_attack_viable`'s body into `_sprint`; add two functions)
- Test: `bots/ourbot/tests/pt_attacking.cp` (append)

**Interfaces:**
- Produces:
  `std::vector<int> attacking::child_body(const std::vector<int>& tiles, int k);` — tail first: `tiles[k-1], ..., tiles[0]`.
  `std::optional<std::vector<int>> attacking::child_sprint(const mapping::Map& m, const std::vector<int>& tiles, int k, int target, int now);`
- `sprint_attack_viable`'s signature and results are unchanged.

- [ ] **Step 1: Write the failing tests** (append to `pt_attacking.cp`)

```cpp
// --- tail attack (spec 2026-10-07-tail-attack §2): the split child's sprint ---

namespace {
// tail first (6,9) (6,10) (5,10) (5,9) (5,8) (5,7), head (5,7) facing north
XYs bent6() { return {{6, 9}, {6, 10}, {5, 10}, {5, 9}, {5, 8}, {5, 7}}; }
}  // namespace

PT_TEST(attacking__test_child_body_is_the_rear_reversed)
{
    CHECK_EQ(attacking::child_body({10, 11, 12, 13, 14}, 3), (std::vector<int>{12, 11, 10}));
    CHECK_EQ(attacking::child_body({10, 11, 12, 13}, 2), (std::vector<int>{11, 10}));
}

PT_TEST(attacking__test_child_sprint_from_the_old_tail)
{
    auto b = tall(6);   // tail (5, 12)
    const int s = enemy_in_view(b.m, 5, 13, 11, 3);
    CHECK(attacking::child_sprint(b.m, b.body, 2, s, NOW) == std::optional<Dirs>(Dirs{S}));
    const int e = enemy_in_view(b.m, 6, 12, 12, 3);
    CHECK(attacking::child_sprint(b.m, b.body, 2, e, NOW) == std::optional<Dirs>(Dirs{E}));
}

PT_TEST(attacking__test_child_sprint_length_two_reaches_one_tile_only)
{
    auto b = tall(6);
    const int t = enemy_in_view(b.m, 5, 14, 11, 3);   // two steps from the old tail
    CHECK(attacking::child_sprint(b.m, b.body, 2, t, NOW) == std::nullopt);   // the 2nd step is paid at length 2
    CHECK(attacking::child_sprint(b.m, b.body, 3, t, NOW) == std::optional<Dirs>(Dirs{S, S}));
}

PT_TEST(attacking__test_child_sprint_not_through_the_parent)
{
    // k = 3: child (6,9) (6,10) (5,10), head (6,9); parent (5,9) (5,8) (5,7). E's head (4,9): the 2-step way
    // W, W crosses the parent's (5,9); every other way is too long for length 3
    auto b = board(bent6(), 12, 20);
    const int t = enemy_in_view(b.m, 4, 9, 11, 3);
    CHECK(attacking::child_sprint(b.m, b.body, 3, t, NOW) == std::nullopt);
    const int e = enemy_in_view(b.m, 8, 9, 12, 3);   // east, clear: E, E
    CHECK(attacking::child_sprint(b.m, b.body, 3, e, NOW) == std::optional<Dirs>(Dirs{E, E}));
}

PT_TEST(attacking__test_child_sprint_bad_k_and_unknown_child_tile)
{
    auto b = tall(6);
    const int t = enemy_in_view(b.m, 5, 13, 11, 3);
    CHECK(attacking::child_sprint(b.m, b.body, 1, t, NOW) == std::nullopt);   // child < 2
    CHECK(attacking::child_sprint(b.m, b.body, 5, t, NOW) == std::nullopt);   // parent < 2
    auto body = b.body;
    body[1] = -1;
    CHECK(attacking::child_sprint(b.m, body, 2, t, NOW) == std::nullopt);
}
```

Name the unknown-tile test `attacking__test_child_sprint_unknown_child_tile` if you split it out; keeping it inside `..._bad_k_and_unknown_child_tile` is fine.

- [ ] **Step 2: Run them to see them fail**

Run: `bots/ourbot/run_tests.sh attacking__test_child`
Expected: compile error (`child_body` / `child_sprint` not declared).

- [ ] **Step 3: Implement**

`attacking.hpp`, after `sprint_attack_viable`:

```cpp
// spec 2026-10-07-tail-attack §2: the child a split of k makes, tail first: tiles[k-1], ..., tiles[0] (its head is
// our old tail tiles[0]).
std::vector<int> child_body(const std::vector<int>& tiles, int k);
// spec 2026-10-07-tail-attack §2: sprint_attack_viable for the child a split of k makes, on its first turn: the BFS
// moves the child's body (not ours), and a sprint that enters a parent tile (tiles[k..], still there: the parent
// does not move on its split turn; our own tiles have occ 0) is skipped. None when k < 2, the parent would keep
// fewer than 2, or a child tile is unknown (-1).
std::optional<std::vector<int>> child_sprint(const mapping::Map& m, const std::vector<int>& tiles, int k, int target,
                                             int now);
```

`attacking.cpp`: move the body of `sprint_attack_viable` into an anonymous-namespace helper with two extra parameters, and make `sprint_attack_viable` call it:

```cpp
namespace {
// sprint_attack_viable's search. vb: the body the BFS moves (nullptr = our real body); forbidden: tiles no sprint
// may enter.
std::optional<std::vector<int>> _sprint(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                                        int target, int now, const pathfinding::VirtualBody* vb,
                                        const std::vector<int>& forbidden)
{
    if (head < 0 || target < 0 || body_tiles.empty()) return std::nullopt;
    if (!(m.occ.at(static_cast<std::size_t>(target)) & 4 && m.is_enemy(target, now, 0))) return std::nullopt;   // bit 2: is_head
    const int max_steps = hp::SPRINT_ATTACK_MAX_STEPS;
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& edge = m.edge;
    std::shared_ptr<pathfinding::Search> s = pathfinding::bfs(m, head, now, {}, max_steps - 1, 0, vb, true);
    std::vector<std::tuple<int, std::vector<int>, std::vector<int>>> cands;   // (steps, path tiles, directions)
    for (int d = 0; d < 4; ++d) {
        const int nb = nbr[static_cast<std::size_t>(target * 4 + d)];
        if (nb < 0 || !s->dist.contains(nb)) continue;
        int d2 = 0;
        bool found = false;
        for (d2 = 0; d2 < 4; ++d2)
            if (nbr[static_cast<std::size_t>(nb * 4 + d2)] == target && edge[static_cast<std::size_t>(nb * 4 + d2)] != 0) {
                found = true;
                break;
            }
        if (!found) continue;
        std::vector<int> tiles = s->path_tiles(nb).value();
        tiles.push_back(target);
        bool crosses = false;
        for (int t : tiles) crosses |= std::find(forbidden.begin(), forbidden.end(), t) != forbidden.end();
        if (crosses) continue;
        std::vector<int> dirs = s->path(nb).value();
        dirs.push_back(d2);
        cands.emplace_back(static_cast<int>(tiles.size()), std::move(tiles), std::move(dirs));
    }
    std::stable_sort(cands.begin(), cands.end(), [](const auto& a, const auto& b) { return std::get<0>(a) < std::get<0>(b); });
    for (const auto& [n, tiles, dirs] : cands)
        if (n <= max_steps && simulate(m, body_tiles, tiles)) return dirs;
    return std::nullopt;
}
}  // namespace

std::optional<std::vector<int>> sprint_attack_viable(const mapping::Map& m, const std::vector<int>& body_tiles,
                                                     int head, int target, int now)
{
    return _sprint(m, body_tiles, head, target, now, nullptr, {});
}

std::vector<int> child_body(const std::vector<int>& tiles, int k)
{
    std::vector<int> c(tiles.begin(), tiles.begin() + k);
    std::reverse(c.begin(), c.end());
    return c;
}

std::optional<std::vector<int>> child_sprint(const mapping::Map& m, const std::vector<int>& tiles, int k, int target,
                                             int now)
{
    const int n = static_cast<int>(tiles.size());
    if (k < 2 || n - k < 2) return std::nullopt;
    const std::vector<int> child = child_body(tiles, k);
    for (int t : child)
        if (t < 0) return std::nullopt;
    const pathfinding::VirtualBody vb(child);
    const std::vector<int> parent(tiles.begin() + k, tiles.end());
    return _sprint(m, child, tiles[0], target, now, &vb, parent);
}
```

`_sprint` is declared before `sprint_attack_viable` but calls `simulate`, which is defined later in the file: add a forward declaration of `simulate` is not needed (it is declared in `attacking.hpp`).

- [ ] **Step 4: Run the tests**

Run: `bots/ourbot/run_tests.sh attacking__` then `bots/ourbot/run_tests.sh`
Expected: all pass. If `attacking__test_child_sprint_not_through_the_parent`'s second check fails, print `child_sprint`'s result and check the layout by hand before changing code: the child's tail (5,10) blocks only step 1, its middle (6,10) steps 1-2.

- [ ] **Step 5: Commit**

```bash
git add bots/ourbot/attacking.hpp bots/ourbot/attacking.cpp bots/ourbot/tests/pt_attacking.cp
git commit -m "attacking: child_sprint, the split child's sprint that never crosses the parent (tail attack §2)"
```

---

### Task 3: `find_tail`, `child_sure`, `hp::TAIL_ATTACK`

**Files:**
- Modify: `bots/ourbot/hyperparameters.hpp` (after `TRADE_ATTACK`, line ~32)
- Modify: `bots/ourbot/tests/pt_fake.hh` (`PT_HP_FIELDS`, add `X(bool, TAIL_ATTACK)` after `X(bool, TRADE_ATTACK)`)
- Modify: `bots/ourbot/attacking.hpp`, `bots/ourbot/attacking.cpp` (include `childtask.hpp`, `actions.hpp` is there)
- Test: `bots/ourbot/tests/pt_attacking.cp` (append)

**Interfaces:**
- Consumes: `child_body`, `child_sprint` (Task 2); `hit_length` (existing); `childtask::ray_hits_child(m, tiles, k, now)`; `actions::may_split(ct, k, false)`; `enemy_length::enemies.table` (id → (last_seen, sure, est_length_min)).
- Produces:
  `struct attacking::TailAttack { int k; int target; int enemy_id; int route_mask; bool sure; };`
  `bool attacking::child_sure(const mapping::Map& m, int child_head, int enemy_id, int k, int now);`
  `std::optional<TailAttack> attacking::find_tail(const unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int now);`
  `hp::TAIL_ATTACK` (bool, true).

- [ ] **Step 1: Write the failing tests** (append to `pt_attacking.cp`)

```cpp
// --- tail attack (spec 2026-10-07-tail-attack §2): find_tail and the sure test ---

namespace {
// A FakeCt for may_split: our length n, one dragon, limit 10.
FakeCt tail_ct(int n) { return FakeCt(12, 20, {5, 7}, n); }

// tail first (4,13) (4,12) (5,12) (5,11) (5,10) (5,9) (5,8) (5,7), head (5,7) facing north. A split of 2 cuts at
// the bend: the parent's tail (5,12) points S down an empty column, so no ray reaches the child (4,13) (4,12).
// E (id 11): head (3,13) right of the child's head, body (3,14) (3,15).
Board bend_with_enemy(int body_segments)
{
    auto b = board({{4, 13}, {4, 12}, {5, 12}, {5, 11}, {5, 10}, {5, 9}, {5, 8}, {5, 7}}, 12, 20);
    enemy_in_view(b.m, 3, 13, 11, 3);
    if (body_segments >= 1) enemy_body_in_view(b.m, 3, 14, 11);
    if (body_segments >= 2) enemy_body_in_view(b.m, 3, 15, 11);
    return b;
}
}  // namespace

PT_TEST(attacking__test_find_tail_smallest_k_by_the_ray)
{
    auto b = tall(6);   // tail (5, 12)
    FakeCt ct = tail_ct(6);
    const int t = enemy_in_view(b.m, 5, 13, 11, 3);
    const auto r = attacking::find_tail(ct, b.m, b.body, NOW);
    CHECK(r.has_value());
    CHECK_EQ(r->k, 2);
    CHECK_EQ(r->target, t);
    CHECK_EQ(r->enemy_id, 11);
    CHECK_EQ(r->route_mask, 1 << S);   // the parent's tail (5,10) points S at the child
    CHECK(!r->sure);                   // one segment in the window, not > 2
}

PT_TEST(attacking__test_find_tail_takes_the_next_k_when_the_smaller_cannot_reach)
{
    auto b = tall(6);
    FakeCt ct = tail_ct(6);
    enemy_in_view(b.m, 5, 14, 11, 3);   // two steps: length 2 can't pay
    const auto r = attacking::find_tail(ct, b.m, b.body, NOW);
    CHECK(r.has_value());
    CHECK_EQ(r->k, 3);
}

PT_TEST(attacking__test_find_tail_payoff)
{
    // tall(8): tail (5,14); E three steps away at (5,17). k = 2, 3 can't reach; k = 4 hits at a' = 3, k = 5 at 5,
    // k = 6 at 6. b = 1: 1 + 1 + 2 - 4 = 0, 1 + 1 + 3 - 5 = 0, 1 + 1 + 3 - 6 < 0: none. b = 2: k = 4 (2 + 1 + 2 - 4 = 1).
    auto b = tall(8);
    FakeCt ct = tail_ct(8);
    enemy_in_view(b.m, 5, 17, 11, 1);
    CHECK(attacking::find_tail(ct, b.m, b.body, NOW) == std::nullopt);
    enemy_length::enemies.table.set(11, {NOW, false, 2});
    const auto r = attacking::find_tail(ct, b.m, b.body, NOW);
    CHECK(r.has_value());
    CHECK_EQ(r->k, 4);
}

PT_TEST(attacking__test_find_tail_longer_enemy_first_within_a_k)
{
    auto b = tall(6);
    FakeCt ct = tail_ct(6);
    enemy_in_view(b.m, 5, 13, 11, 3);
    const int w = enemy_in_view(b.m, 4, 12, 12, 6);
    const auto r = attacking::find_tail(ct, b.m, b.body, NOW);
    CHECK(r.has_value());
    CHECK_EQ(r->k, 2);
    CHECK_EQ(r->target, w);
    CHECK_EQ(r->enemy_id, 12);
}

PT_TEST(attacking__test_find_tail_sure_route_when_no_ray)
{
    auto b = bend_with_enemy(2);   // E: 3 segments in the child's window > k = 2
    FakeCt ct = tail_ct(8);
    const auto r = attacking::find_tail(ct, b.m, b.body, NOW);
    CHECK(r.has_value());
    CHECK_EQ(r->k, 2);
    CHECK_EQ(r->route_mask, 0);
    CHECK(r->sure);
}

PT_TEST(attacking__test_find_tail_not_sure_then_the_next_k_by_the_ray)
{
    // E with 2 segments (== k = 2): k = 2 is not sure and no ray reaches; k = 3 (child (4,13) (4,12) (5,12)) is
    // reached by the parent's tail ray from (5,11), pointing S
    {
        auto b = bend_with_enemy(1);
        FakeCt ct = tail_ct(8);
        const auto r = attacking::find_tail(ct, b.m, b.body, NOW);
        CHECK(r.has_value());
        CHECK_EQ(r->k, 3);
        CHECK_EQ(r->route_mask, 1 << S);
        CHECK(!r->sure);
    }
    pt::reset();
    // fog in the child's window: not sure either
    auto b = bend_with_enemy(2);
    b.m.last_seen[static_cast<std::size_t>(b.m.idx(7, 16))] = -1;
    FakeCt ct = tail_ct(8);
    const auto r = attacking::find_tail(ct, b.m, b.body, NOW);
    CHECK(r.has_value());
    CHECK_EQ(r->k, 3);
    CHECK(!r->sure);
}

PT_TEST(attacking__test_find_tail_off_cases)
{
    {
        auto b = tall(6);
        FakeCt ct = tail_ct(6);
        enemy_in_view(b.m, 5, 13, 11, 3);
        ct.unit_count = 9;   // may_split keeps the last slot: 9 < 10 - 1 is false
        CHECK(attacking::find_tail(ct, b.m, b.body, NOW) == std::nullopt);
        ct.unit_count = 1;
        hp::TAIL_ATTACK = false;
        CHECK(attacking::find_tail(ct, b.m, b.body, NOW) == std::nullopt);
        hp::TAIL_ATTACK = true;
        enemy_length::enemies.table.erase(11);   // no length record
        CHECK(attacking::find_tail(ct, b.m, b.body, NOW) == std::nullopt);
    }
    pt::reset();
    auto b = tall(3);   // L < 4: no k
    FakeCt ct = tail_ct(3);
    enemy_in_view(b.m, 5, 10, 11, 3);
    CHECK(attacking::find_tail(ct, b.m, b.body, NOW) == std::nullopt);
}

PT_TEST(attacking__test_child_sure_counts_each_tile_once_on_a_small_map)
{
    // 5 x 5: the 7 x 7 window wraps onto the whole board; E's 3 tiles count 3 times in the raw 49, once each here
    Board b{see_all(blank(5, 5, NOW)), {}};
    b.m.my_team = 0;
    enemy_in_view(b.m, 1, 1, 11, 3);
    enemy_body_in_view(b.m, 1, 2, 11);
    enemy_body_in_view(b.m, 1, 3, 11);
    const int c = b.m.idx(3, 3);
    CHECK(attacking::child_sure(b.m, c, 11, 2, NOW));    // 3 > 2
    CHECK(!attacking::child_sure(b.m, c, 11, 3, NOW));   // 3 > 3 is false
    CHECK(!attacking::child_sure(b.m, c, 12, 1, NOW));   // another id: no head in the window
}
```

`FakeCt` is in `pt_fake.hh` (already included). `S` and `E` direction ints are the ones the existing tests use.

- [ ] **Step 2: Run them to see them fail**

Run: `bots/ourbot/run_tests.sh attacking__test_find_tail` and `bots/ourbot/run_tests.sh attacking__test_child_sure`
Expected: compile error (`find_tail`, `child_sure`, `hp::TAIL_ATTACK` not declared).

- [ ] **Step 3: Implement**

`hyperparameters.hpp`, after `TRADE_ATTACK`:

```cpp
inline bool TAIL_ATTACK = true;   // tail attack (spec 2026-10-07-tail-attack)
```

`pt_fake.hh`: add `X(bool, TAIL_ATTACK)` to `PT_HP_FIELDS` right after `X(bool, TRADE_ATTACK)` (keep the trailing `\`).

`attacking.hpp`, after `find_trade`:

```cpp
// spec 2026-10-07-tail-attack §2: the split find_tail chose. route_mask: the sonar slots whose ray reaches the child
// (childtask::ray_hits_child; 0 = none); sure: the child's own find_attack will fire (child_sure).
struct TailAttack {
    int k;
    int target;      // E's head tile
    int enemy_id;
    int route_mask;
    bool sure;
};
// spec 2026-10-07-tail-attack §2.4: a new child's first turn sees E as longer than itself, so its find_attack fires:
// every tile of the 7x7 window round child_head (wrapped; each tile once, also on maps under 7 wide or high) is in
// this turn's view, E's head is among them, and E's tiles there (enemy, occ id == enemy_id) number more than k.
// child_head < 0: false.
bool child_sure(const mapping::Map& m, int child_head, int enemy_id, int k, int now);
// spec 2026-10-07-tail-attack §2: the smallest split k (2 .. L-2) whose child can ram an enemy head in view. Within a
// k the enemies go longest first (est_length_min, then tile, descending: find_attack's order); no length record:
// skipped. Accepted when may_split(ct, k, false), child_sprint finds a sprint, the drops pay (b + ceil(b/2) +
// ceil(a/2) - k > 0, a = hit_length of the child's sprint) and the child will act: ray_hits_child != 0 or child_sure.
// No length gate against E: the child may be longer. None: TAIL_ATTACK off, an empty body, an unknown head, L < 4,
// or nothing accepted.
std::optional<TailAttack> find_tail(const unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles,
                                    int now);
```

`attacking.cpp`: add `#include "childtask.hpp"` and `#include <functional>`, `#include <set>`; then:

```cpp
bool child_sure(const mapping::Map& m, int child_head, int enemy_id, int k, int now)
{
    if (child_head < 0) return false;
    const auto [cx, cy] = m.xy(child_head);
    const int r = unswbc::Constants::VISION_RADIUS;
    std::set<int> window;
    for (int dy = -r; dy <= r; ++dy)
        for (int dx = -r; dx <= r; ++dx) window.insert(m.idx(py_mod(cx + dx, m.w), py_mod(cy + dy, m.h)));
    bool head_in = false;
    int segs = 0;
    for (int t : window) {
        const std::size_t i = static_cast<std::size_t>(t);
        if (m.last_seen[i] != now) return false;
        const int v = m.occ[i];
        if (v == 0 || (v >> 5) != enemy_id || !m.is_enemy(t, now, 0)) continue;
        ++segs;
        if (v & 4) head_in = true;
    }
    return head_in && segs > k;
}

std::optional<TailAttack> find_tail(const unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles,
                                    int now)
{
    if (!hp::TAIL_ATTACK || tiles.empty() || tiles.back() < 0) return std::nullopt;
    const auto& table = enemy_length::enemies.table;
    std::vector<std::tuple<int, int, int>> cands;   // (est_length_min, head tile, id)
    for (int t : m.enemy_view) {
        const int v = m.occ.at(static_cast<std::size_t>(t));
        if (!(v & 4)) continue;
        const int id = v >> 5;
        if (table.contains(id)) cands.emplace_back(std::get<2>(table.get(id)), t, id);
    }
    std::sort(cands.begin(), cands.end(), std::greater<>());
    const int L = static_cast<int>(tiles.size());
    for (int k = 2; k <= L - 2; ++k) {
        if (!actions::may_split(ct, k, false)) continue;
        int ray = -1;   // ray_hits_child for this k, once
        for (const auto& [b, target, id] : cands) {
            const auto dirs = child_sprint(m, tiles, k, target, now);
            if (!dirs || dirs->empty()) continue;
            std::vector<int> path;
            int t = tiles[0];
            for (int d : *dirs) {
                t = m.nbr[static_cast<std::size_t>(t * 4 + d)];
                if (t < 0) break;
                path.push_back(t);
            }
            if (t < 0) continue;
            const std::optional<int> a = hit_length(m, child_body(tiles, k), path);
            if (!a) continue;
            if (b + (b + 1) / 2 + (*a + 1) / 2 - k <= 0) continue;   // the drops don't pay for the child
            if (ray < 0) ray = childtask::ray_hits_child(m, tiles, k, now);
            const bool sure = child_sure(m, tiles[0], id, k, now);
            if (ray == 0 && !sure) continue;   // the child would neither hear the order nor attack on its own
            return TailAttack{k, target, id, ray, sure};
        }
    }
    return std::nullopt;
}
```

(`py_mod` is in `pyutil.hpp`, already included. If `childtask.hpp` including `attacking.hpp` ever makes a cycle, it does not today: check with `grep -n include bots/ourbot/childtask.hpp`.)

- [ ] **Step 4: Run the tests**

Run: `bots/ourbot/run_tests.sh attacking__` then `bots/ourbot/run_tests.sh`
Expected: all pass. If a layout test fails, print `find_tail`'s fields and `childtask::ray_hits_child(b.m, b.body, k, NOW)` per k and compare with the comment in the test before touching the code.

- [ ] **Step 5: Commit**

```bash
git add bots/ourbot/hyperparameters.hpp bots/ourbot/tests/pt_fake.hh bots/ourbot/attacking.hpp bots/ourbot/attacking.cpp bots/ourbot/tests/pt_attacking.cp
git commit -m "attacking: find_tail, the smallest split whose child rams an enemy head (ray or sure route), TAIL_ATTACK"
```

---

### Task 4: the order on the wire (`childtask::Order`, `word`, `send`, `receive`)

**Files:**
- Modify: `bots/ourbot/childtask.hpp`, `bots/ourbot/childtask.cpp` (`reset`, `word`, `send`, `receive`)
- Test: `bots/ourbot/tests/pt_childtask.cp` (append)

**Interfaces:**
- Consumes: `communication::encode_task(..., atk, ax, ay, aid)`, `TaskMsg::atk/ax/ay/aid` (Task 1).
- Produces:
  `struct childtask::Order { int round = -1; int target = -1; int id = -1; };`
  `inline childtask::Order childtask::outgoing;` (set by normal_turn, Task 5) and `inline childtask::Order childtask::heard;` (set by receive).
  `std::uint64_t childtask::word(const mapping::Map& m, int candidates, int target, const Order* order = nullptr);`

- [ ] **Step 1: Write the failing tests** (append to `pt_childtask.cp`)

```cpp
// ---- tail attack order (spec 2026-10-07-tail-attack §4-5) ----

PT_TEST(childtask__word_carries_an_order)
{
    const mapping::Map m = seen_board(12, 12);
    const childtask::Order o{NOW, m.idx(9, 4), 300};
    const auto t = std::get<comm::TaskMsg>(*comm::decode(childtask::word(m, 0b010, -1, &o)));
    CHECK(t.atk);
    CHECK_EQ(t.ax, 9);
    CHECK_EQ(t.ay, 4);
    CHECK_EQ(t.aid, 300);
    CHECK(!std::get<comm::TaskMsg>(*comm::decode(childtask::word(m, 0b010, -1))).atk);
}

PT_TEST(childtask__send_carries_the_tail_order_this_round_only)
{
    {
        FakeCt ct(12, 12, {5, 5}, 4);
        const mapping::Map m = seen_board(12, 12);
        childtask::outgoing = childtask::Order{NOW, m.idx(5, 10), 77};
        CHECK(childtask::send(ct, m, split_body(tiles(m, {{5, 8}, {5, 7}, {5, 6}, {5, 5}}), 2), NOW));
        const auto s = sonars(ct);
        CHECK_EQ(dirs_of(s), (std::vector<std::string>{"N", "S"}));
        for (const auto& x : s) {
            CHECK(x.msg.atk);
            CHECK_EQ(x.msg.ax, 5);
            CHECK_EQ(x.msg.ay, 10);
            CHECK_EQ(x.msg.aid, 77);
        }
    }
    pt::reset();
    FakeCt ct(12, 12, {5, 5}, 4);
    const mapping::Map m = seen_board(12, 12);
    childtask::outgoing = childtask::Order{NOW - 1, m.idx(5, 10), 77};   // last round's: not sent
    CHECK(childtask::send(ct, m, split_body(tiles(m, {{5, 8}, {5, 7}, {5, 6}, {5, 5}}), 2), NOW));
    for (const auto& x : sonars(ct)) CHECK(!x.msg.atk);
}

PT_TEST(childtask__send_the_order_with_child_task_off)
{
    FakeCt ct(12, 12, {5, 5}, 4);
    const mapping::Map m = seen_board(12, 12, {{10, 10}});
    hp::CHILD_TASK = false;
    childtask::outgoing = childtask::Order{NOW, m.idx(5, 10), 77};
    CHECK(childtask::send(ct, m, split_body(tiles(m, {{5, 8}, {5, 7}, {5, 6}, {5, 5}}), 2), NOW));
    const auto s = sonars(ct);
    CHECK(!s.empty());
    for (const auto& x : s) {
        CHECK(x.msg.atk);
        CHECK(!x.msg.has);   // no fog target with the child task off
    }
    pt::reset();
    FakeCt ct2(12, 12, {5, 5}, 4);
    const mapping::Map m2 = seen_board(12, 12);
    hp::CHILD_TASK = false;   // and no order: nothing, as before
    CHECK(!childtask::send(ct2, m2, split_body(tiles(m2, {{5, 8}, {5, 7}, {5, 6}, {5, 5}}), 2), NOW));
}

PT_TEST(childtask__receive_keeps_the_order)
{
    FakeCt ct(12, 12, {5, 5});
    mapping::Map m = seen_board(12, 12);
    const childtask::Order o{NOW, m.idx(9, 4), 300};
    ct.sonar_in = {childtask::word(m, 0b111, -1, &o)};
    config::DEBUG = true;
    childtask::receive(ct, m, NOW);
    CHECK_EQ(childtask::heard.round, NOW);
    CHECK_EQ(childtask::heard.target, m.idx(9, 4));
    CHECK_EQ(childtask::heard.id, 300);
    CHECK_EQ(ct.logs, (Strs{"TASK heard 7 none", "TAIL heard 300 9,4"}));
}

PT_TEST(childtask__receive_no_order_and_an_order_off_the_map)
{
    {
        FakeCt ct(12, 12, {5, 5});
        mapping::Map m = seen_board(12, 12);
        ct.sonar_in = {childtask::word(m, 0b111, m.idx(2, 2))};
        childtask::receive(ct, m, NOW);
        CHECK_EQ(childtask::heard.round, -1);
    }
    pt::reset();
    FakeCt ct(12, 12, {5, 5});
    mapping::Map m = seen_board(12, 12);
    ct.sonar_in = {comm::encode_task(0b111, false, 0, 0, true, 40, 3, 9)};   // x 40 off a 12-wide map
    childtask::receive(ct, m, NOW);
    CHECK_EQ(childtask::heard.round, -1);
}
```

- [ ] **Step 2: Run them to see them fail**

Run: `bots/ourbot/run_tests.sh childtask__`
Expected: compile error (`childtask::Order`, `outgoing`, `heard` not declared; `word` takes 3 arguments).

- [ ] **Step 3: Implement**

`childtask.hpp`, after the per-process state block:

```cpp
// spec 2026-10-07-tail-attack §4-5: a tail-attack order. Only the round it carries counts.
struct Order {
    int round = -1;    // parent: the round it split for the tail attack; child: the round it heard the order
    int target = -1;   // E's head tile (parent: at plan time; child: as heard)
    int id = -1;       // E's dragon id
};
inline Order outgoing;   // normal_turn sets it on a tail-attack split; send() adds it to the TASK word that round
inline Order heard;      // receive() sets it from the first TASK word when that word has atk = 1 and an on-map tile
```

Change the `word` declaration and comment:

```cpp
// The TASK word: mask = candidates (0, symmetry off, is sent as 0b111: no information), the target's (x, y) if
// target >= 0, else has = 0. order (spec 2026-10-07-tail-attack §4): atk = 1 with its tile's (x, y) and id; nullptr
// or a target < 0: atk = 0.
std::uint64_t word(const mapping::Map& m, int candidates, int target, const Order* order = nullptr);
```

Add to the `send` comment: `spec 2026-10-07-tail-attack §4: when outgoing.round == now the word carries that order, and it is sent even with hp::CHILD_TASK off (then has = 0: no fog target is computed).` Add to the `receive` comment: `spec 2026-10-07-tail-attack §5: that word's atk = 1 with ax < w and ay < h: heard = {now, m.idx(ax, ay), aid}, DEBUG "TAIL heard <id> <x,y>".`

`childtask.cpp`:

`reset()` gains:

```cpp
    outgoing = Order{};
    heard = Order{};
```

`word`:

```cpp
std::uint64_t word(const mapping::Map& m, int candidates, int t, const Order* order)
{
    const int mask = candidates == 0 ? 0b111 : candidates;
    // keep the existing has / x / y lines here unchanged; then:
    const bool atk = order != nullptr && order->target >= 0;
    const auto [ax, ay] = atk ? m.xy(order->target) : std::tuple<int, int>{0, 0};
    return communication::encode_task(mask, /* existing has */, /* existing x */, /* existing y */, atk, ax, ay,
                                      atk ? order->id : 0);
}
```

Read the current body of `word` first and keep its has / x / y computation exactly; only add the `atk` lines and the four new arguments.

`send`:

```cpp
bool send(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now)
{
    const bool order = outgoing.round == now;   // spec 2026-10-07-tail-attack §4: this turn's tail-attack split
    if ((!hp::CHILD_TASK && !order) || !body.last_action || body.last_action->kind != "split" || body.tiles.empty())
        return false;
    const int slots = ray_hits_child(m, body.tiles, body.last_action->k, now);
    if (slots == 0) {   // only an ungated split (pocket, POCKET, HEAD, queen fallback) or a sure-route tail split
        if (config::DEBUG) ct.output_log("TASK miss", now);
        return false;
    }
    fogclusters::Target t;
    if (hp::CHILD_TASK) t = fogclusters::target(m, body.tiles.back(), symmetry::sym.resolved());
    const std::uint64_t w = word(m, symmetry::sym.candidates, t.tile, order ? &outgoing : nullptr);
    std::string names;
    for (int d = 0; d < 4; ++d)
        if (slots & (1 << d)) {
            ct.send_sonar(movement::DIRS[static_cast<std::size_t>(d)], w);
            names += "NESW"[d];
        }
    const int mask = symmetry::sym.candidates == 0 ? 0b111 : symmetry::sym.candidates;
    if (config::DEBUG) {
        ct.output_log("TASK sent", names, xy_or_none(m, t.tile), mask);
        if (hp::CHILD_TASK)
            ct.output_log("TASK map", m.w, m.h, t.k, sizes_str(t.sizes), fog_hex(m, symmetry::sym.resolved()));
        if (order) ct.output_log("TAIL sent", names, outgoing.id, xy_or_none(m, outgoing.target));
    }
    return true;
}
```

`receive`, inside the loop right after the symmetry / target lines and the existing `TASK heard` log, before `return;`:

```cpp
        if (msg.atk && msg.ax < m.w && msg.ay < m.h) {   // spec 2026-10-07-tail-attack §5
            heard = Order{now, m.idx(msg.ax, msg.ay), msg.aid};
            if (config::DEBUG) ct.output_log("TAIL heard", heard.id, xy_or_none(m, heard.target));
        }
```

- [ ] **Step 4: Run the tests**

Run: `bots/ourbot/run_tests.sh childtask__` then `bots/ourbot/run_tests.sh`
Expected: all pass, the existing childtask tests unchanged (their DEBUG log lists see no `TAIL` lines: no order).

- [ ] **Step 5: Commit**

```bash
git add bots/ourbot/childtask.hpp bots/ourbot/childtask.cpp bots/ourbot/tests/pt_childtask.cp
git commit -m "childtask: the tail-attack order rides in the TASK word (outgoing / heard)"
```

---

### Task 5: wire it into `normal_turn` (parent split + child obeys)

**Files:**
- Modify: `bots/ourbot/attacking.hpp`, `bots/ourbot/attacking.cpp` (add `enemy_head`)
- Modify: `bots/ourbot/normal_turn.cpp` (after the `kill_queen` block, ~line 129-135)
- Test: `bots/ourbot/tests/pt_attacking.cp` (enemy_head), `bots/ourbot/tests/pt_normal_turn.cp` (append)

**Interfaces:**
- Consumes: `attacking::find_tail` (Task 3), `childtask::outgoing` / `childtask::heard` (Task 4), `attacking::sprint_attack_viable`, `attacking::attack`, `actions::split`.
- Produces: `int attacking::enemy_head(const mapping::Map& m, int id, int now);` — enemy `id`'s head tile in this round's view, else -1. Result strings `"attack-tail"`, `"attack-tail-order"`.

- [ ] **Step 1: Write the failing tests**

`pt_attacking.cp` (append):

```cpp
PT_TEST(attacking__test_enemy_head_by_id)
{
    auto b = tall(6);
    const int t = enemy_in_view(b.m, 5, 13, 11, 3);
    enemy_body_in_view(b.m, 5, 14, 11);
    CHECK_EQ(attacking::enemy_head(b.m, 11, NOW), t);
    CHECK_EQ(attacking::enemy_head(b.m, 12, NOW), -1);
    CHECK_EQ(attacking::enemy_head(b.m, 11, NOW + 1), -1);   // seen last round only
}
```

`pt_normal_turn.cp` (append; it already has `fresh()`, `Setup`, `setup`, `with_enemy(body, enemy, id)` and `NOW` = 350; bodies and enemies are listed head first):

```cpp
// --- tail attack (spec 2026-10-07-tail-attack §1, §3, §5) ---

namespace {
// length 6 in a U, head (10,10) facing W, tail (10,11) right below the head:
// (10,10) (11,10) (12,10) (12,11) (11,11) (10,11). Enemy id 7 head (10,12) right below our tail, body (10,13).
// A split of 2 (child (10,11) (11,11), head (10,11)) rams it S in one step; the head's S ray hits the child at once.
const std::vector<XY> U6{{10, 10}, {11, 10}, {12, 10}, {12, 11}, {11, 11}, {10, 11}};
const std::vector<XY> E_BELOW{{10, 12}, {10, 13}};
}  // namespace

PT_TEST(normal_turn__test_tail_attack_splits_before_find_attack)
{
    fresh();
    Setup s = with_enemy(U6, E_BELOW, 7);
    auto& [ct, m, body] = s;
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "attack-tail");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
    CHECK_EQ(childtask::outgoing.round, NOW);
    CHECK_EQ(childtask::outgoing.id, 7);
    CHECK_EQ(childtask::outgoing.target, m.idx(10, 12));
}

PT_TEST(normal_turn__test_tail_attack_off_is_todays_turn)
{
    fresh();
    hp::TAIL_ATTACK = false;
    Setup s = with_enemy(U6, E_BELOW, 7);
    auto& [ct, m, body] = s;
    CHECK(normal_turn::execute_turn(ct, m, body, NOW) != "attack-tail");
    CHECK_EQ(childtask::outgoing.round, -1);
}

PT_TEST(normal_turn__test_child_obeys_the_order_wherever_e_is)
{
    // a length-3 child, head (10,10) facing N, with an order for id 7; E moved: its head is now two tiles north at
    // (10,8) and E (length 2) is shorter than us, so find_attack would not fire: the order wins with no length gate
    fresh();
    Setup s = with_enemy({{10, 10}, {10, 11}, {10, 12}}, {{10, 8}, {11, 8}}, 7);
    auto& [ct, m, body] = s;
    childtask::heard = childtask::Order{NOW, m.idx(10, 7), 7};   // the tile the parent saw
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "attack-tail-order");
    CHECK_EQ(ct.sent, (Strs{"MOVE NN"}));
}

PT_TEST(normal_turn__test_child_without_e_in_view_plays_normally)
{
    {
        fresh();
        Setup s = setup(BODY3);
        auto& [ct, m, body] = s;
        childtask::heard = childtask::Order{NOW, m.idx(3, 3), 7};   // id 7 not in view
        CHECK(normal_turn::execute_turn(ct, m, body, NOW) != "attack-tail-order");
    }
    pt::reset();   // fresh() resets only normal_turn's globals
    fresh();
    Setup s = with_enemy({{10, 10}, {10, 11}, {10, 12}}, {{10, 8}, {11, 8}}, 7);
    auto& [ct, m, body] = s;
    childtask::heard = childtask::Order{NOW - 1, m.idx(10, 8), 7};   // last round's order: ignored
    CHECK(normal_turn::execute_turn(ct, m, body, NOW) != "attack-tail-order");
}
```

`MOVE NN` is how `FakeCt` prints a two-step sprint (see `pt_normal_turn.cp` line ~835).

- [ ] **Step 2: Run them to see them fail**

Run: `bots/ourbot/run_tests.sh attacking__test_enemy_head_by_id` and `bots/ourbot/run_tests.sh normal_turn__test_tail` and `bots/ourbot/run_tests.sh normal_turn__test_child`
Expected: compile error (`enemy_head`), then failures (`execute_turn` never returns the new strings).

- [ ] **Step 3: Implement**

`attacking.hpp`, after `enemy_queen_head`:

```cpp
// spec 2026-10-07-tail-attack §5: enemy `id`'s head tile in view this round, else -1.
int enemy_head(const mapping::Map& m, int id, int now);
```

`attacking.cpp`:

```cpp
int enemy_head(const mapping::Map& m, int id, int now)
{
    for (int t : m.enemy_view) {
        const int v = m.occ.at(static_cast<std::size_t>(t));
        if ((v & 4) && (v >> 5) == id && m.last_seen.at(static_cast<std::size_t>(t)) == now) return t;
    }
    return -1;
}
```

`normal_turn.cpp`, right after the `kill_queen` block and before the `find_attack` block (add `#include "actions.hpp"` if it is not there):

```cpp
    if (childtask::heard.round == now) {   // spec 2026-10-07-tail-attack §5: a tail-attack child obeys, no gates
        const int e = attacking::enemy_head(m, childtask::heard.id, now);
        const auto dirs = e >= 0 ? attacking::sprint_attack_viable(m, tiles, head, e, now) : std::nullopt;
        if (dirs.has_value() && !dirs->empty()) {
            if (config::DEBUG) ct.output_log("TAIL order", now, childtask::heard.id, "hit-try");
            attacking::attack(ct, *dirs);
            return "attack-tail-order";
        }
        if (config::DEBUG) ct.output_log("TAIL order", now, childtask::heard.id, e < 0 ? "lost" : "unreachable");
    }
    {
        const auto t = attacking::find_tail(ct, m, tiles, now);   // spec 2026-10-07-tail-attack §3
        if (t.has_value()) {
            if (config::DEBUG)
                ct.output_log("ATTACK tail", now, t->k, t->enemy_id, m.xy_str(t->target), t->route_mask, t->sure ? 1 : 0);
            childtask::outgoing = childtask::Order{now, t->target, t->enemy_id};
            actions::split(ct, t->k);
            return "attack-tail";
        }
    }
```

- [ ] **Step 4: Run the tests**

Run: `bots/ourbot/run_tests.sh normal_turn__` then `bots/ourbot/run_tests.sh`
Expected: all pass. If an older test now returns `"attack-tail"`, do not change that test's expectation silently: print the layout, and report it (it means a tail split now fires where it didn't; the user decides).

- [ ] **Step 5: Commit**

```bash
git add bots/ourbot/attacking.hpp bots/ourbot/attacking.cpp bots/ourbot/normal_turn.cpp bots/ourbot/tests/pt_attacking.cp bots/ourbot/tests/pt_normal_turn.cp
git commit -m "normal_turn: tail attack after kill_queen; a child obeys its order by enemy id (tail attack §1, §3, §5)"
```

---

### Task 6: game check (no merge)

**Files:** none in the repo (results in `lab/`, git-ignored). Report numbers to the user.

- [ ] **Step 1: Build copies**

```bash
tools/getbot.sh feat/tail-attack lab/opp/tail
touch lab/opp/tail/debug.flag
tools/getbot.sh v30 lab/opp/v30
```

(`debug.flag` in the bot's start dir turns `config::DEBUG` on: `bots/ourbot/config.cpp`.)

- [ ] **Step 2: DEBUG games on the ladder maps** (max 3 jobs: the box has 30 GB)

```bash
env -u PYTHONPATH .venv/bin/python arena/tournament.py lab/opp/tail lab/opp/v30 --mapdir arena/ladder --repeats 2 --jobs 3 --replays --tag tail-check
```

- [ ] **Step 3: Count from the replays' LOG lines** (`tools/replayview/README.md` shows how to print a replay's logs)

Report: `ATTACK tail` count (ray vs sure: the last two fields), `TAIL sent` vs `TAIL heard` (heard rate on the ray route; under 95% = stop and report), `TAIL order hit-try / lost / unreachable`, and for each hit-try whether E died that round (replayview deaths). Also `TASK miss` lines on tail splits (= sure route only).

- [ ] **Step 4: CPU check (sandboxed)**

```bash
env -u PYTHONPATH .venv/bin/python lab/cpucheck/run.py lab/opp/tail lab/opp/v30 --maps arena/ladder/schooltime.map arena/ladder/devil.map maps/help.map --seeds 1 --jobs 3 --tag tail-cpu
```

Expected: no timeouts and no hidden restarts (`lab/cpucheck/out/tail-cpu/summary.md`).

- [ ] **Step 5: Report and stop**

Give the user the numbers above. Do not merge into main and do not upload: the user decides after the check, and the real comparison is on ladder replays.
