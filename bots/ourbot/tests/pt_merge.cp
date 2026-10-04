// Port of v22 tests/test_merge.py (7 tests; 7 ported, 0 not ported).
// Python's autouse fresh: actions.take, caches, enemy table, merge_target.best = None (all pt::reset), plus
// normal_turn._first = queen_turn._first = False (gone with issue #9: there is no first-turn path).
#include "check.hh"
#include "pt_fake.hh"
#include "actions.hpp"
#include "communication.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "merge.hpp"
#include "normal_turn.hpp"
#include "policy.hpp"
#include "pyfmt.hpp"
#include "queen_turn.hpp"
#include "selfbody.hpp"
#include <string>
#include <variant>
#include <vector>

using namespace pt;

namespace {

const int END = 450;   // inside the last MERGE_ROUNDS (75) rounds of 500
const std::vector<XY> BODY3{{10, 10}, {10, 11}, {10, 12}};

struct Setup {
    FakeCt ct;
    mapping::Map m;
    selfbody::SelfBody body;
};

// As main's turn start: map, body, then the sonar inbox (intel.board.update).
Setup setup(int now, int dragon_id = 5, const std::vector<XY>& body_xys = BODY3,
            const std::vector<std::uint64_t>& sonar = {})
{
    Setup s{FakeCt(30, 30, body_xys[0], 3, dragon_id, Team::A, D::NORTH, -1), mapping::Map(30, 30),
            selfbody::SelfBody()};
    s.ct.set_body(body_xys);
    s.ct.sonar_in = sonar;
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
    auto [ct, m, body] = setup(400);
    after_a_move(ct, m, body);
    intel::board.send(ct, m, body, 400, policy::NORMAL);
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
