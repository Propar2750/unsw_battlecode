// Hand tests for spec docs/specs/2026-10-08-spawn-tiebreak.md: a weighted Search (our real body, not known_only)
// keeps, among the equal-length paths to a tile, the one with the fewest tiles whose next pearl spawn our body would
// sit on (pathfinding::spawn_penalty); every other Search, and dist / order / found, are unchanged.
// Board: 10x10, every edge seen and open, now = 10. A length-2 snake faces north: head (5, 5), neck (5, 6).
// "Forward" is the tile north of the head, "left" the tile west of it; the target, north-west of the head, is two
// steps either way (forward then left, or left then forward).
#include "check.hh"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "pt_trapboard.hh"
#include <cstdint>
#include <set>
#include <vector>

using mapping::Map;
using pathfinding::Search;
using pathfinding::spawn_penalty;
using pt::see_all;

namespace {
constexpr int N = 0, E = 1, S = 2, W = 3;
constexpr int NOW = 10;

int nb(const Map& m, int idx, int d) { return m.nbr[static_cast<std::size_t>(idx * 4 + d)]; }
void ns(Map& m, int idx, int round) { m.next_spawn[static_cast<std::size_t>(idx)] = round; }

// body: head first.
void put_body(Map& m, const std::vector<int>& body)
{
    const int L = static_cast<int>(body.size());
    for (int k = 0; k < L; ++k) m.self_seq[static_cast<std::size_t>(body[static_cast<std::size_t>(k)])] = L - 1 - k;
    m.head_seq = L ? L - 1 : 0;
    m.my_length = L;
}

struct Snake {
    Map m;
    int head, neck, fwd, left, target;
};

Snake snake()
{
    Snake b{see_all(Map(10, 10)), 0, 0, 0, 0, 0};
    b.m.last_seen.assign(static_cast<std::size_t>(b.m.n), NOW);
    b.head = b.m.idx(5, 5);
    b.neck = nb(b.m, b.head, S);
    b.fwd = nb(b.m, b.head, N);
    b.left = nb(b.m, b.head, W);
    b.target = nb(b.m, b.fwd, W);
    put_body(b.m, {b.head, b.neck});
    return b;
}

std::vector<int> route(Search& s, int target)
{
    s.run([target](int i, int) { return i == target; });
    CHECK_EQ(s.found, target);
    return s.path(target).value_or(std::vector<int>{-9});
}
}  // namespace

// The user's example: forward is due to spawn next round or the round after; a length-2 snake on it would block it,
// so the path goes left first. A spawn 3 rounds out is past the body (window now+1..now+2): N/E/S/W order, forward first.
TEST(spawn_tiebreak_user_example_goes_left_first) {
    for (int when : {NOW + 1, NOW + 2}) {
        Snake b = snake();
        ns(b.m, b.fwd, when);
        Search s(b.m, b.head, NOW);
        CHECK(route(s, b.target) == (std::vector<int>{W, N}));
        CHECK_EQ(s.first.get(b.target), W);
        CHECK_EQ(s.pen.get(b.fwd), 1);
        CHECK_EQ(s.pen.get(b.left), 0);
        CHECK_EQ(s.pen.get(b.target), 0);
        CHECK_EQ(s.dist.get(b.target), 2);
        // the bot's entry point: the cached bfs, then a goal query on it (explorer / pearls style)
        pathfinding::clear_cache();
        auto c = pathfinding::bfs(b.m, b.head, NOW, {}, 0, 0, nullptr, false, {}, nullptr, true);
        const int t = b.target;
        c->run([t](int i, int) { return i == t; }, 20);
        CHECK(c->path(t) == (std::vector<int>{W, N}));
        pathfinding::clear_cache();
    }
    for (int when : {NOW + 3, NOW + 50}) {
        Snake b = snake();
        ns(b.m, b.fwd, when);
        Search s(b.m, b.head, NOW);
        CHECK(route(s, b.target) == (std::vector<int>{N, W}));
        CHECK_EQ(s.pen.get(b.fwd), 0);
    }
    Snake plain = snake();
    Search s(plain.m, plain.head, NOW);
    CHECK(route(s, plain.target) == (std::vector<int>{N, W}));
    // both first tiles blocking: a tie, the earlier (N) route stays
    Snake both = snake();
    ns(both.m, both.fwd, NOW + 1);
    ns(both.m, both.left, NOW + 2);
    Search s2(both.m, both.head, NOW);
    CHECK(route(s2, both.target) == (std::vector<int>{N, W}));
    CHECK_EQ(s2.pen.get(both.target), 1);
}

