// Port of v22 tests/test_mapping_self.py (11 tests; 11 ported, 0 not ported: see NOT_PORTED).
#include "check.hh"
#include "mapping.hpp"
#include "pt_fake.hh"
#include <algorithm>
#include <map>
#include <vector>

using namespace pt;

namespace {

mapping::Map make(FakeCt& ct, int now = 1)
{
    mapping::Map m(ct.w, ct.h);
    m.update(ct, now);
    return m;
}

void drop_dragon(FakeCt& ct, int id)
{
    std::erase_if(ct.parts, [id](const auto& kv) { return kv.second.id == id; });
}

// Python dict equality: same keys and values, order ignored.
bool same_view(const PyDict<int, int>& v, const std::map<int, int>& want)
{
    if (v.size() != want.size()) return false;
    for (const auto& [k, x] : want)
        if (!v.contains(k) || v.get(k) != x) return false;
    return true;
}

}  // namespace

PT_TEST(mapping_self__test_update_sets_identity)
{
    FakeCt ct(10, 10, {5, 5}, 3, 7, Team::B);
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    auto m = make(ct);
    CHECK_EQ(m.my_id, 7);
    CHECK_EQ(m.my_team, 1);
}

PT_TEST(mapping_self__test_own_parts_never_in_occ_but_in_self_view)
{
    FakeCt ct(10, 10, {5, 5}, 3, 7);
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    auto m = make(ct);
    for (XY xy : std::vector<XY>{{5, 5}, {5, 6}, {5, 7}}) CHECK_EQ(m.occ[static_cast<std::size_t>(m.idx(xy.first, xy.second))], 0);
    CHECK(same_view(m.self_view, {{m.idx(5, 5), 0}, {m.idx(5, 6), 0}, {m.idx(5, 7), 0}}));   // all face north
}

PT_TEST(mapping_self__test_self_view_is_rebuilt_each_update)
{
    FakeCt ct(10, 10, {5, 5}, 3, 7);
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    auto m = make(ct);
    ct.set_body({{5, 4}, {5, 5}, {5, 6}});
    m.update(ct, 2);
    CHECK(!m.self_view.contains(m.idx(5, 7)));
    CHECK(m.self_view.contains(m.idx(5, 4)));
}

PT_TEST(mapping_self__test_friend_and_enemy_land_in_occ_with_team)
{
    FakeCt ct(10, 10, {5, 5}, 3, 7, Team::A);
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    ct.place({{2, 2}, {3, 2}}, 3, Team::A);
    ct.place({{8, 8}, {8, 7}}, 9, Team::B);
    auto m = make(ct, 4);
    auto [team, is_head, d, did] = mapping::unpack_occ(m.occ[static_cast<std::size_t>(m.idx(2, 2))]);
    CHECK(team == 0 && is_head == 1 && did == 3);
    std::tie(team, is_head, d, did) = mapping::unpack_occ(m.occ[static_cast<std::size_t>(m.idx(8, 7))]);
    CHECK(team == 1 && is_head == 0 && did == 9);
    CHECK(m.is_friend(m.idx(2, 2), 4, 0) && !m.is_enemy(m.idx(2, 2), 4, 0));
    CHECK(m.is_enemy(m.idx(8, 7), 4, 0) && !m.is_friend(m.idx(8, 7), 4, 0));
}

PT_TEST(mapping_self__test_friend_enemy_respect_max_age)
{
    FakeCt ct(10, 10, {5, 5}, 3, 7, Team::A);
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    ct.place({{2, 2}, {3, 2}}, 3, Team::A);
    ct.place({{8, 8}, {8, 7}}, 9, Team::B);
    auto m = make(ct, 3);
    CHECK(m.is_friend(m.idx(2, 2), 5, 1) == false);
    CHECK(m.is_friend(m.idx(2, 2), 5, 2) == true);
    CHECK(m.is_enemy(m.idx(8, 8), 5, 1) == false);
    CHECK(m.is_enemy(m.idx(8, 8), 5, 2) == true);
}

