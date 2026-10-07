// Port of v22 tests/test_merge.py (7 tests; 7 ported, 0 not ported).
// merge__41_*: not in v22, issue #41 (spec 2026-10-06-sprint-checks-41 §8 N4).
// Python's autouse fresh: actions.take, caches, enemy table, merge_target.best = None (all pt::reset), plus
// normal_turn._first = queen_turn._first = False (gone with issue #9: there is no first-turn path).
#include "check.hh"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "actions.hpp"
#include "communication.hpp"
#include "enemy_length.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "merge.hpp"
#include "normal_turn.hpp"
#include "policy.hpp"
#include "pyfmt.hpp"
#include "queen_turn.hpp"
#include "selfbody.hpp"
#include <functional>
#include <string>
#include <variant>
#include <vector>

using namespace pt;

namespace {

const int END = 450;   // inside the last MERGE_ROUNDS (125) rounds of 500
const std::vector<XY> BODY3{{10, 10}, {10, 11}, {10, 12}};

struct Setup {
    FakeCt ct;
    mapping::Map m;
    selfbody::SelfBody body;
};

// As main's turn start: map, body, then the sonar inbox (intel.board.update). edit(ct) puts other dragons and kelp
// on the board before the map reads it.
Setup setup(int now, int dragon_id = 5, const std::vector<XY>& body_xys = BODY3,
            const std::vector<std::uint64_t>& sonar = {}, const std::function<void(FakeCt&)>& edit = {})
{
    Setup s{FakeCt(30, 30, body_xys[0], 3, dragon_id, Team::A, D::NORTH, -1), mapping::Map(30, 30),
            selfbody::SelfBody()};
    s.ct.set_body(body_xys);
    s.ct.sonar_in = sonar;
    if (edit) edit(s.ct);
    s.m.update(s.ct, now);
    s.body.update(s.ct, s.m);
    intel::board.update(s.ct, s.m, now, dragon_id <= 1 ? policy::QUEEN : policy::NORMAL);
    return s;
}

// Python's decoded word as its tuple repr, e.g. "(3, 10, 9, 3)".
std::string decoded_repr(const std::optional<communication::Decoded>& d)
{
    using namespace communication;
    if (!d) return "None";
    if (auto* q = std::get_if<QueenPosMsg>(&*d)) return py_tuple(TYPE_QUEEN_POS, q->x, q->y, q->r4);
    if (auto* s = std::get_if<StatusMsg>(&*d)) return py_tuple(TYPE_STATUS, s->x, s->y, s->length);
    return "<type " + std::to_string(d->index() + 1) + ">";
}

Strs sent_words(const FakeCt& ct)
{
    Strs out;
    for (const std::string& s : ct.sent)
        if (startswith(s, "SONAR")) out.push_back(decoded_repr(communication::decode(std::stoull(split(s)[2]))));
    return out;
}

void after_a_move(FakeCt& ct, mapping::Map& m, selfbody::SelfBody& body)
{
    actions::move(ct, D::NORTH);
    body.predict(ct, m);
    ct.sent.clear();
}

}  // namespace

PT_TEST(merge__test_queen_broadcasts_her_position_in_the_endgame_heard_as_the_max_length)
{
    auto [ct, m, body] = setup(END, 0);
    after_a_move(ct, m, body);
    intel::board.send(ct, m, body, END, policy::QUEEN);
    const std::uint64_t word = communication::encode_queen(10, 9, END);
    const std::string w = decoded_repr(communication::decode(word));
    CHECK_EQ(sent_words(ct), (Strs{w, w, w, w}));
    setup(END, 5, BODY3, {word});   // a normal dragon hears it
    CHECK_EQ(intel::board.merge_msgs,
             (std::vector<std::tuple<int, int, int>>{{10, 9, communication::MAX_LENGTH}}));
}

PT_TEST(merge__test_normal_dragon_sends_no_status_before_the_endgame)
{
    auto [ct, m, body] = setup(370);   // the endgame starts at 500 - MERGE_ROUNDS (125) = 375
    after_a_move(ct, m, body);
    intel::board.send(ct, m, body, 370, policy::NORMAL);
    CHECK_EQ(ct.sent, Strs{});
}

PT_TEST(merge__test_normal_dragon_broadcasts_its_real_length)
{
    auto [ct, m, body] = setup(END);
    after_a_move(ct, m, body);
    intel::board.send(ct, m, body, END, policy::NORMAL);
    const std::string w = py_tuple(communication::TYPE_STATUS, 10, 9, 3);
    CHECK_EQ(sent_words(ct), (Strs{w, w, w, w}));
}

PT_TEST(merge__test_normal_dragon_suicides_next_to_the_queen)
{
    const std::uint64_t word = communication::encode_queen(12, 9, END);   // the queen, 2 tiles away
    auto [ct, m, body] = setup(END, 5, BODY3, {word});
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, END), "merge-suicide");
    CHECK_EQ(ct.sent, Strs{});
}

