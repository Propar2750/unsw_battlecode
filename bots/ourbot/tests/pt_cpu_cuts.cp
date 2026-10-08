// Port of v22 tests/test_cpu_cuts.py (8 tests; 5 ported, 3 not ported: see NOT_PORTED).
// "The exact CPU cuts never change an answer" (spec docs/specs/2026-10-03-cpu-cuts.md): random boards with kelp,
// unseen edges, linked and unlinked portals, pearls seen at various rounds, spawn timers, our body, enemy heads
// with known lengths, ally heads, pearl claims and vetoes. The boards come from std::mt19937_64, not Python's
// random.Random, so the individual boards differ from Python's; the properties asserted are the same.
#include "check.hh"
#include "enemy_length.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "pearls.hpp"
#include "policy.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "routes.hpp"
#include "safety.hpp"
#include <algorithm>
#include <random>

using namespace pt;

namespace {
class Rng {
    std::mt19937_64 g_;
public:
    explicit Rng(std::uint64_t seed) : g_(seed) {}
    int randrange(int a, int b) { return a + static_cast<int>(g_() % static_cast<std::uint64_t>(b - a)); }   // [a, b)
    int randrange(int b) { return randrange(0, b); }
    double random() { return static_cast<double>(g_() >> 11) / 9007199254740992.0; }
    template <class T> T choice(const std::vector<T>& v) { return v[static_cast<std::size_t>(randrange(static_cast<int>(v.size())))]; }
    // k distinct elements of v, in random order
    template <class T> std::vector<T> sample(std::vector<T> v, int k)
    {
        std::vector<T> out;
        for (int i = 0; i < k; ++i) {
            const std::size_t j = static_cast<std::size_t>(randrange(static_cast<int>(v.size())));
            out.push_back(v[j]);
            v.erase(v.begin() + static_cast<std::ptrdiff_t>(j));
        }
        return out;
    }
};

struct Board {
    mapping::Map m;
    int head;
    std::vector<int> body;
};

void clear_caches()
{
    safety::clear_cache();
    pathfinding::clear_cache();
}

// A random but consistent board; caches cleared. pearls_n < 0: about n / 6 seen pearls; portals false: no portal edges.
Board random_board(Rng& rng, int w, int h, int now, int pearls_n = -1, bool portals = true)
{
    mapping::Map m(w, h);
    m.my_id = 5;
    m.my_team = 0;
    const std::size_t n = static_cast<std::size_t>(m.n);
    for (int idx = 0; idx < m.n; ++idx) {
        const std::size_t i = static_cast<std::size_t>(idx);
        m.last_seen[i] = rng.choice(std::vector<int>{-1, now, now, now - 1, now - rng.randrange(1, 40)});
        m.next_spawn[i] = rng.choice(std::vector<int>{-1, -1, 0, now + rng.randrange(-5, 10)});
    }
    for (int idx = 0; idx < m.n; ++idx)
        for (int d : {N, W}) {   // each physical edge once
            const double r = rng.random();
            if (r < 0.15) m.set_edge(idx, d, 2, -1);
            else if (r > 0.25) m.set_edge(idx, d, 1, -1);   // else: never seen (optimistic open)
        }
    std::vector<int> all_slots(n * 4);
    for (std::size_t i = 0; i < all_slots.size(); ++i) all_slots[i] = static_cast<int>(i);
    if (portals) {
        int pid = 1;
        for (int slot : rng.sample(all_slots, 6)) {
            m.set_edge(slot >> 2, slot & 3, 3, pid / 2 + 1);   // pids 1, 2, 2, 3, 3, 4: 2 and 3 link, 1 and 4 stay unlinked
            ++pid;
        }
    }
    std::vector<int> all_tiles(n);
    for (std::size_t i = 0; i < n; ++i) all_tiles[i] = static_cast<int>(i);
    for (int idx : rng.sample(all_tiles, pearls_n < 0 ? m.n / 6 : pearls_n)) {
        if (m.last_seen[static_cast<std::size_t>(idx)] >= 0) {
            m.pearl[static_cast<std::size_t>(idx)] = 1;
            m.pearl_tiles.insert(idx);
        }
    }
    for (int idx = 0; idx < m.n; ++idx)
        if (m.next_spawn[static_cast<std::size_t>(idx)] > 0) m.pearl_tiles.insert(idx);
    // our body: a random self-avoiding walk, tail first
    const int L = rng.choice(std::vector<int>{2, 3, 3, 4, 6, 12, 30});
    int cur = rng.randrange(m.n);
    std::vector<int> body{cur};
    for (int i = 0; i < L - 1; ++i) {
        std::vector<int> opts;
        for (int d = 0; d < 4; ++d) {
            const int t = m.geo(cur * 4 + d);
            if (std::find(body.begin(), body.end(), t) == body.end()) opts.push_back(t);
        }
        if (opts.empty()) break;
        cur = rng.choice(opts);
        body.push_back(cur);
    }
    const int head = body.back();   // the walk went from the tail to the head
    stamp_self(m, body);
    for (int t : body) m.pearl[static_cast<std::size_t>(t)] = 0;
    enemy_length::enemies.table.clear();
    m.enemy_view.clear();
    m.ally_heads.clear();
    auto near_head = [&] { return py_mod(head + rng.randrange(-3, 4) + w * rng.randrange(-3, 4), m.n); };
    const int n_enemy = rng.randrange(0, 4);
    for (int k = 0; k < n_enemy; ++k) {   // enemy heads near us, seen now
        const int t = near_head();
        if (std::find(body.begin(), body.end(), t) != body.end() || m.occ[static_cast<std::size_t>(t)]) continue;
        const int did = 20 + k;
        m.occ[static_cast<std::size_t>(t)] = mapping::pack_occ(1, 1, rng.randrange(4), did);
        m.last_seen[static_cast<std::size_t>(t)] = now;
        m.enemy_view.push_back(t);
        enemy_length::enemies.table.set(did, {now, rng.random() < 0.5, rng.randrange(2, 9)});
    }
    const int n_ally = rng.randrange(0, 3);
    for (int k = 0; k < n_ally; ++k) {   // ally heads near us, seen now
        const int t = near_head();
        if (std::find(body.begin(), body.end(), t) != body.end() || m.occ[static_cast<std::size_t>(t)]) continue;
        m.occ[static_cast<std::size_t>(t)] = mapping::pack_occ(0, 1, rng.randrange(4), 40 + k);
        m.last_seen[static_cast<std::size_t>(t)] = now;
        m.ally_heads.push_back(t);
    }
    intel::claimed.clear();
    pearls::veto.clear();
    pearls::ally_rejected.clear();
    const std::vector<int> pt_sorted(m.pearl_tiles.begin(), m.pearl_tiles.end());
    const int take = std::min(3, static_cast<int>(pt_sorted.size()));
    for (int t : rng.sample(pt_sorted, take)) intel::claimed.set(t, now + rng.randrange(-1, 2));
    for (int t : rng.sample(pt_sorted, take)) pearls::veto.set(t, now + rng.randrange(-1, 3));
    clear_caches();
    return Board{std::move(m), head, std::move(body)};
}

const std::vector<std::pair<int, int>> SIZES_SMALL{{9, 9}, {14, 11}, {20, 20}};
const std::vector<std::pair<int, int>> SIZES_BIG{{9, 9}, {14, 11}, {30, 30}, {40, 12}};

// The plain form of the D1/D1' test: list every qualifying pearl, then decide.
bool reference_in_reach(const mapping::Map& m, int head, int now, int free)
{
    const int lo = -py_floordiv(-(hp::PEARL_RADIUS + 1), free) + now - hp::MEMORY_PEARL_BUDGET;   // ceil division
    std::vector<int> listed;
    for (int i : m.pearl_tiles) {
        const std::size_t u = static_cast<std::size_t>(i);
        if (m.pearl[u] && m.last_seen[u] >= lo && (!pearls::veto.contains(i) || pearls::veto.get(i) < now) &&
            (!pearls::claimed.contains(i) || pearls::claimed.get(i) < now) && !pearls::rejected_for_ally(m, i))
            listed.push_back(i);
    }
    if (listed.empty()) return false;
    const int R = hp::MEMORY_PEARL_RADIUS;
    auto td = [&](int a, int b) { return pathfinding::torus_dist(m, a, b); };
    for (const auto& kv : m._portals) {
        if (kv.second.size() != 2) continue;
        for (int c : kv.second)
            if (td(head, c >> 2) < R || td(head, m.geo(c)) < R) return true;
    }
    for (int i : listed)
        if (td(head, i) <= R) return true;
    return false;
}
}  // namespace

