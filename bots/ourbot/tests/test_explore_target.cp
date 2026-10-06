// Hand tests for spec docs/specs/2026-10-05-explore-target.md: explore blacklists dead-end targets (A) and keeps
// last round's target (B); and spec docs/specs/2026-10-05-explore-probe-blacklist.md (C): a step the portal probe
// refuses blacklists for 10 rounds. Board as in pt_explore: 21x21, every tile and edge seen except the tiles a test
// marks unseen; our head (8, 10), body straight south. A blacklist entry is the round the key is a candidate again.
#include "check.hh"
#include "config.hpp"
#include "enemy_length.hpp"
#include "explorer.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "portalprobe.hpp"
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
// only way out is back through our own neck, so stepping N is DEAD_END (with TRAIL_GAP 1000: no trail round our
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

// #41: the board seen again in round now: every tile seen before (last_seen >= 0) with no dragon on it (never-seen
// tiles and dragon sightings keep theirs). This turn's sprint plan walks only tiles seen this round (spec
// 2026-10-06-sprint-checks-41 §5, §6.3), as a dragon's neighbours always are in a game.
void see_round(mapping::Map& m, int now)
{
    for (std::size_t i = 0; i < m.last_seen.size(); ++i)
        if (m.last_seen[i] >= 0 && m.occ[i] == 0) m.last_seen[i] = now;
}

// explore_dir's first direction, -1 for None. #41: the board is seen in the call's round first (see_round).
int first(Start& st, int now, int heading = N)
{
    see_round(st.m, now);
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
    CHECK_EQ(safety::safe_check(st.m, st.body, {st.m.idx(8, 9)}, 1, false, checks::Room::R1, policy::NORMAL),
             safety::DEAD_END);
    config::DEBUG = true;
    CHECK_EQ(first(st, 1), E);
    CHECK(explorer::blacklist == bl({{key(st.m, 8, 7), 21}, {key(st.m, 8, 6), 21}}));   // until: round 1 + 20
    CHECK_EQ(explorer::ally_log.size(), 1u);
    if (!explorer::ally_log.empty()) {
        const PyLogLine& l = explorer::ally_log[0];
        CHECK_EQ(l.size(), 6u);
        CHECK_EQ(std::get<std::string>(l.at(0)), std::string("EXPLORE black"));
        CHECK_EQ(std::get<int>(l.at(1)), 1);
        CHECK_EQ(std::get<std::string>(l.at(2)), std::string("8,7"));
        CHECK_EQ(std::get<int>(l.at(3)), -1);
        CHECK_EQ(std::get<int>(l.at(4)), 2);
        CHECK_EQ(std::get<std::string>(l.at(5)), std::string("noway"));   // spec explore-probe-blacklist.5
    }
}

PT_TEST(explore_target__blacklist_expires_after_20_rounds)
{
    Start st = start({{8, 7}, {8, 6}, {13, 10}});
    pocket_north(st.m);
    CHECK_EQ(first(st, 1), E);
    CHECK_EQ(explorer::blacklist.at(key(st.m, 8, 7)), 21);
    CHECK_EQ(first(st, 20), E);   // r + 19: still skipped, not tried again
    CHECK(explorer::blacklist == bl({{key(st.m, 8, 7), 21}, {key(st.m, 8, 6), 21}}));
    hp::EXPLORE_STICKY_MARGIN = 0;   // else round 20's target (13, 10) is kept and (8, 7) never tried
    CHECK_EQ(first(st, 21), E);   // r + 20: a candidate again, refused again, blacklisted from round 21 (until 41)
    CHECK(explorer::blacklist == bl({{key(st.m, 8, 7), 41}, {key(st.m, 8, 6), 41}}));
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
    // spec explore-probe-blacklist.4: the switch only stops adding keys. A stored key (e.g. a probe one, until 3) is
    // still skipped at round 2; N is refused for no way back and not blacklisted, so nothing is left.
    explorer::blacklist[key(st.m, 13, 10)] = 3;
    CHECK_EQ(first(st, 2), -1);
    CHECK(explorer::blacklist == bl({{key(st.m, 13, 10), 3}}));
}

