// Port of v22 tests/test_pathfinding.py (57 tests; 55 ported, 2 not ported: see NOT_PORTED).
// The Python random boards use random.Random; here a std::mt19937 with the same seeds stands in (same
// shapes of board, different boards).
#include "check.hh"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "pearls.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include <algorithm>
#include <map>
#include <memory>
#include <random>

using namespace pt;

namespace {
using pathfinding::astar;
using pathfinding::astar_toward;
using pathfinding::bfs;
using pathfinding::can_enter;
using pathfinding::portal_costs;
using pathfinding::portal_h;
using pathfinding::torus_dist;
using pathfinding::VirtualBody;
using Path = std::optional<std::vector<int>>;
using AR = std::tuple<int, Path>;
using Ints = std::vector<int>;

AR ar(int code) { return AR(code, std::nullopt); }
AR ar(int code, Ints p) { return AR(code, std::move(p)); }

mapping::Map make(int w = 10, int h = 10)
{
    mapping::Map m(w, h);
    m.last_seen.assign(static_cast<std::size_t>(m.n), 1);
    return m;
}

int walk(const mapping::Map& m, int start, const Ints& dirs)
{
    int idx = start;
    for (int d : dirs) idx = m.nbr[static_cast<std::size_t>(idx * 4 + d)];
    return idx;
}

// tiles head first
void set_body(mapping::Map& m, const std::vector<XY>& tiles)
{
    const int L = static_cast<int>(tiles.size());
    for (int k = 0; k < L; ++k) m.self_seq[static_cast<std::size_t>(m.idx(tiles[k].first, tiles[k].second))] = L - 1 - k;
    m.head_seq = L - 1;
    m.my_length = L;
}

template <class Dict> auto asmap(const Dict& d)
{
    std::map<std::decay_t<decltype(d.begin()->first)>, std::decay_t<decltype(d.begin()->second)>> out;
    for (const auto& kv : d) out.emplace(kv.first, kv.second);
    return out;
}

template <class Dict> std::set<int> keys(const Dict& d)
{
    std::set<int> out;
    for (const auto& kv : d) out.insert(kv.first);
    return out;
}

pathfinding::Goal is(int target)
{
    return [target](int i, int) { return i == target; };
}

int rnd(std::mt19937& rng, int n) { return static_cast<int>(rng() % static_cast<unsigned>(n)); }
int rnd(std::mt19937& rng, int a, int b) { return a + rnd(rng, b - a); }
double rnd01(std::mt19937& rng) { return static_cast<double>(rng()) / 4294967296.0; }

int occ_of(int team, int id) { return static_cast<int>(mapping::pack_occ(team, 0, 0, id)); }
}  // namespace

// --- can_enter ---

PT_TEST(pathfinding__test_own_tail_blocks_on_the_turn_it_leaves)
{
    auto m = make();
    set_body(m, {{5, 5}, {5, 6}, {5, 7}});
    const int tail = m.idx(5, 7);
    CHECK(!can_enter(m, tail, 1, 1));       // engine: moving into own tail kills
    CHECK(can_enter(m, tail, 2, 1));
}

PT_TEST(pathfinding__test_neck_blocks_first_step)
{
    auto m = make();
    set_body(m, {{5, 5}, {5, 6}, {5, 7}});
    CHECK(!can_enter(m, m.idx(5, 6), 1, 1));
    CHECK(!can_enter(m, m.idx(5, 6), 2, 1));
    CHECK(can_enter(m, m.idx(5, 6), 3, 1));
}

PT_TEST(pathfinding__test_other_dragon_respects_max_age)
{
    auto m = make();
    const int i = m.idx(3, 3);
    m.occ[static_cast<std::size_t>(i)] = occ_of(1, 9);
    m.last_seen[static_cast<std::size_t>(i)] = 5;
    CHECK(!can_enter(m, i, 1, 5));
    CHECK(can_enter(m, i, 1, 7, 1));
    CHECK(!can_enter(m, i, 1, 7, 2));
}

// --- bfs ---

PT_TEST(pathfinding__test_bfs_unknown_start_is_empty)
{
    auto res = bfs(make(), -1, 1);
    CHECK_EQ(res->found, -1);
    CHECK_EQ(items(res->dist), (std::vector<std::pair<int, int>>{{-1, 0}}));
}

PT_TEST(pathfinding__test_bfs_wraps_around_board)
{
    auto m = make();
    auto res = bfs(m, m.idx(0, 5), 1);
    CHECK_EQ(res->dist.get(m.idx(9, 5)), 1);
    CHECK(res->path(m.idx(9, 5)) == Ints{W});
}

PT_TEST(pathfinding__test_bfs_goal_stops_and_path_matches_first)
{
    auto m = make();
    const int target = m.idx(7, 3);
    auto res = bfs(m, m.idx(5, 5), 1, is(target));
    CHECK_EQ(res->found, target);
    CHECK_EQ(res->dist.get(target), 4);
    auto p = res->path(target).value();
    CHECK_EQ(p.size(), 4u);
    if (p.empty()) return;
    CHECK_EQ(p[0], res->first.get(target));
    CHECK_EQ(walk(m, m.idx(5, 5), p), target);
}

PT_TEST(pathfinding__test_bfs_goal_never_matches_start)
{
    auto m = make();
    auto res = bfs(m, m.idx(5, 5), 1, [](int, int) { return true; });
    CHECK(res->found != m.idx(5, 5));
    CHECK_EQ(res->dist.get(res->found), 1);
}

PT_TEST(pathfinding__test_bfs_max_dist)
{
    auto m = make();
    auto res = bfs(m, m.idx(5, 5), 1, {}, 2);
    int mx = 0;
    for (const auto& kv : res->dist) mx = std::max(mx, kv.second);
    CHECK_EQ(mx, 2);
    CHECK_EQ(res->dist.size(), static_cast<std::size_t>(1 + 4 + 8));
}

