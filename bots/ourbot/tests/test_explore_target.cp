// Hand tests for spec docs/specs/2026-10-05-explore-target.md: explore blacklists dead-end targets (A) and keeps
// last round's target (B). Board as in pt_explore: 21x21, every tile and edge seen except the tiles a test marks
// unseen; our head (8, 10), body straight south.
#include "check.hh"
#include "config.hpp"
#include "enemy_length.hpp"
#include "explorer.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "safety.hpp"

using namespace pt;

namespace {
using XYs = std::vector<std::pair<int, int>>;
using explorer::Key;
constexpr int KELP = 2;

mapping::Map make()
{
    mapping::Map m(21, 21);
    m.next_spawn.assign(static_cast<std::size_t>(m.n), -1);
    m.last_seen.assign(static_cast<std::size_t>(m.n), 0);
    see_all(m);
    return m;
}

void unseen(mapping::Map& m, const XYs& xys)
{
    for (const auto& [x, y] : xys) m.last_seen[static_cast<std::size_t>(m.idx(x, y))] = -1;
}

// 7 long, head (8, 10), straight south (as pt_explore's LONG_BODY).
const XYs LONG_BODY = [] {
    XYs v;
    for (int i = 0; i < 7; ++i) v.push_back({8, 16 - i});
    return v;
}();

struct Start {
    mapping::Map m;
    std::vector<int> body;
    int head;
};
Start start(const XYs& unknown = {})
{
    mapping::Map m = make();
    unseen(m, unknown);
    std::vector<int> b = tiles(m, LONG_BODY);
    stamp_self(m, b);
    const int head = m.idx(8, 10);
    return Start{std::move(m), std::move(b), head};
}

// Seals the 1-wide corridor (8, 9) .. (8, 6) north of the head: kelp on its W and E sides and north of (8, 6). The
// only way out is back through our own neck, so stepping N is NO_WAY_BACK (with TRAIL_GAP 1000: no trail round our
// own body counts as room).
void pocket_north(mapping::Map& m)
{
    for (int y = 6; y <= 9; ++y) {
        m.set_edge(m.idx(8, y), W, KELP, -1);
        m.set_edge(m.idx(8, y), E, KELP, -1);
    }
    m.set_edge(m.idx(8, 6), N, KELP, -1);
    hp::TRAIL_GAP = 1000;
}

// An enemy head on (x, y) seen in round now, length 3 (shorter than our 7: enemy_check refuses steps it can reach).
void enemy_head(mapping::Map& m, int x, int y, int now)
{
    m.my_team = 0;
    const std::size_t i = static_cast<std::size_t>(m.idx(x, y));
    m.occ[i] = mapping::pack_occ(1, 1, 0, 9);
    m.last_seen[i] = now;
    m.enemy_view.push_back(static_cast<int>(i));
    enemy_length::enemies.table.set(9, {now, false, 3});
}

// explore_dir's first direction, -1 for None.
int first(const Start& st, int now, int heading = N)
{
    const auto p = explorer::explore_dir(st.m, st.body, st.head, now, heading, policy::NORMAL);
    return p && !p->empty() ? (*p)[0] : -1;
}

Key key(const mapping::Map& m, int x, int y, int cross = -1) { return Key(m.idx(x, y), cross); }

std::map<Key, int> bl(std::initializer_list<std::pair<const Key, int>> kv) { return std::map<Key, int>(kv); }
}  // namespace

// --- A. blacklist ---

PT_TEST(explore_target__dead_end_blacklists_the_candidate_and_its_first_step)
{
    // (8, 7) at 3 and (8, 6) at 4 both start N into the sealed corridor; (13, 10) at 5 starts E
    Start st = start({{8, 7}, {8, 6}, {13, 10}});
    pocket_north(st.m);
    CHECK_EQ(safety::safe_check(st.m, st.body, {st.m.idx(8, 9)}, 1, false, policy::NORMAL), safety::NO_WAY_BACK);
    config::DEBUG = true;
    CHECK_EQ(first(st, 1), E);
    CHECK(explorer::blacklist == bl({{key(st.m, 8, 7), 1}, {key(st.m, 8, 6), 1}}));
    CHECK_EQ(explorer::ally_log.size(), 1u);
    if (!explorer::ally_log.empty()) {
        const PyLogLine& l = explorer::ally_log[0];
        CHECK_EQ(std::get<std::string>(l.at(0)), std::string("EXPLORE black"));
        CHECK_EQ(std::get<int>(l.at(1)), 1);
        CHECK_EQ(std::get<std::string>(l.at(2)), std::string("8,7"));
        CHECK_EQ(std::get<int>(l.at(3)), -1);
        CHECK_EQ(std::get<int>(l.at(4)), 2);
    }
}

