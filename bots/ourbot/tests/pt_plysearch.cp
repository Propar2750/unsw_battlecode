// plysearch: the queen's 3-ply move filter (spec docs/specs/2026-10-08-queen-safety-bundle.md P4).
#include "actions.hpp"
#include "check.hh"
#include "config.hpp"
#include "enemy_length.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "plysearch.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "queen_turn.hpp"
#include "safety.hpp"
#include "selfbody.hpp"
#include <map>
#include <set>
#include <string>
#include <utility>
#include <vector>

using namespace pt;

namespace {

constexpr int NOW = 50;
const std::vector<XY> QUEEN3 = {{10, 10}, {10, 11}, {10, 12}};   // head (10, 10) facing north

struct Rig {
    FakeCt ct;
    mapping::Map m;
    selfbody::SelfBody body;
    int head() const { return m.idx(ct.head_xy.first, ct.head_xy.second); }
};

using Enemies = std::vector<std::pair<std::vector<XY>, int>>;
using Lengths = std::map<int, std::pair<bool, int>>;

// as pt_defense's setup: the queen (id 0, team A), enemies (head-first xys + id, team B), kelp, length overrides
// (id -> (sure, n)); every edge outside her 7x7 view is then seen open (kelp stays), so the board is known
Rig setup(const std::vector<XY>& body_xys, const Enemies& enemies = {}, const std::set<XYD>& kelp = {},
          const Lengths& lengths = {}, int w = 20, int h = 20)
{
    FakeCt ct(w, h, body_xys[0], 3, 0, Team::A, D::NORTH, -1);
    ct.set_body(body_xys);
    for (const auto& [xys, did] : enemies) ct.place(xys, did, Team::B);
    for (const auto& k : kelp) ct.kelp.insert(k);
    mapping::Map m(w, h);
    selfbody::SelfBody body;
    m.update(ct, NOW);
    body.update(ct, m);
    enemy_length::enemies.update(ct, m);
    for (const auto& [did, sn] : lengths) enemy_length::enemies.table.set(did, {NOW, sn.first, sn.second});
    for (int idx = 0; idx < m.n; ++idx)
        for (int d = 0; d < 4; ++d)
            if (m.edge[static_cast<std::size_t>(idx * 4 + d)] == 0) m.set_edge(idx, d, 1, -1);
    return Rig{std::move(ct), std::move(m), std::move(body)};
}

// the chain's move: sent through actions (as the producers do), then the FakeCt's record cleared
void chain_sends(Rig& r, const std::vector<D>& dirs)
{
    if (dirs.size() == 1) actions::move(r.ct, dirs[0]);
    else actions::moves(r.ct, dirs);
    r.ct.sent.clear();
}

// 1448646 turned 180 degrees (see pt_defense): a length-3 queen at (10, 10), kelp west of (10, 10) and (10, 9), a
// sure length-2 enemy head at (11, 9) diagonal to hers; N and E are both next to it
Rig board_1448646() { return setup(QUEEN3, {{{{11, 9}, {12, 9}}, 9}}, {{10, 10, W}, {10, 9, W}}, {{9, {true, 2}}}); }

// a 1-wide corridor along y = 10 (kelp north and south of x = 5..15), open to the north at x = 12 only; the queen
// (length 3, tail west) at (10, 10); a sure length-2 enemy head at (12, 8) (body (12, 7)) above the opening
Rig board_block()
{
    std::set<XYD> kelp;
    for (int x = 5; x <= 15; ++x) {
        kelp.insert({x, 10, S});
        if (x != 12) kelp.insert({x, 10, N});
    }
    return setup({{10, 10}, {9, 10}, {8, 10}}, {{{{12, 8}, {12, 7}}, 9}}, kelp, {{9, {true, 2}}});
}

std::string last_log(const FakeCt& ct) { return ct.logs.empty() ? "" : ct.logs.back(); }

}  // namespace

// --- the gate: nothing done, nothing printed ---