PT_TEST(pathfinding__test_bfs_kelp_and_unknown_portal_not_crossed)
{
    auto m = make();
    const int s = m.idx(5, 5);
    m.set_edge(s, E, 2, -1);                  // kelp
    m.set_edge(s, N, 3, 7);                   // portal, exit unknown
    auto res = bfs(m, s, 1, {}, 1);
    CHECK(!res->reached(m.idx(6, 5)) && !res->reached(m.idx(5, 4)));
    CHECK(res->reached(m.idx(4, 5)) && res->reached(m.idx(5, 6)));
}

PT_TEST(pathfinding__test_bfs_goes_through_linked_portal)
{
    auto m = make(20, 20);
    const int a = m.idx(2, 2), b = m.idx(15, 15);
    m.set_edge(a, E, 3, 1);                   // portal on (2,2)'s east side
    m.set_edge(b, E, 3, 1);                   // partner on (15,15)'s east side
    auto res = bfs(m, a, 1);
    CHECK_EQ(res->dist.get(m.idx(16, 15)), 1);   // east across A comes out east of B
    CHECK_EQ(walk(m, a, res->path(m.idx(16, 15)).value()), m.idx(16, 15));
}

PT_TEST(pathfinding__test_bfs_body_tile_reached_later_by_longer_path)
{
    auto m = make();
    set_body(m, {{5, 5}, {5, 6}, {5, 7}});
    auto res = bfs(m, m.idx(5, 5), 1);
    CHECK_EQ(res->dist.get(m.idx(5, 6)), 3);     // blocked at t=1, free by t=3
}

// --- astar ---

PT_TEST(pathfinding__test_astar_trivial_cases)
{
    auto m = make();
    CHECK(astar(m, m.idx(1, 1), m.idx(1, 1), 1) == ar(pathfinding::FOUND, {}));
    CHECK(astar(m, -1, 3, 1) == ar(pathfinding::UNREACHABLE));
    CHECK(astar(m, 3, -1, 1) == ar(pathfinding::UNREACHABLE));
}

PT_TEST(pathfinding__test_astar_found_gives_a_path)
{
    auto m = make();
    const int s = m.idx(2, 2), t = m.idx(5, 4);
    auto [code, p] = astar(m, s, t, 1);
    CHECK_EQ(code, pathfinding::FOUND);
    CHECK(p.has_value() && p->size() == 5u && walk(m, s, *p) == t);
}

PT_TEST(pathfinding__test_astar_too_costly_when_max_nodes_too_small)
{
    auto m = make();
    const int s = m.idx(0, 0), t = m.idx(5, 5);
    CHECK(astar(m, s, t, 1, 0, 3) == ar(pathfinding::TOO_COSTLY));
    auto [code, p] = astar(m, s, t, 1, 0, -1);     // no limit
    CHECK_EQ(code, pathfinding::FOUND);
    CHECK(p.has_value() && p->size() == 10u);
}

PT_TEST(pathfinding__test_astar_unreachable_beats_too_costly_when_the_open_set_empties_first)
{
    auto m = make();
    const int t = m.idx(5, 5);
    for (int d = 0; d < 4; ++d) m.set_edge(t, d, 2, -1);
    const int s = m.idx(0, 0);
    for (int d = 0; d < 4; ++d) m.set_edge(s, d, 2, -1);   // start boxed in too: 1 node expanded
    CHECK(astar(m, s, t, 1, 0, 5) == ar(pathfinding::UNREACHABLE));
}

PT_TEST(pathfinding__test_astar_max_age_minus_one_ignores_dragon_past_the_first_step)
{
    auto m = make();
    const int s = m.idx(5, 5), t = m.idx(5, 2);
    const int block = m.idx(5, 3);                 // two steps ahead: it will have moved
    m.occ[static_cast<std::size_t>(block)] = occ_of(1, 9);
    m.last_seen[static_cast<std::size_t>(block)] = 1;
    CHECK_EQ(std::get<1>(astar(m, s, t, 1))->size(), 5u);    // round the dragon
    CHECK(astar(m, s, t, 1, -1) == ar(pathfinding::FOUND, {N, N, N}));
}

PT_TEST(pathfinding__test_astar_dragon_next_to_the_head_blocks_the_first_step)
{
    auto m = make();
    const int s = m.idx(5, 5), t = m.idx(5, 3);
    const int block = m.idx(5, 4);                 // right in front, seen this round
    m.occ[static_cast<std::size_t>(block)] = occ_of(1, 9);
    m.last_seen[static_cast<std::size_t>(block)] = 1;
    auto [code, p] = astar(m, s, t, 1, -1);
    CHECK_EQ(code, pathfinding::FOUND);
    CHECK(p.has_value() && p->size() == 4u && (*p)[0] != N);
}

PT_TEST(pathfinding__test_astar_matches_bfs_length_around_walls)
{
    auto m = make();
    const int s = m.idx(2, 5), t = m.idx(7, 5);
    for (int y = 0; y < 10; ++y)
        if (y != 0) m.set_edge(m.idx(4, y), E, 2, -1);   // kelp wall with a gap at y=0
    auto [code, p] = astar(m, s, t, 1);
    CHECK_EQ(code, pathfinding::FOUND);
    CHECK(p.has_value() && walk(m, s, *p) == t);
    if (!p) return;
    CHECK_EQ(static_cast<int>(p->size()), bfs(m, s, 1)->dist.get(t));
}

PT_TEST(pathfinding__test_astar_uses_portal_shortcut)
{
    auto m = make(30, 30);
    const int s = m.idx(0, 0), t = m.idx(15, 15);
    m.set_edge(m.idx(1, 0), E, 3, 4);
    m.set_edge(m.idx(14, 15), E, 3, 4);            // east across lands on (15,15)
    auto [code, p] = astar(m, s, t, 1);
    CHECK_EQ(code, pathfinding::FOUND);
    CHECK(p.has_value() && walk(m, s, *p) == t);
    if (!p) return;
    CHECK_EQ(p->size(), 2u);
    CHECK_EQ(bfs(m, s, 1)->dist.get(t), 2);
    CHECK_EQ(torus_dist(m, s, t), 30);             // the plain heuristic would overestimate
}

