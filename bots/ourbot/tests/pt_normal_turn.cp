// Port of v22 tests/test_normal_turn.py (40 tests; 39 ported, 1 not ported: see NOT_PORTED).
// Python's autouse fixtures: fresh (actions.take, caches, enemy table: pt::reset) sets normal_turn._first = False
// and calls _load_rest (gone with issue #9); no_pocket sets pocket_left = 0 and unit_limit = 10. pt::reset puts
// unit_limit back to 0, so every test here starts with fresh(), which sets it to 10.
// Issue #9: the first turn runs the normal chain. The tests that set _first = True are rewritten to that rule
// (marked "#9 rewrite"): setup() already gives a fresh process's state (a new Map and SelfBody, one update).
#include "check.hh"
#include "pt_fake.hh"
#include "attacking.hpp"
#include "childtask.hpp"
#include "actions.hpp"
#include "pyfmt.hpp"
#include "communication.hpp"
#include "config.hpp"
#include "distress.hpp"
#include "enemy_length.hpp"
#include "fallback.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "normal_turn.hpp"
#include "pathfinding.hpp"
#include "probable.hpp"
#include "routes.hpp"
#include "safety.hpp"
#include "selfbody.hpp"
#include "splitting.hpp"
#include <algorithm>
#include <optional>
#include <set>
#include <string>
#include <variant>
#include <vector>

using namespace pt;

namespace {

const int NOW = 350;     // SPLIT_UNTIL_ROUND (350): split rule 1 is off
const int EARLY = 20;    // round < SPLIT_UNTIL_ROUND: split rule 1 is on

const std::vector<XY> BODY3{{10, 10}, {10, 11}, {10, 12}};   // head (10, 10) facing north

// The autouse no_pocket fixture (fresh is pt::reset): untagged, below the unit limit as main.py would set it.
void fresh()
{
    normal_turn::pocket_left = 0;
    normal_turn::unit_limit = 10;
}

struct Setup {
    FakeCt ct;
    mapping::Map m;
    selfbody::SelfBody body;
};

FakeCt make_ct(int w, int h, XY head) { return FakeCt(w, h, head, 3, 5, Team::A, D::NORTH, -1); }

Setup setup(const std::vector<XY>& body_xys, const std::set<XY>& pearls = {}, const std::set<XYD>& kelp = {},
            int w = 20, int h = 20)
{
    Setup s{make_ct(w, h, body_xys[0]), mapping::Map(w, h), selfbody::SelfBody()};
    s.ct.set_body(body_xys);
    s.ct.pearls.insert(pearls.begin(), pearls.end());
    s.ct.kelp.insert(kelp.begin(), kelp.end());
    s.m.update(s.ct, NOW);
    s.body.update(s.ct, s.m);
    enemy_length::enemies.update(s.ct, s.m);
    return s;
}

// --- attack

Setup with_enemy(const std::vector<XY>& body_xys, const std::vector<XY>& enemy_xys, int enemy_id,
                 const std::set<XY>& pearls = {})
{
    Setup s{make_ct(20, 20, body_xys[0]), mapping::Map(20, 20), selfbody::SelfBody()};
    s.ct.set_body(body_xys);
    s.ct.place(enemy_xys, enemy_id, Team::B);
    s.ct.pearls.insert(pearls.begin(), pearls.end());
    s.m.update(s.ct, NOW);
    s.body.update(s.ct, s.m);
    enemy_length::enemies.update(s.ct, s.m);
    return s;
}

bool in(const std::string& s, std::initializer_list<const char*> options)
{
    return std::any_of(options.begin(), options.end(), [&](const char* o) { return s == o; });
}

// --- pocket routes: a 1-wide dead end north of the mouth (10, 10): (10, 9), (10, 8), (10, 7), kelp on both
// sides and north of (10, 7). Open ground round the mouth.

const std::vector<XY> DEAD_END{{10, 9}, {10, 8}, {10, 7}};
std::set<XYD> dead_end_kelp()
{
    std::set<XYD> k;
    for (const auto& [x, y] : DEAD_END)
        for (int d : {1, 3}) k.insert({x, y, d});
    k.insert({10, 7, 0});
    return k;
}

// Our dragon on the board; the open ground south of the mouth was seen last round (from (10, 13), as on the way
// in), so the child's way out isn't fog.
Setup pocket_setup(const std::vector<XY>& body_xys, const std::vector<XY>& pearls = {}, int now = EARLY,
                   std::optional<std::set<XYD>> kelp = std::nullopt)
{
    Setup s{make_ct(20, 20, body_xys[0]), mapping::Map(20, 20), selfbody::SelfBody()};
    s.ct.set_body(body_xys);
    s.ct.pearls.insert(pearls.begin(), pearls.end());
    const std::set<XYD> k = kelp ? *kelp : dead_end_kelp();
    s.ct.kelp.insert(k.begin(), k.end());
    s.ct.head_xy = {10, 13};
    s.m.update(s.ct, now - 1);
    s.ct.head_xy = body_xys[0];
    s.m.update(s.ct, now);
    s.body.update(s.ct, s.m);
    enemy_length::enemies.update(s.ct, s.m);
    return s;
}

const std::vector<XY> AT_MOUTH{{10, 10}, {10, 11}};                              // length 2, head on the mouth facing north
const std::vector<XY> IN_4{{10, 8}, {10, 9}, {10, 10}, {10, 11}};                // length 4: 2 of 3 pearls eaten, (10, 7) left
const std::vector<XY> AT_END_5{{10, 7}, {10, 8}, {10, 9}, {10, 10}, {10, 11}};   // length 5: all 3 eaten

// Python's spy_decide counts splitting.decide calls; C++ has no seam. Under config::DEBUG, decide logs
// "SPLIT rule1 ..." when it returns a split and "SPLIT eat-first ..." when rule E blocks it: on the boards
// below (length >= SPLIT_MIN_LEN, round < SPLIT_UNTIL_ROUND, team not full) every call logs one of the two.
int decide_logs(const FakeCt& ct)
{
    return static_cast<int>(std::count_if(ct.logs.begin(), ct.logs.end(), [](const std::string& s) {
        return startswith(s, "SPLIT rule1 ") || startswith(s, "SPLIT eat-first ");
    }));
}

bool any_split_sent(const FakeCt& ct)
{
    return std::any_of(ct.sent.begin(), ct.sent.end(), [](const std::string& s) { return startswith(s, "SPLIT"); });
}

// --- friendly_check: the dead end (10, 9), (10, 8), (10, 7), open north into an ally head on (10, 6) (body
// (11, 6), kelp north and west of it). We are 5 long (2 free steps), head on (10, 9), pearls on (10, 8) and
// (10, 7): the 2-step sprint ends on (10, 7), the ally's last way out.
std::set<XYD> ally_end_kelp()
{
    std::set<XYD> k = dead_end_kelp();
    k.erase({10, 7, 0});
    k.insert({10, 6, 0});
    k.insert({10, 6, 3});
    return k;
}
const std::vector<XY> IN_5{{10, 9}, {10, 10}, {10, 11}, {10, 12}, {11, 12}};   // all in view of the head

// pocket_setup's board (seen last round from (10, 13) too) with the ally on it.
Setup ally_pocket(const std::set<XY>& pearls = {{10, 8}, {10, 7}})
{
    Setup s{make_ct(20, 20, {10, 13}), mapping::Map(20, 20), selfbody::SelfBody()};
    s.ct.set_body(IN_5);
    s.ct.place({{10, 6}, {11, 6}}, 4, Team::A);
    s.ct.pearls.insert(pearls.begin(), pearls.end());
    const std::set<XYD> k = ally_end_kelp();
    s.ct.kelp.insert(k.begin(), k.end());
    s.ct.head_xy = {10, 13};
    s.m.update(s.ct, NOW - 1);
    s.ct.head_xy = IN_5[0];
    s.m.update(s.ct, NOW);
    s.body.update(s.ct, s.m);
    enemy_length::enemies.update(s.ct, s.m);
    CHECK(s.m.ally_heads == std::vector<int>{s.m.idx(10, 6)});
    CHECK(std::find(s.body.tiles.begin(), s.body.tiles.end(), -1) == s.body.tiles.end());
    return s;
}

// A first turn (#9: the normal chain): an ally head on (10, 8) (body (10, 7), kelp east and west of it) has
// (10, 9), our step north, as its last way out. Python set normal_turn._first = True here.
// ally_id (C++ only, spec 2026-10-08-ally-closer-pearl): the ally's id, below our 5 by default.
Setup ally_north(const std::set<XY>& pearls = {}, const std::set<XYD>& kelp = {}, bool ally = true, int ally_id = 4)
{
    Setup s{make_ct(20, 20, BODY3[0]), mapping::Map(20, 20), selfbody::SelfBody()};
    s.ct.set_body(BODY3);
    if (ally) s.ct.place({{10, 8}, {10, 7}}, ally_id, Team::A);   // ally = false: the control board, same kelp
    s.ct.pearls.insert(pearls.begin(), pearls.end());
    s.ct.kelp.insert({{10, 8, 1}, {10, 8, 3}});
    s.ct.kelp.insert(kelp.begin(), kelp.end());
    s.m.update(s.ct, NOW);
    s.body.update(s.ct, s.m);
    enemy_length::enemies.update(s.ct, s.m);
    return s;
}

// --- pearl claims

// What main does before execute_turn: intel.board.update (claims -> last_claims, claims cleared).
void new_turn(FakeCt& ct, mapping::Map& m, int now) { intel::board.update(ct, m, now, normal_turn::POL); }

// Python's decoded word as its tuple repr, e.g. "(5, 10, 9)".
std::string decoded_repr(const communication::Decoded& d)
{
    using namespace communication;
    if (auto* q = std::get_if<QueenPosMsg>(&d)) return py_tuple(TYPE_QUEEN_POS, q->x, q->y, q->r4);
    if (auto* s = std::get_if<StatusMsg>(&d)) return py_tuple(TYPE_STATUS, s->x, s->y, s->length);
    // issue #43: a claim word's tiles flattened into the tuple, e.g. "(5, 10, 9, 12, 10)"
    auto tiles = [](std::string head, const std::vector<std::pair<int, int>>& xys) {
        for (const auto& [x, y] : xys) head += ", " + std::to_string(x) + ", " + std::to_string(y);
        return head + ")";
    };
    if (auto* c = std::get_if<PearlClaimMsg>(&d)) return tiles("(" + std::to_string(TYPE_PEARL_CLAIM), c->xys);
    if (auto* c = std::get_if<QueenClaimMsg>(&d))
        return tiles("(" + std::to_string(TYPE_QUEEN_CLAIM) + ", " + std::to_string(c->qx) + ", " + std::to_string(c->qy)
                         + ", " + std::to_string(c->qr4),
                     c->xys);
    return "<type " + std::to_string(d.index() + 1) + ">";
}

// What main does after execute_turn: body.predict, then intel.board.send; the decoded word (None: nullopt).
std::optional<std::string> sonar_word(FakeCt& ct, mapping::Map& m, selfbody::SelfBody& body, int now)
{
    body.predict(ct, m);
    intel::board.send(ct, m, body, now, normal_turn::POL);
    std::set<std::uint64_t> words;
    for (const std::string& s : ct.sent)
        if (startswith(s, "SONAR")) words.insert(std::stoull(split(s)[2]));
    CHECK(words.size() <= 1u);
    if (words.empty()) return std::nullopt;
    const auto d = communication::decode(*words.begin());
    if (!d) return "<undecodable>";
    return decoded_repr(*d);
}

}  // namespace