PT_TEST(plysearch__gate_no_enemy_split_or_no_action)
{
    auto r = setup(QUEEN3);
    auto s = board_1448646();
    config::DEBUG = true;   // after the setups (SelfBody's BODY line)
    chain_sends(r, {D::NORTH});
    CHECK_EQ(plysearch::filter(r.ct, r.m, r.body.tiles, r.head(), NOW), "");   // no enemy head in view
    actions::split(s.ct, 1);
    CHECK_EQ(plysearch::filter(s.ct, s.m, s.body.tiles, s.head(), NOW), "");   // a split
    actions::take();
    CHECK_EQ(plysearch::filter(s.ct, s.m, s.body.tiles, s.head(), NOW), "");   // no action
    chain_sends(s, {D::NORTH});
    CHECK_EQ(plysearch::filter(s.ct, s.m, s.body.tiles, -1, NOW), "");          // head unknown
    CHECK_EQ(plysearch::filter(s.ct, s.m, {}, s.head(), NOW), "");              // no body
    CHECK_EQ(r.ct.logs, Strs{});
    CHECK_EQ(s.ct.logs, Strs{});
}

// --- keep ---

PT_TEST(plysearch__keep_a_move_that_survives_three_plies)
{
    // a sure length-2 head at (13, 7), in her view, is nowhere near N (10, 9): she keeps N, nothing is sent
    config::DEBUG = true;
    auto r = setup(QUEEN3, {{{{13, 7}, {14, 7}}, 9}}, {}, {{9, {true, 2}}});
    chain_sends(r, {D::NORTH});
    CHECK_EQ(plysearch::filter(r.ct, r.m, r.body.tiles, r.head(), NOW), "keep");
    CHECK(r.ct.sent.empty());
    CHECK(actions::_sent == move_action({D::NORTH}));
    const std::vector<std::string> w = split(last_log(r.ct));
    CHECK_EQ(w.size(), 7u);
    if (w.size() == 7u) {
        CHECK_EQ(w[0], "PLY3");
        CHECK_EQ(w[1], std::to_string(NOW));
        CHECK_EQ(w[2], "keep");
        CHECK_EQ(w[3], "orig=N");
        CHECK_EQ(w[4], "new=-");
        CHECK_EQ(w[5], "fail=-");
        CHECK(startswith(w[6], "nodes=") && std::stoi(w[6].substr(6)) >= 1);
    }
}

// --- RAM ---

PT_TEST(plysearch__ram_an_adjacent_head_at_turn_start)
{
    // a sure length-3 head at (11, 10), next to her head: N (10, 9) is 2 steps for it (1 free + 1 paid): RAM.
    // W (9, 10) is 4 steps round her: not a RAM.
    auto r = setup(QUEEN3, {{{{11, 10}, {12, 10}, {13, 10}}, 9}}, {}, {{9, {true, 3}}});
    plysearch::Search s(r.m, r.body.tiles, r.head(), NOW);
    CHECK_EQ(s.enemy_count(), 1);
    CHECK(s.check({mapping::N}) == plysearch::Fail::RAM);
    CHECK(s.check({mapping::W}) != plysearch::Fail::RAM);
    CHECK(s.check({mapping::E}) == plysearch::Fail::ILLEGAL);   // onto its head
    CHECK(s.check({mapping::S}) == plysearch::Fail::ILLEGAL);   // her own neck
    CHECK(!s.capped());
}

PT_TEST(plysearch__ram_across_the_wrap)
{
    // the queen on the west edge (0, 10), a sure length-2 head at (19, 9) across the wrap: N (0, 9) is next to it
    auto r = setup({{0, 10}, {0, 11}, {0, 12}}, {{{{19, 9}, {18, 9}}, 9}}, {}, {{9, {true, 2}}});
    plysearch::Search s(r.m, r.body.tiles, r.head(), NOW);
    CHECK(s.check({mapping::N}) == plysearch::Fail::RAM);
    CHECK(s.check({mapping::E}) == plysearch::Fail::OK);
}

// --- swap: the 1448646 shape, an adjacent length-2 head, a 2-step escape ---

PT_TEST(plysearch__swap_to_a_two_step_escape)
{
    config::DEBUG = true;
    auto r = board_1448646();
    chain_sends(r, {D::NORTH});   // the move she died on (turned)
    CHECK_EQ(plysearch::filter(r.ct, r.m, r.body.tiles, r.head(), NOW), "swap");
    // both free ends RAM; the paid ends NN, EE, ES pass; NN first in BFS order (all ROOM, 2 steps, 1 paid)
    CHECK_EQ(r.ct.sent, (Strs{"MOVE NN"}));
    CHECK(actions::_sent == move_action({D::NORTH, D::NORTH}));   // SelfBody.predict and distress see the swap
    const std::vector<std::string> w = split(last_log(r.ct));
    CHECK_EQ(w.size(), 7u);
    if (w.size() == 7u) {
        CHECK_EQ(w[2], "swap");
        CHECK_EQ(w[3], "orig=N");
        CHECK_EQ(w[4], "new=NN");
        CHECK_EQ(w[5], "fail=RAM");
    }
}

