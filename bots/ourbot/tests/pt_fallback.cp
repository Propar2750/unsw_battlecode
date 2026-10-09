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
    // ENOPTL (spec 2026-10-09-enoptl-fallback), was W: T1. West's corridor ends in kelp, so the step is a certain trap
    // (T1 = L = 3) even though its room search reaches the 9-tile goal; east ends in fog, no trap, and its room term
    // is T3 = (3 / 3) * (1 - 7 / 9) = 0.222. The lower one wins.
    CHECK_EQ(fb(j.m, j.body, j.h, N, NORMAL), E);
}

// --- fallback_dir: enemy heads (safety.enemy_check) ---
// #26: body_at stamps our turn-start length (7 here, 3 for the short snake); a head flags a step only if shorter

PT_TEST(fallback__test_clear_direction_beats_one_next_to_an_enemy_head)
{
    // #26: our turn-start length 7 > enemy 3
    auto l = long_open();
    enemy_head(l.m, 5, 4);   // next to N's (6, 4) and W's (5, 5); sees 4 of us
    // ENOPTL, was E: T2 on every step, then the split. The head seen as 3 long (unsure) is next to N's and W's end:
    // T2 = 7 - 3 = 4 each. E's end (7, 5) is 3 sprint steps away: out of reach at 3, in reach at 4 (one more than
    // seen, weight 2/3): T2 = (7 - 4) * 2/3 = 2. The split L - 2 = 5 scores 0.1 (the 5-long child 0; the 2-long
    // parent's room search finds its trail after 17 tiles, T3 = (2 / 3) * (1 - 17 / 20)), strictly below 2: SPLIT.
    CHECK_EQ(fb(l.m, l.body, l.h, N, NORMAL), fallback::SPLIT);
    // ENOPTL, was N (no enemy filter: heading first): T2. Without the split, the lowest step: E (2 < 4).
    CHECK_EQ(fb(l.m, l.body, l.h, N, NORMAL, false), E);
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
    // ENOPTL, was SPLIT: the split rule's L - 2 >= MIN_SIZE gate (spec §2.5). A 3-long dragon has no split to score
    // (its child would be 1 long; the old SPLIT was refused by may_split and the step was asked for again). Every step
    // is next to a 2-long head: T2 = 3 - 2 = 1 each, a tie, and the room order takes N (heading, ROOM).
    CHECK_EQ(fb(l.m, l.body, l.h, N, NORMAL), N);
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
    // ENOPTL, was SPLIT: T2 on N against T1 on E and on the split's child. N is next to the 3-long head: T2 = 7 - 3 =
    // 4. E's 2-tile pocket is a certain trap: T1 = 7. The split L - 2 = 5 spawns the child at the bottom of our own
    // 1-wide column (carved along our body only): a certain trap, T1 = 5; the 2-long parent 0. 4 < 5: step N.
    CHECK_EQ(fb(p.m, p.body, p.h, N, NORMAL), N);
    CHECK_EQ(fb(p.m, p.body, p.h, N, NORMAL, false), N);   // room up there
}

PT_TEST(fallback__test_clear_unknown_no_path_is_taken_over_a_split)
{
    // #26: our turn-start length 7 > enemy 3
    auto p = pocket_beside_head(true);
    safety::clear_cache();
    CHECK_EQ(fb(p.m, p.body, p.h, N, NORMAL), E);
    // ENOPTL, was N (no enemy filter: heading, ROOM): T2 on N against T3 on E. N is next to the 3-long head: T2 = 4.
    // E's pocket ends in fog: no trap, 1 tile counted, T3 = (7 / 3) * (1 - 1 / 20) = 2.217. E is lower.
    CHECK_EQ(fb(p.m, p.body, p.h, N, NORMAL, false), E);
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
    // ENOPTL: both steps are certain traps (T1 = 7), a tie: the room order takes W (more tiles). The split L - 2 = 5
    // scores 7 too (the child in our own 1-wide column: T1 = 5; the 2-long parent at the junction: T1 = 2): equal is
    // not lower, so the dragon steps (a split can't be undone).
    CHECK_EQ(fb(m, body, h, N, NORMAL), W);
    CHECK_EQ(fb(m, body, h, N, NORMAL, false), W);
}

