// heurexplore (spec docs/specs/2026-10-09-heuristic-explore.md §8): each term alone (new / stale incl. wrap and small
// maps, the frontier field against single-source searches, the spawn sum, ENOPTL subtracted), the candidates
// (occupied tiles, our vacated tail, crossings, wall_dirs / avoid_dirs vetoes), the tiebreaks, the bound against full
// scoring, and the move (length 4 sends 1 step, length 8 sends 2, an empty plan falls to the next candidate, nothing
// reachable). Boards are seen in round NOW with no pearl spawning unless a test says so; we are team 0.
#include "actions.hpp"
#include "check.hh"
#include "heurexplore.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "portalprobe.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <utility>
#include <vector>

using namespace pt;

#define CHECK_NEAR(a, b) do { const double _a = (a), _b = (b); if (!(std::abs(_a - _b) <= 1e-9)) { \
    ++check::failures; std::fprintf(stderr, "%s:%d: CHECK_NEAR(%s, %s) failed: %.12g != %.12g\n", __FILE__, \
    __LINE__, #a, #b, _a, _b); } } while (0)

namespace {

constexpr int NOW = 100;
constexpr int KELP = 2, PORTAL = 3;
const policy::Policy& NORMAL = policy::NORMAL;
using XYs = std::vector<std::pair<int, int>>;
using Cands = std::vector<heurexplore::Cand>;

// m.window as Map::update fills it: the 7x7 square round head, row-major from the top left, wrapped (a map under 7
// wide or high repeats idxs).
void fill_window(mapping::Map& m, int head)
{
    m.window.clear();
    const int x = head % m.w, y = head / m.w;
    for (int dy = -3; dy <= 3; ++dy)
        for (int dx = -3; dx <= 3; ++dx) m.window.push_back(py_mod(y + dy, m.h) * m.w + py_mod(x + dx, m.w));
}

struct Board {
    mapping::Map m;
    std::vector<int> body;   // tail first
    int head;
};

// A w x h board, every edge open, every tile seen at NOW; our body (tail first) stamped and the window round its head.
Board open_board(int w, int h, const XYs& body_xys)
{
    fresh_board();
    mapping::Map m = see_all(blank(w, h, NOW));
    m.my_team = 0;
    std::vector<int> body = tiles(m, body_xys);
    stamp_self(m, body);
    const int head = body.back();
    fill_window(m, head);
    return Board{std::move(m), std::move(body), head};
}

void unseen(mapping::Map& m, int x, int y) { m.last_seen[static_cast<std::size_t>(m.idx(x, y))] = -1; }

// A part of dragon `id` on (x, y) seen at NOW, listed as Map::update lists it.
void put_part(mapping::Map& m, int x, int y, int team, bool head, int id)
{
    const int i = m.idx(x, y);
    m.occ[static_cast<std::size_t>(i)] = static_cast<int>(mapping::pack_occ(team, head ? 1 : 0, 0, id));
    m.last_seen[static_cast<std::size_t>(i)] = NOW;
    if (team != m.my_team) m.enemy_view.push_back(i);
    else if (head) m.ally_heads.push_back(i);
}

const heurexplore::Cand* find_tile(const Cands& cs, int end)
{
    for (const auto& c : cs)
        if (c.end == end) return &c;
    return nullptr;
}
const heurexplore::Cand* find_cross(const Cands& cs, int from, int d)
{
    for (const auto& c : cs)
        if (c.end == -2 && c.from == from && c.cross == d) return &c;
    return nullptr;
}

Cands cands_of(const Board& b) { return heurexplore::candidates(b.m, b.body, b.head, NOW, heurexplore::frontier(b.m, NOW, NORMAL), NORMAL); }

}  // namespace

// --- new / stale -------------------------------------------------------------------

// Round (6, 6): two never-seen tiles inside the square, one outside; (3, 3) last seen 51 rounds ago is stale, (4, 4)
// 50 rounds ago is not (strictly more than HEXPLORE_STALE_ROUNDS).
PT_TEST(heurexplore__discovery_counts_new_and_stale)
{
    Board b = open_board(16, 16, {{6, 8}, {6, 7}, {6, 6}});
    mapping::Map& m = b.m;
    unseen(m, 5, 5);
    unseen(m, 9, 9);
    unseen(m, 10, 10);   // Chebyshev 4: outside
    m.last_seen[static_cast<std::size_t>(m.idx(3, 3))] = NOW - 51;
    m.last_seen[static_cast<std::size_t>(m.idx(4, 4))] = NOW - 50;
    CHECK_EQ(heurexplore::discovery(m, m.idx(6, 6), NOW), (std::pair<int, int>{2, 1}));
    hp::HEXPLORE_STALE_ROUNDS = 49;   // now (4, 4) is stale too
    CHECK_EQ(heurexplore::discovery(m, m.idx(6, 6), NOW), (std::pair<int, int>{2, 2}));
    CHECK_EQ(heurexplore::discovery(m, -2, NOW), (std::pair<int, int>{0, 0}));
    CHECK_EQ(heurexplore::discovery(m, -1, NOW), (std::pair<int, int>{0, 0}));
}

// The square wraps the torus: round (0, 0) it covers x and y 13..15 and 0..3.
PT_TEST(heurexplore__discovery_wraps)
{
    Board b = open_board(16, 16, {{8, 10}, {8, 9}, {8, 8}});
    mapping::Map& m = b.m;
    unseen(m, 15, 15);
    unseen(m, 13, 13);
    unseen(m, 12, 12);   // 4 away across the wrap: outside
    m.last_seen[static_cast<std::size_t>(m.idx(2, 14))] = 0;
    CHECK_EQ(heurexplore::discovery(m, m.idx(0, 0), NOW), (std::pair<int, int>{2, 1}));
}

// A 5x5 map: the 7x7 square covers every tile, each counted once: 25, not 49. 7 wide, 4 high: 28.
PT_TEST(heurexplore__discovery_small_map_counts_each_tile_once)
{
    fresh_board();
    mapping::Map m = see_all(blank(5, 5, NOW));
    std::fill(m.last_seen.begin(), m.last_seen.end(), -1);
    CHECK_EQ(heurexplore::discovery(m, m.idx(2, 2), NOW), (std::pair<int, int>{25, 0}));
    fresh_board();
    mapping::Map m2 = see_all(blank(7, 4, NOW));
    std::fill(m2.last_seen.begin(), m2.last_seen.end(), -1);
    CHECK_EQ(heurexplore::discovery(m2, m2.idx(0, 0), NOW), (std::pair<int, int>{28, 0}));
}

// --- frontier ----------------------------------------------------------------------

namespace {
// The frontier the spec defines, from single-source searches: for each t, the smallest Search distance from t to a
// never-seen tile, or to a tile with an unlinked portal side plus 1; -1 if neither is reachable.
std::vector<int> frontier_by_searches(const mapping::Map& m)
{
    std::vector<int> want(static_cast<std::size_t>(m.n), -1);
    for (int t = 0; t < m.n; ++t) {
        pathfinding::Search s(m, t, NOW);
        s.run();
        int best = -1;
        for (int u = 0; u < m.n; ++u) {
            if (!s.reached(u)) continue;
            int d = -1;
            if (m.last_seen[static_cast<std::size_t>(u)] == -1) d = s.dist.get(u);
            else
                for (int k = 0; k < 4; ++k)
                    if (m.nbr[static_cast<std::size_t>(u * 4 + k)] == -2) d = s.dist.get(u) + 1;
            if (d >= 0 && (best < 0 || d < best)) best = d;
        }
        want[static_cast<std::size_t>(t)] = best;
    }
    return want;
}
}  // namespace

// A 12x12 board with kelp walls, two never-seen tiles, an unlinked portal and a linked portal pair: the multi-source
// field equals the single-source search distances on every tile (the edges set_edge writes are symmetric).
PT_TEST(heurexplore__frontier_equals_single_source_distances)
{
    fresh_board();
    mapping::Map m = see_all(blank(12, 12, NOW));
    for (int y = 0; y < 10; ++y) m.set_edge(m.idx(5, y), E, KELP, -1);   // a wall with a gap at y 10, 11
    for (int x = 0; x < 5; ++x) m.set_edge(m.idx(x, 6), S, KELP, -1);
    unseen(m, 9, 2);
    unseen(m, 1, 1);
    m.set_edge(m.idx(2, 9), N, PORTAL, 7);    // unlinked
    m.set_edge(m.idx(8, 8), E, PORTAL, 8);    // linked to (3, 3)'s west side
    m.set_edge(m.idx(3, 3), W, PORTAL, 8);
    CHECK(m.nbr[static_cast<std::size_t>(m.idx(2, 9) * 4 + N)] == -2);
    CHECK(m.nbr[static_cast<std::size_t>(m.idx(8, 8) * 4 + E)] >= 0);
    const std::vector<int> f = heurexplore::frontier(m, NOW, NORMAL);
    CHECK_EQ(f, frontier_by_searches(m));
    CHECK_EQ(f[static_cast<std::size_t>(m.idx(9, 2))], 0);
    CHECK_EQ(f[static_cast<std::size_t>(m.idx(2, 9))], 1);   // the unlinked portal's tile
    CHECK_EQ(f[static_cast<std::size_t>(m.idx(2, 8))], 1);   // its other side
}

// No never-seen tile and no unlinked portal: every entry -1, and every candidate's progress is 0.
PT_TEST(heurexplore__frontier_without_source_gives_progress_zero)
{
    Board b = open_board(16, 16, {{8, 10}, {8, 9}, {8, 8}});
    const std::vector<int> f = heurexplore::frontier(b.m, NOW, NORMAL);
    CHECK(std::all_of(f.begin(), f.end(), [](int v) { return v == -1; }));
    const Cands cs = cands_of(b);
    CHECK(!cs.empty());
    for (const auto& c : cs) CHECK_EQ(c.progress, 0);
}

// progress = frontier[head] - frontier[end]: never-seen column x = 14, head (8, 8) 6 away. (11, 8) is 3 closer,
// (5, 8) 3 farther (the wrap round to x = 14 is 7 from x = 5: 6 -> 9, but 5 -> 14 the other way is 7: frontier 7).
PT_TEST(heurexplore__progress_term)
{
    Board b = open_board(16, 16, {{8, 10}, {8, 9}, {8, 8}});
    for (int y = 0; y < 16; ++y) unseen(b.m, 14, y);
    const std::vector<int> f = heurexplore::frontier(b.m, NOW, NORMAL);
    CHECK_EQ(f[static_cast<std::size_t>(b.head)], 6);
    const Cands cs = cands_of(b);
    CHECK_EQ(find_tile(cs, b.m.idx(11, 8))->progress, 3);
    CHECK_EQ(find_tile(cs, b.m.idx(5, 8))->progress, 6 - 7);
    CHECK_EQ(find_tile(cs, b.m.idx(11, 8))->fresh, 7);         // x 8..14 round (11, 8): column 14, 7 tiles
    CHECK_NEAR(find_tile(cs, b.m.idx(11, 8))->ub, 0.1 * 7 + 0.25 * 3);
}

// --- spawn -------------------------------------------------------------------------

// L = 3 (one free step a turn): step s is made in turn s, and the body covers its tile through turn s + 2. A spawn due
// at NOW + 2 on step 2's tile and at NOW + 3 on step 1's tile are blocked; one at NOW + 1 on step 3's tile is not
// (step 3 comes in turn 3). The sum is 2, the same as spawn_penalty step by step; -2 adds 0; an empty path is 0.
PT_TEST(heurexplore__spawn_sum_along_a_path)
{
    Board b = open_board(16, 16, {{8, 10}, {8, 9}, {8, 8}});
    mapping::Map& m = b.m;
    const std::vector<int> path = tiles(m, {{8, 7}, {8, 6}, {8, 5}});
    put_spawn(m, 8, 7, NOW + 3);
    put_spawn(m, 8, 6, NOW + 2);
    put_spawn(m, 8, 5, NOW + 1);
    CHECK_EQ(heurexplore::spawn_sum(m, path, NOW), 2);
    int by_hand = 0;
    for (int s = 1; s <= 3; ++s) by_hand += pathfinding::spawn_penalty(m, path[static_cast<std::size_t>(s - 1)], s, NOW);
    CHECK_EQ(by_hand, 2);
    std::vector<int> crossing = path;
    crossing.push_back(-2);
    CHECK_EQ(heurexplore::spawn_sum(m, crossing, NOW), 2);
    CHECK_EQ(heurexplore::spawn_sum(m, {}, NOW), 0);
    // in a candidate: (8, 6)'s path north carries the spawn, so its ub is -1
    const Cands cs = cands_of(b);
    const heurexplore::Cand* c = find_tile(cs, m.idx(8, 6));
    CHECK(c != nullptr);
    CHECK_EQ(c->tiles, tiles(m, {{8, 7}, {8, 6}}));
    CHECK_EQ(c->spawn, 2);
    CHECK_NEAR(c->ub, -2.0);
}

// --- ENOPTL ------------------------------------------------------------------------

// A dead-end corridor (1..5, 5) west of an open area (6..10, 2..8). Body L = 3 heading west, head (6, 5) at the mouth.
// Every candidate's ub is 0 (all seen, no source, no spawn), so the tiebreak alone would take (5, 5), one step on the
// heading; it is a certain trap (ENOPTL >= L), so a one-step end in the open area wins: (6, 4), the lower idx of N / S.
PT_TEST(heurexplore__enoptl_is_subtracted)
{
    fresh_board();
    mapping::Map m = blank(12, 12, NOW);
    m.my_team = 0;
    XYs open;
    for (int x = 1; x <= 5; ++x) open.push_back({x, 5});
    for (int x = 6; x <= 10; ++x)
        for (int y = 2; y <= 8; ++y) open.push_back({x, y});
    carve(m, open);
    const std::vector<int> body = tiles(m, {{8, 5}, {7, 5}, {6, 5}});
    stamp_self(m, body);
    const int head = body.back();
    fill_window(m, head);
    Cands cs = heurexplore::candidates(m, body, head, NOW, heurexplore::frontier(m, NOW, NORMAL), NORMAL);
    for (const auto& c : cs) CHECK_NEAR(c.ub, 0);
    heurexplore::sort_ub(cs, W);
    CHECK_EQ(cs[0].end, m.idx(5, 5));   // first in the tie order
    const int i = heurexplore::pick(m, cs, {}, W, NOW, true);
    CHECK_EQ(cs[static_cast<std::size_t>(i)].end, m.idx(6, 4));
    CHECK_NEAR(cs[static_cast<std::size_t>(i)].enoptl, 0);
    CHECK(cs[0].scored);
    CHECK(cs[0].enoptl >= 3);
    const auto ch = heurexplore::explore(m, body, head, NOW, W, NORMAL);
    CHECK(ch.has_value());
    CHECK_EQ(ch->cand.end, m.idx(6, 4));
    CHECK_EQ(ch->plan.steps, (std::vector<int>{N}));
}

// --- candidates --------------------------------------------------------------------

// Body (9, 9) tail, (8, 9), head (8, 8); another dragon on (7, 8). The dragon's tile is never a candidate; our tail
// is reached at step 2 (round (9, 8)) once it has moved; the neck at step 3. The end body follows the path.
PT_TEST(heurexplore__candidates_skip_occupied_and_reach_our_vacated_tail)
{
    Board b = open_board(16, 16, {{9, 9}, {8, 9}, {8, 8}});
    mapping::Map& m = b.m;
    put_part(m, 7, 8, 1, true, 9);
    const Cands cs = cands_of(b);
    CHECK(find_tile(cs, m.idx(7, 8)) == nullptr);
    CHECK(find_tile(cs, b.head) == nullptr);
    const heurexplore::Cand* tail = find_tile(cs, m.idx(9, 9));
    CHECK(tail != nullptr);
    CHECK_EQ(tail->dirs, (std::vector<int>{E, S}));
    CHECK_EQ(tail->end_body, tiles(m, {{8, 8}, {9, 8}, {9, 9}}));
    CHECK(!tail->crossed_portal);
    const heurexplore::Cand* neck = find_tile(cs, m.idx(8, 9));
    CHECK(neck != nullptr);
    CHECK_EQ(neck->dirs.size(), 3u);
    // 48 window tiles minus the dragon: every other one is reached within 20 steps
    CHECK_EQ(cs.size(), 47u);
}

// A pearl on the path keeps the tail: (8, 6)'s end body is one longer, its tail still (8, 9).
PT_TEST(heurexplore__candidate_end_body_grows_on_a_pearl)
{
    Board b = open_board(16, 16, {{8, 10}, {8, 9}, {8, 8}});
    put_pearl(b.m, 8, 7);
    const Cands cs = cands_of(b);
    CHECK_EQ(find_tile(cs, b.m.idx(8, 6))->end_body, tiles(b.m, {{8, 9}, {8, 8}, {8, 7}, {8, 6}}));
    CHECK_EQ(find_tile(cs, b.m.idx(8, 5))->end_body, tiles(b.m, {{8, 8}, {8, 7}, {8, 6}, {8, 5}}));
}

// An unlinked portal on the head's east side (and so on (9, 8)'s west side). Crossing from the head: one step E, end
// body = our body minus its tail plus -2, progress frontier[head] - 0 = 1, no discovery, crossed_portal. Crossing from
// (9, 8) west: its 3-step path round (9, 7) then W. Without cross_unknown_portals there are no crossings.
PT_TEST(heurexplore__crossing_candidates)
{
    Board b = open_board(16, 16, {{8, 10}, {8, 9}, {8, 8}});
    mapping::Map& m = b.m;
    m.set_edge(b.head, E, PORTAL, 7);
    const Cands cs = cands_of(b);
    const heurexplore::Cand* h = find_cross(cs, b.head, E);
    CHECK(h != nullptr);
    CHECK_EQ(h->dirs, (std::vector<int>{E}));
    CHECK(h->tiles.empty());
    CHECK_EQ(h->end_body, (std::vector<int>{m.idx(8, 9), m.idx(8, 8), -2}));
    CHECK_EQ(h->progress, 1);
    CHECK_EQ(h->fresh, 0);
    CHECK_EQ(h->stale, 0);
    CHECK(h->crossed_portal);
    const heurexplore::Cand* o = find_cross(cs, m.idx(9, 8), W);
    CHECK(o != nullptr);
    CHECK_EQ(o->dirs, (std::vector<int>{N, E, S, W}));
    CHECK_EQ(o->end_body, (std::vector<int>{m.idx(9, 7), m.idx(9, 8), -2}));
    // no crossing without cross_unknown_portals
    policy::Policy no_cross = NORMAL;
    no_cross.cross_unknown_portals = false;
    fresh_board();
    const Cands nc = heurexplore::candidates(m, b.body, b.head, NOW, heurexplore::frontier(m, NOW, no_cross), no_cross);
    CHECK(std::none_of(nc.begin(), nc.end(), [](const heurexplore::Cand& c) { return c.end == -2; }));
}

// A linked portal pair: (8, 6)'s north side and (11, 10)'s south side. Every candidate's crossed_portal is true
// exactly when one of its steps uses a portal edge, and its directions walk m.nbr to its end tile; some window tile
// is reached through the pair.
PT_TEST(heurexplore__linked_portal_path_is_crossed_portal)
{
    Board b = open_board(20, 20, {{8, 10}, {8, 9}, {8, 8}});
    mapping::Map& m = b.m;
    m.set_edge(m.idx(8, 6), N, PORTAL, 7);
    m.set_edge(m.idx(11, 10), S, PORTAL, 7);
    CHECK(m.nbr[static_cast<std::size_t>(m.idx(8, 6) * 4 + N)] >= 0);
    const Cands cs = cands_of(b);
    for (const auto& c : cs) {
        if (c.end < 0) continue;
        int cur = b.head;
        bool via = false;
        for (int d : c.dirs) {
            via = via || m.edge[static_cast<std::size_t>(cur * 4 + d)] == PORTAL;
            cur = m.nbr[static_cast<std::size_t>(cur * 4 + d)];
        }
        CHECK_EQ(c.crossed_portal, via);
        CHECK_EQ(cur, c.end);
    }
    CHECK(std::any_of(cs.begin(), cs.end(), [](const heurexplore::Cand& c) { return c.crossed_portal; }));
}

// The probe's wall_dirs and avoid_dirs drop every candidate whose first step they hold (crossings included).
PT_TEST(heurexplore__vetoes)
{
    Board b = open_board(16, 16, {{8, 10}, {8, 9}, {8, 8}});
    b.m.set_edge(b.head, E, PORTAL, 7);
    portalprobe::probe.wall_dirs = {E};
    Cands cs = cands_of(b);
    CHECK(!cs.empty());
    CHECK(std::none_of(cs.begin(), cs.end(), [](const heurexplore::Cand& c) { return c.dirs[0] == E; }));
    CHECK(find_cross(cs, b.head, E) == nullptr);
    portalprobe::probe.avoid_dirs = {N};
    cs = cands_of(b);
    CHECK(!cs.empty());
    for (const auto& c : cs) CHECK_EQ(c.dirs[0], W);   // S is the neck
    portalprobe::probe.wall_dirs = {E, W};
    CHECK(cands_of(b).empty());
    CHECK(!heurexplore::explore(b.m, b.body, b.head, NOW, N, NORMAL).has_value());
}

// --- tiebreaks ---------------------------------------------------------------------

// before(): shorter path, then first step == heading, then lower from-tile, then crossing dir (-1 first).
PT_TEST(heurexplore__tiebreak_order)
{
    auto cand = [](std::vector<int> dirs, int from, int cross) {
        heurexplore::Cand c;
        c.dirs = std::move(dirs);
        c.from = from;
        c.cross = cross;
        c.end = cross >= 0 ? -2 : from;
        c.scored = true;
        return c;
    };
    const auto a = cand({E, E}, 50, -1), b = cand({N}, 90, -1);
    CHECK(heurexplore::before(b, a, E));                                   // shorter wins, heading or not
    CHECK(heurexplore::before(cand({E}, 90, -1), cand({N}, 10, -1), E));   // heading over idx
    CHECK(heurexplore::before(cand({N}, 10, -1), cand({N}, 90, -1), E));   // lower idx
    CHECK(heurexplore::before(cand({N, W}, 10, -1), cand({N, W}, 10, 3), E));
    CHECK(heurexplore::before(cand({N, W}, 10, 1), cand({N, W}, 10, 3), E));
    CHECK(!heurexplore::before(a, a, E));
    // better(): the score first, the order only within TIE
    auto hi = cand({E, E, E}, 99, -1), lo = cand({E}, 1, -1);
    hi.ub = 0.5;
    lo.ub = 0.4;
    CHECK(heurexplore::better(hi, lo, E));
    lo.ub = 0.5 + 1e-12;
    CHECK(heurexplore::better(lo, hi, E));
    CHECK(!heurexplore::better(hi, lo, E));
}

// On an open board every score is 0: the one-step candidate on the heading wins; heading E -> (9, 8); heading S (the
// neck: no one-step there) -> the lowest idx of the N / E / W one-steps: (8, 7).
PT_TEST(heurexplore__tiebreak_on_a_board)
{
    Board b = open_board(16, 16, {{8, 10}, {8, 9}, {8, 8}});
    auto ch = heurexplore::explore(b.m, b.body, b.head, NOW, N, NORMAL);
    CHECK(ch.has_value());
    CHECK_EQ(ch->cand.end, b.m.idx(8, 7));
    CHECK_EQ(ch->plan.steps, (std::vector<int>{N}));
    ch = heurexplore::explore(b.m, b.body, b.head, NOW, E, NORMAL);
    CHECK_EQ(ch->cand.end, b.m.idx(9, 8));
    ch = heurexplore::explore(b.m, b.body, b.head, NOW, S, NORMAL);
    CHECK_EQ(ch->cand.end, b.m.idx(8, 7));
    CHECK_EQ(ch->n_scored, ch->n_cands);   // every ub ties at 0, so the bound computes every ENOPTL
}

// --- bound -------------------------------------------------------------------------

namespace {
// A deterministic LCG for the randomised boards.
struct Rng {
    std::uint32_t s;
    int below(int n) { s = s * 1664525u + 1013904223u; return static_cast<int>((s >> 8) % static_cast<std::uint32_t>(n)); }
};
}  // namespace

// Randomised boards (kelp, fog, spawns, enemies, allies, portals, bodies of 2-8): the bounded pick takes the same
// candidate, with the same score, as scoring every candidate, and never computes more ENOPTL values.
PT_TEST(heurexplore__bound_matches_full_scoring)
{
    int fewer = 0;
    for (std::uint32_t seed = 1; seed <= 40; ++seed) {
        reset();
        Rng r{seed};
        fresh_board();
        mapping::Map m = see_all(blank(14, 14, NOW));
        m.my_team = 0;
        for (int k = 0; k < 40; ++k) m.set_edge(r.below(m.n), r.below(4), KELP, -1);
        for (int k = 0; k < 30; ++k) m.last_seen[static_cast<std::size_t>(r.below(m.n))] = -1;
        for (int k = 0; k < 15; ++k) m.last_seen[static_cast<std::size_t>(r.below(m.n))] = NOW - 60;
        for (int k = 0; k < 6; ++k) put_spawn(m, r.below(14), r.below(14), NOW + 1 + r.below(6));
        if (r.below(2)) m.set_edge(r.below(m.n), r.below(4), PORTAL, 7);
        // body: a straight run west from (7, 7), L in 2..8
        const int L = 2 + r.below(7);
        XYs bxy;
        for (int i = L - 1; i >= 0; --i) bxy.push_back({py_mod(7 + i, 14), 7});
        for (const auto& [x, y] : bxy) {   // open our own tiles to each other
            (void)y;
            m.set_edge(m.idx(x, 7), W, 1, -1);
        }
        std::vector<int> body = tiles(m, bxy);
        for (int t : body) m.last_seen[static_cast<std::size_t>(t)] = NOW;
        stamp_self(m, body);
        const int head = body.back();
        fill_window(m, head);
        for (int k = 0; k < 3; ++k) {
            const int x = py_mod(7 + r.below(7) - 3, 14), y = py_mod(7 + r.below(7) - 3, 14);
            const int t = m.idx(x, y);
            if (std::find(body.begin(), body.end(), t) != body.end() || m.occ[static_cast<std::size_t>(t)]) continue;
            put_part(m, x, y, k == 0 ? 0 : 1, true, 20 + k);
        }
        const int heading = r.below(4);
        Cands bounded = heurexplore::candidates(m, body, head, NOW, heurexplore::frontier(m, NOW, NORMAL), NORMAL);
        Cands full = bounded;
        heurexplore::sort_ub(bounded, heading);
        const int ib = heurexplore::pick(m, bounded, {}, heading, NOW, true);
        const int ifull = heurexplore::pick(m, full, {}, heading, NOW, false);
        CHECK_EQ(ib < 0, ifull < 0);
        if (ib < 0 || ifull < 0) continue;
        const auto& cb = bounded[static_cast<std::size_t>(ib)];
        const auto& cf = full[static_cast<std::size_t>(ifull)];
        CHECK_EQ(cb.from, cf.from);
        CHECK_EQ(cb.cross, cf.cross);
        CHECK_NEAR(cb.score(), cf.score());
        CHECK_EQ(heurexplore::n_scored(full), static_cast<int>(full.size()));
        CHECK(heurexplore::n_scored(bounded) <= heurexplore::n_scored(full));
        if (heurexplore::n_scored(bounded) < heurexplore::n_scored(full)) ++fewer;
        // after dropping the winner the bounded pick still matches the full one
        std::vector<char> db(bounded.size(), 0), df(full.size(), 0);
        db[static_cast<std::size_t>(ib)] = 1;
        df[static_cast<std::size_t>(ifull)] = 1;
        const int jb = heurexplore::pick(m, bounded, db, heading, NOW, true);
        const int jf = heurexplore::pick(m, full, df, heading, NOW, false);
        CHECK_EQ(jb < 0, jf < 0);
        if (jb >= 0 && jf >= 0) {
            CHECK_EQ(bounded[static_cast<std::size_t>(jb)].from, full[static_cast<std::size_t>(jf)].from);
            CHECK_EQ(bounded[static_cast<std::size_t>(jb)].cross, full[static_cast<std::size_t>(jf)].cross);
        }
    }
    CHECK(fewer > 0);
}

// Never-seen columns x 12..15 east of head (8, 8): the 7 tiles of column 11 have the top ub (21 new, progress 3), and
// all are safe (ENOPTL 0), so ENOPTL is computed only for those 7: the rest have a lower ub.
PT_TEST(heurexplore__bound_skips_enoptl_after_a_safe_top_candidate)
{
    Board b = open_board(16, 16, {{8, 10}, {8, 9}, {8, 8}});
    for (int x = 12; x < 16; ++x)
        for (int y = 0; y < 16; ++y) unseen(b.m, x, y);
    Cands cs = cands_of(b);
    heurexplore::sort_ub(cs, N);
    const int i = heurexplore::pick(b.m, cs, {}, N, NOW, true);
    CHECK_EQ(cs[static_cast<std::size_t>(i)].end, b.m.idx(11, 8));
    CHECK_EQ(cs[static_cast<std::size_t>(i)].fresh, 21);
    CHECK_EQ(cs[static_cast<std::size_t>(i)].progress, 3);
    CHECK_EQ(heurexplore::n_scored(cs), 7);
    CHECK_EQ(cs.size(), 48u);   // every window tile but the head (the neck at step 3, the tail round it at step 4)
}

// --- move --------------------------------------------------------------------------

// The winner is 3+ steps east; length 4 has one free step a turn, length 8 two: the plan sends 1 and 2 steps.
PT_TEST(heurexplore__move_sends_free_steps_only)
{
    for (int L : {4, 8}) {
        reset();
        XYs bxy;
        for (int i = L - 1; i >= 0; --i) bxy.push_back({8 - i, 8});   // straight, heading E, head (8, 8)
        Board b = open_board(24, 24, bxy);
        for (int x = 12; x < 16; ++x)
            for (int y = 0; y < 24; ++y) unseen(b.m, x, y);
        const auto ch = heurexplore::explore(b.m, b.body, b.head, NOW, E, NORMAL);
        CHECK(ch.has_value());
        CHECK_EQ(ch->cand.end, b.m.idx(11, 8));
        CHECK_EQ(ch->plan.steps, (L == 4 ? std::vector<int>{E} : std::vector<int>{E, E}));
        CHECK_EQ(ch->plan.next_dir, E);
        CHECK(ch->n_scored <= ch->n_cands);
    }
}

// A dead-end corridor (3..7, 5), body (7, 5) (6, 5) head (5, 5) heading W, an unlinked portal on the head's north
// side. Both tile candidates (4, 5) and (3, 5) are certain traps (ENOPTL >= L = 3), so the head's crossing wins
// (0.25 * 1 - (3/3 + 0.093 * 3): T3 is L/3 for an unknown exit). With the head's north slot as our self_wall,
// plan_turn refuses the crossing (an empty plan), so the next best goes: (4, 5), one step W.
PT_TEST(heurexplore__empty_plan_falls_to_the_next_candidate)
{
    fresh_board();
    mapping::Map m = blank(12, 12, NOW);
    m.my_team = 0;
    carve(m, {{3, 5}, {4, 5}, {5, 5}, {6, 5}, {7, 5}});
    const std::vector<int> body = tiles(m, {{7, 5}, {6, 5}, {5, 5}});
    stamp_self(m, body);
    const int head = body.back();
    fill_window(m, head);
    m.set_edge(head, N, PORTAL, 7);
    auto ch = heurexplore::explore(m, body, head, NOW, W, NORMAL);
    CHECK(ch.has_value());
    CHECK_EQ(ch->cand.from, head);
    CHECK_EQ(ch->cand.cross, N);
    CHECK_EQ(ch->plan.steps, (std::vector<int>{N}));
    CHECK_NEAR(ch->cand.score(), 0.25 - (1 + 0.093 * 3));
    CHECK_EQ(ch->n_cands, 3);
    m.self_wall = head * 4 + N;
    fresh_board();
    ch = heurexplore::explore(m, body, head, NOW, W, NORMAL);
    CHECK(ch.has_value());
    CHECK_EQ(ch->cand.end, m.idx(4, 5));
    CHECK_EQ(ch->plan.steps, (std::vector<int>{W}));
    CHECK(ch->cand.enoptl >= 3);
}

// Boxed in: kelp on every side of the head but the neck. Nothing is reachable: nullopt, nothing sent. Also head < 0
// and an empty body.
PT_TEST(heurexplore__nothing_reachable)
{
    fresh_board();
    mapping::Map m = blank(12, 12, NOW);
    carve(m, {{5, 5}, {5, 6}});
    const std::vector<int> body = tiles(m, {{5, 6}, {5, 5}});
    stamp_self(m, body);
    fill_window(m, body.back());
    CHECK(heurexplore::candidates(m, body, body.back(), NOW, heurexplore::frontier(m, NOW, NORMAL), NORMAL).empty());
    CHECK(!heurexplore::explore(m, body, body.back(), NOW, N, NORMAL).has_value());
    CHECK(!heurexplore::explore(m, body, -1, NOW, N, NORMAL).has_value());
    CHECK(!heurexplore::explore(m, {}, body.back(), NOW, N, NORMAL).has_value());
    CHECK(actions::take() == std::nullopt);
}