PT_TEST(pathfinding__test_astar_unreachable)
{
    auto m = make();
    const int t = m.idx(5, 5);
    for (int d = 0; d < 4; ++d) m.set_edge(t, d, 2, -1);
    CHECK(astar(m, m.idx(0, 0), t, 1) == ar(pathfinding::UNREACHABLE));
}

PT_TEST(pathfinding__test_astar_respects_own_body)
{
    auto m = make();
    set_body(m, {{5, 5}, {5, 6}, {5, 7}});
    auto [code, p] = astar(m, m.idx(5, 5), m.idx(5, 6), 1);
    CHECK_EQ(code, pathfinding::FOUND);
    CHECK(p.has_value() && p->size() == 3u && (*p)[0] != S);
}

PT_TEST(pathfinding__test_astar_agrees_with_bfs_on_random_boards)
{
    std::mt19937 rng(0);
    for (int board = 0; board < 40; ++board) {
        auto m = make(12, 9);
        pathfinding::clear_cache();   // Python's cache keeps the old Map alive, so a new Map is never "the same"; C++ compares addresses and m is reused
        for (int i = 0; i < 40; ++i) m.set_edge(rnd(rng, m.n), rnd(rng, 4), 2, -1);
        const bool portals = board % 2 == 1;       // the heuristic ignores portals: shortest only without them
        for (int pid = 0; pid < (portals ? 3 : 0); ++pid) {
            m.set_edge(rnd(rng, m.n), rnd(rng, 4), 3, pid);
            m.set_edge(rnd(rng, m.n), rnd(rng, 4), 3, pid);
        }
        const int s = rnd(rng, m.n);
        auto res = bfs(m, s, 1);
        Ints all(static_cast<std::size_t>(m.n));
        for (int i = 0; i < m.n; ++i) all[static_cast<std::size_t>(i)] = i;
        std::shuffle(all.begin(), all.end(), rng);
        for (int k = 0; k < 10; ++k) {
            const int t = all[static_cast<std::size_t>(k)];
            auto [code, p] = astar(m, s, t, 1);
            if (t == s) {
                CHECK(std::make_tuple(code, p) == ar(pathfinding::FOUND, {}));
            } else if (res->reached(t)) {
                CHECK_EQ(code, pathfinding::FOUND);
                CHECK(p.has_value() && walk(m, s, *p) == t);
                if (p.has_value()) {
                    const int len = static_cast<int>(p->size());
                    CHECK(portals ? len >= res->dist.get(t) : len == res->dist.get(t));
                }
            } else {
                CHECK(std::make_tuple(code, p) == ar(pathfinding::UNREACHABLE));
            }
        }
    }
}

PT_TEST(pathfinding__test_astar_ties_go_to_the_deeper_node)
{
    auto m = make(32, 32);
    const int s = m.idx(0, 0), t = m.idx(16, 16);   // far corner on the torus
    auto [code, p] = astar(m, s, t, 1, 0, 33);      // path length 32, +1 for the start
    CHECK_EQ(code, pathfinding::FOUND);
    CHECK(p.has_value() && p->size() == 32u && walk(m, s, *p) == t);
}

// --- per-turn cache ---

namespace {
std::shared_ptr<pathfinding::Search> fresh_full(const mapping::Map& m, int start, int now)
{
    pathfinding::clear_cache();
    return bfs(m, start, now);
}
}  // namespace

PT_TEST(pathfinding__test_cache_reuses_same_search_in_a_turn)
{
    auto m = make();
    auto a = bfs(m, m.idx(5, 5), 1);
    auto b = bfs(m, m.idx(5, 5), 1);
    CHECK(a == b && a->complete());
}

PT_TEST(pathfinding__test_cache_resets_on_new_round_or_new_map)
{
    auto m = make();
    auto a = bfs(m, m.idx(5, 5), 1);
    CHECK(bfs(m, m.idx(5, 5), 2) != a);
    auto other = make();
    CHECK(bfs(other, m.idx(5, 5), 2) != a);
}

PT_TEST(pathfinding__test_cache_separate_per_start_and_max_age)
{
    auto m = make();
    auto a = bfs(m, m.idx(5, 5), 1);
    CHECK(bfs(m, m.idx(4, 4), 1) != a);
    CHECK(bfs(m, m.idx(5, 5), 1, {}, -1, 3) != a);
    CHECK(bfs(m, m.idx(5, 5), 1) == a);
}

PT_TEST(pathfinding__test_early_stop_then_resume_matches_fresh_full_search)
{
    auto m = make();
    set_body(m, {{5, 5}, {5, 6}, {5, 7}});
    m.set_edge(m.idx(6, 5), E, 2, -1);
    const int s = m.idx(5, 5);
    const int target = m.idx(6, 5);
    pathfinding::clear_cache();
    auto res = bfs(m, s, 1, is(target));
    CHECK_EQ(res->found, target);
    CHECK(!res->complete());
    res = bfs(m, s, 1);                               // carries on from the frontier
    auto full = fresh_full(m, s, 1);
    CHECK(res != full);
    CHECK(asmap(res->dist) == asmap(full->dist));
    CHECK(asmap(res->first) == asmap(full->first));
    CHECK(asmap(res->parent) == asmap(full->parent));
}

PT_TEST(pathfinding__test_goal_query_respects_max_dist_on_cached_tiles)
{
    auto m = make();
    const int s = m.idx(5, 5);
    bfs(m, s, 1);                                     // everything reached
    auto res = bfs(m, s, 1, is(m.idx(9, 9)), 3);
    CHECK_EQ(res->found, -1);
}