PT_TEST(normal_turn__test_attack_comes_first)
{
    // Python patched attacking.find_attack -> [0] and splitting.decide -> 2 on BODY3 at NOW. No seam: decide
    // can't give 2 at length 3 (can_split leaves < 2), so the board is a length-4 dragon at EARLY (rule 1
    // gives 2) with a definitely longer ordinary enemy (id 7, length 5, all in view) head-on north.
    fresh();
    const std::vector<XY> body4{{10, 10}, {10, 11}, {10, 12}, {10, 13}};
    Setup s{make_ct(20, 20, body4[0]), mapping::Map(20, 20), selfbody::SelfBody()};
    auto& [ct, m, body] = s;
    ct.set_body(body4);
    ct.place({{10, 9}, {10, 8}, {10, 7}, {11, 7}, {12, 7}}, 7, Team::B);
    m.update(ct, EARLY);
    body.update(ct, m);
    enemy_length::enemies.update(ct, m);
    CHECK(attacking::find_attack(m, body.tiles, m.idx(10, 10), EARLY, 4) == std::vector<int>{0});   // the patches
    CHECK_EQ(splitting::decide(ct, m, body, EARLY, normal_turn::POL), 2);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "attack");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}

PT_TEST(normal_turn__test_defend_queen_before_pearls)
{
    // Python patched defendqueen.defend -> True (sending nothing). No seam: the board makes the real defend
    // return True. Our queen is heard at (11, 11); an ordinary enemy (id 7, length 2, not longer: no attack)
    // has its head on (11, 10), next to her (length 2 reaches 1 step) and to us. The real defend sends its
    // attack (MOVE E), where the patch sent nothing; the pearl north is not taken.
    fresh();
    Setup s{make_ct(20, 20, BODY3[0]), mapping::Map(20, 20), selfbody::SelfBody()};
    auto& [ct, m, body] = s;
    ct.set_body(BODY3);
    ct.place({{11, 10}, {12, 10}}, 7, Team::B);
    ct.pearls.insert({10, 9});
    m.update(ct, NOW);
    body.update(ct, m);
    enemy_length::enemies.update(ct, m);
    ct.sonar_in = {communication::encode_queen(11, 11, NOW)};
    new_turn(ct, m, NOW);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "defendqueen");
    CHECK_EQ(ct.sent, (Strs{"MOVE E"}));
}

PT_TEST(normal_turn__test_pearl_when_no_split)
{
    fresh();
    auto [ct, m, body] = setup(BODY3, {{10, 8}});   // length 3, round 350: no split rule
    CHECK(in(normal_turn::execute_turn(ct, m, body, NOW), {"route", "pearl"}));
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}

PT_TEST(normal_turn__test_explore_then_fallback)
{
    fresh();
    {
        auto [ct, m, body] = setup(BODY3);   // no pearls; unseen tiles beyond the view
        CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "explore");
    }
    hp::EXPLORE = false;
    fresh_board();
    auto [ct, m, body] = setup(BODY3);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "fallback");
}

// --- child task (spec 2026-10-06-child-task §5): after the remembered pearl, before explore

PT_TEST(normal_turn__test_child_task_wins_over_explore)
{
    fresh();
    auto [ct, m, body] = setup(BODY3);   // unseen tiles beyond the view: explore would run
    childtask::target = m.idx(10, 2);    // 8 north, out of view
    childtask::birth_round = NOW;
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "task");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}

PT_TEST(normal_turn__test_a_pearl_route_wins_over_the_child_task)
{
    fresh();
    auto [ct, m, body] = setup(BODY3, {{12, 10}});
    childtask::target = m.idx(10, 2);
    childtask::birth_round = NOW;
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "route");
    CHECK(!childtask::done);
}

PT_TEST(normal_turn__test_a_done_child_task_falls_to_explore)
{
    fresh();
    auto [ct, m, body] = setup(BODY3);
    childtask::target = m.idx(10, 2);
    childtask::birth_round = NOW - 41;   // 2 x max(20, 20) rounds are over
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "explore");
    CHECK(childtask::done);
}

// --- probable pearl (spec 2026-10-04-probable-pearl): after explore, before fallback

// setup(BODY3) with every tile out of view seen 10 rounds ago (nothing for explore) and a spawn tile 7 north
// not seen for 50 rounds (a rule ii candidate; no pearl seen there, so no route / pearl search takes it).
namespace {
int seen_board_with_stale_spawn(mapping::Map& m)
{
    for (int& r : m.last_seen)
        if (r == -1) r = NOW - 10;
    const int i = m.idx(10, 3);
    m.pearl_tiles.insert(i);
    m.last_seen.at(static_cast<std::size_t>(i)) = NOW - 50;
    return i;
}
}  // namespace

PT_TEST(normal_turn__test_explore_wins_over_probable)
{
    fresh();
    auto [ct, m, body] = setup(BODY3);   // unseen tiles beyond the view
    const int i = m.idx(10, 3);
    m.pearl_tiles.insert(i);
    m.last_seen.at(static_cast<std::size_t>(i)) = NOW - 50;
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "explore");
    CHECK_EQ(probable::target, -1);
}

PT_TEST(normal_turn__test_probable_acts_when_explore_has_nothing)
{
    fresh();
    hp::HEXPLORE = false;   // the old explore has nothing here; the heuristic one still moves (test below)
    auto [ct, m, body] = setup(BODY3);
    const int i = seen_board_with_stale_spawn(m);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "probable");
    CHECK_EQ(probable::target, i);
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}

PT_TEST(normal_turn__test_probable_off_goes_to_fallback)
{
    fresh();
    hp::HEXPLORE = false;
    hp::PROBABLE_PEARL = false;
    auto [ct, m, body] = setup(BODY3);
    seen_board_with_stale_spawn(m);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "fallback");
    CHECK_EQ(probable::target, -1);
}

PT_TEST(normal_turn__test_probable_without_candidate_goes_to_fallback)
{
    fresh();
    hp::HEXPLORE = false;
    auto [ct, m, body] = setup(BODY3);
    for (int& r : m.last_seen)
        if (r == -1) r = NOW - 10;
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "fallback");
    CHECK_EQ(probable::target, -1);
}

// Spec 2026-10-09-heuristic-explore §3 (no threshold): on the board where the old explore has nothing (every tile seen
// 10 rounds ago), the heuristic explore still takes the best end state, so probable doesn't run. With HEXPLORE off the
// same board goes to probable (test_probable_acts_when_explore_has_nothing).
PT_TEST(normal_turn__test_heuristic_explore_moves_where_old_explore_had_nothing)
{
    fresh();
    hp::HEXPLORE = true;
    auto [ct, m, body] = setup(BODY3);
    seen_board_with_stale_spawn(m);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "explore");
    CHECK_EQ(probable::target, -1);
    CHECK_EQ(ct.sent.size(), 1u);
}

// Spec 2026-10-09-heuristic-explore §5-6: HEXPLORE on, explore is heurexplore (DEBUG: one HEXPLORE line, the plan
// sent as it is); off, explorer::explore_dir exactly as before (no HEXPLORE line). Both say "explore". First turn on
// the 20x20 board (only the view seen): the window corners have the most new tiles (33 of their 49) and progress 3
// (4 -> 1 to the fog); the best is (13, 7), ENOPTL 0.150 (the room term: its room search stops short of 20 tiles),
// score 3.3 + 0.75 - 0.15 = 3.9, 48 candidates, ENOPTL computed for 4 (the corners: every other ub is lower). Its
// 6-step path starts N (the heading) and L = 3 walks one free step.
PT_TEST(normal_turn__test_heuristic_explore_switch)
{
    fresh();
    config::DEBUG = true;
    hp::HEXPLORE = true;
    {
        auto [ct, m, body] = setup(BODY3);
        CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "explore");
        CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
        CHECK_EQ(std::count_if(ct.logs.begin(), ct.logs.end(), [](const std::string& l) { return startswith(l, "HEXPLORE"); }), 1);
        CHECK(std::find(ct.logs.begin(), ct.logs.end(), "HEXPLORE " + std::to_string(NOW) + " 13,7 33 0 3 0 0.150 3.900 48 4")
              != ct.logs.end());
    }
    actions::take();
    fresh_board();
    hp::HEXPLORE = false;
    auto [ct, m, body] = setup(BODY3);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "explore");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
    CHECK(std::none_of(ct.logs.begin(), ct.logs.end(), [](const std::string& l) { return startswith(l, "HEXPLORE"); }));
}