PT_TEST(explore_target__blacklist_expires_after_20_rounds)
{
    Start st = start({{8, 7}, {8, 6}, {13, 10}});
    pocket_north(st.m);
    CHECK_EQ(first(st, 1), E);
    CHECK_EQ(explorer::blacklist.at(key(st.m, 8, 7)), 1);
    CHECK_EQ(first(st, 20), E);   // r + 19: still skipped, not tried again
    CHECK(explorer::blacklist == bl({{key(st.m, 8, 7), 1}, {key(st.m, 8, 6), 1}}));
    hp::EXPLORE_STICKY_MARGIN = 0;   // else round 20's target (13, 10) is kept and (8, 7) never tried
    CHECK_EQ(first(st, 21), E);   // r + 20: a candidate again, refused again, blacklisted from round 21
    CHECK(explorer::blacklist == bl({{key(st.m, 8, 7), 21}, {key(st.m, 8, 6), 21}}));
}

PT_TEST(explore_target__enemy_refusal_does_not_blacklist)
{
    // (8, 7) north at 3 starts N onto (8, 9), next to the enemy head (7, 9); (12, 10) east at 4
    Start st = start({{8, 7}, {12, 10}});
    enemy_head(st.m, 7, 9, 1);
    CHECK_EQ(first(st, 1), E);
    CHECK(explorer::blacklist.empty());
}

PT_TEST(explore_target__blacklist_off_at_zero_rounds)
{
    hp::EXPLORE_BLACKLIST_ROUNDS = 0;
    Start st = start({{8, 7}, {8, 6}, {13, 10}});
    pocket_north(st.m);
    CHECK_EQ(first(st, 1), E);
    CHECK(explorer::blacklist.empty());
    explorer::blacklist[key(st.m, 13, 10)] = 2;   // even a stored key is not skipped when off
    CHECK_EQ(first(st, 2), E);
}

PT_TEST(explore_target__blacklisted_keys_do_not_use_up_tries)
{
    // 8 unseen tiles east along y = 10, at 3..10 steps; the 7 nearest are blacklisted, so the 8th is the target
    XYs east;
    for (int x = 11; x <= 18; ++x) east.push_back({x, 10});
    Start st = start(east);
    CHECK_EQ(hp::EXPLORE_TRIES, 7);
    for (int x = 11; x <= 17; ++x) explorer::blacklist[key(st.m, x, 10)] = 1;
    const auto p = explorer::explore_dir(st.m, st.body, st.head, 1, N, policy::NORMAL);
    CHECK(p.has_value());
    if (p) CHECK_EQ(static_cast<int>(p->size()), 10);   // (18, 10): 10 steps
    // control: without the blacklist the nearest, (11, 10), at 3
    explorer::reset();
    fresh_board();
    const auto q = explorer::explore_dir(st.m, st.body, st.head, 2, N, policy::NORMAL);
    CHECK(q.has_value());
    if (q) CHECK_EQ(static_cast<int>(q->size()), 3);
}

PT_TEST(explore_target__blacklisted_head_crossing_is_skipped)
{
    // an unlinked portal E of the head (1 step) is blacklisted: the unseen (8, 7) north at 3 is taken
    Start st = start({{8, 7}});
    st.m.set_edge(st.head, E, 3, 7);
    CHECK_EQ(first(st, 1), E);
    explorer::reset();
    explorer::blacklist[Key(st.head, E)] = 2;
    CHECK_EQ(first(st, 2), N);
}

// --- B. sticky target ---

namespace {
// Round 1: only (12, 10) unseen (E, 4 steps), so it becomes the target; then `more` are marked unseen too.
Start sticky_start(const XYs& more)
{
    Start st = start({{12, 10}});
    CHECK_EQ(first(st, 1), E);
    CHECK(explorer::target == key(st.m, 12, 10));
    CHECK_EQ(explorer::target_round, 1);
    unseen(st.m, more);
    return st;
}
}  // namespace

PT_TEST(explore_target__kept_over_a_candidate_2_steps_closer)
{
    Start st = sticky_start({{8, 8}});   // N, 2 steps
    config::DEBUG = true;
    CHECK_EQ(first(st, 2), E);
    CHECK(explorer::target == key(st.m, 12, 10));
    CHECK_EQ(explorer::target_round, 2);
    CHECK_EQ(explorer::ally_log.size(), 1u);
    if (!explorer::ally_log.empty()) {
        const PyLogLine& l = explorer::ally_log[0];
        CHECK_EQ(std::get<std::string>(l.at(0)), std::string("EXPLORE keep"));
        CHECK_EQ(std::get<int>(l.at(1)), 2);
        CHECK_EQ(std::get<std::string>(l.at(2)), std::string("12,10"));
        CHECK_EQ(std::get<int>(l.at(3)), 4);
        CHECK_EQ(std::get<int>(l.at(4)), 2);
    }
}