PT_TEST(pathfinding__test_max_dist_then_deeper_query_extends)
{
    auto m = make();
    const int s = m.idx(5, 5);
    pathfinding::clear_cache();
    auto res = bfs(m, s, 1, {}, 1);
    CHECK(res->dist.size() == 5u && !res->complete());
    res = bfs(m, s, 1, {}, 2);
    CHECK_EQ(res->dist.size(), 13u);
    res = bfs(m, s, 1);
    CHECK(asmap(res->dist) == asmap(fresh_full(m, s, 1)->dist));
}

PT_TEST(pathfinding__test_found_is_per_query)
{
    auto m = make();
    const int s = m.idx(5, 5);
    auto res = bfs(m, s, 1, [](int, int t) { return t == 2; });
    CHECK(res->found >= 0);
    res = bfs(m, s, 1, [](int, int) { return false; });
    CHECK_EQ(res->found, -1);
}

PT_TEST(pathfinding__test_find_nearest_pearl_uses_the_cache)
{
    auto m = see_all(make());
    m.next_spawn.assign(static_cast<std::size_t>(m.n), -1);
    put_pearl(m, 8, 5);
    const int s = m.idx(5, 5);
    const Ints body{m.idx(5, 7), m.idx(5, 6), s};
    pathfinding::clear_cache();
    auto r = pearls::find_nearest_pearl(m, s, 1, body, policy::NORMAL);
    CHECK(r.has_value() && std::get<0>(*r) == m.idx(8, 5));
    auto search = bfs(m, s, 1, {}, 0);
    CHECK(search->reached(m.idx(8, 5)));              // the pearl search's tiles are kept
    r = pearls::find_nearest_pearl(m, s, 1, body, policy::NORMAL);
    CHECK(r.has_value() && std::get<0>(*r) == m.idx(8, 5));
}

PT_TEST(pathfinding__test_dist_to_extends_only_as_far_as_needed)
{
    auto m = make();
    const int s = m.idx(5, 5);
    pathfinding::clear_cache();
    auto search = bfs(m, s, 1, {}, 1);
    CHECK_EQ(search->dist_to(m.idx(8, 5)), 3);
    CHECK(!search->complete());                       // stopped once (8, 5) was reached
    auto full = fresh_full(m, s, 1);
    for (const auto& kv : search->dist) {
        CHECK(full->dist.contains(kv.first));
        if (full->dist.contains(kv.first)) CHECK_EQ(full->dist.get(kv.first), kv.second);
    }
    for (const auto& kv : full->dist)
        if (search->dist.contains(kv.first)) CHECK_EQ(search->dist.get(kv.first), kv.second);
}

PT_TEST(pathfinding__test_dist_to_unreachable)
{
    auto m = make();
    const int t = m.idx(2, 2);
    for (int d = 0; d < 4; ++d) m.set_edge(t, d, 2, -1);
    pathfinding::clear_cache();
    auto search = bfs(m, m.idx(5, 5), 1, {}, 0);
    CHECK_EQ(search->dist_to(t), -1);
    CHECK(search->complete());
}

// --- virtual bodies and known-only searches ---

PT_TEST(pathfinding__test_virtual_body_seg_and_known_prefix)
{
    VirtualBody vb({7, -1, 3, 4, 5});                 // tail first
    CHECK_EQ(vb.length, 5);
    CHECK((asmap(vb.seg) == std::map<int, int>{{7, 4}, {3, 2}, {4, 1}, {5, 0}}));
    CHECK_EQ(vb.known_prefix, 3);
    CHECK_EQ(VirtualBody({1, 2, 3}).known_prefix, 3);
    CHECK_EQ(VirtualBody({1, 2, -1}).known_prefix, 0);
}

PT_TEST(pathfinding__test_virtual_body_revisit_keeps_head_side_index)
{
    VirtualBody vb({9, 8, 9});
    CHECK_EQ(vb.seg.get(9), 0);
}

PT_TEST(pathfinding__test_can_enter_virtual_matches_self_layer)
{
    auto m = make();
    const std::vector<XY> xs{{5, 5}, {5, 6}, {5, 7}, {6, 7}};   // head first
    set_body(m, xs);
    Ints tail_first;
    for (auto it = xs.rbegin(); it != xs.rend(); ++it) tail_first.push_back(m.idx(it->first, it->second));
    VirtualBody vb(tail_first);
    auto fresh = make();                              // no self layer at all
    for (int idx = 0; idx < m.n; ++idx)
        for (int t = 1; t < 6; ++t) CHECK_EQ(can_enter(m, idx, t, 1), can_enter(fresh, idx, t, 1, 0, &vb));
}

PT_TEST(pathfinding__test_virtual_body_ignores_real_self_layer)
{
    auto m = make();
    set_body(m, {{5, 5}, {5, 6}, {5, 7}});
    VirtualBody vb({m.idx(0, 1), m.idx(0, 0)});
    CHECK(can_enter(m, m.idx(5, 6), 1, 1, 0, &vb));
    CHECK(!can_enter(m, m.idx(0, 1), 1, 1, 0, &vb));
}

PT_TEST(pathfinding__test_known_only_skips_unseen_edges)
{
    auto m = make();
    const int s = m.idx(5, 5);
    m.set_edge(s, N, 1, -1);                          // seen open
    auto res = bfs(m, s, 1, {}, -1, 0, nullptr, true);
    CHECK((keys(res->dist) == std::set<int>{s, m.idx(5, 4)}));
}

PT_TEST(pathfinding__test_known_only_crosses_linked_portal)
{
    auto m = make(20, 20);
    const int a = m.idx(2, 2), b = m.idx(15, 15);
    m.set_edge(a, E, 3, 1);
    m.set_edge(b, E, 3, 1);
    auto res = bfs(m, a, 1, {}, -1, 0, nullptr, true);
    CHECK(res->reached(m.idx(16, 15)));
}