PT_TEST(cpu_cuts__test_d2_no_pearl_means_find_nearest_pearl_finds_none)
{
    for (const policy::Policy* pol : {&policy::NORMAL, &policy::QUEEN}) {
        pt::reset();
        Rng rng(11);
        int seen_true = 0, seen_false = 0;
        for (int i = 0; i < 400; ++i) {
            const auto [w, h] = rng.choice(SIZES_SMALL);
            const int now = rng.randrange(5, 400);
            Board b = random_board(rng, w, h, now);
            routes::plan(b.m, b.head, now, b.body, false, rng.random() < 0.5, *pol);
            (routes::no_pearl ? seen_true : seen_false) += 1;
            if (routes::no_pearl) {
                const bool none = !pearls::find_nearest_pearl(b.m, b.head, now, b.body, *pol).has_value();
                if (!none) std::fprintf(stderr, "board %d\n", i);
                CHECK(none);
            }
        }
        CHECK(seen_true > 20 && seen_false > 20);   // both branches exercised
        if (!(seen_true > 20 && seen_false > 20)) std::fprintf(stderr, "seen %d / %d\n", seen_true, seen_false);
    }
}

PT_TEST(cpu_cuts__test_d2_plan_sets_no_pearl_on_every_early_return)
{
    mapping::Map m(9, 9);
    routes::no_pearl = false;
    routes::plan(m, -1, 5, {1, 2}, false, true, policy::NORMAL);   // no head
    CHECK(routes::no_pearl);
    routes::no_pearl = false;
    routes::plan(m, 3, 5, {}, false, true, policy::NORMAL);   // no body
    CHECK(routes::no_pearl);
    routes::no_pearl = false;
    routes::plan(m, 3, 5, {1, 2, 3}, false, true, policy::NORMAL);   // no pearl tiles
    CHECK(routes::no_pearl);
}