PT_TEST(explore_target__dropped_for_a_candidate_3_steps_closer)
{
    Start st = sticky_start({{8, 9}});   // N, 1 step
    config::DEBUG = true;
    CHECK_EQ(first(st, 2), N);
    CHECK(explorer::target == key(st.m, 8, 9));
    CHECK_EQ(explorer::ally_log.size(), 1u);
    if (!explorer::ally_log.empty()) {
        const PyLogLine& l = explorer::ally_log[0];
        CHECK_EQ(std::get<std::string>(l.at(0)), std::string("EXPLORE switch"));
        CHECK_EQ(std::get<std::string>(l.at(2)), std::string("12,10"));
        CHECK_EQ(std::get<std::string>(l.at(4)), std::string("8,9"));
    }
}

PT_TEST(explore_target__dropped_when_seen)
{
    Start st = sticky_start({{8, 8}});
    st.m.last_seen[static_cast<std::size_t>(st.m.idx(12, 10))] = 2;
    CHECK_EQ(first(st, 2), N);
}

PT_TEST(explore_target__dropped_when_blacklisted)
{
    Start st = sticky_start({{8, 8}});
    explorer::blacklist[key(st.m, 12, 10)] = 1;
    CHECK_EQ(first(st, 2), N);
}

PT_TEST(explore_target__dropped_when_out_of_radius)
{
    Start st = sticky_start({{8, 8}});
    hp::EXPLORE_RADIUS = 3;   // (12, 10) is 4 steps
    CHECK_EQ(first(st, 2), N);
}

PT_TEST(explore_target__dropped_unless_returned_the_round_before)
{
    Start st = sticky_start({{8, 8}});
    CHECK_EQ(first(st, 3), N);   // target_round 1 != 3 - 1
}

PT_TEST(explore_target__sticky_off_at_zero_margin)
{
    Start st = sticky_start({{8, 8}});
    hp::EXPLORE_STICKY_MARGIN = 0;
    CHECK_EQ(first(st, 2), N);
}

PT_TEST(explore_target__kept_beyond_the_first_7_candidates)
{
    // round 1: only (8, 4) unseen, 6 steps N. Round 2: 7 tiles 4 steps away fill `tries` before the BFS gets to
    // (8, 4); best 4 > 6 - 3, so (8, 4) is kept, found by running the same search on.
    Start st = start({{8, 4}});
    CHECK_EQ(first(st, 1), N);
    const XYs four{{9, 7}, {7, 7}, {10, 8}, {6, 8}, {12, 10}, {4, 10}, {11, 9}};
    unseen(st.m, four);
    const auto p = explorer::explore_dir(st.m, st.body, st.head, 2, N, policy::NORMAL);
    CHECK(p.has_value());
    if (p) CHECK_EQ(*p, (std::vector<int>{N, N, N, N, N, N}));
    CHECK(explorer::target == key(st.m, 8, 4));
    // control: without the kept target, one of the 4-step tiles
    explorer::reset();
    fresh_board();
    const auto q = explorer::explore_dir(st.m, st.body, st.head, 3, N, policy::NORMAL);
    CHECK(q.has_value());
    if (q) CHECK_EQ(static_cast<int>(q->size()), 4);
}

PT_TEST(explore_target__refused_target_falls_back_with_its_step_refused)
{
    // round 2: an enemy head on (9, 11) refuses the E step (not a dead end: no blacklist). (11, 10) also starts E
    // and sorts first (heading E), so it is skipped; (8, 7) N is taken.
    Start st = sticky_start({{11, 10}, {8, 7}});
    enemy_head(st.m, 9, 11, 2);
    CHECK(safety::enemy_check(st.m, st.m.idx(9, 10), 2, st.body, policy::NORMAL));
    CHECK(!safety::enemy_check(st.m, st.m.idx(8, 9), 2, st.body, policy::NORMAL));
    CHECK_EQ(first(st, 2, E), N);
    CHECK(explorer::target == key(st.m, 8, 7));
    CHECK(explorer::blacklist.empty());
}

PT_TEST(explore_target__dead_end_target_is_blacklisted_with_its_first_step)
{
    // round 1: (8, 6) N at 4 on the open board. Round 2: the corridor is sealed; (8, 7) N at 3 and (12, 10) E at 4.
    // T is kept (best 3 > 4 - 3), refused for no way back: T and (8, 7) are blacklisted, (12, 10) taken.
    Start st = start({{8, 6}});
    CHECK_EQ(first(st, 1), N);
    pocket_north(st.m);
    unseen(st.m, {{8, 7}, {12, 10}});
    CHECK_EQ(first(st, 2), E);
    CHECK(explorer::blacklist == bl({{key(st.m, 8, 6), 2}, {key(st.m, 8, 7), 2}}));
    CHECK(explorer::target == key(st.m, 12, 10));
}