PT_TEST(fallback__test_unlinked_portal_is_taken_when_nothing_clear_was_checked)
{
    // #26: our turn-start length 7 > enemy 3
    auto l = long_open();
    enemy_head(l.m, 5, 4);   // N and W next to a head
    l.m.set_edge(l.h, E, 3, 7);   // E: a portal with an unknown exit
    // ENOPTL, was E: T3 + T6 on E against the split. N and W: T2 = 4. E through the unknown exit: T3 = L/3 = 2.333
    // (room 0) + T6 = 0.093 * 7 = 0.651 (a crossing) = 2.984. The split L - 2 = 5 scores 0.267 (the 2-long parent's
    // room search ends after 12 tiles, T3 = (2 / 3) * (1 - 12 / 20); the child 0), strictly lower: SPLIT.
    CHECK_EQ(fb(l.m, l.body, l.h, N, NORMAL), fallback::SPLIT);
    CHECK_EQ(fb(l.m, l.body, l.h, N, NORMAL, false), E);   // without the split: the lowest step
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

// --- fallback_dir, a normal dragon: ENOPTL (spec 2026-10-09-enoptl-fallback §2) ---

namespace {
// An ally head (id did) on (x, y) seen in round 1, listed in m.ally_heads as Map.update would.
void ally_head(mapping::Map& m, int x, int y, int did = 7)
{
    const int i = m.idx(x, y);
    set_occ(m, i, 0, 1, did);
    m.ally_heads.push_back(i);
}
// Kelp on three sides of (x, y), leaving `open_side` open: a 1-tile dead end.
void dead_end(mapping::Map& m, int x, int y, int open_side)
{
    for (int d = 0; d < 4; ++d)
        if (d != open_side) m.set_edge(m.idx(x, y), d, 2, -1);
}
}  // namespace

// Ties go to today's room order. Head (6, 6) facing north, 3 long. N leads into a 2-tile pocket (6, 5), (6, 4) whose
// far edge is unseen: no trap, 1 tile counted, T3 = (3 / 3) * (1 - 1 / 20) = 0.95. E and W are open ground: 0. One
// ally head in view and no enemy: T5 = -0.979 * 2 on every step, so all three clamp to 0. Over the tie, _pick takes
// the first ROOM (E), not the heading's fog step.
PT_TEST(fallback__test_enoptl_tie_at_zero_follows_the_room_order)
{
    auto m = blank(20, 20);
    std::vector<XY> open_xy{{6, 5}, {6, 4}};
    for (int x = 0; x < 20; ++x)
        for (int y = 6; y < 20; ++y) open_xy.push_back({x, y});
    carve(m, open_xy, {{6, 4, N}});
    m.my_team = 0;
    auto body = body_at(m, UP_TO_POCKET);
    ally_head(m, 15, 15);
    safety::clear_cache();
    CHECK_EQ(fb(m, body, m.idx(6, 6), N, NORMAL), E);
}

// A step that boxes an ally in costs friend_loss(its length) and is taken only when every other step costs more.
// The ally head (6, 4) (its body on (6, 3), kelp E and W) has one way out, (6, 5): our N step. An enemy head far away
// keeps the crowd even (1 vs 1, T5 0; with the ally alone in view T5 = -1.958 would cancel the box cost).
// Open ground: N costs friend_loss(2) = 1.021, E and W 0: E (the room order over the tie). With E and W 1-tile dead
// ends (T1 = 3 each), N (1.021) is the lowest and is taken. 3 long: no split to score.
PT_TEST(fallback__test_enoptl_boxing_an_ally_only_when_every_other_step_is_worse)
{
    auto m = see_all(blank(20, 20));
    m.my_team = 0;
    ally_head(m, 6, 4);
    set_occ(m, m.idx(6, 3), 0, 0, 7);
    m.set_edge(m.idx(6, 4), E, 2, -1);
    m.set_edge(m.idx(6, 4), W, 2, -1);
    enemy_head(m, 15, 15, 1, 1, 2);
    auto body = body_at(m, UP_TO_POCKET);
    const int h = m.idx(6, 6);
    CHECK_EQ(fb(m, body, h, N, NORMAL), E);
    dead_end(m, 7, 6, W);
    dead_end(m, 5, 6, E);
    safety::clear_cache();
    CHECK_EQ(fb(m, body, h, N, NORMAL), N);
}

// The split L - 2 is taken only when strictly lower than the best step. test_no_enemy_head_near_keeps_todays_roomiest
// _trap is the equal case (7 = 7: step). Here the same junction, but our body comes up a 1-wide column (10, 2..4)
// from an open area (5..15, 5..12) where the tail lies: W and E are still certain traps (T1 = 7), the 5-long child
// spawns in the open area (no trap, room), the 2-long parent stays at the junction (T1 = 2): the split scores 2,
// below 7: SPLIT. Not allowed to split (avoid_heads false: normal_turn's ask when may_split says no): the best
// step, W (a tie at 7; the room order takes the 5-tile side over the 3-tile one).
PT_TEST(fallback__test_enoptl_split_only_when_strictly_lower)
{
    auto m = blank(20, 20);
    std::vector<XY> body_xy;
    for (int i = 0; i < 7; ++i) body_xy.push_back({10, 7 - i});   // head (10, 1) facing north into kelp
    std::vector<XY> open_xy = body_xy;
    for (int x = 5; x < 14; ++x) open_xy.push_back({x, 1});      // west: 5 tiles, east: 3
    for (int x = 5; x < 16; ++x)
        for (int y = 5; y < 13; ++y) open_xy.push_back({x, y});
    carve(m, open_xy);
    m.my_team = 0;
    auto body = body_at(m, body_xy);
    const int h = m.idx(10, 1);
    safety::clear_cache();
    CHECK_EQ(fb(m, body, h, N, NORMAL), fallback::SPLIT);
    CHECK_EQ(fb(m, body, h, N, NORMAL, false), W);
}

// Portalprobe's avoid-dirs stay a soft veto: dropped while another direction is left, even when the avoided one
// scores lowest, and kept when it is the only legal step.
PT_TEST(fallback__test_enoptl_portal_avoid_dir_dropped_unless_alone)
{
    auto m = see_all(blank());
    auto body = body_at(m, UP_TO_POCKET);
    const int h = m.idx(6, 6);
    portalprobe::probe.avoid_dirs = {N};
    CHECK_EQ(fb(m, body, h, N, NORMAL), E);   // all 0: N (heading) would win
    dead_end(m, 7, 6, W);
    dead_end(m, 5, 6, E);
    safety::clear_cache();
    CHECK_EQ(fb(m, body, h, N, NORMAL), E);   // N 0, E and W certain traps (T1 = 3): N still dropped
    m.set_edge(h, E, 2, -1);
    m.set_edge(h, W, 2, -1);
    safety::clear_cache();
    CHECK_EQ(fb(m, body, h, N, NORMAL), N);   // the only legal step: kept
}

// --- fallback_dir, the queen: the stay (spec 2026-10-09-queen-stay §S2, C++ only) ---

namespace {
using Sides = std::vector<std::pair<int, int>>;
const policy::Policy& QUEEN = policy::QUEEN;

// 30 x 20 carved out of kelp, as 1508108 r385: the queen 4 long in a 1-wide column (10, 10..13), head (10, 10)
// facing north. W: ally 7 on (9, 10) (head) and (8, 10), then the row (7..6, 10) into an open area (0..5, 5..15).
// N: (10, 9), a 1-tile dead end; north_open: the column goes on (10, 5..8) into an open area (6..14, 0..4).
// ally8: ally 8 on (7, 10) (head) and (6, 10) behind 7. ally9_north: ally 9 on (10, 6), (10, 5) plugging the north
// column. E kelp, S her neck: N is her only legal step. Every tile seen in round 1.
Long stay_board(bool north_open, bool ally8, bool ally9_north)
{
    mapping::Map m = blank(30, 20);
    std::vector<XY> open_xy{{10, 9}, {10, 10}, {10, 11}, {10, 12}, {10, 13}, {9, 10}, {8, 10}, {7, 10}, {6, 10}};
    for (int x = 0; x < 6; ++x)
        for (int y = 5; y < 16; ++y) open_xy.push_back({x, y});
    if (north_open) {
        for (int y = 5; y < 9; ++y) open_xy.push_back({10, y});
        for (int x = 6; x < 15; ++x)
            for (int y = 0; y < 5; ++y) open_xy.push_back({x, y});
    }
    carve(m, open_xy);
    m.my_team = 0;
    Ints body = body_at(m, {{10, 13}, {10, 12}, {10, 11}, {10, 10}});
    set_occ(m, m.idx(9, 10), 0, 1, 7);
    set_occ(m, m.idx(8, 10), 0, 0, 7);
    if (ally8) {
        set_occ(m, m.idx(7, 10), 0, 1, 8);
        set_occ(m, m.idx(6, 10), 0, 0, 8);
    }
    if (ally9_north) {
        set_occ(m, m.idx(10, 6), 0, 1, 9);
        set_occ(m, m.idx(10, 5), 0, 0, 9);
    }
    const int h = m.idx(10, 10);
    return {std::move(m), std::move(body), h};
}
const Sides ALLY7_W = {{W, 7}};   // what stay::allies_next_to gives on stay_board
}  // namespace

// N is a dead end at both tiers; with ally 7 (named on W) gone, staying reaches the open area: STAY, side W.
PT_TEST(fallback__stay_when_no_dir_is_room_and_the_named_ally_frees_her)
{
    auto b = stay_board(false, false, false);
    int side = -1;
    CHECK_EQ(fallback::fallback_dir(b.m, b.body, b.h, 1, N, true, QUEEN, &ALLY7_W, &side), fallback::STAY);
    CHECK_EQ(side, W);
    side = -1;
    const auto [d, code] = fallback::_pick(b.m, b.body, b.h, 1, {N}, QUEEN, &ALLY7_W, &side);
    CHECK_EQ(std::make_pair(d, code), std::make_pair(fallback::STAY, safety::ROOM));
    CHECK_EQ(side, W);
    // the first ally that frees her wins, in the list's order; one that frees nothing is skipped
    const Sides two = {{N, 5}, {W, 7}};
    side = -1;
    CHECK_EQ(fallback::fallback_dir(b.m, b.body, b.h, 1, N, true, QUEEN, &two, &side), fallback::STAY);
    CHECK_EQ(side, W);
}

// No stay asked (no list, an empty list, or only allies whose removal frees nothing): today's pick, the dead end N.
PT_TEST(fallback__no_stay_without_candidates)
{
    auto b = stay_board(false, false, false);
    int side = -1;
    CHECK_EQ(fallback::fallback_dir(b.m, b.body, b.h, 1, N, true, QUEEN), N);
    const Sides none;
    CHECK_EQ(fallback::fallback_dir(b.m, b.body, b.h, 1, N, true, QUEEN, &none, &side), N);
    const Sides other = {{N, 5}};   // no dragon 5 on the board: nothing cleared, her column only
    CHECK_EQ(fallback::fallback_dir(b.m, b.body, b.h, 1, N, true, QUEEN, &other, &side), N);
    CHECK_EQ(side, -1);
    // a normal dragon never stays: ENOPTL's path, no list
    CHECK(fallback::fallback_dir(b.m, b.body, b.h, 1, N, true, NORMAL) != fallback::STAY);
}

// With ally 7 gone, ally 8 behind it still walls the row: staying is not ROOM, no stay.
PT_TEST(fallback__no_stay_when_the_stay_end_is_still_walled)
{
    auto b = stay_board(false, true, false);
    int side = -1;
    const Sides ally7 = ALLY7_W;
    CHECK_EQ(fallback::fallback_dir(b.m, b.body, b.h, 1, N, true, QUEEN, &ally7, &side), N);
    CHECK_EQ(side, -1);
}

// A step that is ROOM at tier 1, or only at tier 2 (allies open), beats the stay.
PT_TEST(fallback__a_room_dir_at_either_tier_beats_the_stay)
{
    {
        auto b = stay_board(true, false, false);   // N: the column into the north area, ROOM at tier 1
        int side = -1;
        CHECK_EQ(fallback::fallback_dir(b.m, b.body, b.h, 1, N, true, QUEEN, &ALLY7_W, &side), N);
        CHECK_EQ(side, -1);
    }
    fresh_board();
    {
        auto b = stay_board(true, false, true);    // ally 9 plugs the column: N is ROOM at tier 2 only
        safety::clear_cache();
        auto [c1, n1] = safety::_safety(b.m, b.body, {b.m.idx(10, 9)}, 1, false, checks::Room::R2, QUEEN, 1);
        CHECK_EQ(checks::level_code(checks::Room::R2, c1, n1), safety::DEAD_END);
        int side = -1;
        CHECK_EQ(fallback::fallback_dir(b.m, b.body, b.h, 1, N, true, QUEEN, &ALLY7_W, &side), N);
        CHECK_EQ(side, -1);
    }
}

// Every step enemy-flagged (_decide's clear list empty): the stay when it is ROOM, else SPLIT as before.
PT_TEST(fallback__every_dir_flagged_stays_or_splits)
{
    {
        auto b = stay_board(true, false, false);
        enemy_head(b.m, 10, 7);   // reaches N's (10, 9): her only step is flagged
        int side = -1;
        CHECK_EQ(fallback::fallback_dir(b.m, b.body, b.h, 1, N, true, QUEEN, &ALLY7_W, &side), fallback::STAY);
        CHECK_EQ(side, W);
        side = -1;
        const auto [d, code] = fallback::_decide(b.m, b.body, b.h, 1, {N}, true, QUEEN, &ALLY7_W, &side);
        CHECK_EQ(std::make_pair(d, code), std::make_pair(fallback::STAY, safety::ROOM));
        CHECK_EQ(side, W);
        CHECK_EQ(fallback::fallback_dir(b.m, b.body, b.h, 1, N, true, QUEEN), fallback::SPLIT);   // no list
    }
    fresh_board();
    {
        auto b = stay_board(true, true, false);    // ally 8 walls the row behind 7: no stay
        enemy_head(b.m, 10, 7);
        int side = -1;
        CHECK_EQ(fallback::fallback_dir(b.m, b.body, b.h, 1, N, true, QUEEN, &ALLY7_W, &side), fallback::SPLIT);
        CHECK_EQ(side, -1);
    }
}

// No legal step at all: -1, the stay is not asked (trapped handles it).
PT_TEST(fallback__no_legal_dir_is_minus_one_even_with_a_stay)
{
    auto b = stay_board(false, false, false);
    b.m.set_edge(b.m.idx(10, 9), S, 2, -1);
    safety::clear_cache();
    int side = -1;
    CHECK_EQ(fallback::fallback_dir(b.m, b.body, b.h, 1, N, true, QUEEN, &ALLY7_W, &side), -1);
    CHECK_EQ(side, -1);
}