PT_TEST(mapping_self__test_is_self_uses_sequence_window)
{
    mapping::Map m(10, 10);
    m.head_seq = 10;
    m.my_length = 3;
    int t = m.idx(1, 1);
    m.self_seq[static_cast<std::size_t>(t)] = 8;
    CHECK(m.is_self(t) && m.self_index(t) == 2);
    m.self_seq[static_cast<std::size_t>(t)] = 7;
    CHECK(!m.is_self(t));
    m.self_seq[static_cast<std::size_t>(t)] = -1;
    CHECK(!m.is_self(t));
    m.self_seq[static_cast<std::size_t>(t)] = 10;
    CHECK(m.is_self(t) && m.self_index(t) == 0);
}

PT_TEST(mapping_self__test_blocked_by_dragon_any_of_the_three)
{
    FakeCt ct(10, 10, {5, 5}, 3, 7, Team::A);
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    ct.place({{2, 2}, {3, 2}}, 3, Team::A);
    ct.place({{8, 8}, {8, 7}}, 9, Team::B);
    auto m = make(ct, 3);
    m.head_seq = 5;
    m.my_length = 3;
    m.self_seq[static_cast<std::size_t>(m.idx(5, 5))] = 5;
    CHECK(m.blocked_by_dragon(m.idx(5, 5), 3, 0));    // self
    CHECK(m.blocked_by_dragon(m.idx(2, 2), 3, 0));    // friend
    CHECK(m.blocked_by_dragon(m.idx(8, 8), 3, 0));    // enemy
    CHECK(!m.blocked_by_dragon(m.idx(0, 0), 3, 0));   // empty
    CHECK(!m.blocked_by_dragon(m.idx(2, 2), 9, 0));   // too old
}

PT_TEST(mapping_self__test_enemy_view_holds_only_enemy_segments)
{
    FakeCt ct(10, 10, {5, 5}, 3, 7, Team::A);
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});   // own id: not listed
    ct.place({{2, 2}, {3, 2}}, 3, Team::A);   // teammate: not listed
    ct.place({{8, 8}, {8, 7}}, 9, Team::B);
    auto m = make(ct);
    auto got = m.enemy_view;
    std::sort(got.begin(), got.end());
    std::vector<int> want = {m.idx(8, 8), m.idx(8, 7)};
    std::sort(want.begin(), want.end());
    CHECK_EQ(got, want);
}

PT_TEST(mapping_self__test_enemy_view_is_rebuilt_each_update)
{
    FakeCt ct(10, 10, {5, 5}, 3, 7, Team::A);
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    ct.place({{8, 8}, {8, 7}}, 9, Team::B);
    auto m = make(ct);
    drop_dragon(ct, 9);
    ct.place({{3, 3}}, 9, Team::B, D::NORTH);
    m.update(ct, 2);
    CHECK_EQ(m.enemy_view, (std::vector<int>{m.idx(3, 3)}));
    drop_dragon(ct, 9);
    m.update(ct, 3);
    CHECK_EQ(m.enemy_view, (std::vector<int>{}));
}

// --- ally_heads (spec docs/specs/2026-10-02-friendly-check.md §3) ---

PT_TEST(mapping_self__test_ally_heads_lists_ally_heads_in_view_only)
{
    FakeCt ct(10, 10, {5, 5}, 3, 7, Team::A);
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    ct.place({{2, 2}, {3, 2}}, 3, Team::A);   // ally: head (2, 2), body (3, 2)
    ct.place({{8, 8}, {8, 7}}, 9, Team::B);   // enemy head: not an ally
    auto m = make(ct, 4);
    CHECK_EQ(m.ally_heads, (std::vector<int>{m.idx(2, 2)}));   // not our head, not the ally's body
    CHECK_EQ(m.enemy_view, (std::vector<int>{m.idx(8, 7), m.idx(8, 8)}));
}

PT_TEST(mapping_self__test_ally_heads_is_rebuilt_each_update)
{
    FakeCt ct(10, 10, {5, 5}, 3, 7, Team::B);
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    ct.place({{3, 3}, {3, 4}}, 4, Team::B);
    auto m = make(ct);
    CHECK_EQ(m.ally_heads, (std::vector<int>{m.idx(3, 3)}));
    drop_dragon(ct, 4);
    m.update(ct, 2);
    CHECK_EQ(m.ally_heads, (std::vector<int>{}));
}
