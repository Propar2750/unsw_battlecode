// Port of v22 tests/test_fallback.py (21 tests; 20 ported, 1 not ported: see NOT_PORTED).
#include "check.hh"
#include "fallback.hpp"
#include "hyperparameters.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "safety.hpp"
using namespace pt;

namespace {
using Ints = std::vector<int>;
const policy::Policy& NORMAL = policy::NORMAL;

Ints body_at(mapping::Map& m, const std::vector<XY>& xys_tail_first)
{
    Ints b = tiles(m, xys_tail_first);
    stamp_self(m, b);
    return b;
}

int fb(const mapping::Map& m, const Ints& body, int head, int heading, const policy::Policy& pol,
       bool avoid_heads = true)
{
    return fallback::fallback_dir(m, body, head, 1, heading, avoid_heads, pol);
}

const std::vector<XY> POCKET = {{6, 1}, {6, 2}, {6, 3}};          // 1-wide dead end, mouth at (6, 4)
const std::vector<XY> UP_TO_POCKET = {{6, 8}, {6, 7}, {6, 6}};    // head (6, 6) facing north
const std::vector<XY> MOUTH = {{6, 6}, {6, 5}, {6, 4}};           // head at the pocket mouth, facing north

mapping::Map& kelp_pocket(mapping::Map& m)
{
    for (auto [x, y] : POCKET) {
        m.set_edge(m.idx(x, y), E, 2, -1);
        m.set_edge(m.idx(x, y), W, 2, -1);
    }
    m.set_edge(m.idx(6, 1), N, 2, -1);
    return m;
}

void set_occ(mapping::Map& m, int i, int team, int is_head, int did)
{
    m.occ[static_cast<std::size_t>(i)] = static_cast<int>(mapping::pack_occ(team, is_head, 0, did));
}

// 1-wide corridor on y=1 of a 30 x 5 board, head (10, 1) facing north into kelp, body from the south.
// `west` tiles run west of the head, `east` tiles east. unseen_end 'W' or 'E' leaves that far end's outward
// edge unseen. Returns (m, body, head).
struct Junction {
    mapping::Map m;
    Ints body;
    int h;
};
Junction junction(int west, int east, char unseen_end = 0)
{
    mapping::Map m = blank(30, 5);
    std::vector<XY> xy;
    for (int x = 10 - west; x < 11 + east; ++x) xy.push_back({x, 1});
    xy.push_back({10, 2});
    xy.push_back({10, 3});
    std::vector<std::tuple<int, int, int>> unseen;
    if (unseen_end == 'W') unseen = {{10 - west, 1, W}};
    else if (unseen_end == 'E') unseen = {{10 + east, 1, E}};
    carve(m, xy, unseen);
    Ints body = body_at(m, {{10, 3}, {10, 2}, {10, 1}});
    const int h = m.idx(10, 1);
    return {std::move(m), std::move(body), h};
}

const std::vector<XY> LONG_BODY = {{6, 11}, {6, 10}, {6, 9}, {6, 8}, {6, 7}, {6, 6}, {6, 5}};   // 7 long, tail first, head (6, 5) facing north

struct Long {
    mapping::Map m;
    Ints body;
    int h;
};
Long long_open(const std::vector<XY>& body = LONG_BODY)
{
    mapping::Map m = see_all(blank(20, 20));
    m.my_team = 0;
    Ints b = body_at(m, body);
    const int h = m.idx(body.back().first, body.back().second);
    return {std::move(m), std::move(b), h};
}

// An enemy segment on (x, y) seen in round `now`, listed in m.enemy_view as Map.update would, and its
// dragon's known minimum length (enemy_length.enemies) set to `length`.
void enemy_head(mapping::Map& m, int x, int y, int is_head = 1, int now = 1, int length = 3, int did = 9)
{
    const int i = m.idx(x, y);
    set_occ(m, i, 1, is_head, did);
    m.last_seen[static_cast<std::size_t>(i)] = now;
    m.enemy_view.push_back(i);
    enemy_length::enemies.table.set(did, {now, false, length});
}

// 20 x 20, head (5, 5) facing north, 7 long, body straight south. North (5, 4) is in an open area, rows 0..4,
// with an enemy head on (4, 4) next to it. East is a 2-tile dead end (6, 5), (7, 5), kelp on its north side,
// its far edge left unseen if unseen_end. West is kelp.
Long pocket_beside_head(bool unseen_end = false)
{
    mapping::Map m = blank(20, 20);
    std::vector<XY> body_xy;
    for (int i = 0; i < 7; ++i) body_xy.push_back({5, 11 - i});
    std::vector<XY> open_xy = body_xy;
    open_xy.push_back({6, 5});
    open_xy.push_back({7, 5});
    for (int x = 0; x < 12; ++x)
        for (int y = 0; y < 5; ++y) open_xy.push_back({x, y});
    std::vector<std::tuple<int, int, int>> unseen;
    if (unseen_end) unseen = {{7, 5, E}};
    carve(m, open_xy, unseen);
    m.set_edge(m.idx(6, 5), N, 2, -1);
    m.set_edge(m.idx(7, 5), N, 2, -1);
    m.my_team = 0;
    Ints body = body_at(m, body_xy);
    enemy_head(m, 4, 4);
    const int h = m.idx(5, 5);
    return {std::move(m), std::move(body), h};
}
}  // namespace

