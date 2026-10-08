// Hand tests for mapping (Task 13) where the golden cases are thin: the pytest cases all come from FakeCt,
// whose head part always faces the controller's heading, and no case has a third portal endpoint.
#include "check.hh"
#include "helper.hpp"
#include "mapping.hpp"
#include <optional>
#include <stdexcept>
#include <string>
#include <vector>

using mapping::Map;

namespace {
// The 49 window tiles round (hx, hy), row-major from the top left, wrapped (the engine's order).
// parts: (x, y, id, team, facing, is_head).
struct P { int x, y, id; char team, facing; bool head; };
unswbc::Controller window_ct(int w, int h, int hx, int hy, int my_id, char dir, const std::vector<P>& parts,
                             int pearl_time = 5)
{
    std::vector<unswbc::Tile> tiles;
    for (int r = 0; r < 7; ++r)
        for (int c = 0; c < 7; ++c) {
            const unswbc::Position pos(py_mod(hx - 3 + c, w), py_mod(hy - 3 + r, h));
            std::optional<unswbc::DragonPart> part;
            for (const P& p : parts)
                if (p.x == pos.x && p.y == pos.y) part.emplace(pos, p.id, unswbc::Team(p.team), unswbc::Direction(p.facing), p.head);
            tiles.emplace_back(pos, part, pearl_time, false);
        }
    unswbc::Controller ct(my_id, unswbc::Team('A'), unswbc::Direction(dir), unswbc::Vision(std::move(tiles)), 10);
    ct.head.position = unswbc::Position(hx, hy);
    return ct;
}
}  // namespace

// mapping.py:603, DECISIONS.md #7: our head's facing is the controller's (the DIR line), not the part's.
// Body segments keep their own facing.
TEST(mapping_update_own_head_facing_is_the_controllers_dir) {
    Map m(7, 7);
    auto ct = window_ct(7, 7, 0, 0, 5, 'N', {{0, 0, 5, 'A', 'E', true}, {0, 1, 5, 'A', 'S', false}});
    m.update(ct, 3);
    CHECK_EQ(m.self_view.size(), static_cast<std::size_t>(2));
    CHECK_EQ(m.self_view.get(m.idx(0, 0)), mapping::N);
    CHECK_EQ(m.self_view.get(m.idx(0, 1)), mapping::S);
    CHECK_EQ(m.occ[0], 0);
}

// Head at (0,0) and (w-1,h-1): the window wraps (negative %), and enemy_view / ally_heads follow window order.
TEST(mapping_update_window_wraps_in_row_major_order) {
    for (const int w : {7, 64}) {
        for (const bool corner : {false, true}) {
            const int hx = corner ? w - 1 : 0, hy = corner ? w - 1 : 0;
            const int ax = py_mod(hx + 2, w), ay = py_mod(hy - 3, w);    // window (5, 0): i = 5
            const int bx = py_mod(hx - 2, w), by = py_mod(hy + 3, w);    // window (1, 6): i = 43
            const int cx = py_mod(hx - 1, w), cy = py_mod(hy - 1, w);    // window (2, 2): i = 16
            Map m(w, w);
            auto ct = window_ct(w, w, hx, hy, 5, 'N',
                                {{hx, hy, 5, 'A', 'N', true}, {bx, by, 9, 'B', 'W', true}, {ax, ay, 8, 'B', 'E', false},
                                 {cx, cy, 3, 'A', 'S', true}});
            m.update(ct, 1);
            CHECK(m.enemy_view == (std::vector<int>{m.idx(ax, ay), m.idx(bx, by)}));
            CHECK(m.ally_heads == (std::vector<int>{m.idx(cx, cy)}));
            CHECK_EQ(m.occ[static_cast<std::size_t>(m.idx(bx, by))], static_cast<int>(mapping::pack_occ(1, 1, 3, 9)));
            int seen = 0;
            for (int i = 0; i < m.n; ++i) seen += m.last_seen[static_cast<std::size_t>(i)] == 1;
            CHECK_EQ(seen, 49);
            CHECK_EQ(m.last_seen[static_cast<std::size_t>(m.idx(py_mod(hx - 3, w), py_mod(hy - 3, w)))], 1);
            CHECK_EQ(m.last_seen[static_cast<std::size_t>(m.idx(py_mod(hx + 3, w), py_mod(hy + 3, w)))], 1);
        }
    }
}

// mapping.py:593: round 0 + pearl_time 0 writes next_spawn 0, the "unknown" value (copied).
TEST(mapping_update_next_spawn_zero_doubles_as_unknown) {
    Map m(8, 8);
    auto ct = window_ct(8, 8, 4, 4, 5, 'N', {{4, 4, 5, 'A', 'N', true}}, 0);
    m.update(ct, 0);
    CHECK_EQ(m.next_spawn[static_cast<std::size_t>(m.idx(4, 4))], 0);
    CHECK_EQ(m.spawns[static_cast<std::size_t>(m.idx(4, 4))], 1);
    CHECK(m.pearl_tiles.count(m.idx(4, 4)) == 1);
    CHECK(!m.probable_pearl(m.idx(4, 4), 5));
}

