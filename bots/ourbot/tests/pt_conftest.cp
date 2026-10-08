// Port of the v22 tests/test_conftest.py (4 tests), then self-tests of the scaffolding (pt_fake.hh,
// pt_trapboard.hh) that have no Python counterpart (prefix pt_fake__).
#include "check.hh"
#include "mapping.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include <fstream>
#include <regex>
#include <set>
#include <string>

using namespace pt;

PT_TEST(conftest__test_dir_between_wraps)
{
    CHECK(dir_between({0, 0}, {0, 9}, 10, 10) == 0);   // north wraps to bottom row
    CHECK(dir_between({9, 3}, {0, 3}, 10, 10) == 1);   // east wraps
    CHECK(dir_between({5, 5}, {7, 5}, 10, 10) == std::nullopt);
}

PT_TEST(conftest__test_window_is_49_tiles_centred_on_head)
{
    FakeCt ct(10, 10, {5, 5});
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    const auto& tiles = ct.get_tiles();
    CHECK_EQ(tiles.size(), 49u);
    const unswbc::Position centre = tiles[24].get_position();
    CHECK_EQ(XY(centre.x, centre.y), XY(5, 5));
    CHECK(tiles[24].get_dragon() != nullptr && tiles[24].get_dragon()->is_head());
    CHECK_EQ(ct.heading, D::NORTH);   // derived: segment 1 is south of head
}

PT_TEST(conftest__test_map_update_reads_edges_from_either_side)
{
    FakeCt ct(10, 10, {5, 5});
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    ct.kelp.insert({5, 4, 2});   // south side of (5,4) == north side of (5,5)
    mapping::Map m(10, 10);
    m.update(ct, 1);
    CHECK_EQ(m.nbr[static_cast<std::size_t>(m.idx(5, 5) * 4 + 0)], -1);
    CHECK_EQ(m.nbr[static_cast<std::size_t>(m.idx(5, 4) * 4 + 2)], -1);
}

PT_TEST(conftest__test_place_other_dragon_facings)
{
    FakeCt ct(10, 10, {5, 5});
    ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    ct.place({{2, 2}, {3, 2}, {3, 3}}, 4, Team::B);
    CHECK_EQ(ct.parts.at({3, 2}).facing, D::WEST);   // body faces the head at (2,2)
    CHECK_EQ(ct.parts.at({3, 3}).facing, D::NORTH);
    CHECK(ct.parts.at({2, 2}).is_head);
}

// ---- scaffolding self-tests (no Python counterpart) ----

namespace {
struct Setup {
    FakeCt ct;
    mapping::Map m;
};
Setup setup_after_a_move()
{
    Setup s{FakeCt(10, 10, {5, 5}), mapping::Map(10, 10)};
    s.ct.set_body({{5, 5}, {5, 6}, {5, 7}});
    s.m.update(s.ct, 1);
    actions::move(s.ct, D::NORTH);   // printed before the move out of this function
    return s;
}
}  // namespace

// A setup helper can return its FakeCt (moved) in a struct; the routing follows the move.
PT_TEST(pt_fake__setup_struct_keeps_routing)
{
    auto [ct, m] = setup_after_a_move();
    actions::move(ct, D::WEST);
    CHECK_EQ(ct.sent, (Strs{"MOVE N", "MOVE W"}));
    CHECK_EQ(m.my_id, 0);
    std::erase_if(ct.parts, [](const auto& kv) { return kv.second.id == 0; });
    CHECK(ct.parts.empty());
}

// Printed commands land in the FakeCt last converted to a Controller: logs without "LOG ", the rest in sent.
PT_TEST(pt_fake__output_routes_to_the_last_used_fake_ct)
{
    FakeCt a(10, 10, {5, 5}), b(10, 10, {2, 2});
    a.set_body({{5, 5}, {5, 6}, {5, 7}});
    b.set_body({{2, 2}, {2, 3}, {2, 4}});
    unswbc::Controller& ca = a;
    ca.make_move(D::EAST);
    ca.output_log("hello", 3);
    ca.output_log();
    actions::moves(b, {D::NORTH, D::NORTH});
    actions::split(b, 2);
    b.ctl().send_sonar(D::WEST, 7u);
    CHECK_EQ(a.sent, (Strs{"MOVE E"}));
    CHECK_EQ(a.logs, (Strs{"hello 3", ""}));
    CHECK_EQ(b.sent, (Strs{"MOVE NN", "SPLIT 2", "SONAR W 7"}));
    if (b.sent.size() == 3u) {
        CHECK_EQ(std::stoull(split(b.sent[2]).at(2)), 7ull);
        CHECK(startswith(b.sent[2], "SONAR"));
    }
    CHECK(actions::take() == split_action(2));
    CHECK(actions::take() == std::nullopt);
    // capture() takes everything printed inside it, FakeCt output included
    const std::string out = capture([&] { a.ctl().make_move(D::SOUTH); });
    CHECK_EQ(out, std::string("MOVE S\n"));
    CHECK_EQ(a.sent.size(), 1u);
}