PT_TEST(normal_turn__test_split_childs_first_turn_takes_an_adjacent_pearl)
{
    // #9 rewrite: was "first" (the blind first step onto a pearl). Now a fresh process plans: it eats the
    // pearl west of its head (heading north) by route or pearl search.
    fresh();
    auto [ct, m, body] = setup(BODY3, {{9, 10}});
    CHECK(in(normal_turn::execute_turn(ct, m, body, NOW), {"route", "pearl"}));
    CHECK_EQ(ct.sent, (Strs{"MOVE W"}));
}

PT_TEST(normal_turn__test_first_turn_of_the_game_is_cheap_too)
{
    // #9 rewrite: round 0 was "first" (no full planning). Now round 0 runs the chain too: length 3 can't
    // split, so it plans to the pearl 2 north.
    fresh();
    auto [ct, m, body] = setup(BODY3, {{10, 8}});
    // #41: the view is seen in this turn's round. setup() sees it in round NOW (350); a sprint only walks tiles seen
    // this round, so a round-0 turn plans no step: the route was skipped (RERANK route ... no_step) and the pearl only
    // moved by the step(dirs[0]) override, which the pearl's turn plan replaces (spec 2026-10-06-sprint-checks-41
    // §6.2, §7). The assertions below are unchanged.
    for (int& r : m.last_seen)
        if (r == NOW) r = 0;
    CHECK(in(normal_turn::execute_turn(ct, m, body, 0), {"route", "pearl"}));
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}

PT_TEST(normal_turn__test_trapped_without_a_split_sends_nothing)
{
    // length 3 boxed in: kelp N, W, E of the head, neck south
    fresh();
    auto [ct, m, body] = setup(BODY3, {}, {{10, 10, 0}, {10, 10, 1}, {10, 10, 3}});
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "none");
    CHECK_EQ(ct.sent, Strs{});
}

PT_TEST(normal_turn__test_trapped_splits_off_all_but_2_before_dying)
{
    fresh();
    const std::vector<XY> body5{{10, 10}, {10, 11}, {10, 12}, {10, 13}, {10, 14}};
    auto [ct, m, body] = setup(body5, {}, {{10, 10, 0}, {10, 10, 1}, {10, 10, 3}});
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 3"}));
}

PT_TEST(normal_turn__test_first_turn_with_no_legal_step_splits)
{
    // #9 rewrite: was the first turn's own split rule. Now the normal fallback (fallback_dir says SPLIT, the
    // HEAD split) splits off all but 2, as on any turn: length 4 sends SPLIT 2.
    fresh();
    const std::vector<XY> body4{{10, 10}, {10, 11}, {10, 12}, {10, 13}};
    auto [ct, m, body] = setup(body4, {}, {{10, 10, 0}, {10, 10, 1}, {10, 10, 3}});
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
}

// --- distress: the named ally clears the queen's square or dies (spec 2026-10-07-queen-room-tiers-distress A3) ---

namespace {
// Our dragon (id 5, body_xys head first) hears the queen's distress word naming it: her head queen_xys[0] (her body
// placed as dragon 0 of our team), the square on `side` of her head. An enemy (id 11) is placed when given.
Setup distress_setup(const std::vector<XY>& body_xys, const std::vector<XY>& queen_xys, int side,
                     const std::set<XYD>& kelp = {}, const std::set<XY>& pearls = {},
                     const std::vector<XY>& enemy_xys = {})
{
    Setup s{make_ct(20, 20, body_xys[0]), mapping::Map(20, 20), selfbody::SelfBody()};
    s.ct.set_body(body_xys);
    s.ct.place(queen_xys, 0, Team::A);
    if (!enemy_xys.empty()) s.ct.place(enemy_xys, 11, Team::B);
    s.ct.kelp.insert(kelp.begin(), kelp.end());
    s.ct.pearls.insert(pearls.begin(), pearls.end());
    s.ct.sonar_in = {communication::encode_distress(5, queen_xys[0].first, queen_xys[0].second, side)};
    s.m.update(s.ct, NOW);
    s.body.update(s.ct, s.m);
    enemy_length::enemies.update(s.ct, s.m);
    intel::board.update(s.ct, s.m, NOW, normal_turn::POL);
    return s;
}
bool known(const std::vector<int>& tiles) { return std::count(tiles.begin(), tiles.end(), -1) == 0; }
// Length 5, bent so every tile is in view (known): head (10, 10) facing north, tail (9, 13).
const std::vector<XY> BENT5{{10, 10}, {10, 11}, {10, 12}, {10, 13}, {9, 13}};
const std::set<XYD> HEAD_EW_KELP{{10, 10, 1}, {10, 10, 3}};   // only north is open from our head
std::string log_back(const FakeCt& ct) { return ct.logs.empty() ? "" : ct.logs.back(); }
}  // namespace

PT_TEST(normal_turn__test_distress_tail_square_one_step_clears_it)
{
    // BODY3, the queen's head (11, 12) east of our tail: her W side is our tail. f = 1: MOVE N frees it.
    fresh();
    config::DEBUG = true;
    auto s = distress_setup(BODY3, {{11, 12}, {12, 12}, {13, 12}}, 3);
    CHECK(intel::board.distress_order.has_value());
    CHECK_EQ(normal_turn::execute_turn(s.ct, s.m, s.body, NOW), "distress-clear");
    CHECK_EQ(s.ct.sent, (Strs{"MOVE N"}));
    CHECK_EQ(log_back(s.ct), "DISTRESS clear " + std::to_string(NOW) + " 1 1");
}

PT_TEST(normal_turn__test_distress_square_two_from_the_tail_sprints_two_free_steps)
{
    // BENT5 (f = 2): the square (10, 13) is next to the tail, on the queen's W side ((11, 13) her head). One step
    // drops only the tail; two steps (N, N: the first in BFS order) free it.
    fresh();
    config::DEBUG = true;
    auto s = distress_setup(BENT5, {{11, 13}, {12, 13}, {13, 13}}, 3);
    CHECK(known(s.body.tiles));
    CHECK_EQ(normal_turn::execute_turn(s.ct, s.m, s.body, NOW), "distress-clear");
    CHECK_EQ(s.ct.sent, (Strs{"MOVE NN"}));
    CHECK_EQ(log_back(s.ct), "DISTRESS clear " + std::to_string(NOW) + " 2 1");
}

PT_TEST(normal_turn__test_distress_a_pearl_on_the_path_needs_one_more_step)
{
    // Only north is open; a pearl on (10, 9) keeps the tail in place for that step.
    // BODY3 (f = 1): the tail can't be freed: die. BENT5 (f = 2): N, N frees it (no pearl: N alone).
    for (bool pearl : {false, true}) {
        pt::reset();
        fresh();
        config::DEBUG = true;
        const std::set<XY> pearls = pearl ? std::set<XY>{{10, 9}} : std::set<XY>{};
        auto s = distress_setup(BODY3, {{11, 12}, {12, 12}, {13, 12}}, 3, HEAD_EW_KELP, pearls);
        CHECK_EQ(s.m.pearl[static_cast<std::size_t>(s.m.idx(10, 9))] != 0, pearl);
        CHECK_EQ(normal_turn::execute_turn(s.ct, s.m, s.body, NOW), pearl ? "distress-die" : "distress-clear");
        CHECK_EQ(s.ct.sent, pearl ? Strs{} : Strs{"MOVE N"});
        if (pearl) CHECK_EQ(log_back(s.ct), "DISTRESS die " + std::to_string(NOW) + " no-path");
    }
    for (bool pearl : {false, true}) {
        pt::reset();
        fresh();
        const std::set<XY> pearls = pearl ? std::set<XY>{{10, 9}} : std::set<XY>{};
        auto s = distress_setup(BENT5, {{8, 13}, {7, 13}, {6, 13}}, 1, HEAD_EW_KELP, pearls);   // tail on her E
        CHECK(known(s.body.tiles));
        CHECK_EQ(normal_turn::execute_turn(s.ct, s.m, s.body, NOW), "distress-clear");
        CHECK_EQ(s.ct.sent, pearl ? Strs{"MOVE NN"} : Strs{"MOVE N"});
    }
}

PT_TEST(normal_turn__test_distress_head_square_dies)
{
    // The queen's head (11, 10) east of ours: her W side is our head, which no path of f < L steps frees.
    fresh();
    config::DEBUG = true;
    auto s = distress_setup(BODY3, {{11, 10}, {12, 10}, {13, 10}}, 3);
    CHECK_EQ(normal_turn::execute_turn(s.ct, s.m, s.body, NOW), "distress-die");
    CHECK_EQ(s.ct.sent, Strs{});
    CHECK_EQ(log_back(s.ct), "DISTRESS die " + std::to_string(NOW) + " no-path");
}

PT_TEST(normal_turn__test_distress_an_unknown_body_tile_dies)
{
    // Length 5 straight south: the tail (10, 14) is out of view on a fresh process, so it is -1. We die even
    // though the square (our (10, 12), the queen's W side) could be freed.
    fresh();
    config::DEBUG = true;
    auto s = distress_setup({{10, 10}, {10, 11}, {10, 12}, {10, 13}, {10, 14}}, {{11, 12}, {12, 12}, {13, 12}}, 3);
    CHECK(!known(s.body.tiles));
    CHECK_EQ(normal_turn::execute_turn(s.ct, s.m, s.body, NOW), "distress-die");
    CHECK_EQ(s.ct.sent, Strs{});
    CHECK_EQ(log_back(s.ct), "DISTRESS die " + std::to_string(NOW) + " unsure");
}

PT_TEST(normal_turn__test_distress_a_square_not_ours_plays_a_normal_turn)
{
    // The queen's head (15, 15): her N side (15, 14) is not ours. The order is ignored: the normal chain runs.
    fresh();
    config::DEBUG = true;
    auto s = distress_setup(BODY3, {{15, 15}, {15, 16}, {15, 17}}, 0);
    CHECK(intel::board.distress_order.has_value());
    const std::string did = normal_turn::execute_turn(s.ct, s.m, s.body, NOW);
    CHECK(did != "distress-die" && did != "distress-clear");
    CHECK(!s.ct.sent.empty());
    for (const auto& l : s.ct.logs) CHECK(!startswith(l, "DISTRESS"));
}

