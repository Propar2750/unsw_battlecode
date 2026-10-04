// Hand tests for selfbody step 4b (issue #9 regression): the neck is the tile directly behind the head's facing.
// A split child born on a portal edge has its neck across the portal, out of vision, so the window chain leaves
// it -1. Step 4b names it from a linked portal, or walls the back step (Map::self_wall) when the portal is
// unlinked. Boards: 16x16, every edge open, every tile seen this round (as test_normal_turn.cp), a fresh process
// (world_default.txt), id 5 facing N at (5, 5) so the back step is S.
#include "actions.hpp"
#include "check.hh"
#include "config.hpp"
#include "mapping.hpp"
#include "movement.hpp"
#include "normal_turn.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "safety.hpp"
#include "selfbody.hpp"
#include "world.hh"
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <set>
#include <sstream>
#include <string>
#include <vector>

namespace {
constexpr int NOW = 300;
constexpr int PID = 9;

// Loads a fresh process's globals and saves the old ones; restores them on exit.
struct FreshWorld {
    std::string saved = world::encode_world();
    FreshWorld()
    {
        std::ifstream in("bots/ourbot/tests/fixtures/world/world_default.txt");
        std::string fresh;
        std::getline(in, fresh);
        CHECK(!fresh.empty());
        world::load_world(Val::parse(fresh));
    }
    ~FreshWorld()
    {
        world::load_world(Val::parse(saved));
        actions::take();
        safety::clear_cache();
        pathfinding::clear_cache();
    }
};
mapping::Map board()
{
    safety::clear_cache();
    pathfinding::clear_cache();
    actions::take();
    mapping::Map m(16, 16);
    m.my_id = 5;
    m.my_team = 0;
    m.last_seen.assign(static_cast<std::size_t>(m.n), NOW);
    m.next_spawn.assign(static_cast<std::size_t>(m.n), -1);
    for (int i = 0; i < m.n; ++i)
        for (int d = 0; d < 4; ++d) m.set_edge(i, d, 1, -1);
    return m;
}
unswbc::Controller child(int length)
{
    unswbc::Controller ct(5, unswbc::Team('A'), unswbc::Direction('N'), unswbc::Vision(), 10);
    ct.head.position = unswbc::Position(5, 5);
    ct.length = length;
    return ct;
}
// What Map::update leaves for our own parts: the head faces ct.get_dir() (N = 0).
void see_head(mapping::Map& m, int head) { m.self_view.set(head, mapping::N); }
template <class F> std::string captured(F f)
{
    std::ostringstream buf;
    std::streambuf* old = std::cout.rdbuf(buf.rdbuf());
    f();
    std::cout.rdbuf(old);
    return buf.str();
}
}  // namespace

// (a) Neck across a LINKED portal: the exit tile is named as the neck (own body everywhere downstream), and the
// planner doesn't step back through the portal although a pearl lies one step past the neck that way (without
// step 4b this turn sends MOVE S).
TEST(neck_across_a_linked_portal_is_named_and_not_stepped_into)
{
    FreshWorld fw;
    mapping::Map m = board();
    const int head = m.idx(5, 5);
    m.set_edge(head, mapping::S, 3, PID);
    m.set_edge(m.idx(12, 12), mapping::N, 3, PID);         // the other end: linked
    const int neck = m.nbr[static_cast<std::size_t>(head * 4 + mapping::S)];
    CHECK(neck >= 0 && neck != m.idx(5, 6));                // across the portal, not the geometric neighbour
    m.last_seen[static_cast<std::size_t>(neck)] = NOW - 1;  // out of the 7x7 window
    for (int d = 0; d < 4; ++d) {                           // pearls all round the neck: one step past it
        const int t = m.nbr[static_cast<std::size_t>(neck * 4 + d)];
        if (t >= 0 && t != head) { m.pearl[static_cast<std::size_t>(t)] = 1; m.pearl_tiles.insert(t); }
    }
    see_head(m, head);
    unswbc::Controller ct = child(2);
    selfbody::SelfBody body;
    body.update(ct, m);
    CHECK((body.tiles == std::vector<int>{neck, head}));
    CHECK(m.is_self(neck));
    CHECK_EQ(m.self_wall, -1);
    CHECK_EQ(movement::why_not(m, head, mapping::S, NOW, policy::NORMAL), std::string("self"));
    const std::string out = captured([&] { normal_turn::execute_turn(ct, m, body, NOW); });
    CHECK(out.find("MOVE") != std::string::npos);
    CHECK(out.find("MOVE S") == std::string::npos);
}

