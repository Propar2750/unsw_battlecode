// Port of v22 tests/test_enemy_length.py (17 tests; 17 ported, 0 not ported: see NOT_PORTED).
#include "check.hh"
#include "pt_fake.hh"
#include "enemy_length.hpp"
#include "mapping.hpp"

using namespace pt;

namespace {
const Team ENEMY = Team::B;
using Table = std::vector<std::pair<int, std::tuple<int, bool, int>>>;

struct Setup {
    FakeCt ct;
    mapping::Map m;
    enemy_length::EnemyLengths el;
    Setup(int w, int h, XY head) : ct(w, h, head), m(w, h) {}
};

// Python board(): head facing north, body straight south, our dragon id 1 on team A.
void board(FakeCt& ct, XY head)
{
    ct.dragon_id = 1;
    ct.team = Team::A;
    auto [hx, hy] = head;
    ct.set_body({{hx, hy}, {hx, (hy + 1) % ct.h}, {hx, (hy + 2) % ct.h}});
}

std::unique_ptr<Setup> make(int w = 12, int h = 12, XY head = {5, 5})
{
    auto s = std::make_unique<Setup>(w, h, head);
    board(s->ct, head);
    return s;
}

// Python run(ct, now, m, el): update the map from the window, then the lengths.
void run(Setup& s, int now = 1)
{
    s.m.update(s.ct, now);
    s.el.update(s.ct, s.m);
}

Table table(const Setup& s) { return items(s.el.table); }
}  // namespace

// --- fully visible ---

PT_TEST(enemy_length__test_fully_visible_two_segments_is_sure)
{
    auto s = make();
    s->ct.place({{3, 3}, {3, 4}}, 20, ENEMY);
    run(*s, 4);
    CHECK_EQ(table(*s), (Table{{20, {4, true, 2}}}));
}

PT_TEST(enemy_length__test_fully_visible_three_segments_is_sure)
{
    auto s = make();
    s->ct.place({{7, 3}, {7, 4}, {7, 5}}, 20, ENEMY);
    run(*s, 4);
    CHECK_EQ(table(*s), (Table{{20, {4, true, 3}}}));
}

// --- vision edge ---

PT_TEST(enemy_length__test_tail_at_vision_edge_is_unsure)
{
    auto s = make();
    s->ct.place({{6, 3}, {7, 3}, {8, 3}}, 20, ENEMY);   // tail on x=8, (9, 3) out of view
    run(*s);
    CHECK_EQ(table(*s), (Table{{20, {1, false, 3}}}));
}

PT_TEST(enemy_length__test_tail_at_vision_edge_behind_kelp_is_sure)
{
    auto s = make();
    s->ct.place({{6, 3}, {7, 3}, {8, 3}}, 20, ENEMY);
    s->ct.kelp.insert({8, 3, 1});   // the tail's only unseen side is kelp
    run(*s);
    CHECK_EQ(table(*s), (Table{{20, {1, true, 3}}}));
}

PT_TEST(enemy_length__test_head_out_of_view_is_unsure)
{
    auto s = make();
    s->ct.place({{9, 4}, {8, 4}, {7, 4}}, 20, ENEMY);   // head on x=9, out of view
    run(*s);
    CHECK_EQ(table(*s), (Table{{20, {1, false, 2}}}));
}

PT_TEST(enemy_length__test_head_only_sighting_at_edge_is_unsure)
{
    auto s = make();
    s->ct.place({{8, 4}, {9, 4}, {10, 4}}, 20, ENEMY);   // only the head in view
    run(*s);
    CHECK_EQ(table(*s), (Table{{20, {1, false, 1}}}));
}

PT_TEST(enemy_length__test_disconnected_pieces_are_unsure_with_all_counted)
{
    auto s = make();
    // leaves view through (9, 3) and comes back through (9, 4)
    s->ct.place({{7, 3}, {8, 3}, {9, 3}, {9, 4}, {8, 4}, {7, 4}}, 20, ENEMY);
    run(*s);
    CHECK_EQ(table(*s), (Table{{20, {1, false, 4}}}));
}

// --- portals ---

PT_TEST(enemy_length__test_tail_next_to_unknown_portal_exit_is_unsure)
{
    auto s = make();
    s->ct.portals[{4, 4, 3}] = 1;     // tail's west edge ...
    s->ct.portals[{10, 10, 3}] = 1;   // ... exits out of view (unknown)
    s->ct.place({{4, 2}, {4, 3}, {4, 4}}, 20, ENEMY);
    run(*s);
    CHECK_EQ(s->m.nbr[static_cast<std::size_t>(s->m.idx(4, 4) * 4 + 3)], -2);
    CHECK_EQ(table(*s), (Table{{20, {1, false, 3}}}));
}

