// Port of v22 tests/test_selfbody.py (32 tests; 32 ported, 0 not ported: see NOT_PORTED).
#include "actions.hpp"
#include "check.hh"
#include "config.hpp"
#include "helper.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "pt_fake.hh"
#include "selfbody.hpp"
#include <optional>
#include <string>
#include <vector>

using namespace pt;

namespace {

using Ints = std::vector<int>;
using Pred = std::optional<Ints>;

struct Mb {
    mapping::Map m;
    selfbody::SelfBody body;
};

// First turn: map + body from a fresh process.
Mb start(FakeCt& ct, int now = 1)
{
    Mb mb{mapping::Map(ct.w, ct.h), selfbody::SelfBody()};
    mb.m.update(ct, now);
    mb.body.update(ct, mb.m);
    ct.logs.clear();   // drop the DEBUG start line; tests assert on mismatch logs only
    return mb;
}

// Finish this turn (send an action, predict), let the fake engine apply it, then run the next turn's update.
// Returns the prediction taken right after predict.
template <class Send, class Engine>
Pred turn(FakeCt& ct, mapping::Map& m, selfbody::SelfBody& body, int now, Send send, Engine engine)
{
    send(ct);
    body.predict(ct, m);
    Pred pred = body.predicted;
    engine(ct);
    m.update(ct, now + 1);
    body.update(ct, m);
    return pred;
}

Ints idxs(const mapping::Map& m, const std::vector<XY>& xys)
{
    Ints out;
    for (const XY& xy : xys) out.push_back(m.idx(xy.first, xy.second));
    return out;
}


std::vector<XY> rev(std::vector<XY> v) { return {v.rbegin(), v.rend()}; }
std::vector<XY> head_n(const std::vector<XY>& v, std::size_t n) { return {v.begin(), v.begin() + static_cast<long>(n)}; }

bool starts(const std::string& s, const char* p) { return startswith(s, p); }

// Portal 3: north edge of (4,5) <-> north edge of (7,3). Both in view of (4,5).
void linked_portal(FakeCt& ct)
{
    ct.portals[{4, 5, 0}] = 3;
    ct.portals[{7, 3, 0}] = 3;
}

// A fresh child of 12: head (10,10) north, body runs south out of view, loops east and back north, and the
// tail (13,12) comes back into the 7x7 window. The chain from the head stops at (10,13).
const std::vector<XY> LOOP = {{10, 10}, {10, 11}, {10, 12}, {10, 13}, {10, 14}, {11, 14},
                              {12, 14}, {13, 14}, {14, 14}, {14, 13}, {14, 12}, {13, 12}};

struct Loop {
    FakeCt ct;
    mapping::Map m;
    selfbody::SelfBody body;
};
Loop loop_child()
{
    FakeCt ct(20, 20, {10, 10}, 3, 1);
    ct.set_body(LOOP);
    Mb mb = start(ct);
    return Loop{std::move(ct), std::move(mb.m), std::move(mb.body)};
}

}  // namespace

// --- fresh start ---

PT_TEST(selfbody__test_fresh_start_fills_body_from_window)
{
    FakeCt ct(10, 10, {5, 5});
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    auto [m, body] = start(ct);
    CHECK_EQ(body.tiles, idxs(m, {{5, 7}, {5, 6}, {5, 5}}));
    CHECK(body.known() == 3 && body.head() == m.idx(5, 5) && body.tail() == m.idx(5, 7));
    for (int t : body.tiles) CHECK(m.is_self(t));
    CHECK(m.self_index(m.idx(5, 5)) == 0 && m.self_index(m.idx(5, 7)) == 2);
    CHECK(!m.is_self(m.idx(5, 4)));
    int lo = 1 << 30;
    for (int t : body.tiles) lo = std::min(lo, m.self_seq[static_cast<std::size_t>(t)]);
    CHECK(lo >= 0);
}

PT_TEST(selfbody__test_fresh_start_long_body_partly_out_of_view)
{
    FakeCt ct(20, 20, {10, 10});
    std::vector<XY> xys;
    for (int i = 0; i < 6; ++i) xys.push_back({10, 10 + i});   // tail at (10,15): 5 south, out of view
    ct.set_body(xys);
    auto [m, body] = start(ct);
    CHECK(body.length == 6 && body.tiles.size() == 6u);
    CHECK_EQ(Ints(body.tiles.end() - 4, body.tiles.end()), idxs(m, {{10, 13}, {10, 12}, {10, 11}, {10, 10}}));
    CHECK_EQ(Ints(body.tiles.begin(), body.tiles.begin() + 2), (Ints{-1, -1}));
    CHECK_EQ(body.known(), 4);
}