PT_TEST(normal_turn__test_distress_a_path_through_a_queen_side_is_refused)
{
    // A U of length 4 (f = 1): head (10, 10), (10, 11), (9, 11), tail (9, 10). The queen's head (9, 9): her S side
    // is our tail, her E side (10, 9) is north of our head. N would free the tail first in BFS order, but it enters
    // her side: E is taken. With kelp east of our head, no path is left: die. m.reserved (the ring the queen's
    // position adds) is cleared, so only the escape search's own rule refuses N.
    for (bool east_kelp : {false, true}) {
        pt::reset();
        fresh();
        const std::set<XYD> kelp = east_kelp ? std::set<XYD>{{10, 10, 1}} : std::set<XYD>{};
        auto s = distress_setup({{10, 10}, {10, 11}, {9, 11}, {9, 10}}, {{9, 9}, {9, 8}, {9, 7}}, 2, kelp);
        CHECK(known(s.body.tiles));
        s.m.reserved.clear();
        const distress::Escape e = distress::plan(s.m, s.body.tiles, 4, *intel::board.distress_order, NOW);
        CHECK(e.verdict == (east_kelp ? distress::Verdict::DIE_NO_PATH : distress::Verdict::CLEAR));
        CHECK_EQ(e.dirs, east_kelp ? std::vector<int>{} : std::vector<int>{1});
    }
}

PT_TEST(normal_turn__test_distress_a_longer_safe_path_beats_a_shorter_unsafe_one)
{
    // BENT5 (f = 2), the tail on the queen's E side ((8, 13) her head), only north open. A length-2 enemy head on
    // (10, 8) can reach (10, 9) (E1: we are longer): N alone is unsafe. N, E ends on (11, 9), out of its reach: taken.
    fresh();
    config::DEBUG = true;
    auto s = distress_setup(BENT5, {{8, 13}, {7, 13}, {6, 13}}, 1, HEAD_EW_KELP, {}, {{10, 8}, {10, 7}});
    CHECK(known(s.body.tiles));
    CHECK_EQ(normal_turn::execute_turn(s.ct, s.m, s.body, NOW), "distress-clear");
    CHECK_EQ(s.ct.sent, (Strs{"MOVE NE"}));
    CHECK_EQ(log_back(s.ct), "DISTRESS clear " + std::to_string(NOW) + " 2 1");
}

PT_TEST(normal_turn__test_distress_with_no_safe_path_the_shortest_unsafe_one_is_taken)
{
    // BODY3 (f = 1), the tail on the queen's W side, only north open, the length-2 enemy reaching (10, 9).
    fresh();
    config::DEBUG = true;
    auto s = distress_setup(BODY3, {{11, 12}, {12, 12}, {13, 12}}, 3, HEAD_EW_KELP, {}, {{10, 8}, {10, 7}});
    CHECK_EQ(normal_turn::execute_turn(s.ct, s.m, s.body, NOW), "distress-clear");
    CHECK_EQ(s.ct.sent, (Strs{"MOVE N"}));
    CHECK_EQ(log_back(s.ct), "DISTRESS clear " + std::to_string(NOW) + " 1 0");
}

// --- attack: the enemy queen (head only), then a definitely-longer enemy, then the chase

PT_TEST(normal_turn__test_kills_the_enemy_queen_at_any_length)
{
    // we are team A and the enemy queen is id 1; her head is right in front of ours, and she is longer
    fresh();
    auto [ct, m, body] = with_enemy(BODY3, {{10, 9}, {10, 8}, {10, 7}, {10, 6}, {10, 5}}, 1);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "attack-queen");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}

PT_TEST(normal_turn__test_kills_the_enemy_queen_with_id_0_too)
{
    // spec 2026-10-02-queen-id.md §5.3: we are team A, but on the ladder the enemy queen can hold id 0
    fresh();
    auto [ct, m, body] = with_enemy(BODY3, {{10, 9}, {10, 8}, {10, 7}, {10, 6}, {10, 5}}, 0);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "attack-queen");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}

PT_TEST(normal_turn__test_does_not_attack_an_ordinary_enemy_that_is_not_longer)
{
    fresh();
    auto [ct, m, body] = with_enemy(BODY3, {{10, 9}, {10, 8}}, 7);   // id 7, length 2: not the queen, not longer
    CHECK(!in(normal_turn::execute_turn(ct, m, body, NOW), {"attack", "attack-queen"}));
}

PT_TEST(normal_turn__test_attack_logs_drop_vetoes)
{
    // spec 2026-10-09-attack-enemy-drops §3: id 7 (length 4) right in front is longer, but id 9 is also in view (spec
    // 2026-10-09-near3-enemy-view: anywhere in view counts) and no ally is near: 4 - 3 - 2 - 2 < 0, refused, logged;
    // the turn goes on as with no sprint
    fresh();
    config::DEBUG = true;
    Setup s{make_ct(20, 20, BODY3[0]), mapping::Map(20, 20), selfbody::SelfBody()};
    auto& [ct, m, body] = s;
    ct.set_body(BODY3);
    ct.place({{10, 9}, {10, 8}, {10, 7}, {10, 6}}, 7, Team::B);
    ct.place({{13, 12}, {13, 13}}, 9, Team::B);   // another enemy, shorter, 6 steps from the hit (10, 9)
    m.update(ct, NOW);
    body.update(ct, m);
    enemy_length::enemies.update(ct, m);
    CHECK(!in(normal_turn::execute_turn(ct, m, body, NOW), {"attack", "attack-queen"}));
    CHECK(std::find(ct.logs.begin(), ct.logs.end(), "ATTACK dropveto " + std::to_string(NOW) + " 1") != ct.logs.end());
}

PT_TEST(normal_turn__test_attacks_a_longer_enemy_alone_in_view)
{
    fresh();
    config::DEBUG = true;
    auto [ct, m, body] = with_enemy(BODY3, {{10, 9}, {10, 8}, {10, 7}, {10, 6}}, 7);   // id 7, length 4
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "attack");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
    for (const auto& l : ct.logs) CHECK(l.rfind("ATTACK dropveto", 0) != 0);
}

PT_TEST(normal_turn__test_chases_the_enemy_queen_out_of_reach)
{
    // her head (13, 10) is 3 steps east: a length-3 dragon can't pay for that sprint, so it closes in
    fresh();
    auto [ct, m, body] = with_enemy(BODY3, {{13, 10}, {14, 10}, {15, 10}}, 1);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "chase");
    CHECK_EQ(ct.sent, (Strs{"MOVE E"}));
}

PT_TEST(normal_turn__test_no_chase_with_only_her_body_in_view)
{
    // her head (10, 5) is out of view (5 north); only the tail end of her body is in view
    fresh();
    auto [ct, m, body] = with_enemy(BODY3, {{10, 5}, {10, 6}, {10, 7}}, 1);
    CHECK(!in(normal_turn::execute_turn(ct, m, body, NOW), {"chase", "attack-queen"}));
}

// #41 S4 (spec 2026-10-06-sprint-checks-41 §6.5): the chase's turn plan is none() = E0 F0 R0, so only stage A
// (legality, free steps) limits it. The old chase ignored the queen's head but still refused a sprint end an enemy
// could reach or a dead end.

PT_TEST(normal_turn__41_chase_has_no_end_checks)
{
    // the queen's head (13, 10) is 3 east: out of reach for length 3, so the chase's path is E, E and its one free step
    // ends on (11, 10). A length-1 enemy head on (11, 9) is next to that end (E1 flags it: we outsize it and it
    // reaches the tile); the old chase dropped the sprint there, the new one goes on
    fresh();
    Setup s{make_ct(20, 20, BODY3[0]), mapping::Map(20, 20), selfbody::SelfBody()};
    auto& [ct, m, body] = s;
    ct.set_body(BODY3);
    ct.place({{13, 10}, {14, 10}, {15, 10}}, 1, Team::B);   // the enemy queen
    ct.place({{11, 9}}, 7, Team::B, D::NORTH);              // another enemy: a lone head
    m.update(ct, NOW);
    body.update(ct, m);
    enemy_length::enemies.update(ct, m);
    CHECK(safety::enemy_check(m, m.idx(11, 10), NOW, body.tiles, checks::Enemy::E1));   // the end an E1 check refuses
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "chase");
    CHECK_EQ(ct.sent, (Strs{"MOVE E"}));
}

PT_TEST(normal_turn__41_chase_may_end_in_a_dead_end)
{
    // the same chase inside a sealed 5 x 4 chamber (x 9..13, y 9..12) that holds us and the queen's head: the end
    // (11, 10) leaves under 20 free tiles, a dead end under R1; the old chase's room check refused it, R0 doesn't look
    fresh();
    Setup s{make_ct(20, 20, BODY3[0]), mapping::Map(20, 20), selfbody::SelfBody()};
    auto& [ct, m, body] = s;
    ct.set_body(BODY3);
    ct.place({{13, 10}, {14, 10}, {15, 10}}, 1, Team::B);   // the enemy queen
    for (int x = 9; x <= 13; ++x) ct.kelp.insert({{x, 9, 0}, {x, 12, 2}});    // the chamber's north and south walls
    for (int y = 9; y <= 12; ++y) ct.kelp.insert({{9, y, 3}, {13, y, 1}});    // its west and east walls
    m.update(ct, NOW);
    body.update(ct, m);
    enemy_length::enemies.update(ct, m);
    CHECK_EQ(safety::safe_check(m, body.tiles, {m.idx(11, 10)}, NOW, false, checks::Room::R1, normal_turn::POL),
             safety::DEAD_END);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "chase");
    CHECK_EQ(ct.sent, (Strs{"MOVE E"}));
}

