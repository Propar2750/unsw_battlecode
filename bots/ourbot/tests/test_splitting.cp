// Hand tests for splitting._most_pearls (no golden cases: it is always called with callables; covered through
// head_pearls / tail_pearls / decide). Expected values were produced by running splitting.py (CPython) on the
// same boards: open 10x10, every edge open, every tile seen in round 1.
#include "check.hh"
#include "checks.hpp"
#include "config.hpp"
#include "helper.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include "safety.hpp"
#include "selfbody.hpp"
#include "splitting.hpp"
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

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

// issue #28: safety::split_trapped (spec docs/specs/2026-10-04-split-trap.md). Hand-built boards, no Python
// reference: a 16x16 board walled by kelp on every edge (the torus wraps, so every edge is written), except
// the body's corridor (2,3)-(6,3), the parent's way out from (6,3) east to (7,3) and down column 7 to row 8,
// and a 128-tile open region in rows 8..15. The body is tail first: tail (2,3), head (6,3). With k = 2 the
// child is (3,3) -> (2,3) (its head at (2,3)) and the parent (4,3), (5,3), (6,3). Each test opens its own
// pocket off the child's head; the region is far more than ROOM_TILES (40).
namespace {
constexpr int NOW28 = 300;
Map walled()
{
    Map m(16, 16);
    m.last_seen.assign(static_cast<std::size_t>(m.n), NOW28);
    m.next_spawn.assign(static_cast<std::size_t>(m.n), -1);
    for (int i = 0; i < m.n; ++i)
        for (int d = 0; d < 4; ++d) m.set_edge(i, d, 2, -1);
    for (int x = 2; x <= 6; ++x) m.set_edge(m.idx(x, 3), mapping::E, 1, -1);
    for (int y = 3; y <= 7; ++y) m.set_edge(m.idx(7, y), mapping::S, 1, -1);
    for (int y = 8; y <= 15; ++y)
        for (int x = 0; x < 16; ++x) {
            m.set_edge(m.idx(x, y), mapping::E, 1, -1);
            if (y < 15) m.set_edge(m.idx(x, y), mapping::S, 1, -1);
        }
    return m;
}
void open_edge(Map& m, int x, int y, int d) { m.set_edge(m.idx(x, y), d, 1, -1); }
// an edge never seen: code 0 and its geometric neighbours (as Map(w, h) starts), over the kelp walled() wrote
void fog(Map& m, int x, int y, int d)
{
    const int i = m.idx(x, y), slot = i * 4 + d;
    const int j = m.geo(slot), opp = j * 4 + ((d + 2) & 3);
    m.edge[static_cast<std::size_t>(slot)] = m.edge[static_cast<std::size_t>(opp)] = 0;
    m.nbr[static_cast<std::size_t>(slot)] = j;
    m.nbr[static_cast<std::size_t>(opp)] = i;
}
// the dead end north of the child's head: (2,3) -> (2,2) -> (2,1), walled
void north_pocket(Map& m)
{
    open_edge(m, 2, 3, mapping::N);
    open_edge(m, 2, 2, mapping::N);
}
std::vector<int> body5(const Map& m) { return {m.idx(2, 3), m.idx(3, 3), m.idx(4, 3), m.idx(5, 3), m.idx(6, 3)}; }
const policy::Policy& POL28 = policy::NORMAL;
constexpr checks::Room ROOM28 = checks::Room::R1;   // #41: NORMAL's room level (the tile goal split_trapped reads)
}  // namespace

TEST(split_trapped_sealed_dead_end)
{
    Map m = walled();
    CHECK(safety::split_trapped(m, body5(m), 2, NOW28, ROOM28, POL28));   // no free first step at all
    north_pocket(m);
    CHECK(safety::split_trapped(m, body5(m), 2, NOW28, ROOM28, POL28));   // one step into a 2-tile dead end: DEAD_END
}