// --- fallback_dir ---

PT_TEST(fallback__test_fallback_keeps_heading_in_open_ground)
{
    auto m = see_all(blank());
    CHECK_EQ(fb(m, body_at(m, UP_TO_POCKET), m.idx(6, 6), N, NORMAL), N);
}

PT_TEST(fallback__test_fallback_turns_away_from_kelp_pocket)
{
    auto m = blank();
    see_all(m);
    kelp_pocket(m);
    const int d = fb(m, body_at(m, MOUTH), m.idx(6, 4), N, NORMAL);
    CHECK(d == E || d == W);
}

PT_TEST(fallback__test_fallback_turns_away_from_enemy_pocket)
{
    auto m = see_all(blank());
    for (auto [x, y] : std::vector<XY>{{5, 1}, {5, 2}, {5, 3}, {7, 1}, {7, 2}, {7, 3}, {6, 0}})
        set_occ(m, m.idx(x, y), 1, 0, 9);
    const int d = fb(m, body_at(m, MOUTH), m.idx(6, 4), N, NORMAL);
    CHECK(d == E || d == W);
}

PT_TEST(fallback__test_fallback_no_safe_step)
{
    auto m = see_all(blank());
    const int h = m.idx(6, 6);
    for (int d = 0; d < 4; ++d) m.set_edge(h, d, 2, -1);
    CHECK_EQ(fb(m, body_at(m, UP_TO_POCKET), h, N, NORMAL), -1);
    CHECK_EQ(fb(m, {}, -1, N, NORMAL), -1);
}

PT_TEST(fallback__test_fallback_without_body_takes_first_safe)
{
    auto m = see_all(blank());
    m.set_edge(m.idx(6, 6), N, 2, -1);
    CHECK_EQ(fb(m, {}, m.idx(6, 6), N, NORMAL), E);
}

PT_TEST(fallback__test_fallback_all_unsafe_picks_most_room)
{
    auto m = blank();
    // head at (5, 5) facing north; west leads to a 2-tile pocket, east to a 4-tile pocket
    carve(m, {{3, 5}, {4, 5}, {5, 5}, {6, 5}, {7, 5}, {8, 5}, {9, 5}, {5, 6}, {5, 7}});
    auto body = body_at(m, {{5, 7}, {5, 6}, {5, 5}});
    CHECK_EQ(fb(m, body, m.idx(5, 5), N, NORMAL), E);
}