// --- BLOCK: a single exit an enemy reply closes ---

PT_TEST(plysearch__block_a_reply_closes_her_only_exit)
{
    // E (11, 10): no head reaches it, and with nobody moving she goes on E (12, 10). But the head at (12, 8) can
    // step to (12, 9), next to (12, 10): her only ply-3 move is then in its reach. EE (paid, 3 -> 2) puts her on
    // (12, 10) itself, past the opening: it passes.
    config::DEBUG = true;
    auto r = board_block();
    plysearch::Search s(r.m, r.body.tiles, r.head(), NOW);
    CHECK(s.check({mapping::E}) == plysearch::Fail::BLOCK);
    CHECK(s.check({mapping::E, mapping::E}) == plysearch::Fail::OK);
    chain_sends(r, {D::EAST});
    CHECK_EQ(plysearch::filter(r.ct, r.m, r.body.tiles, r.head(), NOW), "swap");
    CHECK_EQ(r.ct.sent, (Strs{"MOVE EE"}));
    CHECK(last_log(r.ct).find(" orig=E new=EE fail=BLOCK ") != std::string::npos);
}

PT_TEST(plysearch__block_null_reply_walking_into_a_dead_end)
{
    // a pocket of 2 tiles N of her head ((10, 9), (10, 8), kelp round it): N passes every 1-ply rule but she can't
    // move on from it with room for her length (nobody needs to move): BLOCK
    std::set<XYD> kelp = {{10, 8, N}, {10, 8, E}, {10, 8, W}, {10, 9, E}, {10, 9, W}};
    auto r = setup(QUEEN3, {{{{15, 15}, {16, 15}}, 9}}, kelp, {{9, {true, 2}}});
    plysearch::Search s(r.m, r.body.tiles, r.head(), NOW);
    CHECK(s.check({mapping::N}) == plysearch::Fail::BLOCK);
    CHECK(s.check({mapping::W}) == plysearch::Fail::OK);
}

// --- none and cap: her move is kept ---

PT_TEST(plysearch__none_keeps_her_move)
{
    // an unmeasured head (full reach: 5 free steps) two tiles off: every candidate is in its reach
    config::DEBUG = true;
    auto r = setup(QUEEN3, {{{{12, 9}, {13, 9}}, 9}});
    enemy_length::enemies.table.clear();
    chain_sends(r, {D::WEST});
    CHECK_EQ(plysearch::filter(r.ct, r.m, r.body.tiles, r.head(), NOW), "none");
    CHECK(r.ct.sent.empty());
    CHECK(actions::_sent == move_action({D::WEST}));
    CHECK(last_log(r.ct).find(" none orig=W new=- fail=RAM ") != std::string::npos);
}

PT_TEST(plysearch__cap_keeps_her_move)
{
    config::DEBUG = true;
    hp::QUEEN_PLY3_MAX_NODES = 1;
    auto r = board_block();
    chain_sends(r, {D::EAST});
    CHECK_EQ(plysearch::filter(r.ct, r.m, r.body.tiles, r.head(), NOW), "cap");
    CHECK(r.ct.sent.empty());
    CHECK(actions::_sent == move_action({D::EAST}));
    CHECK(last_log(r.ct).find(" cap orig=E new=- fail=- nodes=2") != std::string::npos);
}

PT_TEST(plysearch__length_2_queen_never_pays)
{
    // a length-2 queen with every free step RAMmed: no paid candidate, none
    config::DEBUG = true;
    auto r = setup({{10, 10}, {10, 11}}, {{{{12, 9}, {13, 9}}, 9}});
    enemy_length::enemies.table.clear();
    chain_sends(r, {D::WEST});
    CHECK_EQ(plysearch::filter(r.ct, r.m, r.body.tiles, r.head(), NOW), "none");
    plysearch::Search s(r.m, r.body.tiles, r.head(), NOW);
    CHECK(s.check({mapping::W, mapping::W}) == plysearch::Fail::ILLEGAL);   // she can't pay for step 2
}

// --- the model ---