PT_TEST(pathfinding__test_virtual_and_known_only_searches_bypass_cache)
{
    auto m = make();
    const int s = m.idx(5, 5);
    pathfinding::clear_cache();
    auto real = bfs(m, s, 1);
    VirtualBody vb({m.idx(5, 6), s});
    auto v = bfs(m, s, 1, {}, -1, 0, &vb);
    auto k = bfs(m, s, 1, {}, -1, 0, nullptr, true);
    CHECK(v != real && k != real);
    CHECK(bfs(m, s, 1, {}, -1, 0, &vb) != v);
    CHECK(bfs(m, s, 1) == real);
    CHECK(!v->reached(m.idx(5, 6)) || v->dist.get(m.idx(5, 6)) >= 2);
}

PT_TEST(pathfinding__test_path_tiles)
{
    auto m = make();
    const int s = m.idx(5, 5);
    const int target = m.idx(7, 4);
    auto res = bfs(m, s, 1, is(target));
    auto tiles = res->path_tiles(target).value();
    CHECK(tiles.size() == 3u && tiles.back() == target && std::count(tiles.begin(), tiles.end(), s) == 0);
    CHECK_EQ(walk(m, s, res->path(target).value()), target);
    CHECK(res->path_tiles(s) == Ints{});
    CHECK(res->path_tiles(!res->reached(m.idx(0, 0)) ? m.idx(0, 0) : -99) == std::nullopt);
}

// --- Search.run inlines can_enter: it must agree with the rule exactly ---

namespace {
struct Ref {
    std::map<int, int> dist;
    std::map<int, std::tuple<int, int>> parent;
    std::map<int, int> first;
    Ints order;
    std::vector<std::pair<int, int>> crosses;
};

// The old Search.run loop: a plain BFS that asks can_enter about every new tile.
Ref reference_search(const mapping::Map& m, int start, int now, int max_age, const VirtualBody* body,
                     bool known_only)
{
    Ref r;
    r.dist[start] = 0;
    r.parent[start] = {-1, -1};
    r.first[start] = -1;
    r.order.push_back(start);
    std::deque<int> q{start};
    while (!q.empty()) {
        const int cur = q.front();
        q.pop_front();
        const int t = r.dist[cur] + 1;
        for (int d = 0; d < 4; ++d) {
            const int nxt = m.nbr[static_cast<std::size_t>(cur * 4 + d)];
            if (nxt < 0 || (known_only && m.edge[static_cast<std::size_t>(cur * 4 + d)] == 0)) continue;
            if (r.dist.count(nxt)) {
                r.crosses.emplace_back(cur, nxt);
                continue;
            }
            if (!can_enter(m, nxt, t, now, max_age, body)) continue;
            r.dist[nxt] = t;
            r.parent[nxt] = {cur, d};
            r.first[nxt] = r.first[cur] < 0 ? d : r.first[cur];
            r.order.push_back(nxt);
            q.push_back(nxt);
        }
    }
    return r;
}

// A small board with kelp, some seen edges, other dragons of mixed ages and our body.
mapping::Map random_board(std::mt19937& rng, int& now, Ints& tiles)
{
    mapping::Map m(rnd(rng, 5, 13), rnd(rng, 5, 13));
    now = rnd(rng, 3, 30);
    m.last_seen.assign(static_cast<std::size_t>(m.n), now);
    for (int i = rnd(rng, m.n / 2); i > 0; --i) m.set_edge(rnd(rng, m.n), rnd(rng, 4), 2, -1);
    for (int i = rnd(rng, m.n); i > 0; --i) m.set_edge(rnd(rng, m.n), rnd(rng, 4), 1, -1);
    for (int i = rnd(rng, m.n / 4); i > 0; --i) {
        const std::size_t at = static_cast<std::size_t>(rnd(rng, m.n));
        m.occ[at] = occ_of(rnd(rng, 2), 5);
        m.last_seen[at] = now - rnd(rng, 4);
    }
    // our body: a random walk (it may cross itself, like a stale self layer can)
    tiles = {rnd(rng, m.n)};
    for (int i = rnd(rng, 1, 12); i > 0; --i) tiles.push_back(m.geo(tiles.back() * 4 + rnd(rng, 4)));
    const int L = static_cast<int>(tiles.size());
    for (int k = 0; k < L; ++k) m.self_seq[static_cast<std::size_t>(tiles[static_cast<std::size_t>(k)])] = L - 1 - k + 3;   // head first
    m.head_seq = L - 1 + 3;
    m.my_length = L - rnd(rng, 2);
    return m;
}
}  // namespace

PT_TEST(pathfinding__test_search_matches_can_enter_on_random_boards)
{
    std::mt19937 rng(1);
    for (int rep = 0; rep < 300; ++rep) {
        int now = 0;
        Ints tiles;
        auto m = random_board(rng, now, tiles);
        const int start = tiles[0];
        Ints vt;
        for (int i = rnd(rng, 1, 10); i > 0; --i) vt.push_back(rnd01(rng) < 0.9 ? rnd(rng, m.n) : -1);
        VirtualBody vb(vt);
        for (int variant = 0; variant < 2; ++variant) {
            const VirtualBody* body = variant == 0 ? nullptr : &vb;
            const int s0 = body == nullptr ? start : (vt.back() >= 0 ? vt.back() : start);
            for (int known_only = 0; known_only < 2; ++known_only) {
                const int max_age = rnd(rng, 3);
                std::vector<std::pair<int, int>> crosses;
                pathfinding::Search s(m, s0, now, max_age, body, known_only != 0);
                s.run({}, -1, [&](int a, int b) {
                    crosses.emplace_back(a, b);
                    return false;
                });
                Ref ref = reference_search(m, s0, now, max_age, body, known_only != 0);
                CHECK(asmap(s.dist) == ref.dist);
                CHECK(asmap(s.parent) == ref.parent);
                CHECK(asmap(s.first) == ref.first);
                CHECK(s.order == ref.order);
                CHECK(crosses == ref.crosses);
            }
        }
    }
}