PT_TEST(fallback__test_fallback_nothing_passes_picks_roomiest_under_room_tiles)
{
    hp::ROOM_TILES = 100;   // #41: the room goal is the level's hp knob now (was NORMAL._replace room_tiles)
    // 1-wide corridor y=1, x=0..130, head (90, 1) facing north into kelp, body from the south.
    // West: 90 tiles, east: 40; both dead ends under ROOM_TILES, so both fail.
    auto m = blank(150, 5);
    std::vector<XY> xy;
    for (int x = 0; x < 131; ++x) xy.push_back({x, 1});
    xy.push_back({90, 2});
    xy.push_back({90, 3});
    carve(m, xy);
    auto body = body_at(m, {{90, 3}, {90, 2}, {90, 1}});
    const int h = m.idx(90, 1);
    safety::clear_cache();
    for (int d : {E, W}) {
        auto [code, room] = safety::_safety(m, body, {m.nbr[static_cast<std::size_t>(h * 4 + d)]}, 1, false,
                                            checks::Room::R1, NORMAL);
        CHECK_EQ(code, safety::DEAD_END);
        CHECK(room < hp::ROOM_TILES);
    }
    CHECK_EQ(fb(m, body, h, N, NORMAL), W);   // heading order would try E first
}

// --- fallback_dir: ROOM, then UNCERTAIN_DEAD_END, then most tiles ---

PT_TEST(fallback__test_fallback_prefers_unknown_over_bigger_certain_trap)
{
    hp::ROOM_TILES = 100;   // #41: was NORMAL._replace room_tiles
    auto j = junction(8, 10, 'W');   // east first in order, more tiles
    safety::clear_cache();
    CHECK_EQ(fb(j.m, j.body, j.h, N, NORMAL), W);
}

PT_TEST(fallback__test_fallback_takes_later_room_over_earlier_unknown)
{
    hp::ROOM_TILES = 9;              // #41: was NORMAL._replace room_tiles
    hp::ROOM_LENGTH_MARGIN = 0;      // room-40: else the 3-long body needs max(9, 13) = 13 tiles and west fails
    auto j = junction(10, 8, 'E');   // east: 7 tiles then fog; west: 9
    safety::clear_cache();
    CHECK_EQ(fb(j.m, j.body, j.h, N, NORMAL), W);
}

// --- fallback_dir: enemy heads (safety.enemy_check) ---
// #26: body_at stamps our turn-start length (7 here, 3 for the short snake); a head flags a step only if shorter

PT_TEST(fallback__test_clear_direction_beats_one_next_to_an_enemy_head)
{
    // #26: our turn-start length 7 > enemy 3
    auto l = long_open();
    enemy_head(l.m, 5, 4);   // next to N's (6, 4) and W's (5, 5); sees 4 of us
    CHECK_EQ(fb(l.m, l.body, l.h, N, NORMAL), E);
    CHECK_EQ(fb(l.m, l.body, l.h, N, NORMAL, false), N);
}

PT_TEST(fallback__test_every_legal_direction_next_to_an_enemy_head_splits)
{
    // #26: our turn-start length 7 > enemies 3
    auto l = long_open();
    enemy_head(l.m, 5, 4);
    enemy_head(l.m, 7, 4, 1, 1, 3, 8);   // N, E and W all next to a head; S is the neck
    CHECK_EQ(fb(l.m, l.body, l.h, N, NORMAL), fallback::SPLIT);
    CHECK_EQ(fb(l.m, l.body, l.h, N, NORMAL, false), N);
}

PT_TEST(fallback__test_enemy_heads_not_shorter_than_us_are_ignored)
{
    // #26: our turn-start length 7 counts, not the 4 of us each head sees (v22 ignored heads of 4 here)
    {
        auto l = long_open();
        enemy_head(l.m, 5, 4, 1, 1, 7);   // a tie with us
        enemy_head(l.m, 7, 4, 1, 1, 7, 8);
        CHECK_EQ(fb(l.m, l.body, l.h, N, NORMAL), N);
    }
    fresh_board();
    {
        auto l = long_open();
        enemy_head(l.m, 5, 4, 1, 1, 4);   // each sees 4 of us after any step, but 7 > 4
        enemy_head(l.m, 7, 4, 1, 1, 4, 8);
        CHECK_EQ(fb(l.m, l.body, l.h, N, NORMAL), fallback::SPLIT);
    }
}