PT_TEST(enemy_length__test_tail_next_to_linked_portal_with_visible_exit_is_sure)
{
    auto s = make();
    s->ct.portals[{4, 4, 3}] = 1;   // west of (4, 4) -> (6, 6)
    s->ct.portals[{7, 6, 3}] = 1;
    s->ct.place({{4, 2}, {4, 3}, {4, 4}}, 20, ENEMY);
    run(*s);
    CHECK_EQ(s->m.nbr[static_cast<std::size_t>(s->m.idx(4, 4) * 4 + 3)], s->m.idx(6, 6));
    CHECK_EQ(table(*s), (Table{{20, {1, true, 3}}}));
}

PT_TEST(enemy_length__test_chain_through_linked_portal_is_walked)
{
    auto s = make();
    s->ct.portals[{4, 4, 3}] = 1;   // (4, 4) W <-> (6, 6) E
    s->ct.portals[{7, 6, 3}] = 1;
    s->ct.place({{4, 3}, {4, 4}, {6, 6}}, 20, ENEMY, std::nullopt, {{{6, 6}, D::EAST}});
    run(*s);
    CHECK_EQ(table(*s), (Table{{20, {1, true, 3}}}));
}

// --- shapes ---

PT_TEST(enemy_length__test_coiled_head_facing_into_own_body_is_sure)
{
    auto s = make();
    // 2x2 loop: head (7, 3) heading south, into its own tail (7, 4)
    s->ct.place({{7, 3}, {8, 3}, {8, 4}, {7, 4}}, 20, ENEMY, D::SOUTH);
    run(*s);
    CHECK_EQ(table(*s), (Table{{20, {1, true, 4}}}));
}

PT_TEST(enemy_length__test_u_shape_is_sure)
{
    auto s = make();
    s->ct.place({{3, 3}, {3, 4}, {3, 5}, {4, 5}, {4, 4}}, 20, ENEMY, D::EAST);
    run(*s);
    CHECK_EQ(table(*s), (Table{{20, {1, true, 5}}}));
}

PT_TEST(enemy_length__test_two_adjacent_enemies_counted_separately)
{
    auto s = make();
    s->ct.place({{3, 3}, {3, 4}}, 20, ENEMY);
    s->ct.place({{4, 3}, {4, 4}, {4, 5}}, 30, ENEMY);
    run(*s);
    CHECK_EQ(table(*s), (Table{{20, {1, true, 2}}, {30, {1, true, 3}}}));
}

PT_TEST(enemy_length__test_teammates_and_own_id_ignored)
{
    auto s = make();
    s->ct.place({{3, 3}, {3, 4}}, 7, Team::A);   // teammate
    run(*s);
    CHECK_EQ(table(*s), (Table{}));
    // our own id in occ (an unlinked own segment), even with the other team bit
    s->m.occ[static_cast<std::size_t>(s->m.idx(7, 7))] = static_cast<int>(mapping::pack_occ(1, 0, 0, s->m.my_id));
    s->el.update(s->ct, s->m);
    CHECK_EQ(table(*s), (Table{}));
}

PT_TEST(enemy_length__test_wrap_across_board_edge)
{
    auto s = make(12, 12, {0, 0});   // window x 9..3, y 9..3
    s->ct.place({{2, 1}, {2, 0}, {2, 11}, {2, 10}}, 20, ENEMY);
    run(*s);
    CHECK_EQ(table(*s), (Table{{20, {1, true, 4}}}));
}

PT_TEST(enemy_length__test_board_narrower_than_window_counts_each_segment_once)
{
    auto s = make(5, 5, {0, 0});   // the window repeats tiles
    s->ct.place({{2, 1}, {2, 2}, {2, 3}}, 20, ENEMY);
    run(*s);
    CHECK_EQ(table(*s), (Table{{20, {1, true, 3}}}));
}

// --- over turns ---

PT_TEST(enemy_length__test_resighting_overwrites_and_unseen_keeps_record)
{
    auto s = make(16, 16);
    s->ct.place({{7, 3}, {7, 4}, {7, 5}}, 20, ENEMY);
    s->ct.place({{3, 7}, {3, 6}}, 30, ENEMY);
    run(*s, 1);
    CHECK_EQ(table(*s), (Table{{20, {1, true, 3}}, {30, {1, true, 2}}}));

    // turn 2: we move east (x 5..11 in view, 30 out of view); 20 now half out of view
    std::erase_if(s->ct.parts, [](auto& kv) { return kv.second.id == 20; });
    s->ct.set_body({{8, 5}, {8, 6}, {8, 7}});
    s->ct.place({{9, 2}, {8, 2}}, 20, ENEMY);   // tail on y=2, (8, 1) out of view
    run(*s, 2);
    CHECK_EQ(table(*s), (Table{{20, {2, false, 2}}, {30, {1, true, 2}}}));
}