PT_TEST(plysearch__reach_is_reach_steps_on_the_known_board)
{
    // every tile in a 9x9 box round two heads, her body as walls: reach() == safety::reach_steps
    auto r = setup(QUEEN3, {{{{12, 9}, {13, 9}, {13, 8}}, 9}, {{{8, 7}, {7, 7}}, 11}}, {{11, 9, N}, {9, 8, E}},
                   {{9, {false, 3}}, {11, {true, 2}}});
    put_pearl(r.m, 11, 8);
    plysearch::Search s(r.m, r.body.tiles, r.head(), NOW);
    CHECK_EQ(s.enemy_count(), 2);
    const std::vector<int> post = safety::sprint_body(r.m, r.body.tiles, {r.m.idx(10, 9)});
    s.set_her(post);
    const std::set<int> post_set(post.begin(), post.end());
    for (const auto& e : s.enemies())
        for (int y = 5; y <= 14; ++y)
            for (int x = 5; x <= 14; ++x) {
                const int t = r.m.idx(x, y);
                CHECK_EQ(s.reach(e.head, e.len, t), safety::reach_steps(r.m, e.head, t, e.len, post_set, NOW));
            }
    // the unsure length-3 enemy reads 3 + QUEEN_UNSURE_EXTRA, its body has the unknown tail tiles in front
    for (const auto& e : s.enemies()) {
        if (e.head != r.m.idx(12, 9)) continue;
        CHECK_EQ(e.len, 5);
        CHECK_EQ(e.body, (std::vector<int>{-1, -1, r.m.idx(13, 8), r.m.idx(13, 9), r.m.idx(12, 9)}));
    }
}

PT_TEST(plysearch__unknown_tail_tiles_in_her_body)
{
    // her tail tiles unknown (-1): ply 1 drops them like any segment, nothing crashes
    auto r = board_1448646();
    std::vector<int> tiles = r.body.tiles;
    tiles[0] = -1;
    plysearch::Search s(r.m, tiles, r.head(), NOW);
    CHECK(s.check({mapping::N}) == plysearch::Fail::RAM);
    CHECK(s.check({mapping::N, mapping::N}) == plysearch::Fail::OK);
}

PT_TEST(plysearch__execute_turn_runs_the_filter_last)
{
    // the whole queen turn on the 1448646 board: defense (P3) already takes NN, and the filter keeps it
    config::DEBUG = true;
    auto r = board_1448646();
    CHECK_EQ(queen_turn::execute_turn(r.ct, r.m, r.body, NOW), "defense");
    CHECK_EQ(r.ct.sent, (Strs{"MOVE NN"}));
    CHECK(last_log(r.ct).find("PLY3 " + std::to_string(NOW) + " keep orig=NN new=- fail=- nodes=") == 0);
}

PT_TEST(plysearch__a_reply_that_rams_one_of_ours_is_a_legal_reply)
{
    // board_block with one of our dragons' heads on the opening (12, 9): the enemy's only way in is to ram it. That
    // reply counts (the enemy is then taken to stand there), so E is still BLOCK; without it E would pass.
    auto r = board_block();
    r.ct.place({{12, 9}, {13, 9}}, 4, Team::A);
    r.m.update(r.ct, NOW);
    for (int idx = 0; idx < r.m.n; ++idx)
        for (int d = 0; d < 4; ++d)
            if (r.m.edge[static_cast<std::size_t>(idx * 4 + d)] == 0) r.m.set_edge(idx, d, 1, -1);
    plysearch::Search s(r.m, r.body.tiles, r.head(), NOW);
    CHECK_EQ(s.enemy_count(), 1);
    CHECK(s.check({mapping::E}) == plysearch::Fail::BLOCK);
}

PT_TEST(plysearch__a_pearl_on_her_paid_step_keeps_her_length)
{
    // length 3: NNN is two paid steps, which she can pay for only if the pearl on (10, 8) keeps her at 3
    auto r = setup(QUEEN3, {{{{15, 15}, {16, 15}}, 9}}, {}, {{9, {true, 2}}});
    {
        plysearch::Search s(r.m, r.body.tiles, r.head(), NOW);
        CHECK(s.check({mapping::N, mapping::N, mapping::N}) == plysearch::Fail::ILLEGAL);
    }
    put_pearl(r.m, 10, 8);
    plysearch::Search s(r.m, r.body.tiles, r.head(), NOW);
    CHECK(s.check({mapping::N, mapping::N, mapping::N}) == plysearch::Fail::OK);
}