PT_TEST(selfbody__test_fresh_start_turned_body)
{
    FakeCt ct(10, 10, {5, 5});
    ct.set_body({{5, 5}, {5, 6}, {6, 6}, {7, 6}});   // head N, then a bend east
    auto [m, body] = start(ct);
    CHECK_EQ(body.tiles, idxs(m, {{7, 6}, {6, 6}, {5, 6}, {5, 5}}));
}

PT_TEST(selfbody__test_fresh_start_head_facing_own_body)
{
    // Head faces N into its own tail segment (5,4) = S5; the window chain must not mistake the head itself
    // for a body predecessor.
    FakeCt ct(10, 10, {5, 5});
    std::vector<XY> xys = {{5, 5}, {5, 6}, {6, 6}, {6, 5}, {6, 4}, {5, 4}, {4, 4}, {3, 4}};
    ct.set_body(xys, D::NORTH);
    auto [m, body] = start(ct);
    CHECK_EQ(body.tiles, idxs(m, {{3, 4}, {4, 4}, {5, 4}, {6, 4}, {6, 5}, {6, 6}, {5, 6}, {5, 5}}));
    CHECK_EQ(body.known(), 8);
    CHECK(m.is_self(m.idx(3, 4)));
}

// --- plain moves ---

PT_TEST(selfbody__test_plain_moves_keep_last_length_tiles)
{
    config::DEBUG = true;
    FakeCt ct(10, 10, {5, 5});
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    auto [m, body] = start(ct);
    turn(ct, m, body, 1, [](FakeCt& c) { actions::move(c, D::NORTH); },
         [](FakeCt& c) { c.set_body({{5, 4}, {5, 5}, {5, 6}}); });
    CHECK_EQ(body.tiles, idxs(m, {{5, 6}, {5, 5}, {5, 4}}));
    turn(ct, m, body, 2, [](FakeCt& c) { actions::move(c, D::NORTH); },
         [](FakeCt& c) { c.set_body({{5, 3}, {5, 4}, {5, 5}}); });
    CHECK_EQ(body.tiles, idxs(m, {{5, 5}, {5, 4}, {5, 3}}));
    turn(ct, m, body, 3, [](FakeCt& c) { actions::move(c, D::EAST); },
         [](FakeCt& c) { c.set_body({{6, 3}, {5, 3}, {5, 4}}); });
    CHECK_EQ(body.tiles, idxs(m, {{5, 4}, {5, 3}, {6, 3}}));
    CHECK(body.known() == 3 && ct.logs.empty());
    CHECK(!m.is_self(m.idx(5, 5)) && !m.is_self(m.idx(5, 6)));
    CHECK(m.is_self(m.idx(5, 4)) && m.self_index(m.idx(5, 4)) == 2);
}

PT_TEST(selfbody__test_body_beyond_window)
{
    // After many moves the tail is far outside the window and still known.
    config::DEBUG = true;
    FakeCt ct(30, 30, {5, 15});
    std::vector<XY> xys = {{5, 15}, {4, 15}, {3, 15}};
    ct.set_body(xys);
    auto [m, body] = start(ct);
    // grow to 12 by eating on every step, walking east: body becomes a 12-long line
    std::vector<XY> body_xys = xys;
    int now = 1;
    for (int step = 0; step < 9; ++step) {
        XY nh{body_xys[0].first + 1, 15};
        ct.pearls.insert(nh);
        m.update(ct, now);   // pearl now on the map
        turn(ct, m, body, now, [](FakeCt& c) { actions::move(c, D::EAST); },
             [&](FakeCt& c) {
                 body_xys.insert(body_xys.begin(), nh);
                 c.pearls.erase(nh);
                 c.set_body(body_xys);
             });
        ++now;
    }
    CHECK(body.length == 12 && body.known() == 12);
    CHECK(ct.logs.empty());
    XY tail = body_xys.back();
    CHECK(std::abs(tail.first - ct.head_xy.first) > 3);   // outside the window
    CHECK(m.is_self(m.idx(tail.first, tail.second)) && m.self_index(m.idx(tail.first, tail.second)) == 11);
}