PT_TEST(pathfinding__test_bfs_without_max_dist_reaches_every_tile_of_a_big_board)
{
    // the safety check's ROOM_TILES limit must not leak into pathfinding
    auto m = make(15, 15);
    for (int idx = 0; idx < m.n; ++idx)
        for (int d = 0; d < 4; ++d) m.set_edge(idx, d, 1, -1);
    CHECK(m.n > 100);
    CHECK_EQ(static_cast<int>(bfs(m, 0, 1)->dist.size()), m.n);
    auto s = bfs(m, 7, 1, [](int, int) { return false; }, -1, 0, nullptr, true);
    CHECK_EQ(static_cast<int>(s->dist.size()), m.n);
}

PT_TEST(pathfinding__test_unseen_skipped_set_only_when_known_only_leaves_out_an_unseen_edge)
{
    auto m = make();
    const int s = m.idx(5, 5);
    m.set_edge(s, N, 1, -1);                          // seen open; the other three unseen
    CHECK(pathfinding::Search(m, s, 1, 0, nullptr, true).run().unseen_skipped);
    CHECK(!pathfinding::Search(m, s, 1).run().unseen_skipped);
    for (int idx = 0; idx < m.n; ++idx)
        for (int d = 0; d < 4; ++d) m.set_edge(idx, d, 1, -1);
    CHECK(!pathfinding::Search(m, s, 1, 0, nullptr, true).run().unseen_skipped);
}

PT_TEST(pathfinding__test_virtual_body_matches_the_old_loops_on_random_bodies)
{
    std::mt19937 rng(4);
    for (int rep = 0; rep < 2000; ++rep) {
        const int n = rnd(rng, 0, 30);
        Ints tiles;
        for (int i = 0; i < n; ++i) tiles.push_back(rnd01(rng) < 0.15 ? -1 : rnd(rng, 12));
        // the old VirtualBody loops: (seg, known_prefix)
        std::map<int, int> seg;
        for (int i = 0; i < n; ++i)
            if (tiles[static_cast<std::size_t>(i)] >= 0) seg[tiles[static_cast<std::size_t>(i)]] = n - 1 - i;
        int kp = 0;
        for (int i = n - 1; i >= 0 && tiles[static_cast<std::size_t>(i)] >= 0; --i) ++kp;
        VirtualBody vb(tiles);
        CHECK(asmap(vb.seg) == seg);
        CHECK_EQ(vb.known_prefix, kp);
        CHECK_EQ(vb.length, n);
        CHECK(vb.tiles == tiles);
    }
}

PT_TEST(pathfinding__test_avoid_first_only_blocks_the_first_step)
{
    auto m = see_all(blank(12, 12, 1));
    const int start = m.idx(5, 5);
    const int north = m.idx(5, 4);
    std::set<int> av{north};
    auto s = bfs(m, start, 1, {}, -1, 0, nullptr, false, {}, &av);
    CHECK_EQ(s->dist.get(m.idx(6, 5)), 1);
    CHECK_EQ(s->dist.get(north), 3);                  // round by E, N, W
    CHECK(s->first.get(m.idx(5, 2)) != 0);
    CHECK(bfs(m, start, 1, {}, -1, 0, nullptr, false, {}, &av) != s);   // uncached
}

// --- portal_costs / portal_h (#13, C++ only) ---

namespace {
using Costs = std::vector<std::pair<int, int>>;

// plain BFS over nbr (no blocking): steps from a to target, -1 if unreachable
int nbr_dist(const mapping::Map& m, int a, int target)
{
    std::vector<int> dist(static_cast<std::size_t>(m.n), -1);
    dist[static_cast<std::size_t>(a)] = 0;
    std::deque<int> q{a};
    while (!q.empty()) {
        const int cur = q.front();
        q.pop_front();
        if (cur == target) return dist[static_cast<std::size_t>(cur)];
        for (int d = 0; d < 4; ++d) {
            const int nxt = m.nbr[static_cast<std::size_t>(cur * 4 + d)];
            if (nxt < 0 || dist[static_cast<std::size_t>(nxt)] >= 0) continue;
            dist[static_cast<std::size_t>(nxt)] = dist[static_cast<std::size_t>(cur)] + 1;
            q.push_back(nxt);
        }
    }
    return -1;
}

int cost_at(const Costs& costs, int entry)
{
    for (const auto& [e, c] : costs)
        if (e == entry) return c;
    return -1;
}
}  // namespace

PT_TEST(pathfinding__test_portal_costs_empty_without_a_linked_portal)
{
    auto m = make(20, 20);
    const int t = m.idx(10, 10);
    CHECK_EQ(portal_costs(m, t), Costs{});
    m.set_edge(m.idx(5, 5), E, 2, -1);              // kelp is no portal
    m.set_edge(m.idx(2, 2), E, 3, 7);               // one end only: nbr -2
    CHECK_EQ(m.nbr[static_cast<std::size_t>(m.idx(2, 2) * 4 + E)], -2);
    CHECK_EQ(portal_costs(m, t), Costs{});
}

PT_TEST(pathfinding__test_portal_costs_keeps_the_sides_that_beat_walking)
{
    auto m = make(30, 30);
    const int t = m.idx(15, 15);
    m.set_edge(m.idx(1, 0), E, 3, 4);
    m.set_edge(m.idx(14, 15), E, 3, 4);             // (1,0) east lands on (15,15); (2,0) west on (14,15)
    // exit is the target: cost 1; one step away: cost 2. The far side's two slots lead away: pruned.
    CHECK_EQ(portal_costs(m, t), (Costs{{m.idx(1, 0), 1}, {m.idx(2, 0), 2}}));
}