// --- pocket routes (spec docs/specs/2026-10-02-pocket-routes.md §5)

PT_TEST(normal_turn__test_pocket_of_three_from_the_mouth_is_a_route_and_tags)
{
    fresh();
    auto [ct, m, body] = pocket_setup(AT_MOUTH, DEAD_END);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "route");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
    CHECK_EQ(normal_turn::pocket_left, 4);   // 3 steps + the split turn
}

PT_TEST(normal_turn__test_pocket_of_two_is_not_taken)
{
    fresh();
    auto [ct, m, body] = pocket_setup(AT_MOUTH, {DEAD_END[0], DEAD_END[1]});
    CHECK(in(normal_turn::execute_turn(ct, m, body, EARLY), {"explore", "pearl", "fallback"}));
    CHECK(!ct.sent.empty() && ct.sent[0] != "MOVE N");   // never into the corridor
    CHECK_EQ(normal_turn::pocket_left, 0);
}

PT_TEST(normal_turn__test_tagged_takes_the_last_pearl_without_asking_splitting)
{
    // control: untagged, the same board splits by rule 1 (length 4, round < 350)
    fresh();
    {
        auto [ct, m, body] = pocket_setup(IN_4, {{10, 7}});
        CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "split");
        CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
        CHECK(safety::safe_check(m, body.tiles, {}, EARLY, false, checks::Room::R1, normal_turn::POL) != safety::ROOM);
    }
    // tagged: the gate skips decide; the in-pocket re-plan takes the 1-pearl route
    actions::take();
    safety::clear_cache();
    pathfinding::clear_cache();
    config::DEBUG = true;   // spy_decide: decide's DEBUG logs stand in for the call count (see decide_logs)
    normal_turn::pocket_left = 2;
    auto [ct, m, body] = pocket_setup(IN_4, {{10, 7}});
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "route");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
    CHECK_EQ(decide_logs(ct), 0);              // calls == []
    CHECK_EQ(normal_turn::pocket_left, 2);     // refreshed: 1 step + 1
}

PT_TEST(normal_turn__test_tagged_trapped_with_no_pearl_left_does_the_planned_split)
{
    fresh();
    config::DEBUG = true;
    normal_turn::pocket_left = 1;
    auto [ct, m, body] = pocket_setup(AT_END_5);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 3"}));   // the old tail (3 segments) walks out, 2 stay
    CHECK_EQ(normal_turn::pocket_left, 0);
    const std::string want = "POCKET split " + std::to_string(EARLY) + " 3";
    CHECK(std::find(ct.logs.begin(), ct.logs.end(), want) != ct.logs.end());
}

PT_TEST(normal_turn__test_tagged_not_trapped_clears_the_tag_and_runs_the_ordinary_turn)
{
    // no pearls, open ground: no route, safe_check is ROOM -> untagged turn, where split rule 1 (round < 350)
    // gives 2 segments, not the planned split's L - 2 = 3
    fresh();
    const std::vector<XY> body5{{10, 10}, {10, 11}, {10, 12}, {10, 13}, {10, 14}};
    config::DEBUG = true;   // spy_decide: decide's DEBUG logs stand in for the call count (see decide_logs)
    normal_turn::pocket_left = 3;
    auto [ct, m, body] = pocket_setup(body5, {}, EARLY, std::set<XYD>{});
    CHECK(safety::safe_check(m, body.tiles, {}, EARLY, false, checks::Room::R1, normal_turn::POL) == safety::ROOM);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
    CHECK_EQ(decide_logs(ct), 1);              // calls == [1]
    CHECK_EQ(normal_turn::pocket_left, 0);
}

PT_TEST(normal_turn__test_tagged_trapped_split_blocked_clears_the_tag)
{
    fresh();
    config::DEBUG = true;
    normal_turn::pocket_left = 1;
    auto [ct, m, body] = pocket_setup(AT_END_5);
    ct.unit_count = ct.unit_limit;   // the team is full
    CHECK(normal_turn::execute_turn(ct, m, body, EARLY) != "split");
    CHECK(!any_split_sent(ct));
    CHECK_EQ(normal_turn::pocket_left, 0);
    const std::string want = "POCKET split blocked " + std::to_string(EARLY) + " 3";
    CHECK(std::find(ct.logs.begin(), ct.logs.end(), want) != ct.logs.end());
}

PT_TEST(normal_turn__test_no_pocket_route_at_the_unit_limit)
{
    fresh();
    auto [ct, m, body] = pocket_setup(AT_MOUTH, DEAD_END);
    ct.unit_count = ct.unit_limit;
    CHECK(normal_turn::execute_turn(ct, m, body, EARLY) != "route");
    CHECK(!ct.sent.empty() && ct.sent[0] != "MOVE N");
    CHECK_EQ(normal_turn::pocket_left, 0);
}

PT_TEST(normal_turn__test_pocket_routes_off_gives_room_routes_only)
{
    fresh();
    hp::POCKET_ROUTES = false;
    auto [ct, m, body] = pocket_setup(AT_MOUTH, DEAD_END);
    CHECK(normal_turn::execute_turn(ct, m, body, EARLY) != "route");
    CHECK(!ct.sent.empty() && ct.sent[0] != "MOVE N");
    CHECK_EQ(normal_turn::pocket_left, 0);
}

// --- pocket unit cap (spec docs/specs/2026-10-07-pocket-unit-cap.md)

PT_TEST(normal_turn__test_pocket_route_at_the_pocket_unit_cap)
{
    fresh();
    normal_turn::unit_limit = 64;
    auto [ct, m, body] = pocket_setup(AT_MOUTH, DEAD_END);
    ct.unit_limit = 64;
    ct.unit_count = hp::POCKET_MAX_UNITS;
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "route");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
    CHECK_EQ(normal_turn::pocket_left, 4);   // 3 steps + the split turn
}

PT_TEST(normal_turn__test_no_pocket_route_over_the_pocket_unit_cap)
{
    fresh();
    normal_turn::unit_limit = 64;
    auto [ct, m, body] = pocket_setup(AT_MOUTH, DEAD_END);
    ct.unit_limit = 64;
    ct.unit_count = hp::POCKET_MAX_UNITS + 1;   // _below_limit (team < 63) still holds: only the cap stops the route
    CHECK(normal_turn::execute_turn(ct, m, body, EARLY) != "route");
    CHECK(!ct.sent.empty() && ct.sent[0] != "MOVE N");
    CHECK_EQ(normal_turn::pocket_left, 0);
}

PT_TEST(normal_turn__test_tagged_over_the_pocket_unit_cap_keeps_its_pocket_route)
{
    fresh();
    normal_turn::unit_limit = 64;
    normal_turn::pocket_left = 2;
    auto [ct, m, body] = pocket_setup(IN_4, {{10, 7}});
    ct.unit_limit = 64;
    ct.unit_count = hp::POCKET_MAX_UNITS + 1;
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "route");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
    CHECK_EQ(normal_turn::pocket_left, 2);   // re-planned as a POCKET route: 1 step + the split turn (ROOM sets 0)
}

// --- pocket early split (issue #36, spec docs/specs/2026-10-04-pocket-early-split.md): a tagged dragon of length
// L >= 4 with 2+ pearls still ahead on its re-planned route splits off L - 2 instead of sending the route

namespace {
const std::vector<XY> IN_4_AT_9{{10, 9}, {10, 10}, {10, 11}, {10, 12}};   // length 4: (10, 8), (10, 7) ahead
const std::vector<XY> LAST_2{{10, 8}, {10, 7}};

// The route _in_pocket's re-plan gets on this board (the same call it makes).
std::optional<routes::Route> pocket_plan(FakeCt& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now)
{
    const int head = m.idx(ct.head_xy.first, ct.head_xy.second);
    return routes::plan(m, head, now, body.tiles, true, normal_turn::_below_limit(ct), normal_turn::POL);
}

bool any_early_log(const FakeCt& ct)
{
    return std::any_of(ct.logs.begin(), ct.logs.end(),
                       [](const std::string& s) { return startswith(s, "POCKET early"); });
}
}  // namespace

PT_TEST(normal_turn__test_pocket_early_split_at_length_4_with_2_pearls_ahead)
{
    fresh();
    config::DEBUG = true;
    normal_turn::pocket_left = 3;
    auto [ct, m, body] = pocket_setup(IN_4_AT_9, LAST_2);
    const std::optional<routes::Route> r = pocket_plan(ct, m, body, EARLY);
    CHECK(r.has_value() && r->kind == routes::POCKET && r->pearls == 2);
    if (!r) return;
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));   // the old tail (2 segments) walks off, 2 stay on the route
    CHECK_EQ(normal_turn::pocket_left, r->steps + 1);   // the tag is kept, as _send_route would set it
    CHECK_EQ(intel::board.claims, (std::vector<int>{m.idx(10, 8), m.idx(10, 7)}));   // issue #43: both pearls ahead
    CHECK_EQ(intel::board.claims, r->targets);
    const std::string want = "POCKET early " + std::to_string(EARLY) + " 2 2";
    CHECK(std::find(ct.logs.begin(), ct.logs.end(), want) != ct.logs.end());
}

PT_TEST(normal_turn__test_pocket_early_split_at_length_5_gives_a_child_of_3)
{
    fresh();
    config::DEBUG = true;
    normal_turn::pocket_left = 3;
    auto [ct, m, body] = pocket_setup(IN_5, LAST_2);
    const std::optional<routes::Route> r = pocket_plan(ct, m, body, EARLY);
    CHECK(r.has_value() && r->pearls == 2);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 3"}));   // child L - 2 = 3; the parent drops to 2
    const std::string want = "POCKET early " + std::to_string(EARLY) + " 3 2";
    CHECK(std::find(ct.logs.begin(), ct.logs.end(), want) != ct.logs.end());
}