PT_TEST(selfbody__test_revisit_after_tail_left)
{
    FakeCt ct(10, 10, {5, 5});
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    auto [m, body] = start(ct);
    std::vector<XY> body_xys = {{5, 5}, {5, 6}, {5, 7}};
    int now = 1;
    for (auto [d, nh] : std::vector<std::pair<D, XY>>{{D::NORTH, {5, 4}}, {D::EAST, {6, 4}}, {D::SOUTH, {6, 5}}, {D::WEST, {5, 5}}}) {
        turn(ct, m, body, now, [&](FakeCt& c) { actions::move(c, d); },
             [&](FakeCt& c) {
                 body_xys.insert(body_xys.begin(), nh);
                 body_xys.pop_back();
                 c.set_body(body_xys);
             });
        ++now;
    }
    CHECK_EQ(body.tiles, idxs(m, {{6, 4}, {6, 5}, {5, 5}}));
    CHECK(m.is_self(m.idx(5, 5)) && m.self_index(m.idx(5, 5)) == 0);
    CHECK(!m.is_self(m.idx(5, 4)));
    CHECK_EQ(m.self_seq[static_cast<std::size_t>(m.idx(5, 5))], m.head_seq);
}

// --- growth, sprints, splits ---

PT_TEST(selfbody__test_growth_keeps_old_tail)
{
    config::DEBUG = true;
    FakeCt ct(10, 10, {5, 5});
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    ct.pearls.insert({5, 4});
    auto [m, body] = start(ct);
    auto pred = turn(ct, m, body, 1, [](FakeCt& c) { actions::move(c, D::NORTH); },
                     [](FakeCt& c) {
                         c.pearls.erase({5, 4});
                         c.set_body({{5, 4}, {5, 5}, {5, 6}, {5, 7}});
                     });
    CHECK_EQ(body.tiles, idxs(m, {{5, 7}, {5, 6}, {5, 5}, {5, 4}}));
    CHECK_EQ(pred.value(), idxs(m, {{5, 7}, {5, 6}, {5, 5}, {5, 4}}));
    CHECK_EQ(body.eaten, (Ints{m.idx(5, 4)}));
    CHECK(ct.logs.empty());
}

PT_TEST(selfbody__test_sprint_nne_no_pearls)
{
    config::DEBUG = true;
    FakeCt ct(10, 10, {5, 5});
    ct.set_body({{5, 5}, {5, 6}, {5, 7}, {5, 8}, {5, 9}});
    auto [m, body] = start(ct);
    // length 5: ceil(5/4) = 2 free steps (N, N), E is paid -> length 4
    auto pred = turn(ct, m, body, 1, [](FakeCt& c) { actions::moves(c, {D::NORTH, D::NORTH, D::EAST}); },
                     [](FakeCt& c) { c.set_body({{6, 3}, {5, 3}, {5, 4}, {5, 5}}); });
    CHECK(!body.predicted.has_value() && body.length == 4);
    CHECK_EQ(body.tiles, idxs(m, {{5, 5}, {5, 4}, {5, 3}, {6, 3}}));
    CHECK_EQ(pred.value(), idxs(m, {{5, 5}, {5, 4}, {5, 3}, {6, 3}}));
    CHECK(ct.logs.empty());
    for (XY xy : std::vector<XY>{{5, 6}, {5, 7}, {5, 8}, {5, 9}}) CHECK(!m.is_self(m.idx(xy.first, xy.second)));
}

PT_TEST(selfbody__test_sprint_nne_with_one_pearl)
{
    config::DEBUG = true;
    FakeCt ct(10, 10, {5, 5});
    ct.set_body({{5, 5}, {5, 6}, {5, 7}, {5, 8}, {5, 9}});
    ct.pearls.insert({5, 3});
    auto [m, body] = start(ct);
    // 2 free steps; the pearl on step 2 stops the tail; the paid E drops 2 -> length 5
    auto pred = turn(ct, m, body, 1, [](FakeCt& c) { actions::moves(c, {D::NORTH, D::NORTH, D::EAST}); },
                     [](FakeCt& c) {
                         c.pearls.erase({5, 3});
                         c.set_body({{6, 3}, {5, 3}, {5, 4}, {5, 5}, {5, 6}});
                     });
    CHECK_EQ(body.tiles, idxs(m, {{5, 6}, {5, 5}, {5, 4}, {5, 3}, {6, 3}}));
    CHECK_EQ(pred.value(), idxs(m, {{5, 6}, {5, 5}, {5, 4}, {5, 3}, {6, 3}}));
    CHECK(ct.logs.empty());
}