PT_TEST(merge__test_normal_dragon_walks_towards_the_queen_out_of_range)
{
    const std::uint64_t word = communication::encode_queen(10, 20, END);  // 10 tiles south, out of vision
    auto [ct, m, body] = setup(END, 5, BODY3, {word});
    CHECK_EQ(normal_turn::execute_turn(ct, m, body, END), "merge-walk");
    CHECK(ct.sent.size() == 1u && startswith(ct.sent[0], "MOVE"));
}

PT_TEST(merge__test_the_queen_is_the_merge_target_over_a_longer_normal_ally)
{
    const std::uint64_t near_normal = communication::encode_status(10, 22, 50);
    const std::uint64_t queen = communication::encode_queen(20, 10, END);
    auto [ct, m, body] = setup(END, 5, BODY3, {queen, near_normal});
    merge::suicide_now(ct, m, END);
    CHECK_EQ(communication::merge_target.get(END, 3), (std::optional<XY>(XY(20, 10))));
}

PT_TEST(merge__test_queen_never_merges)
{
    // even a "longer" message next to her
    const std::uint64_t word = communication::encode_status(12, 9, communication::MAX_LENGTH);
    auto [ct, m, body] = setup(END, 0, BODY3, {word});
    const std::string what = queen_turn::execute_turn(ct, m, body, END);
    CHECK(what != "merge-suicide" && what != "merge-walk" && what != "none");
    CHECK(!ct.sent.empty() && startswith(ct.sent[0], "MOVE"));
}

// --- N4 (spec 2026-10-06-sprint-checks-41 §8): the walk's first-step filter is checks(no_room(NORMAL)) = E1 + F1 ---

namespace {
// We are (10, 10) facing N, body BODY3 behind us; the merge target is 10 tiles north, so the shortest first step is N,
// onto (10, 9). Kelp west of our head leaves E the only other way (S is our neck).
void walled_west(FakeCt& c) { c.kelp.insert({10, 10, W}); }
// An ally head on `head` with its body on `body` and kelp on `kelp_dirs`: the one side left is its last open side.
void ally_head(FakeCt& c, XY head, XY body, int id, std::initializer_list<int> kelp_dirs)
{
    c.place({head, body}, id, Team::A);
    for (int d : kelp_dirs) c.kelp.insert({head.first, head.second, d});
}
}  // namespace

// The ally head (10, 8) has its body north and kelp east and west: (10, 9) is its last open side, and N would close it.
PT_TEST(merge__41_walk_avoids_a_first_step_that_boxes_an_ally)
{
    auto [ct, m, body] = setup(END, 5, BODY3, {}, [](FakeCt& c) {
        walled_west(c);
        ally_head(c, {10, 8}, {10, 7}, 6, {E, W});
    });
    const int head = m.idx(10, 10);
    CHECK_EQ(merge::walk_dir(m, body.tiles, head, END, 10, 0), E);   // not N (0) onto the ally's last open side
    // control: with the friendly check off the same board walks N
    hp::FRIENDLY_CHECK = false;
    safety::clear_cache();
    CHECK_EQ(merge::walk_dir(m, body.tiles, head, END, 10, 0), N);
}

// N4 edge case: every first step toward the target is avoided: no direction, so no merge move and the turn falls
// through as today (walk returns false, nothing is sent). A second ally head (12, 10) with its body east and kelp
// north and south has (11, 10), the E step, as its last open side too.
PT_TEST(merge__41_walk_with_every_first_step_boxing_an_ally_makes_no_move)
{
    auto [ct, m, body] = setup(END, 5, BODY3, {}, [](FakeCt& c) {
        walled_west(c);
        ally_head(c, {10, 8}, {10, 7}, 6, {E, W});
        ally_head(c, {12, 10}, {13, 10}, 7, {N, S});
    });
    const int head = m.idx(10, 10);
    CHECK_EQ(merge::walk_dir(m, body.tiles, head, END, 10, 0), -1);
    communication::merge_target.best = std::make_tuple(10, 0, 9, END);   // a longer ally heard just now, 10 tiles north
    CHECK(!merge::walk(ct, m, body.tiles, head, END));
    CHECK_EQ(ct.sent, Strs{});
}

// The enemy half of the filter is unchanged: a head shorter than us (E1, #26) next to the N step flags it.
PT_TEST(merge__41_walk_still_avoids_a_first_step_an_enemy_reaches)
{
    auto [ct, m, body] = setup(END, 5, BODY3, {}, [](FakeCt& c) {
        walled_west(c);
        c.place({{9, 9}}, 9, Team::B, D::NORTH);   // beside (10, 9); length 1 reaches only the tiles next to it
    });
    const int head = m.idx(10, 10);
    enemy_length::enemies.table.set(9, {END, true, 1});
    CHECK_EQ(merge::walk_dir(m, body.tiles, head, END, 10, 0), E);
    enemy_length::enemies.table.set(9, {END, true, 5});   // longer than our 3: not a threat (#26), N is fine again
    safety::clear_cache();
    CHECK_EQ(merge::walk_dir(m, body.tiles, head, END, 10, 0), N);
}