// (b) Neck across an UNLINKED portal: no tile to name, so the back step is a wall this turn. It is refused by
// why_not / can_move, sprint_steps and the explorer (an unknown portal one step away is its nearest candidate:
// without step 4b this turn sends MOVE S), and also when it is the only open step (without 4b: MOVE S).
// A pearl can't be known to lie through an unlinked portal; a pearl geometrically south (5, 7) is reached
// around the edge (MOVE E) with or without step 4b, so it isn't used here.
TEST(neck_across_an_unlinked_portal_walls_the_back_step)
{
    FreshWorld fw;
    mapping::Map m = board();
    const int head = m.idx(5, 5);
    const int back = head * 4 + mapping::S;
    m.set_edge(head, mapping::S, 3, PID);                   // one endpoint only: nbr -2
    CHECK_EQ(m.nbr[static_cast<std::size_t>(back)], -2);
    for (int y = 0; y < 16; ++y)                            // fog beyond the window: the explorer has work
        for (int x = 0; x < 16; ++x)
            if (std::abs(x - 5) > 3 || std::abs(y - 5) > 3) m.last_seen[static_cast<std::size_t>(m.idx(x, y))] = -1;
    see_head(m, head);
    unswbc::Controller ct = child(2);
    selfbody::SelfBody body;
    body.update(ct, m);
    CHECK((body.tiles == std::vector<int>{-1, head}));
    CHECK_EQ(m.self_wall, back);
    CHECK_EQ(movement::why_not(m, head, mapping::S, NOW, policy::NORMAL), std::string("self"));
    CHECK(movement::can_move(m, head, mapping::N, NOW, policy::NORMAL));     // only the back step is walled
    CHECK(movement::sprint_steps(m, body.tiles, head, {mapping::S}, NOW, {}, false, policy::NORMAL).empty());
    std::string out = captured([&] { normal_turn::execute_turn(ct, m, body, NOW); });
    CHECK(out.find("MOVE") != std::string::npos);
    CHECK(out.find("MOVE S") == std::string::npos);

    // Only the back step is open (kelp N, E, W): the child sends no move rather than enter its neck.
    for (int d : {mapping::N, mapping::E, mapping::W}) m.set_edge(head, d, 2, -1);
    actions::take();
    safety::clear_cache();
    pathfinding::clear_cache();
    out = captured([&] { normal_turn::execute_turn(ct, m, body, NOW); });
    CHECK(out.find("MOVE") == std::string::npos);
}

// (b2) The wall lasts one turn: once the portal is linked, the next update names the neck instead; with the
// neck known (from history) or length 1 there is nothing to do.
TEST(neck_wall_is_per_turn_and_needs_an_unknown_neck)
{
    FreshWorld fw;
    mapping::Map m = board();
    const int head = m.idx(5, 5);
    m.set_edge(head, mapping::S, 3, PID);
    see_head(m, head);
    unswbc::Controller ct = child(2);
    selfbody::SelfBody body;
    body.update(ct, m);
    CHECK_EQ(m.self_wall, head * 4 + mapping::S);
    m.set_edge(m.idx(12, 12), mapping::N, 3, PID);         // linked later (e.g. a portal probe or an ally's map)
    const int neck = m.nbr[static_cast<std::size_t>(head * 4 + mapping::S)];
    m.last_seen[static_cast<std::size_t>(neck)] = NOW - 1;
    body.update(ct, m);                                     // no prediction (predict not called): starts fresh
    CHECK((body.tiles == std::vector<int>{neck, head}));
    CHECK_EQ(m.self_wall, -1);

    mapping::Map u = board();                               // unlinked again, but length 1: no neck
    u.set_edge(head, mapping::S, 3, PID);
    see_head(u, head);
    unswbc::Controller one = child(1);
    selfbody::SelfBody solo;
    solo.update(one, u);
    CHECK((solo.tiles == std::vector<int>{head}));
    CHECK_EQ(u.self_wall, -1);
    CHECK(movement::can_move(u, head, mapping::S, NOW, policy::NORMAL));
}

// (c) An adjacent neck in view is chained by step 4 as before; step 4b leaves it, and leaves an unknown neck
// whose back tile is in view without our part on it (the window says it isn't us).
TEST(neck_adjacent_in_view_is_unchanged)
{
    FreshWorld fw;
    mapping::Map m = board();
    const int head = m.idx(5, 5), below = m.idx(5, 6);
    see_head(m, head);
    m.self_view.set(below, mapping::N);                     // our neck, facing the head
    m.pearl[static_cast<std::size_t>(m.idx(7, 5))] = 1;
    m.pearl_tiles.insert(m.idx(7, 5));
    unswbc::Controller ct = child(2);
    selfbody::SelfBody body;
    body.update(ct, m);
    CHECK((body.tiles == std::vector<int>{below, head}));
    CHECK_EQ(m.self_wall, -1);
    CHECK_EQ(movement::why_not(m, head, mapping::S, NOW, policy::NORMAL), std::string("self"));
    const std::string out = captured([&] { normal_turn::execute_turn(ct, m, body, NOW); });
    CHECK_EQ(out, std::string("MOVE E\n"));                 // to the pearl, as before step 4b

    mapping::Map v = board();                               // back tile in view, not ours: stays unknown
    see_head(v, head);
    selfbody::SelfBody blind;
    blind.update(ct, v);
    CHECK((blind.tiles == std::vector<int>{-1, head}));
    CHECK_EQ(v.self_wall, -1);
}