PT_TEST(normal_turn__test_no_pocket_early_split_at_length_3)
{
    // 3 pearls ahead but only 3 long: eat first, the split comes at length 4
    fresh();
    config::DEBUG = true;
    normal_turn::pocket_left = 4;
    auto [ct, m, body] = pocket_setup(BODY3, DEAD_END);
    const std::optional<routes::Route> r = pocket_plan(ct, m, body, EARLY);
    CHECK(r.has_value() && r->pearls == 3);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "route");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
    CHECK(!any_early_log(ct));
}

PT_TEST(normal_turn__test_no_pocket_early_split_with_1_pearl_ahead)
{
    // length 4 with only (10, 7) left: eat it, then the final POCKET split
    fresh();
    config::DEBUG = true;
    normal_turn::pocket_left = 2;
    auto [ct, m, body] = pocket_setup(IN_4, {{10, 7}});
    const std::optional<routes::Route> r = pocket_plan(ct, m, body, EARLY);
    CHECK(r.has_value() && r->pearls == 1);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "route");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
    CHECK(!any_early_log(ct));
}

PT_TEST(normal_turn__test_no_pocket_early_split_when_may_split_is_false)
{
    // Open ground, 2 pearls north: the re-plan is a ROOM route. The team one below the limit (the queen's last
    // slot) makes may_split false: the route is sent. Control: below that, the same board splits early and the
    // ROOM route sets the tag to 0.
    const std::vector<XY> body4{{10, 10}, {10, 11}, {10, 12}, {10, 13}};
    const std::vector<XY> two{{10, 9}, {10, 8}};
    fresh();
    {
        config::DEBUG = true;
        normal_turn::pocket_left = 3;
        auto [ct, m, body] = pocket_setup(body4, two, EARLY, std::set<XYD>{});
        const std::optional<routes::Route> r = pocket_plan(ct, m, body, EARLY);
        CHECK(r.has_value() && r->kind == routes::ROOM && r->pearls == 2);
        CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "split");
        CHECK_EQ(ct.sent, (Strs{"SPLIT 2"}));
        CHECK_EQ(normal_turn::pocket_left, 0);
        if (r) CHECK_EQ(intel::board.claims, std::vector<int>{r->targets.at(0)});   // issue #43: ROOM claims one
    }
    actions::take();
    safety::clear_cache();
    pathfinding::clear_cache();
    normal_turn::pocket_left = 3;
    auto [ct, m, body] = pocket_setup(body4, two, EARLY, std::set<XYD>{});
    ct.unit_count = ct.unit_limit - 1;
    CHECK(!actions::may_split(ct, 2, false));
    const std::optional<routes::Route> r = pocket_plan(ct, m, body, EARLY);
    CHECK(r.has_value() && r->pearls == 2);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "route");
    CHECK(!any_split_sent(ct));
    CHECK(!any_early_log(ct));
}

PT_TEST(normal_turn__test_no_pocket_early_split_when_the_child_is_trapped)
{
    // The dead end one tile longer, to (10, 6), pearls on (10, 7) and (10, 6). Length 4, head (10, 9), tail in a
    // 1-tile alcove (11, 11) with kelp north, east and south of it. Now the 2-long child's head (11, 11) has its
    // own body west and kelp all round, so split_trapped is true and the route is sent. (The first step eats
    // nothing, so the tail leaves the alcove and the route's final POCKET split is not boxed in.)
    fresh();
    config::DEBUG = true;
    normal_turn::pocket_left = 4;
    std::set<XYD> kelp = dead_end_kelp();
    kelp.erase({10, 7, 0});
    kelp.insert({{10, 6, 0}, {10, 6, 1}, {10, 6, 3}});
    kelp.insert({{11, 11, 0}, {11, 11, 1}, {11, 11, 2}});
    auto [ct, m, body] = pocket_setup({{10, 9}, {10, 10}, {10, 11}, {11, 11}}, {{10, 7}, {10, 6}}, EARLY, kelp);
    CHECK(safety::split_trapped(m, body.tiles, 2, EARLY, checks::Room::R1, normal_turn::POL));
    const std::optional<routes::Route> r = pocket_plan(ct, m, body, EARLY);
    CHECK(r.has_value() && r->pearls == 2);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "route");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
    CHECK(!any_early_log(ct));
}

// --- friendly_check (spec docs/specs/2026-10-02-friendly-check.md §5): the chase ignores it (#41 S4: E0 F0 R0); a
// tagged dragon's pocket route checks it too since #41 (S6: friendly on in a pocket; spec
// 2026-10-06-sprint-checks-41 §6.1)

PT_TEST(normal_turn__test_chase_ignores_the_friendly_flag)
{
    // the chase's step east onto (11, 10) takes the last way out of an ally head on (11, 9)
    fresh();
    Setup s{make_ct(20, 20, BODY3[0]), mapping::Map(20, 20), selfbody::SelfBody()};
    auto& [ct, m, body] = s;
    ct.set_body(BODY3);
    ct.place({{13, 10}, {14, 10}, {15, 10}}, 1, Team::B);   // the enemy queen, 3 east
    ct.place({{11, 9}, {11, 8}}, 4, Team::A);
    ct.kelp.insert({{11, 9, 1}, {11, 9, 3}});
    m.update(ct, NOW);
    body.update(ct, m);
    enemy_length::enemies.update(ct, m);
    CHECK(m.ally_heads == std::vector<int>{m.idx(11, 9)});
    CHECK(safety::friendly_check(m, m.idx(11, 10), NOW, body.tiles, checks::Friendly::F1));
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "chase");
    CHECK_EQ(ct.sent, (Strs{"MOVE E"}));
}

PT_TEST(normal_turn__test_tagged_pocket_route_sprint_checks_friendly)
{
    // issue #36: with both pearls ahead the dragon (length 5) splits early instead (child 3); with only (10, 7)
    // left the 1-pearl route is sent, and its sprint still ends on (10, 7)
    // #41 S6: the in-pocket route's turn plan checks friendly now (spec 2026-10-06-sprint-checks-41 §6.1), so that
    // sprint is cut to (10, 8); the early split is unchanged
    fresh();
    {
        normal_turn::pocket_left = 2;
        auto [ct, m, body] = ally_pocket();
        CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "split");
        CHECK_EQ(ct.sent, (Strs{"SPLIT 3"}));
    }
    actions::take();
    safety::clear_cache();
    pathfinding::clear_cache();
    normal_turn::pocket_left = 2;
    auto [ct, m, body] = ally_pocket({{10, 7}});
    // the ally (head (10, 6)) is 1 step from (10, 7), we are 2, but a tagged dragon's route ignores the ally rule
    // (spec 2026-10-08-ally-closer-pearl amendment rule 2)
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "route");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));   // #41 S6: the end on (10, 7) boxes the ally in (was MOVE NN, not cut)
}

PT_TEST(normal_turn__test_send_route_sends_the_sprint_cut_at_the_ally)
{
    fresh();
    auto [ct, m, body] = ally_pocket();
    const int head = m.idx(10, 9);
    const std::optional<routes::Route> r = routes::plan(m, head, NOW, body.tiles, true, true, normal_turn::POL);
    CHECK(r.has_value() && r->path.size() >= 2u && r->path[0] == 0 && r->path[1] == 0);
    if (!r) return;
    CHECK(normal_turn::_send_route(ct, NOW, r));
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));   // untagged default: the end boxing the ally in is cut
    // #41: _send_route has no friendly flag (spec 2026-10-06-sprint-checks-41 §7); it sends r->turn, which plan()
    // already cut (S6: friendly on in a pocket), so the uncut MOVE NN the flag used to give is gone
    CHECK_EQ(r->turn.steps, std::vector<int>{0});
}

PT_TEST(normal_turn__41_send_route_sends_the_plan)
{
    // #41 (not in v22; spec 2026-10-06-sprint-checks-41 §7): _send_route sends r->turn, the plan routes::plan
    // verified, as it is: not r->path, and no sprint of its own (length 5 on open ground would sprint E, E); the
    // claim, the pocket tag and the ROUTE pocket line are as before
    fresh();
    auto [ct, m, body] = setup({{10, 10}, {10, 11}, {10, 12}, {10, 13}, {10, 14}});
    config::DEBUG = true;   // after setup: its SelfBody update logs BODY start under DEBUG
    const int east = 1;
    const int pearl = m.idx(13, 10);
    routes::Route r({east, east, east}, {pearl}, routes::ROOM, 1, 3,
                    {m.idx(10, 12), m.idx(10, 11), m.idx(10, 10), m.idx(11, 10), m.idx(12, 10), pearl}, 1.0 / 3);
    r.turn.steps = {east};
    r.turn.next_dir = east;
    normal_turn::pocket_left = 3;
    CHECK(normal_turn::_send_route(ct, NOW, r));
    CHECK_EQ(ct.sent, (Strs{"MOVE E"}));
    CHECK(ct.logs.empty());
    CHECK_EQ(intel::board.claims, std::vector<int>{pearl});
    CHECK_EQ(normal_turn::pocket_left, 0);   // not a POCKET route: the tag goes
    CHECK_EQ(portalprobe::probe.next_dir, east);
    ct.sent.clear();
    routes::checks = 2;
    r.kind = routes::POCKET;
    CHECK(normal_turn::_send_route(ct, NOW, r));
    CHECK_EQ(ct.sent, (Strs{"MOVE E"}));
    CHECK_EQ(normal_turn::pocket_left, 4);   // steps + 1
    CHECK_EQ(ct.logs, (Strs{"ROUTE pocket " + std::to_string(NOW) + " 1 3 0.333 2"}));
    ct.sent.clear();
    CHECK(!normal_turn::_send_route(ct, NOW, std::nullopt));
    CHECK(ct.sent.empty());
    CHECK_EQ(normal_turn::pocket_left, 4);   // None: the tag is left as it is
}