PT_TEST(selfbody__test_predict_sprint_step_order_and_drops)
{
    // Mid-sprint the body is right after every step, not just at the end.
    FakeCt ct(10, 10, {5, 5});
    // bent so the whole body is inside the 7x7 window at a fresh start
    ct.set_body({{5, 5}, {5, 6}, {5, 7}, {5, 8}, {6, 8}});
    auto [m, body] = start(ct);
    actions::moves(ct, {D::NORTH, D::NORTH, D::EAST});
    body.predict(ct, m);
    // length 5: steps 1-2 free (drop 1 each), step 3 paid (drops 2)
    CHECK_EQ(body.predicted.value(), idxs(m, {{5, 5}, {5, 4}, {5, 3}, {6, 3}}));
    CHECK_EQ(body.predicted_seq, body.head_seq + 3);
    CHECK_EQ(body._dropped, idxs(m, {{6, 8}, {5, 8}, {5, 7}, {5, 6}}));
}

PT_TEST(selfbody__test_unaffordable_sprint_does_not_raise)
{
    FakeCt ct(10, 10, {5, 5});
    ct.set_body({{5, 5}, {5, 6}});
    auto [m, body] = start(ct);
    actions::moves(ct, {D::NORTH, D::NORTH, D::NORTH, D::NORTH});
    body.predict(ct, m);   // engine kills us; we just must not crash
    CHECK(body.predicted.value().size() >= 1u);
}

PT_TEST(selfbody__test_split_parent_drops_k_without_clearing)
{
    config::DEBUG = true;
    FakeCt ct(10, 10, {5, 5});
    // bent so the whole body is inside the 7x7 window at a fresh start
    std::vector<XY> xys = {{5, 5}, {5, 6}, {5, 7}, {5, 8}, {6, 8}, {7, 8}};
    ct.set_body(xys);
    auto [m, body] = start(ct);
    Ints before;
    for (XY xy : xys) before.push_back(m.self_seq[static_cast<std::size_t>(m.idx(xy.first, xy.second))]);
    auto pred = turn(ct, m, body, 1, [](FakeCt& c) { actions::split(c, 2); },
                     [&](FakeCt& c) {
                         c.set_body(head_n(xys, 4));   // parent keeps the front 4, doesn't move
                         // the child appears where our tail was, with a new id, facing away from us
                         c.place({{7, 8}, {6, 8}}, 1, c.team);
                     });
    std::vector<XY> kept = rev(head_n(xys, 4));
    CHECK_EQ(body.tiles, idxs(m, kept));
    CHECK_EQ(pred.value(), idxs(m, kept));
    CHECK(ct.logs.empty());
    for (std::size_t i = 4; i < xys.size(); ++i) CHECK(!m.is_self(m.idx(xys[i].first, xys[i].second)));
    Ints after;
    for (XY xy : xys) after.push_back(m.self_seq[static_cast<std::size_t>(m.idx(xy.first, xy.second))]);
    CHECK_EQ(after, before);   // nothing rewritten, nothing cleared
    CHECK(m.is_friend(m.idx(7, 8), 2, 0));   // the child shows up in occ
}

PT_TEST(selfbody__test_split_child_fresh_start_reversed)
{
    // The child's body is the parent's old rear, reversed.
    FakeCt ct(10, 10, {5, 0}, 3, 1);
    ct.set_body({{5, 0}, {5, 9}, {5, 8}});   // facings derived: body faces the head
    ct.place({{5, 5}, {5, 6}, {5, 7}}, 0, ct.team);
    auto [m, body] = start(ct);
    CHECK_EQ(body.tiles, idxs(m, {{5, 8}, {5, 9}, {5, 0}}));
    CHECK_EQ(body.known(), 3);
    CHECK(m.is_friend(m.idx(5, 7), 1, 0) && !m.is_self(m.idx(5, 7)));
}

// --- checks, logs, portals, wrap ---