// monkeypatches pearls._remembered_in_reach (the unskipped reference); no C++ seam (NOT_PORTED): test_d1_skip_only_when_the_search_finds_nothing

PT_TEST(cpu_cuts__test_d1_prime_portal_shortcut_keeps_the_search)
{
    // A pearl far away by torus distance but 10 steps through a linked portal next to us is still found.
    const int w = 40, h = 40;
    mapping::Map m(w, h);
    m.my_id = 5;
    m.my_team = 0;
    const int now = 50;
    m.last_seen.assign(static_cast<std::size_t>(m.n), now);
    m.next_spawn.assign(static_cast<std::size_t>(m.n), -1);
    for (int idx = 0; idx < m.n; ++idx)
        for (int d : {N, W}) m.set_edge(idx, d, 1, -1);
    const int head = m.idx(5, 5);
    const std::vector<int> body{m.idx(5, 7), m.idx(5, 6), head};
    stamp_self(m, body);
    m.set_edge(m.idx(5, 4), N, 3, 7);     // portal 7: north edge of (5, 4) ...
    m.set_edge(m.idx(25, 25), N, 3, 7);   // ... linked to the north edge of (25, 25)
    const int target = m.idx(25, 16);     // (5,5)->(5,4)->cross->(25,24)->...->(25,16): 10 steps (> PEARL_RADIUS 8)
    m.pearl[static_cast<std::size_t>(target)] = 1;
    m.pearl_tiles.insert(target);
    CHECK(pathfinding::torus_dist(m, head, target) > 12);
    CHECK(pearls::_remembered_in_reach(m, head, now, 1));
    auto got = pearls::find_remembered_pearl(m, head, now, body, policy::NORMAL);
    CHECK(got.has_value());
    if (got) CHECK_EQ(std::get<0>(*got), target);
}

PT_TEST(cpu_cuts__test_d1_prime_far_pearls_without_portals_skip)
{
    const int w = 40, h = 40;
    mapping::Map m(w, h);
    const int now = 50;
    m.last_seen.assign(static_cast<std::size_t>(m.n), now);
    const int head = m.idx(5, 5);
    const int far = m.idx(25, 25);
    m.pearl[static_cast<std::size_t>(far)] = 1;
    m.pearl_tiles.insert(far);
    CHECK(!pearls::_remembered_in_reach(m, head, now, 1));
    const int near = m.idx(5, 13);   // 8 away: a candidate
    m.pearl[static_cast<std::size_t>(near)] = 1;
    m.pearl_tiles.insert(near);
    CHECK(pearls::_remembered_in_reach(m, head, now, 1));
}

// Python-only (gc / sys.modules / lazy imports; #9 removed _load_rest): not ported (NOT_PORTED):
//   test_g2_main_imports_with_gc_off_then_freezes_and_enables, test_g2_load_rest_leaves_gc_on_and_freezes_the_modules

PT_TEST(cpu_cuts__test_d1_single_pass_matches_the_plain_form)
{
    Rng rng(31);
    const std::vector<int> pearl_counts{0, 1, 2, 4, 8, -1};
    int yes = 0, no = 0;
    for (int i = 0; i < 500; ++i) {
        const auto [w, h] = rng.choice(SIZES_BIG);
        const int now = rng.randrange(5, 400);
        const int pn = rng.choice(pearl_counts);
        Board b = random_board(rng, w, h, now, pn, rng.random() < 0.6);
        const int free = pathfinding::free_steps(static_cast<int>(b.body.size()));
        const bool got = pearls::_remembered_in_reach(b.m, b.head, now, free);
        const bool want = reference_in_reach(b.m, b.head, now, free);
        if (got != want) std::fprintf(stderr, "board %d\n", i);
        CHECK_EQ(got, want);
        (want ? yes : no) += 1;
    }
    CHECK(yes > 30 && no > 30);   // both answers exercised (Python's sibling test asserts this for its skip count)
}