PT_TEST(fallback__test_short_snake_is_checked_too)
{
    // #26: our turn-start length 3 > enemies 2
    auto l = long_open(std::vector<XY>(LONG_BODY.begin() + 4, LONG_BODY.end()));   // 3 long: no length gate
    enemy_head(l.m, 5, 4, 1, 1, 2);
    enemy_head(l.m, 7, 4, 1, 1, 2, 8);
    CHECK_EQ(fb(l.m, l.body, l.h, N, NORMAL), fallback::SPLIT);
}

PT_TEST(fallback__test_enemy_body_or_old_sighting_is_not_a_head_threat)
{
    auto l = long_open();
    enemy_head(l.m, 5, 4, 0);
    enemy_head(l.m, 7, 4, 1, 0, 3, 8);
    CHECK_EQ(fb(l.m, l.body, l.h, N, NORMAL), N);
}

PT_TEST(fallback__test_clear_directions_all_certain_traps_split)
{
    // #26: our turn-start length 7 > enemy 3
    auto p = pocket_beside_head();
    safety::clear_cache();
    CHECK_EQ(safety::safe_check(p.m, p.body, {p.m.idx(6, 5)}, 1, false, checks::Room::R1, NORMAL), safety::DEAD_END);
    CHECK_EQ(fb(p.m, p.body, p.h, N, NORMAL), fallback::SPLIT);
    CHECK_EQ(fb(p.m, p.body, p.h, N, NORMAL, false), N);   // room up there
}

PT_TEST(fallback__test_clear_unknown_no_path_is_taken_over_a_split)
{
    // #26: our turn-start length 7 > enemy 3
    auto p = pocket_beside_head(true);
    safety::clear_cache();
    CHECK_EQ(fb(p.m, p.body, p.h, N, NORMAL), E);
    CHECK_EQ(fb(p.m, p.body, p.h, N, NORMAL, false), N);
}

PT_TEST(fallback__test_no_enemy_head_near_keeps_todays_roomiest_trap)
{
    // like test_fallback_all_unsafe_picks_most_room, 7 long, an enemy head far away
    auto m = blank(20, 20);
    std::vector<XY> body_xy;
    for (int i = 0; i < 7; ++i) body_xy.push_back({10, 7 - i});   // head (10, 1) facing north into kelp
    std::vector<XY> open_xy = body_xy;
    for (int x = 5; x < 14; ++x) open_xy.push_back({x, 1});   // west: 5 tiles, east: 3
    carve(m, open_xy);
    m.my_team = 0;
    auto body = body_at(m, body_xy);
    enemy_head(m, 0, 15);
    const int h = m.idx(10, 1);
    safety::clear_cache();
    CHECK_EQ(fb(m, body, h, N, NORMAL), W);
    CHECK_EQ(fb(m, body, h, N, NORMAL, false), W);
}

PT_TEST(fallback__test_unlinked_portal_is_taken_when_nothing_clear_was_checked)
{
    // #26: our turn-start length 7 > enemy 3
    auto l = long_open();
    enemy_head(l.m, 5, 4);   // N and W next to a head
    l.m.set_edge(l.h, E, 3, 7);   // E: a portal with an unknown exit
    CHECK_EQ(fb(l.m, l.body, l.h, N, NORMAL), E);
}

PT_TEST(fallback__test_unlinked_portal_beats_a_split_when_a_checked_direction_is_a_trap)
{
    // #26: our turn-start length 7 > enemy 3
    // next to an enemy head, a portal step (landing unknown, not a certain trap) beats splitting
    auto p = pocket_beside_head();
    p.m.set_edge(p.h, W, 3, 7);   // W: a portal with an unknown exit
    safety::clear_cache();
    CHECK_EQ(fb(p.m, p.body, p.h, N, NORMAL), W);
}

PT_TEST(fallback__test_enemy_heads_and_no_legal_direction_is_minus_one)
{
    auto l = long_open();
    enemy_head(l.m, 5, 4);
    for (int d : {N, E, W}) l.m.set_edge(l.h, d, 2, -1);
    CHECK_EQ(fb(l.m, l.body, l.h, N, NORMAL), -1);
    CHECK_EQ(fb(l.m, l.body, -1, N, NORMAL), -1);
}