PT_TEST(selfbody__test_length_mismatch_invisible_pearl)
{
    // Engine says one longer than predicted: the dropped tail tile comes back.
    config::DEBUG = true;
    FakeCt ct(10, 10, {5, 5});
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    auto [m, body] = start(ct);
    turn(ct, m, body, 1, [](FakeCt& c) { actions::move(c, D::NORTH); },
         [](FakeCt& c) { c.set_body({{5, 4}, {5, 5}, {5, 6}, {5, 7}}); });   // a pearl spawned on (5,4) this round
    CHECK_EQ(body.tiles, idxs(m, {{5, 7}, {5, 6}, {5, 5}, {5, 4}}));
    CHECK_EQ(body.known(), 4);
    CHECK(ct.logs.size() == 1u && starts(ct.logs[0], "BODY len 2"));
    CHECK(!ct.logs.empty() && ct.logs[0].find("predicted 3 got 4") != std::string::npos);
}

PT_TEST(selfbody__test_restore_dropped_tail_out_of_view)
{
    // The restored tail tile is out of the new head's view, so only the _dropped restore can know it.
    config::DEBUG = true;
    FakeCt ct(20, 20, {10, 10});
    ct.set_body({{10, 10}, {10, 11}, {10, 12}, {10, 13}});
    auto [m, body] = start(ct);
    turn(ct, m, body, 1, [](FakeCt& c) { actions::move(c, D::NORTH); },
         [](FakeCt& c) { c.set_body({{10, 9}, {10, 10}, {10, 11}, {10, 12}, {10, 13}}); });   // unseen pearl on (10,9)
    CHECK_EQ(body.tiles, idxs(m, {{10, 13}, {10, 12}, {10, 11}, {10, 10}, {10, 9}}));
    CHECK_EQ(body.known(), 5);
    CHECK(m.is_self(m.idx(10, 13)) && m.self_index(m.idx(10, 13)) == 4);
    CHECK(ct.logs.size() == 1u && starts(ct.logs[0], "BODY len"));
}

PT_TEST(selfbody__test_restore_two_dropped_tiles_from_the_right_end)
{
    // A sprint drops three tail tiles; the engine only pays for two, so the restore must take the LAST two
    // dropped (closest to the tail that remains), not the first two.
    config::DEBUG = true;
    FakeCt ct(20, 20, {10, 10});
    ct.set_body({{10, 10}, {10, 11}, {10, 12}, {10, 13}});
    auto [m, body] = start(ct);
    turn(ct, m, body, 1, [](FakeCt& c) { actions::moves(c, {D::NORTH, D::NORTH}); },
         [](FakeCt& c) {
             // unseen pearls on (10,9) and (10,8): 4 + 2 - 1 = 5
             c.set_body({{10, 8}, {10, 9}, {10, 10}, {10, 11}, {10, 12}});
         });
    CHECK_EQ(body.tiles, idxs(m, {{10, 12}, {10, 11}, {10, 10}, {10, 9}, {10, 8}}));
    CHECK(m.is_self(m.idx(10, 12)));
    CHECK(!m.is_self(m.idx(10, 13)));
    CHECK(ct.logs.size() == 1u && starts(ct.logs[0], "BODY len"));
}

PT_TEST(selfbody__test_length_mismatch_stale_pearl)
{
    config::DEBUG = true;
    FakeCt ct(10, 10, {5, 5});
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    ct.pearls.insert({5, 4});   // map believes a pearl is there
    auto [m, body] = start(ct);
    turn(ct, m, body, 1, [](FakeCt& c) { actions::move(c, D::NORTH); },
         [](FakeCt& c) {
             c.pearls.erase({5, 4});
             c.set_body({{5, 4}, {5, 5}, {5, 6}});   // it wasn't
         });
    CHECK_EQ(body.tiles, idxs(m, {{5, 6}, {5, 5}, {5, 4}}));
    CHECK(!m.is_self(m.idx(5, 7)));
    CHECK(ct.logs.size() == 1u && ct.logs[0].find("eaten [") != std::string::npos);
}

PT_TEST(selfbody__test_no_logs_when_debug_off)
{
    config::DEBUG = false;
    FakeCt ct(10, 10, {5, 5});
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    auto [m, body] = start(ct);
    turn(ct, m, body, 1, [](FakeCt& c) { actions::move(c, D::NORTH); },
         [](FakeCt& c) { c.set_body({{5, 4}, {5, 5}, {5, 6}, {5, 7}}); });
    CHECK(ct.logs.empty());
    CHECK(body.length == 4 && body.known() == 4);   // still corrected
}