// Window edges: L = 9 (k = 3): a tile first entered at step 2 blocks spawns in now+1..now+3, step 4 in now+2..now+4.
// L = 2 (k = 1): step 1 now+1..now+2, step 2 now+2..now+3. L = 1: step s only now+s.
TEST(spawn_tiebreak_penalty_window_edges) {
    Map m(10, 10);
    const int tile = m.idx(3, 3);
    auto p = [&](int L, int s, int when) {
        m.my_length = L;
        ns(m, tile, when);
        return spawn_penalty(m, tile, s, NOW);
    };
    for (int d = 1; d <= 6; ++d) CHECK_EQ(p(9, 2, NOW + d), d <= 3 ? 1 : 0);
    for (int d = 1; d <= 6; ++d) CHECK_EQ(p(9, 4, NOW + d), d >= 2 && d <= 4 ? 1 : 0);
    for (int d = 1; d <= 6; ++d) CHECK_EQ(p(9, 3, NOW + d), d <= 3 ? 1 : 0);    // 3..11: turns 1..3
    for (int d = 1; d <= 6; ++d) CHECK_EQ(p(2, 1, NOW + d), d <= 2 ? 1 : 0);
    for (int d = 1; d <= 6; ++d) CHECK_EQ(p(2, 2, NOW + d), d >= 2 && d <= 3 ? 1 : 0);
    for (int d = 1; d <= 6; ++d) CHECK_EQ(p(1, 3, NOW + d), d == 3 ? 1 : 0);
    // a nonsense length: free_steps is 1 and the window is empty, never a penalty
    for (int L : {0, -1, -7})
        for (int s = 1; s <= 4; ++s)
            for (int d = -2; d <= 8; ++d) CHECK_EQ(p(L, s, NOW + d), 0);
}

// ns <= now (spawned or stale), 0 (unknown), -1 (never): no penalty, the old route.
TEST(spawn_tiebreak_past_unknown_never_timers_ignored) {
    for (int when : {NOW, NOW - 1, 1, 0, -1}) {
        Snake b = snake();
        ns(b.m, b.fwd, when);
        CHECK_EQ(spawn_penalty(b.m, b.fwd, 1, NOW), 0);
        Search s(b.m, b.head, NOW);
        CHECK(route(s, b.target) == (std::vector<int>{N, W}));
        CHECK_EQ(s.pen.get(b.fwd), 0);
    }
    Map m(4, 4);                                    // now 0: an unknown 0 is still no penalty
    m.my_length = 2;
    CHECK_EQ(spawn_penalty(m, 5, 1, 0), 0);
    CHECK_EQ(spawn_penalty(m, 5, 1, -1), 0);
}

// Only the weighted Search uses it: a VirtualBody search and a known_only search keep the old route and fill no pen.
// An avoid_first search (pearls, routes:54) is weighted: _expand_start gives step-1 tiles their penalty.
TEST(spawn_tiebreak_virtual_body_and_known_only_unchanged) {
    Snake b = snake();
    ns(b.m, b.fwd, NOW + 1);
    const pathfinding::VirtualBody vb(std::vector<int>{b.neck, b.head});    // tail first
    Search v(b.m, b.head, NOW, 0, &vb);
    CHECK(route(v, b.target) == (std::vector<int>{N, W}));
    CHECK_EQ(v.pen.size(), static_cast<std::size_t>(0));
    Search k(b.m, b.head, NOW, 0, nullptr, true);
    CHECK(route(k, b.target) == (std::vector<int>{N, W}));
    CHECK_EQ(k.pen.size(), static_cast<std::size_t>(0));
    const auto vs = pathfinding::bfs(b.m, b.head, NOW, {}, 4, 0, &vb, true);   // attacking's call shape
    CHECK(vs->path(b.target) == (std::vector<int>{N, W}));
    const std::set<int> far{b.m.idx(0, 0)};
    Search a(b.m, b.head, NOW, 0, nullptr, false, &far);
    CHECK_EQ(a.pen.get(b.fwd), 1);
    CHECK_EQ(a.pen.get(b.left), 0);
    CHECK(route(a, b.target) == (std::vector<int>{W, N}));
}

// The goal is found while expanding forward (the first tile of layer 1), before left (the cheaper parent) is
// expanded: the weighted run finishes layer 1 before it returns, so the parent is final and no layer-1 tile is
// left queued. The unweighted (VirtualBody) run returns at once with left still queued. Both find the same tile.
TEST(spawn_tiebreak_goal_found_mid_layer_gets_cheapest_parent) {
    Snake b = snake();
    ns(b.m, b.fwd, NOW + 1);
    Search s(b.m, b.head, NOW);
    CHECK(route(s, b.target) == (std::vector<int>{W, N}));
    for (int q : s.queue) CHECK_EQ(s.dist.get(q), 2);
    const pathfinding::VirtualBody vb(std::vector<int>{b.neck, b.head});
    Search v(b.m, b.head, NOW, 0, &vb);
    v.run([&](int i, int) { return i == b.target; });
    CHECK_EQ(v.found, b.target);
    bool left_queued = false;
    for (int q : v.queue) left_queued |= q == b.left;
    CHECK(left_queued);
    // a later query on the same Search resumes at the layer boundary: same answers as a fresh full run
    const int far = b.m.idx(1, 1);
    CHECK_EQ(s.dist_to(far), Search(b.m, b.head, NOW).run().dist.get(far));
    CHECK(s.path(b.target) == (std::vector<int>{W, N}));
}

