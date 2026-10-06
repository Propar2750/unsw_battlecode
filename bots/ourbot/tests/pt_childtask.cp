// Tests for childtask.cpp (spec docs/specs/2026-10-06-child-task.md §3-5): the facing / send direction, the TASK
// word, the child's first-turn receive and the walker.
#include "check.hh"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "actions.hpp"
#include "childtask.hpp"
#include "communication.hpp"
#include "config.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "selfbody.hpp"
#include "symmetry.hpp"
#include <string>
#include <vector>

using namespace pt;
namespace comm = communication;

namespace {

const int NOW = 100;

// The one SONAR line FakeCt saw: (direction letter, decoded TASK word).
struct Sonar {
    std::string dir;
    comm::TaskMsg msg;
};
std::vector<Sonar> sonars(const FakeCt& ct)
{
    std::vector<Sonar> out;
    for (const auto& s : ct.sent)
        if (startswith(s, "SONAR")) {
            const auto d = comm::decode(std::stoull(split(s)[2]));
            CHECK(d.has_value() && std::holds_alternative<comm::TaskMsg>(*d));
            if (d && std::holds_alternative<comm::TaskMsg>(*d)) out.push_back({split(s)[1], std::get<comm::TaskMsg>(*d)});
        }
    return out;
}

// A SelfBody whose last action was a split of k and whose prediction is `after` (tail first).
selfbody::SelfBody split_body(const std::vector<int>& after, int k = 2)
{
    selfbody::SelfBody b;
    b.last_action = split_action(k);
    b.predicted = after;
    return b;
}

// A w x h board, every edge seen and open, all tiles seen in round now except those in fog.
mapping::Map seen_board(int w, int h, const std::vector<std::pair<int, int>>& fog = {}, int now = NOW)
{
    mapping::Map m = see_all(blank(w, h, now));
    for (auto [x, y] : fog) m.last_seen[static_cast<std::size_t>(m.idx(x, y))] = -1;
    return m;
}

}  // namespace

// ---- facing ----

PT_TEST(childtask__facing_straight_bent_length_two_and_unknown)
{
    const mapping::Map m = seen_board(12, 12);
    CHECK_EQ(childtask::facing(m, tiles(m, {{5, 7}, {5, 6}, {5, 5}})), N);   // straight north
    CHECK_EQ(childtask::facing(m, tiles(m, {{4, 6}, {5, 6}, {5, 5}})), N);   // bent: only neck -> head counts
    CHECK_EQ(childtask::facing(m, tiles(m, {{5, 6}, {6, 6}, {6, 7}})), S);
    CHECK_EQ(childtask::facing(m, tiles(m, {{6, 5}, {5, 5}})), W);           // length 2
    CHECK_EQ(childtask::facing(m, tiles(m, {{11, 3}, {0, 3}})), E);          // across the wrap
    CHECK_EQ(childtask::facing(m, tiles(m, {{5, 5}})), -1);                  // one tile
    CHECK_EQ(childtask::facing(m, {}), -1);
    CHECK_EQ(childtask::facing(m, {-1, m.idx(5, 5)}), -1);                   // unknown neck
    CHECK_EQ(childtask::facing(m, {m.idx(5, 6), -1}), -1);                   // unknown head
    CHECK_EQ(childtask::facing(m, tiles(m, {{1, 1}, {5, 5}})), -1);          // not linked
}

PT_TEST(childtask__facing_through_a_portal_neck)
{
    // the neck (2, 2) links east through a portal to (8, 9): the head faces E (the side it was crossed through)
    mapping::Map m = seen_board(12, 12);
    m.nbr[static_cast<std::size_t>(m.idx(2, 2) * 4 + E)] = m.idx(8, 9);
    CHECK_EQ(childtask::facing(m, tiles(m, {{1, 2}, {2, 2}, {8, 9}})), E);
}

// ---- word / send ----

PT_TEST(childtask__word_packs_mask_and_target_and_symmetry_off_as_all_three)
{
    const mapping::Map m = seen_board(12, 12);
    auto t = std::get<comm::TaskMsg>(*comm::decode(childtask::word(m, 0b010, m.idx(7, 3))));
    CHECK_EQ(t.mask, 0b010);
    CHECK(t.has);
    CHECK_EQ(t.x, 7);
    CHECK_EQ(t.y, 3);
    t = std::get<comm::TaskMsg>(*comm::decode(childtask::word(m, 0, -1)));
    CHECK_EQ(t.mask, 0b111);   // symmetry off: no information
    CHECK(!t.has);
}