PT_TEST(normal_turn__41_send_route_sends_nothing_and_claims_nothing_for_an_empty_plan)
{
    // #41 (not in v22; spec 2026-10-06-sprint-checks-41 §7): routes::plan never returns a route with an empty plan,
    // so only a hand-built one gets here. It is treated as None: false, nothing sent, no claim, no ROUTE pocket line,
    // the pocket tag and the probe's next_dir left as they were (an empty plan must never claim a pearl it won't walk)
    fresh();
    auto [ct, m, body] = setup({{10, 10}, {10, 11}, {10, 12}, {10, 13}, {10, 14}});
    config::DEBUG = true;   // after setup: its SelfBody update logs BODY start under DEBUG
    const int east = 1;
    const int pearl = m.idx(13, 10);
    for (int kind : {routes::ROOM, routes::POCKET}) {
        const routes::Route r({east, east, east}, {pearl}, kind, 1, 3,
                              {m.idx(10, 12), m.idx(10, 11), m.idx(10, 10), m.idx(11, 10), m.idx(12, 10), pearl},
                              1.0 / 3);   // r.turn is empty
        CHECK(r.turn.steps.empty());
        normal_turn::pocket_left = 3;
        portalprobe::probe.next_dir = 2;
        CHECK(!normal_turn::_send_route(ct, NOW, r));
        CHECK(ct.sent.empty());
        CHECK(ct.logs.empty());
        CHECK(intel::board.claims.empty());
        CHECK_EQ(normal_turn::pocket_left, 3);
        CHECK_EQ(portalprobe::probe.next_dir, 2);
    }
}

PT_TEST(normal_turn__41_pearl_turn_sends_the_plan)
{
    // #41 (not in v22; spec 2026-10-06-sprint-checks-41 §6.2, §7): the pearl block sends the plan the search handed
    // back, from either search (one TurnPlan for both), and claims the pearl. Routes off, so the pearl block runs.
    fresh();
    hp::ROUTES = false;
    {   // the nearest search: a pearl 2 N
        auto [ct, m, body] = setup(BODY3, {{10, 8}});
        CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "pearl");
        CHECK_EQ(ct.sent, (Strs{"MOVE N"}));   // length 3: one free step
        CHECK_EQ(intel::board.claims, std::vector<int>{m.idx(10, 8)});
    }
    // the remembered search: a pearl 9 N, out of view, seen 2 rounds ago; nothing nearer
    fresh_board();
    intel::board.claims.clear();
    auto [ct, m, body] = setup(BODY3);
    const int far = m.idx(10, 1);
    m.pearl[static_cast<std::size_t>(far)] = 1;
    m.pearl_tiles.insert(far);
    m.last_seen[static_cast<std::size_t>(far)] = NOW - 2;
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "pearl");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
    CHECK_EQ(intel::board.claims, std::vector<int>{far});
}

PT_TEST(normal_turn__test_first_turn_prefers_a_step_that_does_not_box_in_an_ally)
{
    // #9 rewrite: was "first" (the blind step, skipping N for the ally). Now the normal chain explores, and
    // still steps east: N, its heading, boxes the ally in. The old explore's friendly check (HEXPLORE off).
    fresh();
    hp::HEXPLORE = false;
    {
        // control: the same board without the ally, N (the heading) is taken
        auto [ct, m, body] = ally_north({}, {}, false);
        CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "explore");
        CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
    }
    actions::take();
    fresh_board();
    {
        auto [ct, m, body] = ally_north();
        CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "explore");
        CHECK_EQ(ct.sent, (Strs{"MOVE E"}));
    }
    // Spec 2026-10-09-heuristic-explore §4 (HEXPLORE on): only the end state is scored and this turn's steps are not
    // checked, so the best end, the window corner (7, 7) (33 new tiles, ENOPTL 0: it boxes no one in), is walked along
    // its search path, whose first step N closes the ally's last side for this turn.
    actions::take();
    fresh_board();
    hp::HEXPLORE = true;
    auto [ct, m, body] = ally_north();
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "explore");
    CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
}

PT_TEST(normal_turn__test_first_turn_takes_a_pearl_among_the_unflagged_steps_only)
{
    // #9 rewrite: both halves were "first". Now the normal chain plans: the pearl west is eaten (route or
    // pearl search); the pearl on the flagged step N is not stepped onto: the route's first step is east.
    // The middle case explores with the old explore's friendly check (HEXPLORE off; the heuristic explore steps N
    // there, as in test_first_turn_prefers_a_step_that_does_not_box_in_an_ally).
    fresh();
    hp::HEXPLORE = false;
    {
        auto [ct, m, body] = ally_north({{9, 10}});
        CHECK(in(normal_turn::execute_turn(ct, m, body, NOW), {"route", "pearl"}));
        CHECK_EQ(ct.sent, (Strs{"MOVE W"}));
    }
    actions::take();
    fresh_board();
    {
        auto [ct, m, body] = ally_north({{10, 9}});   // the pearl is on the flagged step
        // spec 2026-10-08-ally-closer-pearl §2-§3 + amendment rule 1: plain walks to the pearl tie at 1 and the ally's
        // id 4 is below our 5: neither the route nor the pearl search takes it, so we explore, still east. Was
        // "route" + MOVE E.
        CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "explore");
        CHECK_EQ(ct.sent, (Strs{"MOVE E"}));
    }
    actions::take();
    fresh_board();
    // an ally id above ours (6) leaves the tie to us: the old result, the route's first step is east
    auto [ct, m, body] = ally_north({{10, 9}}, {}, true, 6);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "route");
    CHECK_EQ(ct.sent, (Strs{"MOVE E"}));
}

PT_TEST(normal_turn__test_first_turn_takes_the_flagged_step_when_it_is_the_only_one)
{
    // #9 rewrite: was "first" + MOVE N. Now the normal chain: with kelp east and west of the head, north (the
    // ally's last way out) is the only legal step, and the fallback takes it (the old explore refuses it: HEXPLORE
    // off). The heuristic explore has no friendly filter (spec 2026-10-09-heuristic-explore §1.5): it explores N.
    fresh();
    for (bool hexplore : {false, true}) {
        actions::take();
        fresh_board();
        hp::HEXPLORE = hexplore;
        auto [ct, m, body] = ally_north({}, {{10, 10, 1}, {10, 10, 3}});
        CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), hexplore ? "explore" : "fallback");
        CHECK_EQ(ct.sent, (Strs{"MOVE N"}));
    }
}

// --- pearl claims (spec docs/specs/2026-10-02-pearl-claims.md §2, §3)

PT_TEST(normal_turn__test_a_sent_route_claims_its_first_pearl)
{
    fresh();
    hp::POCKET_CLAIM_ALL = false;   // issue #43 off: v22's single claim
    auto [ct, m, body] = pocket_setup(AT_MOUTH, DEAD_END);
    new_turn(ct, m, EARLY);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "route");
    CHECK_EQ(intel::board.claims, std::vector<int>{m.idx(10, 9)});
    CHECK_EQ(sonar_word(ct, m, body, EARLY), std::optional<std::string>(py_tuple(communication::TYPE_PEARL_CLAIM, 10, 9)));
}

// issue #43: a POCKET route claims every target, in route order
PT_TEST(normal_turn__test_a_sent_pocket_route_claims_every_pearl)
{
    fresh();
    auto [ct, m, body] = pocket_setup(AT_MOUTH, DEAD_END);
    new_turn(ct, m, EARLY);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "route");
    CHECK_EQ(intel::board.claims, (std::vector<int>{m.idx(10, 9), m.idx(10, 8), m.idx(10, 7)}));
    CHECK_EQ(sonar_word(ct, m, body, EARLY), std::optional<std::string>("(5, 10, 9, 10, 8, 10, 7)"));
}

PT_TEST(normal_turn__test_a_tagged_pocket_route_claims_too)
{
    fresh();
    normal_turn::pocket_left = 2;
    auto [ct, m, body] = pocket_setup(IN_4, {{10, 7}});
    new_turn(ct, m, EARLY);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "route");
    CHECK_EQ(intel::board.claims, std::vector<int>{m.idx(10, 7)});
}

PT_TEST(normal_turn__test_a_sent_pearl_move_claims_its_pearl)
{
    fresh();
    hp::ROUTES = false;
    auto [ct, m, body] = setup(BODY3, {{10, 8}});
    new_turn(ct, m, NOW);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "pearl");
    CHECK_EQ(intel::board.claims, std::vector<int>{m.idx(10, 8)});
}

PT_TEST(normal_turn__test_a_remembered_pearl_move_claims_its_pearl)
{
    fresh();
    hp::ROUTES = false;
    auto [ct, m, body] = setup(BODY3, {{10, 7}});   // seen, 3 north
    ct.pearls.clear();
    hp::PEARL_RADIUS = 2;                            // beyond the near search: the remembered one
    new_turn(ct, m, NOW);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "pearl");
    CHECK_EQ(intel::board.claims, std::vector<int>{m.idx(10, 7)});
}

PT_TEST(normal_turn__test_explore_fallback_attack_and_split_claim_nothing)
{
    fresh();
    {
        auto [ct, m, body] = setup(BODY3);
        new_turn(ct, m, NOW);
        CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "explore");
        CHECK(intel::board.claims.empty());
    }
    hp::EXPLORE = false;
    fresh_board();
    {
        auto [ct, m, body] = setup(BODY3);
        new_turn(ct, m, NOW);
        CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "fallback");
        CHECK(intel::board.claims.empty());
    }
    // Python patched splitting.decide -> 2, then also attacking.find_attack -> [0], on BODY3 with a pearl
    // (10, 9) at NOW. No seam: decide can't give 2 at length 3, so both boards are a length-4 dragon at EARLY
    // (rule 1 gives 2; rule E: 1 head pearl - 0 tail pearls is within the margin), the second with a
    // definitely longer ordinary enemy (id 7, length 5, all in view) whose head is next to ours, east.
    const std::vector<XY> body4{{10, 10}, {10, 11}, {10, 12}, {10, 13}};
    fresh_board();
    {
        Setup s{make_ct(20, 20, body4[0]), mapping::Map(20, 20), selfbody::SelfBody()};
        auto& [ct, m, body] = s;
        ct.set_body(body4);
        ct.pearls.insert({10, 9});
        m.update(ct, EARLY);
        body.update(ct, m);
        enemy_length::enemies.update(ct, m);
        new_turn(ct, m, EARLY);
        CHECK_EQ(splitting::decide(ct, m, body, EARLY, normal_turn::POL), 2);   // the patch
        CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "split");
        CHECK(intel::board.claims.empty());
    }
    fresh_board();
    {
        Setup s{make_ct(20, 20, body4[0]), mapping::Map(20, 20), selfbody::SelfBody()};
        auto& [ct, m, body] = s;
        ct.set_body(body4);
        ct.place({{11, 10}, {12, 10}, {13, 10}, {13, 9}, {13, 8}}, 7, Team::B);
        ct.pearls.insert({10, 9});
        m.update(ct, EARLY);
        body.update(ct, m);
        enemy_length::enemies.update(ct, m);
        new_turn(ct, m, EARLY);
        // a patch (its [0] was north; the enemy is east here because the pearl is north)
        CHECK(attacking::find_attack(m, body.tiles, m.idx(10, 10), EARLY, 4) == std::vector<int>{1});
        CHECK_EQ(splitting::decide(ct, m, body, EARLY, normal_turn::POL), 2);                          // the other
        CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "attack");
        CHECK(intel::board.claims.empty());
    }
}