PT_TEST(selfbody__test_window_overrides_history)
{
    config::DEBUG = true;
    FakeCt ct(20, 20, {10, 10});
    std::vector<XY> xys;
    for (int i = 0; i < 6; ++i) xys.push_back({10, 10 + i});
    ct.set_body(xys);
    auto [m, body] = start(ct);
    // corrupt history: claim segment 1 is somewhere else, and make the far tail "known"
    body.predicted = body.tiles;
    auto& pr = *body.predicted;
    pr[pr.size() - 2] = m.idx(3, 3);
    m.self_seq[static_cast<std::size_t>(m.idx(3, 3))] = body.head_seq - 1;   // stamp it as that segment first
    pr[0] = m.idx(10, 15);   // true tail, out of view
    body.predicted_seq = body.head_seq;
    body._added = 0;
    body._dropped = {};
    m.update(ct, 2);
    body.update(ct, m);
    CHECK(body.tiles.size() >= 2u);
    if (body.tiles.size() < 2u) return;
    CHECK_EQ(body.tiles[body.tiles.size() - 2], m.idx(10, 11));   // window won
    CHECK_EQ(body.tiles[0], m.idx(10, 15));   // history beyond view survived
    bool any = false;
    for (const auto& l : ct.logs) any = any || starts(l, "BODY window");
    CHECK(any);
    CHECK(!m.is_self(m.idx(3, 3)));   // the stale stamp was cleared
}

PT_TEST(selfbody__test_wrap_around)
{
    config::DEBUG = true;
    FakeCt ct(10, 10, {0, 0});
    ct.set_body({{0, 0}, {0, 1}, {0, 2}});
    auto [m, body] = start(ct);
    auto pred = turn(ct, m, body, 1, [](FakeCt& c) { actions::move(c, D::NORTH); },
                     [](FakeCt& c) { c.set_body({{0, 9}, {0, 0}, {0, 1}}); });
    CHECK_EQ(body.tiles, idxs(m, {{0, 1}, {0, 0}, {0, 9}}));
    CHECK_EQ(pred.value(), idxs(m, {{0, 1}, {0, 0}, {0, 9}}));
    CHECK(ct.logs.empty());
}

PT_TEST(selfbody__test_linked_portal_single_step)
{
    config::DEBUG = true;
    FakeCt ct(10, 10, {4, 5}, 3, 0, Team::A, D::WEST);
    ct.set_body({{4, 5}, {5, 5}, {6, 5}}, D::WEST);
    linked_portal(ct);
    auto [m, body] = start(ct);
    CHECK_EQ(m.nbr[static_cast<std::size_t>(m.idx(4, 5) * 4 + 0)], m.idx(7, 2));
    auto pred = turn(ct, m, body, 1, [](FakeCt& c) { actions::move(c, D::NORTH); },
                     [](FakeCt& c) { c.set_body({{7, 2}, {4, 5}, {5, 5}}, D::NORTH, {{{4, 5}, D::NORTH}}); });
    CHECK_EQ(body.tiles, idxs(m, {{5, 5}, {4, 5}, {7, 2}}));
    CHECK_EQ(pred.value(), idxs(m, {{5, 5}, {4, 5}, {7, 2}}));
    CHECK(ct.logs.empty());
}

PT_TEST(selfbody__test_linked_portal_mid_sprint)
{
    config::DEBUG = true;
    FakeCt ct(10, 10, {4, 5}, 3, 0, Team::A, D::WEST);
    ct.set_body({{4, 5}, {5, 5}, {6, 5}, {7, 5}}, D::WEST);
    linked_portal(ct);
    auto [m, body] = start(ct);
    auto pred = turn(ct, m, body, 1, [](FakeCt& c) { actions::moves(c, {D::NORTH, D::EAST}); },
                     [](FakeCt& c) { c.set_body({{8, 2}, {7, 2}, {4, 5}}, D::EAST, {{{4, 5}, D::NORTH}}); });
    CHECK_EQ(body.tiles, idxs(m, {{4, 5}, {7, 2}, {8, 2}}));
    CHECK_EQ(pred.value(), idxs(m, {{4, 5}, {7, 2}, {8, 2}}));
    CHECK(ct.logs.empty());
}