// Revision 3 (R3.3, spec 2026-10-06-child-task): the real case trauma r317 (parent #329, child #342). The child's
// head is in a closed pocket it can circle in (a loop through its head tile); its neck, a tile the child leaves on its
// first step, has a way out besides the parent. The room search circles back onto the head tile (the trail rule), so
// split_trapped says "not surely trapped", as its contract says: no change. Here: the 2 x 3 pocket x 0..2, y 2..3
// holds the head (2, 3); the neck (3, 3) opens south down column 3 to the big region.
TEST(split_trapped_a_pocket_the_child_can_circle_in_is_not_a_sure_trap)
{
    Map m = walled();
    for (int x = 0; x <= 2; ++x) {
        open_edge(m, x, 2, mapping::S);                            // rows 2 and 3 joined
        if (x < 2) {
            open_edge(m, x, 2, mapping::E);
            open_edge(m, x, 3, mapping::E);
        }
    }
    for (int y = 3; y <= 7; ++y) open_edge(m, 3, y, mapping::S);  // the neck's way out
    CHECK(!safety::split_trapped(m, body5(m), 2, NOW28, ROOM28, POL28));
    // a 1 x 4 pocket (column 2, rows 0..2 above the head) has no loop: sealed, a sure trap
    Map n = walled();
    open_edge(n, 2, 3, mapping::N);
    open_edge(n, 2, 2, mapping::N);
    open_edge(n, 2, 1, mapping::N);
    for (int y = 3; y <= 7; ++y) open_edge(n, 3, y, mapping::S);
    CHECK(safety::split_trapped(n, body5(n), 2, NOW28, ROOM28, POL28));
}

TEST(split_trapped_one_open_exit)
{
    Map m = walled();
    north_pocket(m);
    open_edge(m, 2, 1, mapping::N);
    open_edge(m, 2, 0, mapping::N);                                // (2,0) wraps north to (2,15): the region
    CHECK(!safety::split_trapped(m, body5(m), 2, NOW28, ROOM28, POL28));
    // another dragon further along the way out never blocks (max_age -1)
    m.occ[static_cast<std::size_t>(m.idx(2, 1))] = static_cast<int>(mapping::pack_occ(1, 1, 0, 9));
    CHECK(!safety::split_trapped(m, body5(m), 2, NOW28, ROOM28, POL28));
}

TEST(split_trapped_dragon_on_the_first_step)
{
    Map m = walled();
    north_pocket(m);
    open_edge(m, 2, 1, mapping::N);
    open_edge(m, 2, 0, mapping::N);
    const std::size_t first = static_cast<std::size_t>(m.idx(2, 2));
    m.occ[first] = static_cast<int>(mapping::pack_occ(1, 1, 0, 9));
    CHECK(safety::split_trapped(m, body5(m), 2, NOW28, ROOM28, POL28));   // seen this round on the only first step: blocked
    m.last_seen[first] = NOW28 - 1;
    CHECK(!safety::split_trapped(m, body5(m), 2, NOW28, ROOM28, POL28));   // seen last round: it may have moved
}

TEST(split_trapped_fogged_exit_is_room)
{
    Map m = walled();
    north_pocket(m);
    fog(m, 2, 1, mapping::N);                                      // the pocket's end was never seen: UNCERTAIN_DEAD_END
    CHECK(!safety::split_trapped(m, body5(m), 2, NOW28, ROOM28, POL28));
}

TEST(split_trapped_unknown_portal_exit_is_not_sure)
{
    Map m = walled();
    m.set_edge(m.idx(2, 3), mapping::W, 3, 7);                     // first endpoint seen: nbr -2
    CHECK_EQ(m.nbr[static_cast<std::size_t>(m.idx(2, 3) * 4 + mapping::W)], -2);
    CHECK(!safety::split_trapped(m, body5(m), 2, NOW28, ROOM28, POL28));
}

TEST(split_trapped_pearl_on_the_only_exit)
{
    // the child eats on its step (it grows to 3 in the room search); the answer stays the room search's
    Map m = walled();
    north_pocket(m);
    m.pearl[static_cast<std::size_t>(m.idx(2, 2))] = 1;
    CHECK(safety::split_trapped(m, body5(m), 2, NOW28, ROOM28, POL28));
    open_edge(m, 2, 1, mapping::N);
    open_edge(m, 2, 0, mapping::N);
    CHECK(!safety::split_trapped(m, body5(m), 2, NOW28, ROOM28, POL28));
}

TEST(split_trapped_unknown_tail_or_empty_is_false)
{
    Map m = walled();
    std::vector<int> tiles = body5(m);
    CHECK(safety::split_trapped(m, tiles, 2, NOW28, ROOM28, POL28));
    tiles[0] = -1;
    CHECK(!safety::split_trapped(m, tiles, 2, NOW28, ROOM28, POL28));
    CHECK(!safety::split_trapped(m, {}, 2, NOW28, ROOM28, POL28));
}

