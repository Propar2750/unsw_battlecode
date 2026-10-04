// Port of v22 tests/test_mapping_cost.py (5 tests; 2 ported, 3 not ported: see NOT_PORTED).
#include "check.hh"
#include "mapping.hpp"
#include "pt_fake.hh"
#include <map>

using namespace pt;

namespace {
using mapping::N; using mapping::E; using mapping::S; using mapping::W;

// The old per-tile loop that built the geometric-neighbour table, kept as the reference.
std::vector<int> reference_geo(int w, int h)
{
    const int n = w * h;
    std::vector<int> geo(static_cast<std::size_t>(4 * n), 0);
    auto mod = [](int a, int b) { return ((a % b) + b) % b; };
    for (int idx = 0; idx < n; ++idx) {
        const int x = idx % w, y = idx / w, base = idx * 4;
        geo[static_cast<std::size_t>(base + N)] = mod(y - 1, h) * w + x;
        geo[static_cast<std::size_t>(base + E)] = y * w + mod(x + 1, w);
        geo[static_cast<std::size_t>(base + S)] = mod(y + 1, h) * w + x;
        geo[static_cast<std::size_t>(base + W)] = y * w + mod(x - 1, w);
    }
    return geo;
}

// What update's edge pass did before the skip: set_edge on every edge of every tile.
void old_edge_pass(mapping::Map& m, FakeCt& ct)
{
    for (const auto& tile : ct.get_tiles()) {
        const auto pos = tile.get_position();
        const int idx = pos.y * m.w + pos.x;
        for (int d = 0; d < 4; ++d) {
            const auto& e = tile.get_edge(DIRS[static_cast<std::size_t>(d)]);
            const int code = e.get_edge_type() == unswbc::EdgeType::KELP ? 2 : e.get_edge_type() == unswbc::EdgeType::PORTAL ? 3 : 1;
            m.set_edge(idx, d, code, e.get_portal_id());
        }
    }
}

template <class Dict> auto asmap(const Dict& d)
{
    std::map<std::decay_t<decltype(d.begin()->first)>, std::decay_t<decltype(d.begin()->second)>> out;
    for (const auto& kv : d) out.emplace(kv.first, kv.second);
    return out;
}

bool same_static_state(const mapping::Map& a, const mapping::Map& b)
{
    return a.edge == b.edge && a.portal_id == b.portal_id && a.nbr == b.nbr && asmap(a._portals) == asmap(b._portals);
}

// 20x20, head at (10,10): kelp, a portal pair both in view, a portal with one end in view.
FakeCt busy_view()
{
    FakeCt ct(20, 20, {10, 10});
    ct.kelp.insert({10, 9, N});
    ct.portals[{8, 8, W}] = 1;
    ct.portals[{12, 12, N}] = 1;
    ct.portals[{9, 11, E}] = 2;
    ct.portals[{2, 2, N}] = 2;        // out of view
    return ct;
}
}  // namespace

PT_TEST(mapping_cost__test_geo_matches_old_loop)
{
    for (auto [w, h] : std::vector<std::pair<int, int>>{{32, 32}, {54, 18}, {25, 35}, {1, 1}, {1, 5}, {5, 1}, {2, 2}, {3, 7}}) {
        pt::reset();
        mapping::Map m(w, h);
        const auto ref = reference_geo(w, h);
        std::vector<int> got;
        for (int slot = 0; slot < 4 * m.n; ++slot) got.push_back(m.geo(slot));
        CHECK(got == ref);
        // a fresh (eager) map's nbr is the geometric table
        CHECK(m.nbr == ref);
    }
}

// test_second_update_over_known_view_calls_set_edge_zero_times: not ported (monkeypatches Map.set_edge).

PT_TEST(mapping_cost__test_skipped_update_leaves_same_map_as_old_path)
{
    auto ct = busy_view();
    mapping::Map m(20, 20);
    m.update(ct, 1);
    m.update(ct, 2);

    mapping::Map ref(20, 20);
    old_edge_pass(ref, ct);
    old_edge_pass(ref, ct);
    CHECK(same_static_state(m, ref));
    // sanity: the pair is linked, the lone end still waits for its exit
    CHECK(ref.nbr[static_cast<std::size_t>(ref.idx(8, 8) * 4 + W)] >= 0);
    CHECK_EQ(ref.nbr[static_cast<std::size_t>(ref.idx(9, 11) * 4 + E)], -2);
}

// test_tile_with_one_unknown_edge_is_still_processed: not ported (monkeypatches Map.set_edge).
// test_portal_second_end_seen_later_links_after_first_end_skipped: not ported (monkeypatches Map.set_edge).