PT_TEST(selfbody__test_unknown_portal_mid_sprint)
{
    // Portal exit far away and unseen; the sprint carries on 3 steps past it.
    config::DEBUG = true;
    FakeCt ct(30, 30, {4, 5}, 3, 0, Team::A, D::WEST);
    std::vector<XY> xys = {{4, 5}};
    for (int i = 0; i < 5; ++i) xys.push_back({5 + i, 5});
    ct.set_body(xys, D::WEST);   // length 6
    ct.portals[{4, 5, 0}] = 3;
    ct.portals[{20, 20, 0}] = 3;   // partner: north edge of (20,20)
    auto [m, body] = start(ct);
    CHECK_EQ(m.nbr[static_cast<std::size_t>(m.idx(4, 5) * 4 + 0)], -2);
    actions::moves(ct, {D::NORTH, D::EAST, D::EAST, D::EAST});
    body.predict(ct, m);
    CHECK_EQ(body.predicted.value(), (Ints{-1, -1, -1, -1}));   // 6 + 4 - (1+1+2+2) = 4, all unknown
    // engine: emerge at (20,19), then E,E,E -> head (23,19); length 4
    ct.set_body({{23, 19}, {22, 19}, {21, 19}, {20, 19}}, D::EAST);
    m.update(ct, 2);
    body.update(ct, m);
    CHECK_EQ(body.tiles, idxs(m, {{20, 19}, {21, 19}, {22, 19}, {23, 19}}));
    CHECK_EQ(body.known(), 4);
    Strs second;   // only the head check fired
    for (const auto& l : ct.logs) second.push_back(split(l).at(1));
    CHECK_EQ(second, (Strs{"head"}));
}

PT_TEST(selfbody__test_head_mismatch_marks_walked_tiles_unknown)
{
    // The step-3 loop that marks walked-but-wrong tiles -1 is what stops step 5 from stamping a wrong walk
    // into self_seq.
    config::DEBUG = true;
    FakeCt ct(30, 30, {4, 5});
    ct.set_body({{4, 5}, {5, 5}, {6, 5}, {7, 5}, {8, 5}});   // heading W, length 5
    auto [m, body] = start(ct);
    // length 5: 2 free steps, 2 paid -> 5 + 4 - (1+1+2+2) = 3
    auto pred = turn(ct, m, body, 1, [](FakeCt& c) { actions::moves(c, {D::NORTH, D::NORTH, D::NORTH, D::NORTH}); },
                     [](FakeCt& c) {
                         // stand-in for an unseen portal: the engine reports a head the geo walk never predicted
                         c.set_body({{20, 20}, {20, 21}, {20, 22}}, D::NORTH);
                     });
    CHECK_EQ(pred.value(), idxs(m, {{4, 3}, {4, 2}, {4, 1}}));
    CHECK_EQ(body.tiles, idxs(m, {{20, 22}, {20, 21}, {20, 20}}));
    CHECK_EQ(body.known(), 3);
    CHECK(!m.is_self(m.idx(4, 2)));
    CHECK(!m.is_self(m.idx(4, 1)));
    CHECK(!m.is_self(m.idx(4, 3)));
    CHECK(m.is_self(m.idx(20, 21)));
    CHECK(ct.logs.size() == 1u && starts(ct.logs[0], "BODY head"));
}

PT_TEST(selfbody__test_eaten_pearl_out_of_view_is_cleared)
{
    // A pearl eaten mid-sprint sits on a tile that may be out of view; without the step-5 clear it would
    // stay marked eaten forever, even though the tile stays one of our own body segments.
    config::DEBUG = true;
    FakeCt ct(30, 30, {10, 10});
    std::vector<XY> xys;
    for (int i = 0; i < 9; ++i) xys.push_back({10, 10 + i});   // length 9, heading N
    ct.set_body(xys);
    ct.pearls.insert({10, 9});
    auto [m, body] = start(ct);
    turn(ct, m, body, 1,
         [](FakeCt& c) { actions::moves(c, {D::NORTH, D::NORTH, D::NORTH, D::NORTH, D::NORTH}); },
         [](FakeCt& c) {
             c.pearls.erase({10, 9});
             // length 9: 3 free steps (the first eats), 2 paid -> 9 + 5 - (0+1+1+2+2) = 8
             std::vector<XY> nb;
             for (int i = 0; i < 8; ++i) nb.push_back({10, 5 + i});
             c.set_body(nb);
         });
    CHECK_EQ(m.pearl[static_cast<std::size_t>(m.idx(10, 9))], 0);
    CHECK(!m.probable_pearl(m.idx(10, 9), 2));
    CHECK(m.is_self(m.idx(10, 9)));
    CHECK(ct.logs.empty());
}