PT_TEST(pathfinding__test_portal_costs_prunes_a_portal_that_never_beats_walking)
{
    auto m = make(20, 20);
    const int t = m.idx(10, 10);
    m.set_edge(m.idx(5, 10), E, 3, 4);              // both ends 5 from the target, on either side
    m.set_edge(m.idx(15, 10), E, 3, 4);
    // (5,10)E -> (16,10): 7 >= 5; (6,10)W -> (15,10): 6 >= 4; (16,10)W -> (5,10): 6 >= 6 (a tie is pruned too);
    // (15,10)E -> (6,10): 5 >= 5
    CHECK_EQ(portal_costs(m, t), Costs{});
}

PT_TEST(pathfinding__test_portal_costs_chains_two_portals)
{
    auto m = make(40, 40);
    const int t = m.idx(20, 20);
    m.set_edge(m.idx(2, 2), E, 3, 1);
    m.set_edge(m.idx(10, 35), E, 3, 1);             // (2,2) east lands on (11,35)
    m.set_edge(m.idx(12, 35), E, 3, 2);
    m.set_edge(m.idx(19, 20), E, 3, 2);             // (12,35) east lands on (20,20), the target
    const int s = m.idx(2, 2);
    const Costs costs = portal_costs(m, t);
    CHECK_EQ(cost_at(costs, m.idx(12, 35)), 1);
    // portal 1, one step east, portal 2: 3. Portal 1 alone: 1 + 24; walk to portal 2: 17 + 1.
    CHECK_EQ(cost_at(costs, s), 3);
    CHECK_EQ(1 + torus_dist(m, m.idx(11, 35), t), 25);
    CHECK_EQ(torus_dist(m, s, m.idx(12, 35)) + 1, 18);
    CHECK_EQ(portal_h(m, s, t, costs), 3);
    CHECK_EQ(nbr_dist(m, s, t), 3);
}

PT_TEST(pathfinding__test_portal_h_is_torus_dist_or_the_smaller_portal_term)
{
    auto m = make(30, 30);
    const int t = m.idx(15, 15);
    for (int i = 0; i < m.n; i += 7) CHECK_EQ(portal_h(m, i, t, {}), torus_dist(m, i, t));
    m.set_edge(m.idx(1, 0), E, 3, 4);
    m.set_edge(m.idx(14, 15), E, 3, 4);
    const Costs costs = portal_costs(m, t);
    CHECK_EQ(portal_h(m, m.idx(0, 0), t, costs), 2);          // 1 to the entry + 1 through
    CHECK_EQ(torus_dist(m, m.idx(0, 0), t), 30);
    CHECK_EQ(portal_h(m, m.idx(15, 14), t, costs), 1);        // walking is shorter: torus_dist
    CHECK_EQ(portal_h(m, t, t, costs), 0);
}

PT_TEST(pathfinding__test_portal_h_is_consistent_and_admissible_on_random_boards)
{
    std::mt19937 rng(13);
    int kept = 0, lowered = 0;
    for (int board = 0; board < 60; ++board) {
        auto m = make(rnd(rng, 5, 14), rnd(rng, 5, 14));
        for (int i = rnd(rng, m.n / 2); i > 0; --i) m.set_edge(rnd(rng, m.n), rnd(rng, 4), 2, -1);
        // map files pair two edges of one orientation per id; here also a lone end or a third endpoint
        for (int pid = 0, np = rnd(rng, 1, 5); pid < np; ++pid) {
            const int o = rnd(rng, 2);                                   // N/S or E/W edges
            auto put = [&] { m.set_edge(rnd(rng, m.n), o + 2 * rnd(rng, 2), 3, pid); };
            put();
            if (rnd(rng, 5) != 0) put();                                 // else one end only
            if (rnd(rng, 4) == 0) put();                                 // a third endpoint
        }
        for (int k = 0; k < 4; ++k) {
            const int t = rnd(rng, m.n);
            const Costs costs = portal_costs(m, t);
            kept += static_cast<int>(costs.size());
            std::vector<int> h(static_cast<std::size_t>(m.n));
            for (int i = 0; i < m.n; ++i) h[static_cast<std::size_t>(i)] = portal_h(m, i, t, costs);
            int bad = 0;
            for (int a = 0; a < m.n; ++a) {
                const int ha = h[static_cast<std::size_t>(a)];
                for (int d = 0; d < 4; ++d) {
                    const int b = m.nbr[static_cast<std::size_t>(a * 4 + d)];
                    if (b >= 0 && ha > 1 + h[static_cast<std::size_t>(b)]) ++bad;
                }
                const int real = nbr_dist(m, a, t);
                if (real >= 0 && ha > real) ++bad;
                if (ha > torus_dist(m, a, t)) ++bad;
                lowered += ha < torus_dist(m, a, t);
            }
            CHECK_EQ(bad, 0);
        }
    }
    CHECK(kept > 0 && lowered > 0);                                     // the boards do exercise portals
}

// --- astar_toward ---

PT_TEST(pathfinding__test_astar_toward_reaches_goal_on_open_board)
{
    auto m = make(20, 20);
    const int s = m.idx(2, 5), t = m.idx(10, 5);      // 8 east, 12 west
    auto at_t = [t](int i) { return i == t; };
    CHECK_EQ(astar_toward(m, s, t, 1, at_t, 1000), E);
    CHECK_EQ(astar_toward(m, -1, t, 1, at_t, 1000), -1);
    CHECK_EQ(astar_toward(m, s, -1, 1, [](int) { return false; }, 1000), -1);
}

PT_TEST(pathfinding__test_astar_toward_tiny_cap_still_steps_closer)
{
    auto m = make(20, 20);
    const int s = m.idx(2, 2), t = m.idx(12, 9);
    auto at_t = [t](int i) { return i == t; };
    for (int cap : {2, 3, 5}) {
        const int d = astar_toward(m, s, t, 1, at_t, cap);
        CHECK(d >= 0);
        if (d >= 0) CHECK(torus_dist(m, m.nbr[static_cast<std::size_t>(s * 4 + d)], t) < torus_dist(m, s, t));
    }
    CHECK_EQ(astar_toward(m, s, t, 1, at_t, 1), -1);  // only the start expanded
}