PT_TEST(normal_turn__test_first_turn_claims_nothing)
{
    // #9 rewrite: the first turn ("first") claimed nothing. Now it is an ordinary turn: the pearl west is
    // taken by route or pearl search, and that claims it, as on any turn.
    fresh();
    auto [ct, m, body] = setup(BODY3, {{9, 10}});
    new_turn(ct, m, NOW);
    CHECK(in(normal_turn::execute_turn(ct, m, body, NOW), {"route", "pearl"}));
    CHECK_EQ(intel::board.claims, std::vector<int>{m.idx(9, 10)});
}

PT_TEST(normal_turn__test_last_claim_rolls_over_and_our_own_claim_coming_back_is_ignored)
{
    fresh();
    auto [ct, m, body] = pocket_setup(AT_MOUTH, DEAD_END);
    new_turn(ct, m, EARLY);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "route");
    const std::vector<int> ps{m.idx(10, 9), m.idx(10, 8), m.idx(10, 7)};   // issue #43: the whole pocket
    // next turn: an ally (or our own ray) claims the same pearls: first claim heard wins, ours
    ct.sonar_in = {communication::encode_claim({{10, 9}, {10, 7}}), communication::encode_claim({{3, 3}})};
    new_turn(ct, m, EARLY + 1);
    CHECK_EQ(intel::board.last_claims, ps);
    CHECK(intel::board.claims.empty());
    CHECK_EQ(items(intel::claimed), (std::vector<std::pair<int, int>>{{m.idx(3, 3), EARLY + 2}}));
}

PT_TEST(normal_turn__test_a_heard_claim_makes_us_take_the_next_pearl)
{
    fresh();
    hp::ROUTES = false;
    {
        auto [ct, m, body] = setup(BODY3, {{10, 8}, {12, 10}});   // 2 north, 2 east: north first (BFS order)
        new_turn(ct, m, NOW);
        CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "pearl");
        CHECK_EQ(intel::board.claims, std::vector<int>{m.idx(10, 8)});
    }
    actions::take();
    safety::clear_cache();
    pathfinding::clear_cache();
    intel::board.reset();
    auto [ct, m, body] = setup(BODY3, {{10, 8}, {12, 10}});
    ct.sonar_in = {communication::encode_claim({{10, 8}})};   // an ally heads for the north one
    new_turn(ct, m, NOW);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "pearl");
    CHECK_EQ(intel::board.claims, std::vector<int>{m.idx(12, 10)});
}

PT_TEST(normal_turn__test_claims_off_send_todays_words)
{
    fresh();
    hp::PEARL_CLAIMS = false;
    {
        auto [ct, m, body] = pocket_setup(AT_MOUTH, DEAD_END);
        ct.sonar_in = {communication::encode_queen(3, 3, EARLY), communication::encode_claim({{10, 9}})};
        new_turn(ct, m, EARLY);
        CHECK_EQ(intel::claimed.size(), 0u);
        CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "route");
        CHECK(!ct.sent.empty() && ct.sent[0] == "MOVE N");   // the claim heard didn't change the route
        CHECK(intel::board.claims.empty());
        CHECK_EQ(sonar_word(ct, m, body, EARLY),
                 std::optional<std::string>(py_tuple(communication::TYPE_QUEEN_POS, 3, 3, EARLY % 4)));
    }
    actions::take();
    safety::clear_cache();
    pathfinding::clear_cache();
    intel::board.reset();
    auto [ct, m, body] = pocket_setup(AT_MOUTH, DEAD_END);
    new_turn(ct, m, EARLY);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "route");
    CHECK_EQ(sonar_word(ct, m, body, EARLY), std::nullopt);   // no queen, no claim: nothing, as before
}

PT_TEST(normal_turn__test_claims_on_with_a_known_queen_send_queen_claim)
{
    fresh();
    auto [ct, m, body] = pocket_setup(AT_MOUTH, DEAD_END);
    ct.sonar_in = {communication::encode_queen(3, 3, EARLY)};
    new_turn(ct, m, EARLY);
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, EARLY), "route");
    CHECK_EQ(sonar_word(ct, m, body, EARLY),
             std::optional<std::string>(py_tuple(communication::TYPE_QUEEN_CLAIM, 3, 3, EARLY % 4, 10, 9, 10, 8, 10, 7)));
}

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

PT_TEST(normal_turn__test_tail_attack_logs_what_the_preempted_attacks_would_do)
{
    // DEBUG: "TAIL preempt <round> <find_attack fires> <find_trade fires> <E id > ours>", computed from the same
    // state the split sees (id 7 > our id 5: hi = 1)
    fresh();
    config::DEBUG = true;
    Setup s = with_enemy(U6, E_BELOW, 7);
    auto& [ct, m, body] = s;
    const int head = m.idx(10, 10);
    const auto fa = attacking::find_attack(m, body.tiles, head, NOW, ct.length);
    const auto ft = attacking::find_trade(m, body.tiles, head, NOW, ct.length);
    const std::string want = "TAIL preempt " + std::to_string(NOW) + " " + (fa.has_value() && !fa->empty() ? "1" : "0") +
                             " " + (ft.has_value() && !ft->empty() ? "1" : "0") + " 1";
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "attack-tail");
    const auto pre = std::find(ct.logs.begin(), ct.logs.end(), want);
    const auto atk = std::find_if(ct.logs.begin(), ct.logs.end(),
                                  [](const std::string& l) { return l.rfind("ATTACK tail", 0) == 0; });
    CHECK(pre != ct.logs.end() && atk != ct.logs.end() && pre < atk);   // before the split's own line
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
    childtask::heard_order = childtask::Order{NOW, m.idx(10, 7), 7};   // the tile the parent saw
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, NOW), "attack-tail-order");
    CHECK_EQ(ct.sent, (Strs{"MOVE NN"}));
}

PT_TEST(normal_turn__test_child_without_e_in_view_plays_normally)
{
    {
        fresh();
        Setup s = setup(BODY3);
        auto& [ct, m, body] = s;
        childtask::heard_order = childtask::Order{NOW, m.idx(3, 3), 7};   // id 7 not in view
        CHECK(normal_turn::execute_turn(ct, m, body, NOW) != "attack-tail-order");
    }
    pt::reset();   // fresh() resets only normal_turn's globals
    fresh();
    Setup s = with_enemy({{10, 10}, {10, 11}, {10, 12}}, {{10, 8}, {11, 8}}, 7);
    auto& [ct, m, body] = s;
    childtask::heard_order = childtask::Order{NOW - 1, m.idx(10, 8), 7};   // last round's order: ignored
    CHECK(normal_turn::execute_turn(ct, m, body, NOW) != "attack-tail-order");
}

// --- _fallback (spec 2026-10-09-enoptl-fallback §2.5): SPLIT if may_split, else the best step

namespace {
// BENT5 (head (10, 10) facing north, every tile in view) with N (10, 9) and E (11, 10) 1-tile dead ends and W a
// 2-tile one (9, 10), (8, 10): every step is a certain trap (T1 = 5), a tie the room order breaks to W (the most
// tiles). The split L - 2 = 3: the child spawns on our old tail (9, 13), next to fog (no trap, a little room); the
// 2-long parent stays at the head, trapped (T1 = 2): below 5, so fallback_dir says SPLIT.
const std::set<XYD> BOXED_HEAD{{10, 9, 0}, {10, 9, 1}, {10, 9, 3}, {11, 10, 0}, {11, 10, 1}, {11, 10, 2},
                               {9, 10, 0}, {9, 10, 2}, {8, 10, 0}, {8, 10, 2}, {8, 10, 3}};
}  // namespace

PT_TEST(normal_turn__test_fallback_split_when_allowed)
{
    fresh();
    auto [ct, m, body] = setup(BENT5, {}, BOXED_HEAD);
    CHECK(known(body.tiles));
    CHECK_EQ(fallback::fallback_dir(m, body.tiles, body.head(), NOW, mapping::N, true, normal_turn::POL),
             fallback::SPLIT);
    CHECK_EQ(normal_turn::_fallback(ct, m, body.tiles, body.head(), NOW, mapping::N), "split");
    CHECK_EQ(ct.sent, (Strs{"SPLIT 3"}));
}

// may_split false (the last free unit slot is the queen's): no split; the step fallback_dir ranks best, W, instead of
// re-asking without an enemy filter (gone for normal dragons).
PT_TEST(normal_turn__test_fallback_may_split_false_steps_the_best_direction)
{
    fresh();
    auto [ct, m, body] = setup(BENT5, {}, BOXED_HEAD);
    ct.unit_count = normal_turn::unit_limit - 1;
    ct.unit_limit = normal_turn::unit_limit;
    CHECK_EQ(normal_turn::_fallback(ct, m, body.tiles, body.head(), NOW, mapping::N), "fallback");
    CHECK_EQ(ct.sent, (Strs{"MOVE W"}));
}