PT_TEST(selfbody__test_skipped_predict_does_not_revive_old_stamps)
{
    // If predict() is skipped mid-game, tiles the tail already left must not come back as is_self.
    FakeCt ct(10, 10, {5, 5});
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    auto [m, body] = start(ct);
    turn(ct, m, body, 1, [](FakeCt& c) { actions::move(c, D::NORTH); },
         [](FakeCt& c) { c.set_body({{5, 4}, {5, 5}, {5, 6}}); });
    int prev_head_seq = m.head_seq;
    body.predicted = std::nullopt;   // simulate a skipped predict
    ct.set_body({{5, 3}, {5, 4}, {5, 5}});
    m.update(ct, 3);
    body.update(ct, m);
    CHECK(!m.is_self(m.idx(5, 6)));
    CHECK(!m.is_self(m.idx(5, 7)));
    CHECK(m.is_self(m.idx(5, 5)));
    CHECK_EQ(body.known(), 3);
    CHECK(m.head_seq > prev_head_seq);
}

PT_TEST(selfbody__test_split_child_partly_out_of_view_then_moves)
{
    // A child of 5 whose far segments are out of view learns them as it moves.
    config::DEBUG = true;
    FakeCt ct(20, 20, {10, 10}, 3, 1);
    std::vector<XY> xys;
    for (int i = 0; i < 5; ++i) xys.push_back({10, 10 + i});   // (10,14) is 4 away: unseen
    ct.set_body(xys);
    auto [m, body] = start(ct);
    CHECK(body.known() == 4 && body.tiles[0] == -1);
    turn(ct, m, body, 1, [](FakeCt& c) { actions::move(c, D::NORTH); },
         [&](FakeCt& c) {
             std::vector<XY> nb = {{10, 9}};
             for (std::size_t i = 0; i < 4; ++i) nb.push_back(xys[i]);
             c.set_body(nb);
         });
    CHECK(body.known() == 5 && ct.logs.empty());
}

// --- own segments seen but not linked to the head ---

PT_TEST(selfbody__test_unlinked_own_segment_goes_in_occ)
{
    auto [ct, m, body] = loop_child();
    int tail = m.idx(13, 12);
    CHECK(!body.tiles.empty() && body.tiles[0] == -1);   // its place in the body is unknown
    CHECK(!m.is_self(tail));
    CHECK(m.occ[static_cast<std::size_t>(tail)] != 0);
    CHECK(m.is_friend(tail, 1, 0));
    CHECK(!pathfinding::can_enter(m, tail, 1, 1));
    CHECK(!pathfinding::can_enter(m, tail, 20, 1));   // no segment index: blocked at any step
}

PT_TEST(selfbody__test_linked_segments_and_head_stay_out_of_occ)
{
    auto [ct, m, body] = loop_child();
    for (std::size_t i = 0; i < 4; ++i) {
        int t = m.idx(LOOP[i].first, LOOP[i].second);
        CHECK(m.is_self(t) && m.occ[static_cast<std::size_t>(t)] == 0);
    }
}

PT_TEST(selfbody__test_unlinked_occ_cleared_when_seen_empty)
{
    auto [ct, m, body] = loop_child();
    turn(ct, m, body, 1, [](FakeCt& c) { actions::move(c, D::NORTH); },
         [](FakeCt& c) {
             std::vector<XY> nb = {{10, 9}};   // tail leaves (13,12) for (14,12), out of view
             for (std::size_t i = 0; i + 1 < LOOP.size(); ++i) nb.push_back(LOOP[i]);
             c.set_body(nb);
         });
    CHECK_EQ(m.occ[static_cast<std::size_t>(m.idx(13, 12))], 0);
    CHECK(!m.is_self(m.idx(13, 12)));
}

PT_TEST(selfbody__test_known_unlinked_segment_stays_self_only)
{
    // A tail known from history, visible, but past where the chain breaks: it is already in the self layer,
    // so it must not also go in occ.
    auto [ct, m, body] = loop_child();
    Ints pr;
    for (auto it = LOOP.rbegin(); it != LOOP.rend(); ++it) pr.push_back(m.idx(it->first, it->second));
    body.predicted = pr;
    body.predicted_seq = body.head_seq;
    body._added = 0;
    body._dropped = {};
    m.update(ct, 2);
    body.update(ct, m);
    int tail = m.idx(13, 12);
    CHECK(!body.tiles.empty() && body.tiles[0] == tail);
    CHECK(m.is_self(tail) && m.self_index(tail) == 11);
    CHECK_EQ(m.occ[static_cast<std::size_t>(tail)], 0);
}