// Sanity on a cluttered board, many lengths and timer sets: with and without timers, the same queries give the same
// found / dist / order / queue / unseen_skipped; pen[t] is the minimum count over all shortest paths (a DP over the
// BFS layers), and path(t) has dist[t] steps and exactly pen[t] penalised tiles. Some first directions do change.
TEST(spawn_tiebreak_dist_order_unchanged_and_pen_optimal) {
    std::uint32_t rng = 12345;
    auto rnd = [&rng](int k) {
        rng = rng * 1664525u + 1013904223u;
        return static_cast<int>((rng >> 8) % static_cast<std::uint32_t>(k));
    };
    int changed_first = 0;
    for (int trial = 0; trial < 24; ++trial) {
        const int L = std::vector<int>{1, 2, 3, 5, 9, 13}[static_cast<std::size_t>(trial % 6)];
        Map base = see_all(Map(14, 14));
        base.last_seen.assign(static_cast<std::size_t>(base.n), NOW);
        for (int slot = 0; slot < 4 * base.n; ++slot)
            if (rnd(100) < 12) base.set_edge(slot / 4, slot % 4, 2, -1);
        for (int i = 0; i < 6; ++i)
            base.occ[static_cast<std::size_t>(rnd(base.n))] = static_cast<int>(mapping::pack_occ(1, 0, 0, 9));
        const int head = base.idx(7, 7);
        base.occ[static_cast<std::size_t>(head)] = 0;
        std::vector<int> body{head};
        for (int k = 1; k < L; ++k) body.push_back(base.idx(7, (7 + k) % 14));
        for (int t : body) base.occ[static_cast<std::size_t>(t)] = 0;
        put_body(base, body);
        Map timed = base;
        for (int i = 0; i < timed.n; ++i)
            ns(timed, i, std::vector<int>{-1, 0, NOW - 1, NOW}[static_cast<std::size_t>(rnd(4))] * (rnd(3) == 0) +
                             (NOW + 1 + rnd(6)) * (rnd(3) != 0));
        const int g1 = rnd(base.n), g2 = rnd(base.n), g3 = rnd(base.n);
        Search a(base, head, NOW), b(timed, head, NOW);
        std::vector<int> logs[2];
        for (int j = 0; j < 2; ++j) {
            Search* s = j == 0 ? &a : &b;
            std::vector<int>& log = logs[j];
            auto snap = [&]() {
                log.push_back(-7);
                log.push_back(s->found);
                log.insert(log.end(), s->order.begin(), s->order.end());
                log.push_back(-8);
                log.insert(log.end(), s->queue.begin(), s->queue.end());
            };
            s->run([g1](int i, int) { return i == g1; }, 30);
            snap();
            log.push_back(s->dist_to(g2));
            snap();
            int calls = 0;
            s->run([&calls](int, int) { return ++calls == 15; }, 4);
            snap();
            s->run([g3](int i, int) { return i == g3; });
            snap();
            s->run();
            snap();
        }
        CHECK(logs[0] == logs[1]);
        CHECK(a.unseen_skipped == b.unseen_skipped);
        CHECK_EQ(a.dist.size(), b.dist.size());
        std::vector<int> best(static_cast<std::size_t>(timed.n), 1 << 20);
        best[static_cast<std::size_t>(head)] = 0;
        for (int u : b.order) {
            if (u < 0 || !b.dist.contains(u)) continue;
            CHECK_EQ(a.dist.get(u), b.dist.get(u));
            changed_first += a.first.get(u) != b.first.get(u);
            for (int d = 0; d < 4; ++d) {
                const int v = nb(timed, u, d);
                if (v < 0 || !b.dist.contains(v) || b.dist.get(v) != b.dist.get(u) + 1) continue;
                const int c = best[static_cast<std::size_t>(u)] + spawn_penalty(timed, v, b.dist.get(v), NOW);
                if (c < best[static_cast<std::size_t>(v)]) best[static_cast<std::size_t>(v)] = c;
            }
        }
        for (const auto& [t, dt] : b.dist) {
            if (t == head) continue;
            CHECK_EQ(b.pen.get(t), best[static_cast<std::size_t>(t)]);
            const std::vector<int> tiles = b.path_tiles(t).value();
            CHECK_EQ(static_cast<int>(tiles.size()), dt);
            int count = 0;
            for (std::size_t s = 0; s < tiles.size(); ++s) count += spawn_penalty(timed, tiles[s], static_cast<int>(s) + 1, NOW);
            CHECK_EQ(count, b.pen.get(t));
        }
    }
    CHECK(changed_first > 0);
}