PT_TEST(explore_target__blacklisted_keys_do_not_use_up_tries)
{
    // 8 unseen tiles east along y = 10, at 3..10 steps; the 7 nearest are blacklisted, so the 8th is the target
    XYs east;
    for (int x = 11; x <= 18; ++x) east.push_back({x, 10});
    Start st = start(east);
    CHECK_EQ(hp::EXPLORE_TRIES, 7);
    for (int x = 11; x <= 17; ++x) explorer::blacklist[key(st.m, x, 10)] = 21;   // until 21
    see_round(st.m, 1);   // #41: seen in each call's round
    const auto p = explorer::explore_dir(st.m, st.body, st.head, 1, N, policy::NORMAL);
    CHECK(p.has_value());
    if (p) CHECK_EQ(static_cast<int>(p->size()), 10);   // (18, 10): 10 steps
    // control: without the blacklist the nearest, (11, 10), at 3
    explorer::reset();
    fresh_board();
    see_round(st.m, 2);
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
    explorer::blacklist[Key(st.head, E)] = 22;   // until 22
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
    // #41: T (13, 10) E at 5 and the closer candidate (8, 8) N at 2 (were (12, 10) at 4 and (8, 9) at 1). A candidate
    // 1 step away is a never-seen tile next to the head, which this turn's plan can't step onto (stage A walks only
    // tiles seen this round; spec 2026-10-06-sprint-checks-41 §5, §6.3) and which a game never has.
    Start st = start({{13, 10}});
    CHECK_EQ(first(st, 1), E);
    CHECK(explorer::target == key(st.m, 13, 10));
    unseen(st.m, {{8, 8}});   // N, 2 steps
    config::DEBUG = true;
    CHECK_EQ(first(st, 2), N);
    CHECK(explorer::target == key(st.m, 8, 8));
    CHECK_EQ(explorer::ally_log.size(), 1u);
    if (!explorer::ally_log.empty()) {
        const PyLogLine& l = explorer::ally_log[0];
        CHECK_EQ(std::get<std::string>(l.at(0)), std::string("EXPLORE switch"));
        CHECK_EQ(std::get<std::string>(l.at(2)), std::string("13,10"));
        CHECK_EQ(std::get<std::string>(l.at(4)), std::string("8,8"));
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
    explorer::blacklist[key(st.m, 12, 10)] = 21;   // until 21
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
    see_round(st.m, 2);   // #41: seen in each call's round
    const auto p = explorer::explore_dir(st.m, st.body, st.head, 2, N, policy::NORMAL);
    CHECK(p.has_value());
    if (p) CHECK_EQ(*p, (std::vector<int>{N, N, N, N, N, N}));
    CHECK(explorer::target == key(st.m, 8, 4));
    // control: without the kept target, one of the 4-step tiles
    explorer::reset();
    fresh_board();
    see_round(st.m, 3);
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
    CHECK(safety::enemy_check(st.m, st.m.idx(9, 10), 2, st.body, checks::Enemy::E1));
    CHECK(!safety::enemy_check(st.m, st.m.idx(8, 9), 2, st.body, checks::Enemy::E1));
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
    CHECK(explorer::blacklist == bl({{key(st.m, 8, 6), 22}, {key(st.m, 8, 7), 22}}));
    CHECK(explorer::target == key(st.m, 12, 10));
}

PT_TEST(explore__41_kept_target_failing_its_plan_falls_to_the_list)
{
    // #41 (spec 2026-10-06-sprint-checks-41 §6.3): last round's target whose first step passes but whose turn plan is
    // empty falls through to the list. It is not blacklisted, and its first step does not count as refused (B.3 is
    // for first-step refusals only), so a list candidate through that step is planned too.
    // Round 1: (12, 10) E at 4 is the target. Round 2: (11, 10) E at 3 and (8, 7) N at 3 are unseen too; T is kept
    // (best 3 > 4 - 3). The E step's tile (9, 10) was seen last round, not this one, so a plan through E has no step:
    // T and then (11, 10) (the list's first, heading E) are skipped, and (8, 7) is taken.
    Start st = sticky_start({{11, 10}, {8, 7}});
    see_round(st.m, 2);
    st.m.last_seen[static_cast<std::size_t>(st.m.idx(9, 10))] = 1;
    config::DEBUG = true;
    CHECK_EQ(explorer::_refusal(st.m, st.body, st.head, E, 2, policy::NORMAL), explorer::STEP_OK);
    movement::TurnPlan plan;
    const auto p = explorer::explore_dir(st.m, st.body, st.head, 2, E, policy::NORMAL, &plan);
    CHECK(p == std::optional<std::vector<int>>(std::vector<int>{N, N, N}));
    CHECK_EQ(plan.steps, (std::vector<int>{N, N}));   // 7 long: 2 free steps
    CHECK(explorer::target == key(st.m, 8, 7));
    CHECK(explorer::blacklist.empty());
    // #41 fix wave: no "EXPLORE keep" line (T was 4 steps against a best of 3): T was skipped, not kept; the line is
    // for a kept target that is taken (explore_target__kept_over_a_candidate_2_steps_closer)
    const std::vector<PyLogLine> log{
        {std::string("RERANK explore"), 2, std::string("12,10"), -1, std::string("no_step")},
        {std::string("RERANK explore"), 2, std::string("11,10"), -1, std::string("no_step")}};
    CHECK(explorer::ally_log == log);
}

// --- C. probe blacklist (spec docs/specs/2026-10-05-explore-probe-blacklist.md) ---

namespace {
// As start(), but the head on (x, 10), body straight south to (x, 16).
Start start_x(int x, const XYs& unknown)
{
    mapping::Map m = make();
    unseen(m, unknown);
    XYs body;
    for (int i = 0; i < 7; ++i) body.push_back({x, 16 - i});
    std::vector<int> b = tiles(m, body);
    stamp_self(m, b);
    const int head = m.idx(x, 10);
    return Start{std::move(m), std::move(b), head};
}

// The last ally_log line's kind token ("noway" / "probe"), "" when there is no EXPLORE black line.
std::string black_kind()
{
    for (auto it = explorer::ally_log.rbegin(); it != explorer::ally_log.rend(); ++it)
        if (std::get<std::string>(it->at(0)) == "EXPLORE black" && it->size() == 6)
            return std::get<std::string>(it->at(5));
    return "";
}
}  // namespace

PT_TEST(explore_probe__refusal_kinds)
{
    // .1: wall_dirs -> STEP_PROBE (before can_move, which it makes false); avoid_dirs -> STEP_PROBE; else as before
    Start st = start({{8, 7}});
    st.m.set_edge(st.head, E, 3, 7);   // an unlinked portal E of the head
    CHECK_EQ(explorer::_refusal(st.m, st.body, st.head, E, 1, policy::NORMAL), explorer::STEP_OK);
    CHECK_EQ(explorer::_refusal(st.m, st.body, st.head, S, 1, policy::NORMAL), explorer::STEP_REFUSED);   // neck
    portalprobe::probe.wall_dirs = {E};
    CHECK_EQ(explorer::_refusal(st.m, st.body, st.head, E, 1, policy::NORMAL), explorer::STEP_PROBE);
    portalprobe::probe.wall_dirs = {S};   // wall_dirs is checked first, even on a step can_move refuses for itself
    CHECK_EQ(explorer::_refusal(st.m, st.body, st.head, S, 1, policy::NORMAL), explorer::STEP_PROBE);
    portalprobe::probe.wall_dirs.clear();
    portalprobe::probe.avoid_dirs = {N, S};   // avoid_dirs comes after can_move: S stays STEP_REFUSED
    CHECK_EQ(explorer::_refusal(st.m, st.body, st.head, N, 1, policy::NORMAL), explorer::STEP_PROBE);
    CHECK_EQ(explorer::_refusal(st.m, st.body, st.head, S, 1, policy::NORMAL), explorer::STEP_REFUSED);
}

PT_TEST(explore_probe__wall_dirs_crossing_blacklisted_for_10_rounds)
{
    // The edge (8, 10)|(9, 10) is an unlinked portal: (8, 10) cross E at 1, (9, 10) cross W at 4 (N, E, S, W);
    // (8, 4) N at 6. The probe sees a dragon on the E exit: the crossing (the only candidate whose first step is E,
    // since no path starts through an unlinked portal) is blacklisted until 11; the next candidate, first step N, is
    // taken.
    Start st = start({{8, 4}});
    st.m.set_edge(st.head, E, 3, 7);
    portalprobe::probe.wall_dirs = {E};
    config::DEBUG = true;
    CHECK_EQ(first(st, 1), N);
    CHECK(explorer::blacklist == bl({{Key(st.head, E), 11}}));
    CHECK_EQ(explorer::ally_log.size(), 1u);
    if (!explorer::ally_log.empty()) {
        const PyLogLine& l = explorer::ally_log[0];
        CHECK_EQ(l.size(), 6u);
        CHECK_EQ(std::get<std::string>(l.at(0)), std::string("EXPLORE black"));
        CHECK_EQ(std::get<int>(l.at(1)), 1);
        CHECK_EQ(std::get<std::string>(l.at(2)), std::string("8,10"));
        CHECK_EQ(std::get<int>(l.at(3)), E);
        CHECK_EQ(std::get<int>(l.at(4)), 1);
        CHECK_EQ(std::get<std::string>(l.at(5)), std::string("probe"));
    }
    portalprobe::probe.wall_dirs.clear();   // the exchange is over: the E step is open again
    CHECK_EQ(first(st, 10), N);   // r + 9: still skipped
    CHECK_EQ(first(st, 11), E);   // r + 10: a candidate again (1 step: switches from the kept 4-step target)
    CHECK(explorer::blacklist.empty());   // pruned at round 11
}

PT_TEST(explore_probe__avoid_dirs_blacklists_the_same_way)
{
    // A plain step: (8, 7) N at 3 and (8, 6) N at 4 share the first step N the probe's avoid_dirs refuses; both are
    // blacklisted until 11; (13, 10) E at 5 is taken.
    Start st = start({{8, 7}, {8, 6}, {13, 10}});
    portalprobe::probe.avoid_dirs = {N};
    config::DEBUG = true;
    CHECK_EQ(first(st, 1), E);
    CHECK(explorer::blacklist == bl({{key(st.m, 8, 7), 11}, {key(st.m, 8, 6), 11}}));
    CHECK_EQ(black_kind(), std::string("probe"));
    portalprobe::probe.avoid_dirs.clear();
    CHECK_EQ(first(st, 10), E);   // r + 9: still skipped
    hp::EXPLORE_STICKY_MARGIN = 0;   // else round 10's target (13, 10) is kept (3 > 5 - 3)
    CHECK_EQ(first(st, 11), N);   // r + 10: a candidate again
}

PT_TEST(explore_probe__probe_entry_never_shortens_a_dead_end_entry)
{
    // .3: re-blacklisting keeps the later until. In explore_dir a blacklisted key is never a candidate, so only
    // _blacklist itself can meet a key that is already there.
    Start st = start();
    const Key k = key(st.m, 8, 7);
    explorer::_blacklist(k, 1 + hp::EXPLORE_BLACKLIST_ROUNDS);         // dead end at round 1: until 21
    explorer::_blacklist(k, 1 + hp::EXPLORE_PROBE_BLACKLIST_ROUNDS);   // probe at round 1: until 11
    CHECK_EQ(explorer::blacklist.at(k), 21);
    CHECK(explorer::_blacklisted(k, 20));   // r + 19
    CHECK(!explorer::_blacklisted(k, 21));
    explorer::_blacklist(k, 30);   // a later until replaces it
    CHECK_EQ(explorer::blacklist.at(k), 30);
}

PT_TEST(explore_probe__off_at_zero_rounds)
{
    // .4: EXPLORE_PROBE_BLACKLIST_ROUNDS 0 -> a probe refusal is STEP_REFUSED in effect: N refused, not blacklisted
    hp::EXPLORE_PROBE_BLACKLIST_ROUNDS = 0;
    Start st = start({{8, 7}, {8, 6}, {13, 10}});
    portalprobe::probe.avoid_dirs = {N};
    config::DEBUG = true;
    CHECK_EQ(first(st, 1), E);
    CHECK(explorer::blacklist.empty());
    CHECK(explorer::ally_log.empty());
}

PT_TEST(explore_probe__switches_are_independent)
{
    // .4: dead-end blacklisting off, probe blacklisting on: the probe refusal still blacklists
    hp::EXPLORE_BLACKLIST_ROUNDS = 0;
    Start st = start({{8, 7}, {8, 6}, {13, 10}});
    portalprobe::probe.avoid_dirs = {N};
    CHECK_EQ(first(st, 1), E);
    CHECK(explorer::blacklist == bl({{key(st.m, 8, 7), 11}, {key(st.m, 8, 6), 11}}));
}

PT_TEST(explore_probe__kept_target_refused_by_the_probe_is_blacklisted)
{
    // round 1: (12, 10) E at 4 is the target. Round 2: (8, 8) N at 2 (kept: 2 > 4 - 3); the probe refuses E, so T
    // is blacklisted until 12 and N taken.
    Start st = sticky_start({{8, 8}});
    portalprobe::probe.avoid_dirs = {E};
    config::DEBUG = true;
    CHECK_EQ(first(st, 2), N);
    CHECK(explorer::blacklist == bl({{key(st.m, 12, 10), 12}}));
    CHECK(explorer::target == key(st.m, 8, 8));
    CHECK_EQ(black_kind(), std::string("probe"));
}

PT_TEST(explore_probe__g07_two_adjacent_blocked_crossings_are_both_dropped)
{
    // Spec "Why" (g07_max_maze): the edge (8, 10)|(9, 10) is an unlinked portal from both sides and both exits are
    // blocked. Rounds are compressed (the walk from (8, 10) round to (9, 10) is one round) so the target is kept.
    // round 1, head (8, 10): E refused by the probe -> (8, 10) E blacklisted; (9, 10) W (first step N) taken
    Start a = start({{8, 4}});
    a.m.set_edge(a.head, E, 3, 7);
    portalprobe::probe.wall_dirs = {E};
    CHECK_EQ(first(a, 1), N);
    CHECK(explorer::target == key(a.m, 9, 10, W));
    // round 2, head (9, 10): the kept target's W crossing is refused too -> blacklisted; (8, 10) E is still
    // blacklisted, so (8, 4) is the target
    fresh_board();
    Start b = start_x(9, {{8, 4}});
    b.m.set_edge(b.head, W, 3, 7);
    portalprobe::probe.wall_dirs = {W};
    CHECK_EQ(first(b, 2), N);
    CHECK(explorer::target == key(b.m, 8, 4));
    CHECK(explorer::blacklist == bl({{key(a.m, 8, 10, E), 11}, {key(b.m, 9, 10, W), 12}}));
    // round 3, back on (8, 10) with the probe quiet: neither crossing is picked
    fresh_board();
    portalprobe::probe.wall_dirs.clear();
    CHECK_EQ(first(a, 3), N);
    CHECK(explorer::target == key(a.m, 8, 4));
    // round 12: both are candidates again (no kept target: round 3 was the last explore turn); the 1-step
    // crossing is the nearest
    CHECK_EQ(first(a, 12), E);
    CHECK(explorer::target == key(a.m, 8, 10, E));
}