// The Controller is rebuilt from the fields at each conversion: the next "turn" sees the edits.
PT_TEST(pt_fake__controller_follows_the_fields)
{
    FakeCt ct(10, 10, {5, 5}, 3, 7, Team::B);
    ct.set_body({{5, 5}, {6, 5}, {7, 5}});
    ct.pearls.insert({5, 4});
    ct.portals[{5, 5, 3}] = 2;
    ct.sonar_in = {11, 12};
    ct.echoes = unswbc::SonarEchoes{.kelp = 1};
    unswbc::Controller& c = ct;
    CHECK_EQ(c.get_id(), 7);
    CHECK_EQ(c.get_team(), Team::B);
    CHECK_EQ(c.get_dir(), D::WEST);
    CHECK_EQ(c.get_length(), 3);
    CHECK(c.get_tile(unswbc::Position(5, 4))->has_pearl());
    CHECK_EQ(c.get_tile(unswbc::Position(4, 5))->get_edge(D::EAST).get_portal_id(), 2);   // the other side
    CHECK_EQ(c.get_sonar_messages(), (std::vector<std::uint64_t>{11, 12}));
    CHECK_EQ(c.get_sonar_echoes().kelp, 1);
    CHECK(c.can_split(2) == false);   // length 3 - 2 < 2
    ct.set_body({{5, 4}, {5, 5}, {6, 5}, {7, 5}});
    ct.unit_count = ct.unit_limit;
    unswbc::Controller& c2 = ct;
    CHECK_EQ(c2.get_position(), unswbc::Position(5, 4));
    CHECK_EQ(c2.get_length(), 4);
    CHECK(!c2.can_split(2));   // team full
    bool threw = false;
    try {
        ct.place({{1, 1}, {3, 1}}, 9, Team::B);
    } catch (const std::invalid_argument&) {
        threw = true;
    }
    CHECK(threw);
}

// reset() puts back what tests change: hp values, DEBUG, the shared tables, the per-turn caches.
PT_TEST(pt_fake__reset_restores_globals)
{
    {
        HpGuard g;
        hp::EXPLORE = !hp::EXPLORE;
        config::DEBUG = true;
    }
    CHECK_EQ(hp::EXPLORE, hp_defaults.EXPLORE);
    CHECK_EQ(config::DEBUG, false);
    hp::ROUTE_CANDIDATES = 99;
    config::DEBUG = true;
    enemy_length::enemies.table.set(3, {1, true, 4});
    intel::claimed.set(5, 9);
    pearls::veto.set(6, 9);
    pearls::ally_rejected.set(6, 9);
    intel::board.claims = {4};
    normal_turn::pocket_left = 2;
    portalprobe::probe.next_dir = 1;
    CHECK_EQ(items(intel::claimed), (std::vector<std::pair<int, int>>{{5, 9}}));
    reset();
    CHECK_EQ(hp::ROUTE_CANDIDATES, 7);
    CHECK_EQ(config::DEBUG, false);
    CHECK_EQ(enemy_length::enemies.table.size(), 0u);
    CHECK_EQ(intel::claimed.size(), 0u);
    CHECK_EQ(pearls::veto.size(), 0u);
    CHECK_EQ(pearls::ally_rejected.size(), 0u);
    CHECK(intel::board.claims.empty());
    CHECK_EQ(normal_turn::pocket_left, 0);
    CHECK_EQ(portalprobe::probe.next_dir, -1);
}

// PT_HP_FIELDS names every hp:: variable in hyperparameters.hpp (another session may add one).
PT_TEST(pt_fake__hp_list_matches_hyperparameters)
{
    std::ifstream f("bots/ourbot/hyperparameters.hpp");
    CHECK(f.good());
    std::set<std::string> in_header, in_list;
    const std::regex decl(R"(^inline\s+\w+\s+([A-Z_0-9]+)\s*=)");
    for (std::string line; std::getline(f, line);)
        if (std::smatch mt; std::regex_search(line, mt, decl)) in_header.insert(mt[1]);
#define PT_HP_NAME(T, NAME) in_list.insert(#NAME);
    PT_HP_FIELDS(PT_HP_NAME)
#undef PT_HP_NAME
    CHECK_EQ(in_header, in_list);
}

// trapboard: carve opens the region to itself, kelp around it; tiles() maps None to -1.
PT_TEST(pt_fake__trapboard_builders)
{
    mapping::Map m = carve(blank(), {{5, 5}, {5, 4}}, {{5, 4, N}});
    CHECK_EQ(m.edge[static_cast<std::size_t>(m.idx(5, 5) * 4 + N)], 1);
    CHECK_EQ(m.edge[static_cast<std::size_t>(m.idx(5, 5) * 4 + E)], 2);
    CHECK_EQ(m.edge[static_cast<std::size_t>(m.idx(5, 4) * 4 + N)], 0);   // unseen
    CHECK_EQ(tiles(m, {{1, 0}, std::nullopt}), (std::vector<int>{1, -1}));
    const std::vector<std::pair<int, int>> xys{{0, 1}, {0, 2}};
    stamp_self(m, tiles(m, xys));
    CHECK_EQ(m.self_seq[static_cast<std::size_t>(m.idx(0, 2))], 1);
    CHECK_EQ(m.my_length, 2);
    CHECK_EQ(put_pearl(m, 3, 3), m.idx(3, 3));
    CHECK(m.pearl_tiles.count(m.idx(3, 3)) == 1);
    mapping::Map s = see_all(blank(10, 10, 7));
    CHECK_EQ(s.last_seen[0], 7);
    CHECK_EQ(s.edge[0], 1);
}