PT_TEST(childtask__send_on_a_split_goes_once_opposite_the_facing)
{
    // after the split the parent is (5, 6) -> (5, 5) facing north: the word goes south, out of its tail
    FakeCt ct(12, 12, {5, 5});
    const mapping::Map m = seen_board(12, 12, {{10, 10}});
    symmetry::sym.candidates = 0b101;
    config::DEBUG = true;
    CHECK(childtask::send(ct, m, split_body(tiles(m, {{5, 6}, {5, 5}})), NOW));
    const auto s = sonars(ct);
    CHECK_EQ(s.size(), 1u);
    CHECK_EQ(s.at(0).dir, std::string("S"));
    CHECK_EQ(s.at(0).msg.mask, 0b101);
    CHECK(s.at(0).msg.has);
    CHECK_EQ((std::pair<int, int>{s.at(0).msg.x, s.at(0).msg.y}), (std::pair<int, int>{10, 10}));
    CHECK_EQ(ct.logs, (Strs{"TASK sent 1 10,10 5"}));
}

PT_TEST(childtask__send_each_facing_and_no_fog_sends_no_target)
{
    for (auto [body, dir] : std::vector<std::pair<std::vector<std::pair<int, int>>, std::string>>{
             {{{5, 5}, {5, 6}}, "N"}, {{{5, 5}, {4, 5}}, "E"}, {{{5, 5}, {6, 5}}, "W"}, {{{4, 4}, {4, 5}, {5, 5}}, "W"}}) {
        pt::reset();
        FakeCt ct(12, 12, {5, 5});
        const mapping::Map m = seen_board(12, 12);
        CHECK(childtask::send(ct, m, split_body(tiles(m, body)), NOW));
        const auto s = sonars(ct);
        CHECK_EQ(s.size(), 1u);
        CHECK_EQ(s.at(0).dir, dir);
        CHECK(!s.at(0).msg.has);              // nothing unexplored: the symmetry only
        CHECK_EQ(s.at(0).msg.mask, 0b111);    // a fresh symmetry
    }
}

PT_TEST(childtask__send_nothing_without_a_split_with_task_off_or_without_a_facing)
{
    FakeCt ct(12, 12, {5, 5});
    const mapping::Map m = seen_board(12, 12, {{1, 1}});
    selfbody::SelfBody moved;
    moved.last_action = move_action({D::NORTH});
    moved.predicted = tiles(m, {{5, 6}, {5, 5}});
    CHECK(!childtask::send(ct, m, moved, NOW));
    CHECK(!childtask::send(ct, m, selfbody::SelfBody(), NOW));   // no action at all
    hp::CHILD_TASK = false;
    CHECK(!childtask::send(ct, m, split_body(tiles(m, {{5, 6}, {5, 5}})), NOW));
    hp::CHILD_TASK = true;
    config::DEBUG = true;
    CHECK(!childtask::send(ct, m, split_body({-1, m.idx(5, 5)}), NOW));   // neck unknown (a first-turn body)
    selfbody::SelfBody none;
    none.last_action = split_action(2);                                  // split, but no prediction
    CHECK(!childtask::send(ct, m, none, NOW));
    CHECK(sonars(ct).empty());
    CHECK_EQ(ct.logs, (Strs{"TASK nofacing 100", "TASK nofacing 100"}));
}

PT_TEST(childtask__send_through_predict_after_a_real_split)
{
    // length 4 north-facing body (5, 8) .. (5, 5); split 2: the parent keeps (5, 6), (5, 5)
    FakeCt ct(12, 12, {5, 5}, 4);
    mapping::Map m = seen_board(12, 12, {{0, 11}});
    selfbody::SelfBody body;
    body.tiles = tiles(m, {{5, 8}, {5, 7}, {5, 6}, {5, 5}});
    body.length = 4;
    actions::split(ct, 2);
    body.predict(ct, m);
    CHECK_EQ(*body.predicted, tiles(m, {{5, 6}, {5, 5}}));
    ct.sent.clear();
    CHECK(childtask::send(ct, m, body, NOW));
    const auto s = sonars(ct);
    CHECK_EQ(s.size(), 1u);
    CHECK_EQ(s.at(0).dir, std::string("S"));
    CHECK_EQ((std::pair<int, int>{s.at(0).msg.x, s.at(0).msg.y}), (std::pair<int, int>{0, 11}));
}