// mapping.py:385-394: a third endpoint is appended and [0], [1] are linked again; its own slots stay as they were.
// d_opp comes from endpoint [0] for both (an N edge paired with a W edge gets B's S slot).
TEST(mapping_portal_third_endpoint_relinks_the_first_two) {
    Map m(8, 8);
    m.set_edge(m.idx(1, 1), mapping::N, 3, 1);                    // canon 36
    CHECK_EQ(m.nbr[36], -2);
    CHECK_EQ(m.nbr[6], -2);
    m.set_edge(m.idx(4, 4), mapping::W, 3, 1);                    // canon 147, linked with 36
    CHECK_EQ(m.nbr[36], 35);
    CHECK_EQ(m.nbr[6], 36);
    CHECK_EQ(m.nbr[147], 1);
    CHECK_EQ(m.nbr[142], 9);
    m.set_edge(m.idx(6, 6), mapping::N, 3, 1);                    // canon 216: third endpoint
    CHECK(m._portals.get(1) == (std::vector<int>{36, 147, 216}));
    CHECK_EQ(m.nbr[216], m.idx(6, 5));                            // geometric, not -2, not linked
    CHECK_EQ(m.nbr[36], 35);
    CHECK_EQ(m.edge[216], 3);
}

// mapping.py:209: Map with w == 0 raises (range step 0).
TEST(mapping_zero_width_raises) {
    bool threw = false;
    try { Map m(0, 5); } catch (const std::invalid_argument&) { threw = true; }
    CHECK(threw);
}

// mapping.py:204: Map with w > 0 and h == 0 raises ValueError (Python: "attempt to assign sequence of
// size 3 to extended slice of size 0").
TEST(mapping_zero_height_raises) {
    bool threw = false;
    try { Map m(3, 0); } catch (const std::invalid_argument&) { threw = true; }
    CHECK(threw);
}

// C++ only: xy_str is "x,y" of a tile idx (idx % w, idx / w in decimal), the text of the DEBUG lines. A non-square map
// tells x from y; the first and last tile, and the end of a row (not the start of the next), are the edges.
TEST(mapping_xy_str_is_x_comma_y_of_the_tile) {
    Map m(7, 5);
    CHECK_EQ(m.xy_str(0), std::string("0,0"));
    CHECK_EQ(m.xy_str(m.idx(3, 2)), std::string("3,2"));
    CHECK_EQ(m.xy_str(m.idx(6, 0)), std::string("6,0"));          // the end of row 0, not "0,1"
    CHECK_EQ(m.xy_str(m.idx(0, 1)), std::string("0,1"));
    CHECK_EQ(m.xy_str(m.n - 1), std::string("6,4"));
    for (int i = 0; i < m.n; ++i) {                               // the same x, y as xy()
        const auto [x, y] = m.xy(i);
        CHECK_EQ(m.xy_str(i), std::to_string(x) + "," + std::to_string(y));
    }
}

// C++ only (spec 2026-10-09-queen-seen-portals): portal_exit_seen is true only for a linked portal edge whose exit
// tile was seen this round. Open edges, kelp, an unknown exit (-2), an exit seen last round and slots outside
// 0 <= slot < 4n are all false; it reads the exit's last_seen, never the entrance's.
TEST(mapping_portal_exit_seen_linked_and_seen_now_only) {
    const int now = 7;
    Map m(8, 8);
    m.last_seen.assign(static_cast<std::size_t>(m.n), now);
    const int a = m.idx(1, 1), b = m.idx(5, 5), c = m.idx(2, 6);
    m.set_edge(a, mapping::W, 1, -1);                             // open
    CHECK(!m.portal_exit_seen(a * 4 + mapping::W, now));
    m.set_edge(a, mapping::S, 2, -1);                             // kelp
    CHECK(!m.portal_exit_seen(a * 4 + mapping::S, now));
    m.set_edge(c, mapping::W, 3, 4);                              // unlinked: exit unknown
    CHECK_EQ(m.nbr[static_cast<std::size_t>(c * 4 + mapping::W)], -2);
    CHECK(!m.portal_exit_seen(c * 4 + mapping::W, now));
    m.set_edge(a, mapping::E, 3, 1);
    m.set_edge(b, mapping::E, 3, 1);                              // linked with a's east edge
    const int sa = a * 4 + mapping::E, sb = b * 4 + mapping::E;
    const int exit_a = m.nbr[static_cast<std::size_t>(sa)], exit_b = m.nbr[static_cast<std::size_t>(sb)];
    CHECK_EQ(exit_a, m.idx(6, 5));                                // east from a lands east of b ...
    CHECK_EQ(exit_b, m.idx(2, 1));                                // ... and east from b east of a
    CHECK(m.portal_exit_seen(sa, now) && m.portal_exit_seen(sb, now));
    m.last_seen[static_cast<std::size_t>(exit_a)] = now - 1;      // a's exit seen last round
    CHECK(!m.portal_exit_seen(sa, now));
    CHECK(m.portal_exit_seen(sb, now));                           // b's exit is another tile
    m.last_seen[static_cast<std::size_t>(b)] = -1;                // the entrance's own last_seen is not read
    CHECK(m.portal_exit_seen(sb, now));
    CHECK(!m.portal_exit_seen(-1, now));
    CHECK(!m.portal_exit_seen(4 * m.n, now));
    CHECK(!Map().portal_exit_seen(0, now));                       // the empty Map: no slot is in range
}