PT_TEST(pathfinding__test_astar_toward_respects_avoid_first)
{
    auto m = make(20, 20);
    const int s = m.idx(2, 5), t = m.idx(10, 5);      // 8 east, 12 west
    const std::set<int> east{m.nbr[static_cast<std::size_t>(s * 4 + E)]};
    const int d = astar_toward(m, s, t, 1, [t](int i) { return i == t; }, 1000, &east);
    CHECK(d == N || d == S);
}

PT_TEST(pathfinding__test_astar_toward_walled_off_target_gives_partial_step)
{
    auto m = make(20, 20);
    const int t = m.idx(10, 5);
    for (int d = 0; d < 4; ++d) m.set_edge(t, d, 2, -1);
    const int s = m.idx(2, 5);
    auto at_t = [t](int i) { return i == t; };
    CHECK_EQ(astar_toward(m, s, t, 1, at_t, 50), E);        // cap hit: closest so far
    CHECK_EQ(astar_toward(m, s, t, 1, at_t, 1000000), E);   // open set empties: same
}

PT_TEST(pathfinding__test_astar_toward_uses_portal_shortcut)
{
    // ported from pathfinding__test_astar_uses_portal_shortcut (#13)
    auto m = make(30, 30);
    const int s = m.idx(0, 0), t = m.idx(15, 15);
    m.set_edge(m.idx(1, 0), E, 3, 4);
    m.set_edge(m.idx(14, 15), E, 3, 4);            // east across lands on (15,15)
    auto at_t = [t](int i) { return i == t; };
    CHECK_EQ(astar_toward(m, s, t, 1, at_t, 1000), E);
    CHECK_EQ(astar_toward(m, s, t, 1, at_t, 3), E);  // start, (1,0), then the target: goal reached
    CHECK_EQ(bfs(m, s, 1)->dist.get(t), 2);
    CHECK_EQ(portal_h(m, s, t, portal_costs(m, t)), 2);
    CHECK_EQ(torus_dist(m, s, t), 30);             // the plain guess would overestimate
}

PT_TEST(pathfinding__test_astar_toward_heads_into_a_portal_behind_a_kelp_detour)
{
    // #13: a kelp wall between start and target. The plain guess (20 at the start) sends A* east into the
    // wall's pocket, over 200 tiles with f < 34, before the portal 7 tiles west (f 34 by the plain guess).
    // Through the portal the target is 9 steps away, and portal_h says 9.
    auto m = make(60, 60);
    const int s = m.idx(10, 20), t = m.idx(30, 20);
    for (int y = 0; y < 60; ++y) m.set_edge(m.idx(25, y), E, 2, -1);
    m.set_edge(m.idx(3, 20), W, 3, 9);
    m.set_edge(m.idx(31, 21), W, 3, 9);            // (3,20) west lands on (30,21), one step south of t
    CHECK_EQ(m.nbr[static_cast<std::size_t>(m.idx(3, 20) * 4 + W)], m.idx(30, 21));
    auto at_t = [t](int i) { return i == t; };
    CHECK_EQ(portal_h(m, s, t, portal_costs(m, t)), 9);
    CHECK_EQ(bfs(m, s, 1)->dist.get(t), 9);
    CHECK_EQ(astar_toward(m, s, t, 1, at_t, 200), W);   // MERGE_WALK_MAX_NODES
    CHECK_EQ(astar_toward(m, s, t, 1, at_t, 10), W);    // 9 steps + the start: just enough
    CHECK_EQ(astar_toward(m, s, t, 1, at_t, 5), W);     // cap first: the partial step heads west too
}

PT_TEST(pathfinding__test_astar_toward_boxed_in_start_is_minus_one)
{
    auto m = make();
    const int s = m.idx(0, 0), t = m.idx(5, 5);
    for (int d = 0; d < 4; ++d) m.set_edge(s, d, 2, -1);
    CHECK_EQ(astar_toward(m, s, t, 1, [t](int i) { return i == t; }, 100), -1);
}

// --- free_steps / tiles_to_dirs ---

PT_TEST(pathfinding__test_free_steps_is_ceil_quarter_at_least_one)
{
    Ints got;
    for (int n : {0, 1, 2, 3, 4, 5, 8, 9, 12, 13}) got.push_back(pathfinding::free_steps(n));
    CHECK_EQ(got, (Ints{1, 1, 1, 1, 1, 2, 2, 3, 3, 4}));
}

PT_TEST(pathfinding__test_tiles_to_dirs_follows_neighbours_and_wraps)
{
    auto m = make();
    const int start = m.idx(0, 0);
    const Ints tiles{m.idx(9, 0), m.idx(9, 9), m.idx(0, 9)};   // W across the edge, then N, then E
    CHECK(pathfinding::tiles_to_dirs(m, start, tiles) == Ints({3, 0, 1}));
    CHECK(pathfinding::tiles_to_dirs(m, start, {}) == Ints{});
}

PT_TEST(pathfinding__test_tiles_to_dirs_through_a_portal)
{
    auto m = make();
    m.set_edge(m.idx(2, 2), 1, 3, 7);                          // portal 7 on (2,2)'s east side
    m.set_edge(m.idx(6, 6), 1, 3, 7);                          // and on (6,6)'s east side
    CHECK(pathfinding::tiles_to_dirs(m, m.idx(2, 2), {m.nbr[static_cast<std::size_t>(m.idx(2, 2) * 4 + 1)]}) == Ints{1});
}

PT_TEST(pathfinding__test_tiles_to_dirs_rejects_a_jump)
{
    auto m = make();
    CHECK(pathfinding::tiles_to_dirs(m, m.idx(0, 0), {m.idx(2, 0)}) == std::nullopt);
}
