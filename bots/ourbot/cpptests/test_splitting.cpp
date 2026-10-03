// Hand tests for splitting._most_pearls (no golden cases: it is always called with callables; covered through
// head_pearls / tail_pearls / decide). Expected values were produced by running splitting.py (CPython) on the
// same boards: open 10x10, every edge open, every tile seen in round 1.
#include "check.hpp"
#include "mapping.hpp"
#include "splitting.hpp"

using mapping::Map;

namespace {
Map board()
{
    Map m(10, 10);
    m.last_seen.assign(static_cast<std::size_t>(m.n), 1);
    m.edge.assign(static_cast<std::size_t>(4 * m.n), 1);
    return m;
}
}  // namespace

TEST(splitting_head_pearls_counts_free_step_path) {
    Map m = board();
    const int h = m.idx(5, 5);
    for (auto [x, y] : {std::pair{6, 5}, {7, 5}, {8, 5}, {5, 4}, {5, 3}}) m.pearl[static_cast<std::size_t>(m.idx(x, y))] = 1;
    CHECK_EQ(splitting::head_pearls(m, {h}, h, 1, 12), 3);   // free_steps(12) = 3: east x3
    CHECK_EQ(splitting::head_pearls(m, {h}, h, 1, 4), 1);    // one free step
    m.occ[static_cast<std::size_t>(m.idx(7, 5))] = 1;         // a dragon seen this round blocks the east line
    CHECK_EQ(splitting::head_pearls(m, {h}, h, 1, 12), 2);   // north x2 instead
    m.last_seen[static_cast<std::size_t>(m.idx(5, 4))] = 0;   // not seen this round: not enterable
    CHECK_EQ(splitting::head_pearls(m, {h}, h, 1, 12), 1);
    CHECK_EQ(splitting::head_pearls(m, {h}, -1, 1, 12), 0);
    CHECK_EQ(splitting::head_pearls(m, {}, h, 1, 12), 0);
}

TEST(splitting_tail_pearls_uses_candidates_and_blocks_parent) {
    Map m = board();
    for (auto [x, y] : {std::pair{2, 3}, {1, 3}, {3, 2}}) m.pearl[static_cast<std::size_t>(m.idx(x, y))] = 1;
    m.next_spawn[static_cast<std::size_t>(m.idx(3, 4))] = 1;
    const std::vector<int> tiles{m.idx(3, 3), m.idx(4, 3), m.idx(5, 3), m.idx(5, 4)};
    CHECK_EQ(splitting::tail_pearls(m, tiles, 1, 2), 1);
    CHECK_EQ(splitting::tail_pearls(m, tiles, 1, 4), 1);
    CHECK_EQ(splitting::tail_pearls(m, tiles, 1, 12), 2);
    CHECK_EQ(splitting::tail_pearls(m, {-1, 5}, 1, 2), 0);   // unknown tail
    CHECK_EQ(splitting::tail_pearls(m, {}, 1, 2), 0);
}

TEST(splitting_most_pearls_direct_callables) {
    Map m = board();
    const int s = m.idx(5, 5);
    // every tile is worth 1 and every step is ok: a free-moving body of length 3 walks `depth` tiles
    CHECK_EQ(splitting::_most_pearls(m, s, {s}, {}, 3, 1, [](int) { return 1; }, [](int, int, int) { return true; }), 3);
    CHECK_EQ(splitting::_most_pearls(m, s, {s}, {}, 0, 1, [](int) { return 1; }, [](int, int, int) { return true; }), 0);
    // ok vetoes every step: nothing is reachable
    CHECK_EQ(splitting::_most_pearls(m, s, {s}, {}, 3, 1, [](int) { return 1; }, [](int, int, int) { return false; }), 0);
}