TEST(split_trapped_unknown_tiles_inside_are_skipped)
{
    Map m = walled();
    north_pocket(m);
    std::vector<int> tiles = body5(m);
    tiles[1] = -1;                                                 // (3,3) is not the child's body: a free step, still a dead end
    CHECK(safety::split_trapped(m, tiles, 2, NOW28, ROOM28, POL28));
    tiles = body5(m);
    tiles[2] = -1;                                                 // (4,3) is not the parent: skipped, same answer
    CHECK(safety::split_trapped(m, tiles, 2, NOW28, ROOM28, POL28));
}

TEST(split_trapped_parent_blocks)
{
    // a pocket south of the child's head whose only way out is through (5,3), a parent tile:
    // (2,3) -> (2,4) -> (3,4) -> (4,4) -> (5,4) -> (5,3)
    Map m = walled();
    open_edge(m, 2, 3, mapping::S);
    open_edge(m, 2, 4, mapping::E);
    open_edge(m, 3, 4, mapping::E);
    open_edge(m, 4, 4, mapping::E);
    open_edge(m, 5, 4, mapping::N);
    CHECK(safety::split_trapped(m, body5(m), 2, NOW28, ROOM28, POL28));   // parent (4,3), (5,3), (6,3) held still
    // a 3-long body: the parent is (4,3) only, so (5,3) is free and leads on to (6,3), (7,3) and the region
    const std::vector<int> body3{m.idx(2, 3), m.idx(3, 3), m.idx(4, 3)};
    CHECK(!safety::split_trapped(m, body3, 2, NOW28, ROOM28, POL28));
}

TEST(splitting_decide_skips_a_trapped_child)
{
    // a length-5 dragon, head (6,3), no pearls (rule E passes: H = T = 0), room for a new unit
    Map m = walled();
    north_pocket(m);
    unswbc::Controller ct(5, unswbc::Team('A'), unswbc::Direction('E'), unswbc::Vision(), 10);
    ct.head.position = unswbc::Position(6, 3);
    ct.length = 5;
    selfbody::SelfBody b;
    b.tiles = body5(m);
    b.length = 5;
    const bool debug = config::DEBUG;
    config::DEBUG = true;
    std::ostringstream buf;
    std::streambuf* old = std::cout.rdbuf(buf.rdbuf());
    const int sealed = splitting::decide(ct, m, b, NOW28, POL28);
    const std::string sealed_log = buf.str();
    buf.str("");
    open_edge(m, 2, 1, mapping::N);
    open_edge(m, 2, 0, mapping::N);
    const int open = splitting::decide(ct, m, b, NOW28, POL28);
    const std::string open_log = buf.str();
    std::cout.rdbuf(old);
    config::DEBUG = debug;
    CHECK_EQ(sealed, 0);
    CHECK_EQ(sealed_log, std::string("LOG SPLIT trapped 300 2\n"));
    CHECK_EQ(open, 2);
    CHECK_EQ(open_log, std::string("LOG SPLIT rule1 300 2 5 H=0 T=0\n"));
}

// Spec 2026-10-07-queen-room-allies: split_trapped is unchanged next to an ally, for the queen too. The child's
// head (2,3) has one free side, west to (1,3), and (1,3) opens south down column 1 to the big region; an ally seen
// this round on (1,3) blocks that first step, so the child is surely trapped with NORMAL and QUEEN alike. Without
// the ally the way out is there for both.
TEST(split_trapped_unchanged_next_to_an_ally)
{
    Map m = walled();
    m.my_team = 0;
    open_edge(m, 2, 3, mapping::W);
    for (int y = 3; y <= 7; ++y) open_edge(m, 1, y, mapping::S);
    CHECK(!safety::split_trapped(m, body5(m), 2, NOW28, ROOM28, policy::NORMAL));
    CHECK(!safety::split_trapped(m, body5(m), 2, NOW28, ROOM28, policy::QUEEN));
    m.occ[static_cast<std::size_t>(m.idx(1, 3))] = static_cast<int>(mapping::pack_occ(0, 0, mapping::S, 40));
    CHECK(safety::split_trapped(m, body5(m), 2, NOW28, ROOM28, policy::NORMAL));
    CHECK(safety::split_trapped(m, body5(m), 2, NOW28, ROOM28, policy::QUEEN));
}