PT_TEST(childtask__send_with_resolved_symmetry_skips_mirror_seen_fog)
{
    // fog at (1, 1) (its FLIP_LR mirror (10, 1) was seen) and at (3, 9) + (8, 9) (mirrors of each other)
    FakeCt ct(12, 12, {5, 5});
    const mapping::Map m = seen_board(12, 12, {{1, 1}, {3, 9}, {8, 9}});
    symmetry::sym.candidates = 1 << symmetry::FLIP_LR;
    CHECK(childtask::send(ct, m, split_body(tiles(m, {{5, 6}, {5, 5}})), NOW));
    const auto s = sonars(ct);
    CHECK_EQ(s.at(0).msg.mask, 1 << symmetry::FLIP_LR);
    CHECK_EQ(s.at(0).msg.y, 9);   // (1, 1) is not a point; k = 1 (kmax 2) over (3, 9) and (8, 9): the lower tile
    CHECK_EQ(s.at(0).msg.x, 3);
}

// ---- receive ----

PT_TEST(childtask__receive_ands_the_mask_and_keeps_the_target)
{
    FakeCt ct(12, 12, {5, 5});
    mapping::Map m = seen_board(12, 12);
    ct.sonar_in = {comm::encode_status(1, 2, 3), childtask::word(m, 0b110, m.idx(9, 4)),
                   childtask::word(m, 0b001, m.idx(1, 1))};   // only the first TASK word counts
    symmetry::sym.candidates = 0b011;
    config::DEBUG = true;
    childtask::receive(ct, m, NOW);
    CHECK_EQ(symmetry::sym.candidates, 0b010);
    CHECK_EQ(childtask::target, m.idx(9, 4));
    CHECK_EQ(childtask::birth_round, NOW);
    CHECK_EQ(ct.logs, (Strs{"TASK heard 6 9,4"}));
    // a one-bit mask resolves in this turn's sym.update
    symmetry::sym.update(m, NOW);
    CHECK_EQ(symmetry::sym.resolved(), symmetry::FLIP_TB);
    CHECK_EQ(symmetry::sym.resolved_round, NOW);
}

PT_TEST(childtask__receive_a_contradicting_mask_keeps_our_own)
{
    FakeCt ct(12, 12, {5, 5});
    const mapping::Map m = seen_board(12, 12);
    ct.sonar_in = {childtask::word(m, 0b100, -1)};
    symmetry::sym.candidates = 0b011;
    config::DEBUG = true;
    childtask::receive(ct, m, NOW);
    CHECK_EQ(symmetry::sym.candidates, 0b011);
    CHECK_EQ(childtask::target, -1);   // has = 0
    CHECK_EQ(childtask::birth_round, -1);
    CHECK_EQ(ct.logs, (Strs{"TASK heard 4 none"}));
}

PT_TEST(childtask__receive_first_turn_only)
{
    FakeCt ct(12, 12, {5, 5});
    const mapping::Map m = seen_board(12, 12);
    config::DEBUG = true;
    childtask::receive(ct, m, NOW);   // first turn: no TASK word
    CHECK_EQ(ct.logs, (Strs{"TASK none"}));
    ct.sonar_in = {childtask::word(m, 0b001, m.idx(9, 4))};
    childtask::receive(ct, m, NOW + 1);   // a later turn: ignored
    CHECK_EQ(symmetry::sym.candidates, 0b111);
    CHECK_EQ(childtask::target, -1);
    CHECK_EQ(ct.logs, (Strs{"TASK none"}));
}

PT_TEST(childtask__receive_a_target_off_the_map_is_dropped)
{
    // a 12 x 12 map: x = 40 can't be ours; the mask still counts
    FakeCt ct(12, 12, {5, 5});
    const mapping::Map m = seen_board(12, 12);
    ct.sonar_in = {comm::encode_task(0b001, true, 40, 3)};
    childtask::receive(ct, m, NOW);
    CHECK_EQ(childtask::target, -1);
    CHECK_EQ(symmetry::sym.candidates, 0b001);
}
