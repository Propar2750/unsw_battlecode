// Tests for childtask.cpp (spec docs/specs/2026-10-06-child-task.md §3-5): the facing / send direction, the TASK
// word, the child's first-turn receive and the walker; spec 2026-10-07-child-task-memory: birth / spawn in the word,
// the excluded boxes and the per-process memory.
#include "check.hh"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "actions.hpp"
#include "childtask.hpp"
#include "communication.hpp"
#include "config.hpp"
#include "enemy_length.hpp"
#include "fogclusters.hpp"
#include "hyperparameters.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "selfbody.hpp"
#include "symmetry.hpp"
#include <string>
#include <vector>

using namespace pt;
namespace comm = communication;

namespace {

const int NOW = 100;

// The SONAR lines FakeCt saw: (direction letter, decoded TASK word).
struct Sonar {
    std::string dir;
    comm::TaskMsg msg;
};
std::vector<Sonar> sonars(const FakeCt& ct)
{
    std::vector<Sonar> out;
    for (const auto& s : ct.sent)
        if (startswith(s, "SONAR")) {
            const auto d = comm::decode(std::stoull(split(s)[2]));
            CHECK(d.has_value() && std::holds_alternative<comm::TaskMsg>(*d));
            if (d && std::holds_alternative<comm::TaskMsg>(*d)) out.push_back({split(s)[1], std::get<comm::TaskMsg>(*d)});
        }
    return out;
}

// A SelfBody whose body this turn is `before` (tail first) and whose last action was a split of k.
selfbody::SelfBody split_body(const std::vector<int>& before, int k)
{
    selfbody::SelfBody b;
    b.tiles = before;
    b.last_action = split_action(k);
    b.predicted = std::vector<int>(before.begin() + std::min<std::size_t>(before.size(), static_cast<std::size_t>(k)),
                                   before.end());
    return b;
}
std::vector<std::string> dirs_of(const std::vector<Sonar>& s)
{
    std::vector<std::string> out;
    for (const auto& x : s) out.push_back(x.dir);
    return out;
}

// A w x h board, every edge seen and open, all tiles seen in round now except those in fog.
mapping::Map seen_board(int w, int h, const std::vector<std::pair<int, int>>& fog = {}, int now = NOW)
{
    mapping::Map m = see_all(blank(w, h, now));
    for (auto [x, y] : fog) m.last_seen[static_cast<std::size_t>(m.idx(x, y))] = -1;
    return m;
}

}  // namespace

// ---- facing ----

PT_TEST(childtask__facing_straight_bent_length_two_and_unknown)
{
    const mapping::Map m = seen_board(12, 12);
    CHECK_EQ(childtask::facing(m, tiles(m, {{5, 7}, {5, 6}, {5, 5}})), N);   // straight north
    CHECK_EQ(childtask::facing(m, tiles(m, {{4, 6}, {5, 6}, {5, 5}})), N);   // bent: only neck -> head counts
    CHECK_EQ(childtask::facing(m, tiles(m, {{5, 6}, {6, 6}, {6, 7}})), S);
    CHECK_EQ(childtask::facing(m, tiles(m, {{6, 5}, {5, 5}})), W);           // length 2
    CHECK_EQ(childtask::facing(m, tiles(m, {{11, 3}, {0, 3}})), E);          // across the wrap
    CHECK_EQ(childtask::facing(m, tiles(m, {{5, 5}})), -1);                  // one tile
    CHECK_EQ(childtask::facing(m, {}), -1);
    CHECK_EQ(childtask::facing(m, {-1, m.idx(5, 5)}), -1);                   // unknown neck
    CHECK_EQ(childtask::facing(m, {m.idx(5, 6), -1}), -1);                   // unknown head
    CHECK_EQ(childtask::facing(m, tiles(m, {{1, 1}, {5, 5}})), -1);          // not linked
}

PT_TEST(childtask__facing_through_a_portal_neck)
{
    // the neck (2, 2) links east through a portal to (8, 9): the head faces E (the side it was crossed through)
    mapping::Map m = seen_board(12, 12);
    m.nbr[static_cast<std::size_t>(m.idx(2, 2) * 4 + E)] = m.idx(8, 9);
    CHECK_EQ(childtask::facing(m, tiles(m, {{1, 2}, {2, 2}, {8, 9}})), E);
}

// ---- ray_hits_child (spec §3a) ----

namespace {
constexpr int BN = 1 << N, BE = 1 << E, BS = 1 << S, BW = 1 << W;
// The straight body: tail (5, 9) .. head (5, 5) facing N, split 2: child (5, 9), (5, 8); parent (5, 7) .. (5, 5).
const std::vector<std::pair<int, int>> STRAIGHT{{5, 9}, {5, 8}, {5, 7}, {5, 6}, {5, 5}};
void kelp_at(mapping::Map& m, int x, int y, int d) { m.set_edge(m.idx(x, y), d, 2, -1); }
}  // namespace

PT_TEST(childtask__ray_straight_cut_tail_slot_hits)
{
    mapping::Map m = seen_board(12, 12);
    // the tail slot (S, opposite the facing) hits the child at once; the N head ray wraps down column 5 to (5, 9)
    CHECK_EQ(childtask::ray_hits_child(m, tiles(m, STRAIGHT), 2, NOW), BN | BS);
    kelp_at(m, 5, 2, N);   // stops the N ray: the tail slot alone
    CHECK_EQ(childtask::ray_hits_child(m, tiles(m, STRAIGHT), 2, NOW), BS);
}

PT_TEST(childtask__ray_bent_cut_misses_and_a_head_ray_can_hit)
{
    mapping::Map m = seen_board(12, 12);
    // child (4, 7) beside the parent's tail (5, 7): the S tail ray runs down column 5 into the parent; every head ray
    // comes back to the parent
    CHECK_EQ(childtask::ray_hits_child(m, tiles(m, {{4, 7}, {5, 7}, {5, 6}, {5, 5}}), 1, NOW), 0);
    // child (6, 5), (6, 6), (6, 7) beside the parent's column: the E head ray's first tile is the child, and the W
    // head ray wraps round row 5 to it
    const std::vector<int> body = tiles(m, {{6, 5}, {6, 6}, {6, 7}, {5, 7}, {5, 6}, {5, 5}});
    CHECK_EQ(childtask::ray_hits_child(m, body, 3, NOW), BE | BW);
    kelp_at(m, 5, 5, E);
    kelp_at(m, 2, 5, W);
    CHECK_EQ(childtask::ray_hits_child(m, body, 3, NOW), 0);   // kelp on both ways
}

PT_TEST(childtask__ray_length_two_parent_and_too_short_parents)
{
    mapping::Map m = seen_board(12, 12);
    kelp_at(m, 5, 2, N);
    const std::vector<int> body = tiles(m, {{5, 8}, {5, 7}, {5, 6}, {5, 5}});
    CHECK_EQ(childtask::ray_hits_child(m, body, 2, NOW), BS);   // the parent keeps (5, 6), (5, 5)
    CHECK_EQ(childtask::ray_hits_child(m, body, 3, NOW), 0);    // the parent would keep 1 tile: no facing
    CHECK_EQ(childtask::ray_hits_child(m, body, 0, NOW), 0);
    CHECK_EQ(childtask::ray_hits_child(m, {-1, m.idx(5, 7), -1, m.idx(5, 5)}, 1, NOW), 0);   // unknown neck
    // an unknown parent tail: the tail slot has no origin
    CHECK_EQ(childtask::ray_hits_child(m, {m.idx(5, 8), -1, m.idx(5, 6), m.idx(5, 5)}, 1, NOW), 0);
}

PT_TEST(childtask__ray_tail_slot_goes_the_way_the_tail_points)
{
    // a bent 3-tile parent: head (5, 5) facing N, neck (5, 6), tail (6, 6) east of the neck, so the tail points E.
    // The S slot (opposite the facing) leaves the tail going E, not S.
    mapping::Map m = seen_board(12, 12);
    // child (8, 6), (7, 6): on the tail's E line: the S slot hits
    CHECK_EQ(childtask::ray_hits_child(m, tiles(m, {{8, 6}, {7, 6}, {6, 6}, {5, 6}, {5, 5}}), 2, NOW), BS);
    // child (6, 8), (6, 7): below the tail, where a ray going S would hit; the E ray runs along row 6 into the parent
    CHECK_EQ(childtask::ray_hits_child(m, tiles(m, {{6, 8}, {6, 7}, {6, 6}, {5, 6}, {5, 5}}), 2, NOW), 0);
}

PT_TEST(childtask__ray_portal_neck)
{
    // the neck (2, 2) links E through a portal to the head (8, 9): facing E, so the tail slot is W from the parent's
    // tail (1, 2), whose W neighbour (0, 2) is the child
    mapping::Map m = seen_board(12, 12);
    m.nbr[static_cast<std::size_t>(m.idx(2, 2) * 4 + E)] = m.idx(8, 9);
    kelp_at(m, 0, 2, W);   // keep the W head ray of row 9 and the wrap out of it
    const std::vector<int> body = tiles(m, {{0, 2}, {1, 2}, {2, 2}, {8, 9}});
    CHECK_EQ(childtask::facing(m, body), E);
    CHECK_EQ(childtask::ray_hits_child(m, body, 1, NOW) & BW, BW);
}

PT_TEST(childtask__ray_another_dragon_or_unknown_portal_exit_is_a_miss)
{
    mapping::Map m = seen_board(12, 12);
    m.occ[static_cast<std::size_t>(m.idx(5, 1))] = static_cast<int>(mapping::pack_occ(1, 0, 0, 9));
    CHECK_EQ(childtask::ray_hits_child(m, tiles(m, STRAIGHT), 2, NOW), BS);   // the N ray meets the enemy first
    mapping::Map p = seen_board(12, 12);
    p.nbr[static_cast<std::size_t>(p.idx(5, 3) * 4 + N)] = -2;               // an unknown portal exit on the N ray
    CHECK_EQ(childtask::ray_hits_child(p, tiles(p, STRAIGHT), 2, NOW), BS);
}

PT_TEST(childtask__ray_only_sure_rays_count)
{
    // a fog tile, a tile seen last round, or an unknown edge on the N ray: miss, though the child lies beyond
    for (int variant = 0; variant < 3; ++variant) {
        pt::reset();
        mapping::Map m = seen_board(12, 12);
        if (variant == 0) m.last_seen[static_cast<std::size_t>(m.idx(5, 2))] = -1;
        if (variant == 1) m.last_seen[static_cast<std::size_t>(m.idx(5, 2))] = NOW - 1;
        if (variant == 2) m.edge[static_cast<std::size_t>(m.idx(5, 3) * 4 + N)] = 0;
        CHECK_EQ(childtask::ray_hits_child(m, tiles(m, STRAIGHT), 2, NOW), BS);
    }
    // the edge between the parent's tail and the child never seen: the tail slot misses too
    mapping::Map m = seen_board(12, 12);
    kelp_at(m, 5, 2, N);
    m.edge[static_cast<std::size_t>(m.idx(5, 7) * 4 + S)] = 0;
    CHECK_EQ(childtask::ray_hits_child(m, tiles(m, STRAIGHT), 2, NOW), 0);
    // the child tile itself out of view: still a hit (only the tiles before it must be in view)
    mapping::Map c = seen_board(12, 12);
    kelp_at(c, 5, 2, N);
    c.last_seen[static_cast<std::size_t>(c.idx(5, 8))] = -1;
    CHECK_EQ(childtask::ray_hits_child(c, tiles(c, STRAIGHT), 2, NOW), BS);
}

// ---- word / send ----

PT_TEST(childtask__word_packs_mask_and_target_and_symmetry_off_as_all_three)
{
    const mapping::Map m = seen_board(12, 12);
    auto t = std::get<comm::TaskMsg>(*comm::decode(childtask::word(m, 0b010, m.idx(7, 3))));
    CHECK_EQ(t.mask, 0b010);
    CHECK(t.has);
    CHECK_EQ(t.x, 7);
    CHECK_EQ(t.y, 3);
    t = std::get<comm::TaskMsg>(*comm::decode(childtask::word(m, 0, -1)));
    CHECK_EQ(t.mask, 0b111);   // symmetry off: no information
    CHECK(!t.has);
}

PT_TEST(childtask__send_on_every_slot_whose_ray_hits)
{
    // pre-split (5, 8) .. (5, 5) facing N, split 2: the S tail slot hits at once, the N head ray wraps down column 5
    // to (5, 8): the word goes N and S, the same word on both
    FakeCt ct(12, 12, {5, 5}, 4);
    const mapping::Map m = seen_board(12, 12, {{10, 10}});
    symmetry::sym.candidates = 0b101;
    config::DEBUG = true;
    CHECK(childtask::send(ct, m, split_body(tiles(m, {{5, 8}, {5, 7}, {5, 6}, {5, 5}}), 2), NOW));
    const auto s = sonars(ct);
    CHECK_EQ(dirs_of(s), (std::vector<std::string>{"N", "S"}));
    CHECK_EQ(s.at(1).msg.mask, 0b101);
    CHECK(s.at(1).msg.has);
    CHECK_EQ((std::pair<int, int>{s.at(1).msg.x, s.at(1).msg.y}), (std::pair<int, int>{10, 10}));
    CHECK_EQ(s.at(0).msg.x, s.at(1).msg.x);
    // the DEBUG map: 12 rows of 3 hex digits; the one unexplored tile (10, 10) is bit 2 of row 10's last digit
    std::string rows;
    for (int y = 0; y < 12; ++y) rows += std::string(y ? "/" : "") + (y == 10 ? "002" : "000");
    CHECK_EQ(ct.logs, (Strs{"TASK sent NS 10,10 5", "TASK boxes 0 none none - 1 1", "TASK map 12 12 1 1 " + rows}));
}

PT_TEST(childtask__send_only_on_hitting_slots_and_no_fog_sends_no_target)
{
    for (auto [body, want] : std::vector<std::pair<std::vector<std::pair<int, int>>, std::vector<std::string>>>{
             {{{5, 3}, {5, 4}, {5, 5}}, {"N", "S"}},    // facing S: tail slot N, the S head ray wraps to (5, 3)
             {{{3, 5}, {4, 5}, {5, 5}}, {"E", "W"}}}) {  // facing E: tail slot W, the E head ray wraps to (3, 5)
        pt::reset();
        FakeCt ct(12, 12, {5, 5});
        mapping::Map m = seen_board(12, 12);
        CHECK(childtask::send(ct, m, split_body(tiles(m, body), 1), NOW));
        const auto s = sonars(ct);
        CHECK_EQ(dirs_of(s), want);
        CHECK(!s.at(0).msg.has);              // nothing unexplored: the symmetry only
        CHECK_EQ(s.at(0).msg.mask, 0b111);    // a fresh symmetry
    }
    // kelp E of the head: only the tail slot W is left
    FakeCt ct(12, 12, {5, 5});
    mapping::Map m = seen_board(12, 12);
    m.set_edge(m.idx(5, 5), E, 2, -1);
    CHECK(childtask::send(ct, m, split_body(tiles(m, {{3, 5}, {4, 5}, {5, 5}}), 1), NOW));
    CHECK_EQ(dirs_of(sonars(ct)), (std::vector<std::string>{"W"}));
}

PT_TEST(childtask__send_nothing_without_a_split_with_task_off_or_when_no_ray_hits)
{
    FakeCt ct(12, 12, {5, 5});
    mapping::Map m = seen_board(12, 12, {{2, 2}});
    const std::vector<int> straight = tiles(m, {{5, 7}, {5, 6}, {5, 5}});
    selfbody::SelfBody moved;
    moved.tiles = straight;
    moved.last_action = move_action({D::NORTH});
    CHECK(!childtask::send(ct, m, moved, NOW));
    CHECK(!childtask::send(ct, m, selfbody::SelfBody(), NOW));   // no action at all
    hp::CHILD_TASK = false;
    CHECK(!childtask::send(ct, m, split_body(straight, 1), NOW));
    hp::CHILD_TASK = true;
    config::DEBUG = true;
    // a bent cut (child (4, 7) beside the parent's tail (5, 7)): every ray misses, the split is not ours to stop
    CHECK(!childtask::send(ct, m, split_body(tiles(m, {{4, 7}, {5, 7}, {5, 6}, {5, 5}}), 1), NOW));
    CHECK(!childtask::send(ct, m, split_body({-1, m.idx(5, 6), m.idx(5, 5)}, 1), NOW));   // unknown child tile
    CHECK(sonars(ct).empty());
    CHECK_EQ(ct.logs, (Strs{"TASK miss 100", "TASK miss 100"}));
}

PT_TEST(childtask__send_through_predict_after_a_real_split)
{
    // length 4 north-facing body (5, 8) .. (5, 5); split 2: the parent keeps (5, 6), (5, 5)
    FakeCt ct(12, 12, {5, 5}, 4);
    mapping::Map m = seen_board(12, 12, {{0, 10}});
    m.set_edge(m.idx(5, 5), N, 2, -1);   // the N head ray can't wrap round: the tail slot alone
    selfbody::SelfBody body;
    body.tiles = tiles(m, {{5, 8}, {5, 7}, {5, 6}, {5, 5}});
    body.length = 4;
    actions::split(ct, 2);
    body.predict(ct, m);
    CHECK_EQ(*body.predicted, tiles(m, {{5, 6}, {5, 5}}));
    ct.sent.clear();
    CHECK(childtask::send(ct, m, body, NOW));
    const auto s = sonars(ct);
    CHECK_EQ(dirs_of(s), (std::vector<std::string>{"S"}));
    CHECK_EQ((std::pair<int, int>{s.at(0).msg.x, s.at(0).msg.y}), (std::pair<int, int>{0, 10}));
}

PT_TEST(childtask__send_with_resolved_symmetry_skips_mirror_seen_fog)
{
    // 13 x 13, FLIP_LR maps x to 12 - x (even stays even). Fog at (2, 2) (its mirror (10, 2) was seen) and at
    // (4, 8) + (8, 8) (mirrors of each other)
    FakeCt ct(13, 13, {5, 5});
    const mapping::Map m = seen_board(13, 13, {{2, 2}, {4, 8}, {8, 8}});
    symmetry::sym.candidates = 1 << symmetry::FLIP_LR;
    CHECK(childtask::send(ct, m, split_body(tiles(m, {{5, 7}, {5, 6}, {5, 5}}), 1), NOW));
    const auto s = sonars(ct);
    CHECK(!s.empty());
    CHECK_EQ(s.at(0).msg.mask, 1 << symmetry::FLIP_LR);
    // (2, 2) is not a point; k = 2 over (4, 8) and (8, 8): sizes 1, 1; cluster 0 = the point nearest the map centre
    // (6, 6): both are 8 away, the lower tile (4, 8)
    CHECK_EQ(s.at(0).msg.x, 4);
    CHECK_EQ(s.at(0).msg.y, 8);
}

// ---- receive ----

PT_TEST(childtask__receive_ands_the_mask_and_keeps_the_target)
{
    FakeCt ct(12, 12, {5, 5});
    mapping::Map m = seen_board(12, 12);
    ct.sonar_in = {comm::encode_status(1, 2, 3), childtask::word(m, 0b110, m.idx(9, 4)),
                   childtask::word(m, 0b001, m.idx(1, 1))};   // only the first TASK word counts
    symmetry::sym.candidates = 0b011;
    config::DEBUG = true;
    childtask::receive(ct, m, NOW);
    CHECK_EQ(symmetry::sym.candidates, 0b010);
    CHECK_EQ(childtask::target, m.idx(9, 4));
    CHECK_EQ(childtask::birth_round, NOW);
    CHECK_EQ(ct.logs, (Strs{"TASK heard 6 9,4 none none"}));
    // a one-bit mask resolves in this turn's sym.update
    symmetry::sym.update(m, NOW);
    CHECK_EQ(symmetry::sym.resolved(), symmetry::FLIP_TB);
    CHECK_EQ(symmetry::sym.resolved_round, NOW);
}

PT_TEST(childtask__receive_a_contradicting_mask_keeps_our_own)
{
    FakeCt ct(12, 12, {5, 5});
    const mapping::Map m = seen_board(12, 12);
    ct.sonar_in = {childtask::word(m, 0b100, -1)};
    symmetry::sym.candidates = 0b011;
    config::DEBUG = true;
    childtask::receive(ct, m, NOW);
    CHECK_EQ(symmetry::sym.candidates, 0b011);
    CHECK_EQ(childtask::target, -1);   // has = 0
    CHECK_EQ(childtask::birth_round, -1);
    CHECK_EQ(ct.logs, (Strs{"TASK heard 4 none none none"}));
}

PT_TEST(childtask__receive_first_turn_only)
{
    FakeCt ct(12, 12, {5, 5});
    const mapping::Map m = seen_board(12, 12);
    config::DEBUG = true;
    childtask::receive(ct, m, NOW);   // first turn: no TASK word
    CHECK_EQ(ct.logs, (Strs{"TASK none"}));
    ct.sonar_in = {childtask::word(m, 0b001, m.idx(9, 4))};
    childtask::receive(ct, m, NOW + 1);   // a later turn: ignored
    CHECK_EQ(symmetry::sym.candidates, 0b111);
    CHECK_EQ(childtask::target, -1);
    CHECK_EQ(ct.logs, (Strs{"TASK none"}));
}

PT_TEST(childtask__receive_a_target_off_the_map_is_dropped)
{
    // a 12 x 12 map: x = 40 can't be ours; the mask still counts
    FakeCt ct(12, 12, {5, 5});
    const mapping::Map m = seen_board(12, 12);
    ct.sonar_in = {comm::encode_task(0b001, true, 40, 3)};
    childtask::receive(ct, m, NOW);
    CHECK_EQ(childtask::target, -1);
    CHECK_EQ(symmetry::sym.candidates, 0b001);
}

// ---- the walk (act) ----

namespace {

struct Board {
    FakeCt ct;            // only collects what act() sends
    mapping::Map m;
    std::vector<int> body;   // tail first
    int head;
};

// 30 x 30, every edge seen and open, all seen in round now, nothing spawning; our length-3 dragon with its head on
// (10, 10) facing north (neck (10, 11), tail (10, 12)). We are team 0, id 5. The walk's target is (20, 10), heard in
// round `born`.
Board walk_board(int born = NOW, int now = NOW)
{
    Board b{FakeCt(30, 30, {10, 10}, 3, 5), see_all(blank(30, 30, now)), {}, 0};
    b.m.my_id = 5;
    b.m.my_team = 0;
    b.body = tiles(b.m, {{10, 12}, {10, 11}, {10, 10}});
    stamp_self(b.m, b.body);
    b.head = b.m.idx(10, 10);
    childtask::target = b.m.idx(20, 10);
    childtask::birth_round = born;
    return b;
}

void kelp(mapping::Map& m, int x, int y, int d) { m.set_edge(m.idx(x, y), d, 2, -1); }

// A dragon body segment (id 9, team B) on (x, y), seen this round.
void dragon(mapping::Map& m, int x, int y)
{
    const int i = m.idx(x, y);
    m.occ.at(static_cast<std::size_t>(i)) = static_cast<int>(mapping::pack_occ(1, 0, 0, 9));
    m.last_seen.at(static_cast<std::size_t>(i)) = NOW;
}

// Kelp round (20, 10) on N, E, S: the only way in is from (19, 10).
void pocket(mapping::Map& m)
{
    kelp(m, 20, 10, N);
    kelp(m, 20, 10, E);
    kelp(m, 20, 10, S);
}

bool act(Board& b, int now = NOW) { return childtask::act(b.ct, b.m, b.body, b.head, now); }

}  // namespace

PT_TEST(childtask__act_off_cases_touch_nothing)
{
    auto b = walk_board();
    childtask::blocked = 2;
    CHECK(!childtask::act(b.ct, b.m, b.body, -1, NOW));
    CHECK(!childtask::act(b.ct, b.m, {}, b.head, NOW));
    hp::CHILD_TASK = false;
    CHECK(!act(b));
    hp::CHILD_TASK = true;
    childtask::done = true;
    CHECK(!act(b));
    childtask::done = false;
    const int t = childtask::target;
    childtask::target = -1;
    CHECK(!act(b));
    childtask::target = t;
    CHECK_EQ(childtask::blocked, 2);
    CHECK(!childtask::done);
    CHECK(actions::take() == std::nullopt);
}

PT_TEST(childtask__act_walks_towards_the_target)
{
    auto b = walk_board();
    childtask::blocked = 3;
    CHECK(act(b));
    CHECK_EQ(actions::take(), move_action({D::EAST}));
    CHECK_EQ(childtask::blocked, 0);
    CHECK(!childtask::done);
}

PT_TEST(childtask__act_reached_once_in_view)
{
    auto b = walk_board();
    childtask::target = b.m.idx(13, 13);   // 3 away on both axes: in the 7x7 view
    config::DEBUG = true;
    CHECK(!act(b));
    CHECK(childtask::done);
    CHECK_EQ(b.ct.logs, (Strs{"TASK end reached"}));
    CHECK(!act(b));                        // a done walk never restarts
    CHECK_EQ(b.ct.logs, (Strs{"TASK end reached"}));
    CHECK(actions::take() == std::nullopt);
}

PT_TEST(childtask__act_time_runs_out_after_twice_max_w_h_rounds)
{
    auto b = walk_board(NOW - 50);         // deadline = NOW + 10 (2 x 30): 10 rounds left, W = 10: walks this round
    CHECK(act(b));
    actions::take();
    config::DEBUG = true;
    CHECK(!act(b, NOW + 11));              // now > birth_round + TASK_TIME_FACTOR * max(w, h)
    CHECK(childtask::done);
    CHECK_EQ(b.ct.logs, (Strs{"TASK end time"}));
}

PT_TEST(childtask__act_walled_target_ends_at_once)
{
    auto b = walk_board();
    pocket(b.m);
    kelp(b.m, 20, 10, W);
    config::DEBUG = true;
    CHECK(!act(b));
    CHECK(childtask::done);
    CHECK_EQ(b.ct.logs, (Strs{"TASK end wall"}));
    CHECK(actions::take() == std::nullopt);
}

PT_TEST(childtask__act_late_when_the_path_needs_more_rounds_than_are_left)
{
    // W = 10 at 1 free step a round, 5 rounds left
    auto b = walk_board(NOW - 55);
    config::DEBUG = true;
    CHECK(!act(b));
    CHECK(childtask::done);
    CHECK_EQ(b.ct.logs, (Strs{"TASK end late"}));
    // 10 rounds left: on time
    pt::reset();
    auto c = walk_board(NOW - 50);
    CHECK(act(c));
}

PT_TEST(childtask__act_dragon_blocked_waits_then_ends_on_the_fifth_run)
{
    auto b = walk_board();
    pocket(b.m);
    dragon(b.m, 19, 10);   // the only way in
    for (int run = 1; run < hp::TASK_BLOCKED_TURNS; ++run) {
        CHECK(!act(b));
        CHECK_EQ(childtask::blocked, run);
        CHECK(!childtask::done);
    }
    config::DEBUG = true;
    CHECK(!act(b));
    CHECK(childtask::done);
    CHECK_EQ(b.ct.logs, (Strs{"TASK blocked 20,10 5", "TASK end blocked"}));
    CHECK(actions::take() == std::nullopt);
}

PT_TEST(childtask__act_found_path_resets_blocked)
{
    auto b = walk_board();
    pocket(b.m);
    dragon(b.m, 19, 10);
    for (int run = 1; run <= 3; ++run) CHECK(!act(b));
    CHECK_EQ(childtask::blocked, 3);
    b.m.occ.at(static_cast<std::size_t>(b.m.idx(19, 10))) = 0;   // it moved away
    CHECK(act(b));
    CHECK_EQ(childtask::blocked, 0);
}

PT_TEST(childtask__act_empty_plan_counts_as_blocked)
{
    // the one free step east ends on (11, 10), next to a length-1 enemy head on (11, 9) we outsize (E1): the plan is
    // empty, nothing is sent, the run counts as blocked; the TASK_BLOCKED_TURNS-th run in a row ends the walk
    auto b = walk_board();
    const int e = b.m.idx(11, 9);
    b.m.occ.at(static_cast<std::size_t>(e)) = static_cast<int>(mapping::pack_occ(1, 1, 3, 9));
    b.m.enemy_view.push_back(e);
    enemy_length::enemies.table.set(9, std::make_tuple(NOW, true, 1));
    config::DEBUG = true;
    CHECK(!act(b));
    CHECK_EQ(childtask::blocked, 1);
    CHECK_EQ(b.ct.logs, (Strs{"RERANK task 100 20,10 enemy"}));
    for (int run = 2; run <= hp::TASK_BLOCKED_TURNS; ++run) CHECK(!act(b));
    CHECK(childtask::done);
    CHECK(actions::take() == std::nullopt);
}

PT_TEST(childtask__act_portal_rule_takes_a_near_unlinked_portal)
{
    // an unlinked portal on our west side: d = 1, 2 * 1 < W = 10, in time: the blind step west
    auto b = walk_board();
    const std::size_t slot = static_cast<std::size_t>(b.head * 4 + W);
    b.m.edge[slot] = 3;
    b.m.nbr[slot] = -2;
    CHECK(act(b));
    CHECK_EQ(actions::take(), move_action({D::WEST}));
    // off: the walk goes east
    pt::reset();
    auto c = walk_board();
    c.m.edge[static_cast<std::size_t>(c.head * 4 + W)] = 3;
    c.m.nbr[static_cast<std::size_t>(c.head * 4 + W)] = -2;
    hp::TASK_PORTAL_FACTOR = 0;
    CHECK(act(c));
    CHECK_EQ(actions::take(), move_action({D::EAST}));
}

PT_TEST(childtask__act_portal_rule_skips_a_crossing_not_worth_it)
{
    // the target 4 east (just out of view), W = 4; an unlinked portal on the west side, d = 1: with factor 4,
    // 4 * 1 < 4 fails, so the walk goes east
    auto b = walk_board();
    childtask::target = b.m.idx(14, 10);
    b.m.edge[static_cast<std::size_t>(b.head * 4 + W)] = 3;
    b.m.nbr[static_cast<std::size_t>(b.head * 4 + W)] = -2;
    hp::TASK_PORTAL_FACTOR = 4;
    CHECK(act(b));
    CHECK_EQ(actions::take(), move_action({D::EAST}));
}

PT_TEST(childtask__crossing_bound_rules)
{
    CHECK_EQ(childtask::crossing_bound(10, 2, 100, 1), 4);    // 2 * d < 10
    CHECK_EQ(childtask::crossing_bound(-1, 2, 7, 2), 14);     // walled: the time bound only
    CHECK_EQ(childtask::crossing_bound(10, 2, 3, 1), 3);      // the time bound is tighter
    CHECK_EQ(childtask::crossing_bound(10, 0, 3, 1), 0);
    CHECK_EQ(childtask::crossing_bound(10, 2, 0, 1), 0);
    CHECK_EQ(childtask::crossing_bound(1, 2, 5, 1), 0);
}

PT_TEST(childtask__act_portal_rule_empty_plan_counts_as_blocked)
{
    // the crossing is our self_wall slot (our unseen neck lies behind it): nearest_crossing still offers it, plan_turn
    // refuses it (FAIL_NO_STEP): nothing is sent, the run counts as blocked like an empty walk plan
    auto b = walk_board();
    const std::size_t slot = static_cast<std::size_t>(b.head * 4 + W);
    b.m.edge[slot] = 3;
    b.m.nbr[slot] = -2;
    b.m.self_wall = static_cast<int>(slot);
    config::DEBUG = true;
    CHECK(!act(b));
    CHECK_EQ(childtask::blocked, 1);
    CHECK(!childtask::done);
    CHECK(actions::take() == std::nullopt);
    CHECK_EQ(b.ct.logs, (Strs{"TASK portal " + std::to_string(b.head) + " 3 1 10", "RERANK task 100 10,10 no_step"}));
}

// ---- revision 3: wall kinds, retarget, unknown-portal walls (R3.1 / R3.2) ----

namespace {
// Kelp all round (x, y).
void box_tile(mapping::Map& m, int x, int y)
{
    for (int d = 0; d < 4; ++d) kelp(m, x, y, d);
}
// The rectangle x0..x1, y0..y1 walled off with kelp on its outer sides.
void box(mapping::Map& m, int x0, int y0, int x1, int y1)
{
    for (int x = x0; x <= x1; ++x) {
        kelp(m, x, y0, N);
        kelp(m, x, y1, S);
    }
    for (int y = y0; y <= y1; ++y) {
        kelp(m, x0, y, W);
        kelp(m, x1, y, E);
    }
}
// A 1-wide corridor y = 10, x = 10..15, kelp N and S, dead end E of (15, 10); our length-3 body (10, 10), (11, 10),
// (12, 10) with the head on (12, 10) facing E. West of (10, 10) the board is open.
Board corridor_board()
{
    Board b{FakeCt(30, 30, {12, 10}, 3, 5), see_all(blank(30, 30, NOW)), {}, 0};
    b.m.my_id = 5;
    b.m.my_team = 0;
    for (int x = 10; x <= 15; ++x) {
        kelp(b.m, x, 10, N);
        kelp(b.m, x, 10, S);
    }
    kelp(b.m, 15, 10, E);
    b.body = tiles(b.m, {{10, 10}, {11, 10}, {12, 10}});
    stamp_self(b.m, b.body);
    b.head = b.m.idx(12, 10);
    return b;
}
}  // namespace

PT_TEST(childtask__wall_kind_own_body_ring_portal_and_true_wall)
{
    // own body: the only way west is through our neck; the wide BFS ignores our body and reaches (5, 10)
    auto c = corridor_board();
    CHECK_EQ(childtask::wall_kind(c.m, c.head, c.m.idx(5, 10)), childtask::WALL_SELF);
    CHECK(std::get<0>(pathfinding::astar(c.m, c.head, c.m.idx(5, 10), NOW, 0, -1, true)) == pathfinding::UNREACHABLE);
    // ring: the only way into the pocket at (20, 10) is the reserved (19, 10)
    auto b = walk_board();
    pocket(b.m);
    b.m.reserved = {b.m.idx(19, 10)};
    CHECK(std::get<0>(pathfinding::astar(b.m, b.head, childtask::target, NOW, 0, -1, true)) == pathfinding::UNREACHABLE);
    CHECK_EQ(childtask::wall_kind(b.m, b.head, childtask::target), childtask::WALL_SELF);
    // a true wall: the target boxed by kelp
    pt::reset();
    auto t = walk_board();
    box_tile(t.m, 20, 10);
    CHECK_EQ(childtask::wall_kind(t.m, t.head, childtask::target), childtask::WALL_TRUE);
    // our region boxed (x 9..11, y 9..13) with an unknown portal exit on its edge: the portal kind
    pt::reset();
    auto p = walk_board();
    box(p.m, 9, 9, 11, 13);
    CHECK_EQ(childtask::wall_kind(p.m, p.head, childtask::target), childtask::WALL_TRUE);
    p.m.edge[static_cast<std::size_t>(p.m.idx(9, 9) * 4 + W)] = 3;
    p.m.nbr[static_cast<std::size_t>(p.m.idx(9, 9) * 4 + W)] = -2;
    CHECK_EQ(childtask::wall_kind(p.m, p.head, childtask::target), childtask::WALL_PORTAL);
    CHECK_EQ(childtask::wall_kind(p.m, -1, childtask::target), childtask::WALL_TRUE);
}

PT_TEST(childtask__retarget_pick_nearest_reachable_ties_and_none)
{
    // a kelp-boxed tile (20, 10): its four neighbours are all 1 away; the lowest index (20, 9) wins
    auto b = walk_board();
    box_tile(b.m, 20, 10);
    CHECK_EQ(childtask::retarget_pick(b.m, b.head, NOW, b.m.idx(20, 10)), b.m.idx(20, 9));
    // a dragon on (20, 9): the next lowest of the ties, (19, 10)
    dragon(b.m, 20, 9);
    CHECK_EQ(childtask::retarget_pick(b.m, b.head, NOW, b.m.idx(20, 10)), b.m.idx(19, 10));
    // the corridor: from the head only (13..15, 10) are reachable; round (5, 10) none is within 5: no candidate
    auto c = corridor_board();
    CHECK_EQ(childtask::retarget_pick(c.m, c.head, NOW, c.m.idx(5, 10)), -1);
    // round the head itself: the head is never picked, the nearest other tile is (13, 10)
    CHECK_EQ(childtask::retarget_pick(c.m, c.head, NOW, c.head), c.m.idx(13, 10));
    // radius: (15, 10) is 5 from (20, 10) (plain, no wrap); with radius 4 nothing is in reach
    CHECK_EQ(childtask::retarget_pick(c.m, c.head, NOW, c.m.idx(20, 10)), c.m.idx(15, 10));
    hp::TASK_RETARGET_RADIUS = 4;
    CHECK_EQ(childtask::retarget_pick(c.m, c.head, NOW, c.m.idx(20, 10)), -1);
    CHECK_EQ(childtask::retarget_pick(c.m, -1, NOW, c.head), -1);
}

PT_TEST(childtask__act_ring_wall_retargets_once_then_walls)
{
    // the pocket at (20, 10) is closed by the queen's ring on (19, 10): retarget to (20, 9) and walk on this run
    auto b = walk_board();
    childtask::heard = childtask::target;
    pocket(b.m);
    b.m.reserved = {b.m.idx(19, 10)};
    config::DEBUG = true;
    CHECK(act(b));
    CHECK_EQ(childtask::target, b.m.idx(20, 9));
    CHECK_EQ(childtask::retargets, 1);
    CHECK(!childtask::done);
    CHECK(actions::take().has_value());   // a step on the A* path to (20, 9)
    CHECK_EQ(b.ct.logs, (Strs{"TASK retarget 20,10 20,9"}));
    // the new target walled the same way: no retarget left, the walk ends "wall"
    b.ct.logs.clear();
    pocket(b.m);
    kelp(b.m, 20, 9, N);
    kelp(b.m, 20, 9, E);
    b.m.reserved = {b.m.idx(19, 10), b.m.idx(19, 9)};
    CHECK(!act(b));
    CHECK(childtask::done);
    CHECK_EQ(b.ct.logs, (Strs{"TASK end wall"}));
}

PT_TEST(childtask__act_body_wall_with_no_candidate_ends_wall)
{
    // the corridor: (5, 10) is cut off only by our own body, but nothing within 5 of it is reachable: "wall"
    auto c = corridor_board();
    childtask::target = c.m.idx(5, 10);
    childtask::heard = childtask::target;
    childtask::birth_round = NOW;
    hp::TASK_PORTAL_FACTOR = 0;
    config::DEBUG = true;
    CHECK(!childtask::act(c.ct, c.m, c.body, c.head, NOW));
    CHECK(childtask::done);
    CHECK_EQ(childtask::retargets, 0);
    CHECK_EQ(c.ct.logs, (Strs{"TASK end wall"}));
}

PT_TEST(childtask__act_unknown_portal_wall_counts_as_blocked)
{
    // our region (x 9..11, y 9..13) is boxed except an unknown portal exit; the portal rule is off, so the walled
    // target counts as blocked: "TASK wallblocked", and the TASK_BLOCKED_TURNS-th run ends the walk "blocked"
    auto b = walk_board();
    box(b.m, 9, 9, 11, 13);
    b.m.edge[static_cast<std::size_t>(b.m.idx(9, 9) * 4 + W)] = 3;
    b.m.nbr[static_cast<std::size_t>(b.m.idx(9, 9) * 4 + W)] = -2;
    hp::TASK_PORTAL_FACTOR = 0;
    config::DEBUG = true;
    for (int run = 1; run < hp::TASK_BLOCKED_TURNS; ++run) {
        CHECK(!act(b));
        CHECK_EQ(childtask::blocked, run);
        CHECK(!childtask::done);
    }
    CHECK(!act(b));
    CHECK(childtask::done);
    CHECK_EQ(b.ct.logs.front(), std::string("TASK wallblocked 20,10 1"));
    CHECK_EQ(b.ct.logs.back(), std::string("TASK end blocked"));
    CHECK(actions::take() == std::nullopt);
}

// ---- tail attack order (spec 2026-10-07-tail-attack §4-5) ----

PT_TEST(childtask__word_carries_an_order)
{
    const mapping::Map m = seen_board(12, 12);
    const childtask::Order o{NOW, m.idx(9, 4), 300};
    const auto t = std::get<comm::TaskMsg>(*comm::decode(childtask::word(m, 0b010, -1, &o)));
    CHECK(t.atk);
    CHECK_EQ(t.ax, 9);
    CHECK_EQ(t.ay, 4);
    CHECK_EQ(t.aid, 300);
    CHECK(!std::get<comm::TaskMsg>(*comm::decode(childtask::word(m, 0b010, -1))).atk);
}

PT_TEST(childtask__send_carries_the_tail_order_this_round_only)
{
    {
        FakeCt ct(12, 12, {5, 5}, 4);
        const mapping::Map m = seen_board(12, 12);
        childtask::outgoing = childtask::Order{NOW, m.idx(5, 10), 77};
        CHECK(childtask::send(ct, m, split_body(tiles(m, {{5, 8}, {5, 7}, {5, 6}, {5, 5}}), 2), NOW));
        const auto s = sonars(ct);
        CHECK_EQ(dirs_of(s), (std::vector<std::string>{"N", "S"}));
        for (const auto& x : s) {
            CHECK(x.msg.atk);
            CHECK_EQ(x.msg.ax, 5);
            CHECK_EQ(x.msg.ay, 10);
            CHECK_EQ(x.msg.aid, 77);
        }
    }
    pt::reset();
    FakeCt ct(12, 12, {5, 5}, 4);
    const mapping::Map m = seen_board(12, 12);
    childtask::outgoing = childtask::Order{NOW - 1, m.idx(5, 10), 77};   // last round's: not sent
    CHECK(childtask::send(ct, m, split_body(tiles(m, {{5, 8}, {5, 7}, {5, 6}, {5, 5}}), 2), NOW));
    for (const auto& x : sonars(ct)) CHECK(!x.msg.atk);
}

PT_TEST(childtask__send_the_order_with_child_task_off)
{
    FakeCt ct(12, 12, {5, 5}, 4);
    const mapping::Map m = seen_board(12, 12, {{10, 10}});
    hp::CHILD_TASK = false;
    childtask::outgoing = childtask::Order{NOW, m.idx(5, 10), 77};
    CHECK(childtask::send(ct, m, split_body(tiles(m, {{5, 8}, {5, 7}, {5, 6}, {5, 5}}), 2), NOW));
    const auto s = sonars(ct);
    CHECK(!s.empty());
    for (const auto& x : s) {
        CHECK(x.msg.atk);
        CHECK(!x.msg.has);   // no fog target with the child task off
    }
    pt::reset();
    FakeCt ct2(12, 12, {5, 5}, 4);
    const mapping::Map m2 = seen_board(12, 12);
    hp::CHILD_TASK = false;   // and no order: nothing, as before
    CHECK(!childtask::send(ct2, m2, split_body(tiles(m2, {{5, 8}, {5, 7}, {5, 6}, {5, 5}}), 2), NOW));
}

PT_TEST(childtask__receive_keeps_the_order)
{
    FakeCt ct(12, 12, {5, 5});
    mapping::Map m = seen_board(12, 12);
    const childtask::Order o{NOW, m.idx(9, 4), 300};
    ct.sonar_in = {childtask::word(m, 0b111, -1, &o)};
    config::DEBUG = true;
    childtask::receive(ct, m, NOW);
    CHECK_EQ(childtask::heard_order.round, NOW);
    CHECK_EQ(childtask::heard_order.target, m.idx(9, 4));
    CHECK_EQ(childtask::heard_order.id, 300);
    CHECK_EQ(ct.logs, (Strs{"TASK heard 7 none none none", "TAIL heard 300 9,4"}));
}

PT_TEST(childtask__receive_no_order_and_an_order_off_the_map)
{
    {
        FakeCt ct(12, 12, {5, 5});
        mapping::Map m = seen_board(12, 12);
        ct.sonar_in = {childtask::word(m, 0b111, m.idx(2, 2))};
        childtask::receive(ct, m, NOW);
        CHECK_EQ(childtask::heard_order.round, -1);
    }
    pt::reset();
    FakeCt ct(12, 12, {5, 5});
    mapping::Map m = seen_board(12, 12);
    ct.sonar_in = {comm::encode_task(0b111, false, 0, 0, true, 40, 3, 9)};   // x 40 off a 12-wide map
    childtask::receive(ct, m, NOW);
    CHECK_EQ(childtask::heard_order.round, -1);
}

// ---- target memory (spec 2026-10-07-child-task-memory) ----

namespace {
// The north-facing length-4 body (5, 8) .. (5, 5) split 2: the S tail slot always hits the child.
const std::vector<std::pair<int, int>> SPLIT4{{5, 8}, {5, 7}, {5, 6}, {5, 5}};
}  // namespace

PT_TEST(childtask__memory_defaults)
{
    CHECK_EQ(hp::ENEMY_IGNORE_ROUNDS, 75);
    CHECK_EQ(childtask::birth, -1);
    CHECK_EQ(childtask::team_spawn, -1);
    CHECK_EQ(childtask::parent_birth, -1);
    CHECK(childtask::sent.empty());
    childtask::birth = childtask::team_spawn = childtask::parent_birth = 3;
    childtask::sent = {1, 2};
    childtask::reset();
    CHECK_EQ(childtask::birth, -1);
    CHECK_EQ(childtask::team_spawn, -1);
    CHECK_EQ(childtask::parent_birth, -1);
    CHECK(childtask::sent.empty());
}

PT_TEST(childtask__word_carries_birth_and_spawn_block)
{
    const mapping::Map m = seen_board(30, 30);
    // atk 0: born with the birth tile in ax, ay; spawn (13, 20) is block (1, 2)
    auto t = std::get<comm::TaskMsg>(
        *comm::decode(childtask::word(m, 0b010, m.idx(7, 3), nullptr, m.idx(25, 4), m.idx(13, 20))));
    CHECK(t.has);
    CHECK(!t.atk);
    CHECK(t.born);
    CHECK_EQ(t.ax, 25);
    CHECK_EQ(t.ay, 4);
    CHECK(t.spawn_known);
    CHECK_EQ(t.sbx, 1);
    CHECK_EQ(t.sby, 2);
    // no birth, no spawn
    t = std::get<comm::TaskMsg>(*comm::decode(childtask::word(m, 0b010, -1)));
    CHECK(!t.born);
    CHECK_EQ(t.ax, 0);
    CHECK_EQ(t.ay, 0);
    CHECK(!t.spawn_known);
    CHECK_EQ(t.sbx, 0);
    CHECK_EQ(t.sby, 0);
    // atk 1: the order's tile in ax, ay, born = 0; the spawn still rides
    const childtask::Order o{NOW, m.idx(9, 4), 300};
    t = std::get<comm::TaskMsg>(*comm::decode(childtask::word(m, 0b010, -1, &o, m.idx(25, 4), m.idx(29, 29))));
    CHECK(t.atk);
    CHECK(!t.born);
    CHECK_EQ(t.ax, 9);
    CHECK_EQ(t.ay, 4);
    CHECK_EQ(t.aid, 300);
    CHECK(t.spawn_known);
    CHECK_EQ(t.sbx, 3);
    CHECK_EQ(t.sby, 3);
}

PT_TEST(childtask__block_centre_and_its_box)
{
    const mapping::Map m = seen_board(30, 30);
    const int c = childtask::block_centre(m, 1, 2);
    CHECK_EQ(c, m.idx(12, 20));
    int n = 0;   // its box is the block x 8..15, y 16..23
    for (int i = 0; i < m.n; ++i)
        if (fogclusters::in_box(m, c, i)) {
            ++n;
            CHECK(i % m.w / 8 == 1 && i / m.w / 8 == 2);
        }
    CHECK_EQ(n, 64);
    CHECK_EQ(childtask::block_centre(m, 3, 3), m.idx(28, 28));   // 8 * 3 + 4 = 28 <= w - 1: not clipped
    CHECK_EQ(childtask::block_centre(m, -1, 0), -1);
    const mapping::Map s = seen_board(12, 12);
    CHECK_EQ(childtask::block_centre(s, 1, 1), s.idx(11, 11));   // block 8..11: the clipped box is x, y 7..11
}

PT_TEST(childtask__enemy_boxes_per_candidate_and_only_early)
{
    const mapping::Map m = seen_board(30, 20);
    const int spawn = m.idx(2, 3);
    const int lr = m.idx(27, 3), tb = m.idx(2, 16), rot = m.idx(27, 16);
    CHECK_EQ(childtask::enemy_boxes(m, spawn, 1 << symmetry::FLIP_LR, 0), (std::vector<int>{lr}));   // resolved
    CHECK_EQ(childtask::enemy_boxes(m, spawn, 1 << symmetry::ROT180, 74), (std::vector<int>{rot}));
    CHECK_EQ(childtask::enemy_boxes(m, spawn, 0b110, 10), (std::vector<int>{tb, rot}));            // unresolved
    CHECK_EQ(childtask::enemy_boxes(m, spawn, 0b111, 10), (std::vector<int>{lr, tb, rot}));
    CHECK_EQ(childtask::enemy_boxes(m, spawn, 0, 10), (std::vector<int>{lr, tb, rot}));             // off: all three
    CHECK(childtask::enemy_boxes(m, spawn, 0b111, 75).empty());                                    // now >= 75
    CHECK(childtask::enemy_boxes(m, -1, 0b111, 10).empty());                                       // spawn unknown
    hp::ENEMY_IGNORE_ROUNDS = 0;
    CHECK(childtask::enemy_boxes(m, spawn, 0b111, 0).empty());
}

PT_TEST(childtask__excluded_boxes_sent_then_parent_then_enemy)
{
    const mapping::Map m = seen_board(30, 20);
    CHECK(childtask::excluded_boxes(m, 10).empty());   // fresh: nothing
    childtask::sent = {m.idx(10, 10), m.idx(4, 4)};
    childtask::parent_birth = m.idx(1, 1);
    childtask::team_spawn = m.idx(2, 3);
    symmetry::sym.candidates = 1 << symmetry::FLIP_TB;
    CHECK_EQ(childtask::excluded_boxes(m, 10),
             (std::vector<int>{m.idx(10, 10), m.idx(4, 4), m.idx(1, 1), m.idx(2, 16)}));
    CHECK_EQ(childtask::excluded_boxes(m, 75), (std::vector<int>{m.idx(10, 10), m.idx(4, 4), m.idx(1, 1)}));
}

PT_TEST(childtask__send_records_only_a_sent_target_and_the_next_skips_its_box)
{
    // fog: a 12 x 12 block (36 points) on a 30 x 30 board
    FakeCt ct(30, 30, {5, 5}, 4);
    std::vector<std::pair<int, int>> fog;
    for (int y = 14; y < 26; ++y)
        for (int x = 14; x < 26; ++x) fog.push_back({x, y});
    const mapping::Map m = seen_board(30, 30, fog);
    CHECK(childtask::send(ct, m, split_body(tiles(m, SPLIT4), 2), NOW));
    CHECK_EQ(childtask::sent.size(), std::size_t{1});
    const int first = childtask::sent.at(0);
    CHECK(sonars(ct).at(0).msg.has);
    CHECK_EQ(m.idx(sonars(ct).at(0).msg.x, sonars(ct).at(0).msg.y), first);
    // a miss (the bent cut: no ray hits) records nothing
    CHECK(!childtask::send(ct, m, split_body(tiles(m, {{4, 7}, {5, 7}, {5, 6}, {5, 5}}), 1), NOW));
    CHECK_EQ(childtask::sent.size(), std::size_t{1});
    // the next send skips box(first)
    ct.sent.clear();
    config::DEBUG = true;
    CHECK(childtask::send(ct, m, split_body(tiles(m, SPLIT4), 2), NOW));
    CHECK_EQ(childtask::sent.size(), std::size_t{2});
    CHECK(!fogclusters::in_box(m, first, childtask::sent.at(1)));
    CHECK_EQ(ct.logs.at(1).rfind("TASK boxes 1 none none - 36 ", 0), std::size_t{0});
}

PT_TEST(childtask__send_no_target_records_nothing)
{
    // nothing unexplored: has = 0, nothing recorded
    {
        FakeCt ct(12, 12, {5, 5}, 4);
        const mapping::Map m = seen_board(12, 12);
        CHECK(childtask::send(ct, m, split_body(tiles(m, SPLIT4), 2), NOW));
        CHECK(childtask::sent.empty());
    }
    // the child task off (a tail-attack order still sends): no target, nothing recorded
    pt::reset();
    FakeCt ct(12, 12, {5, 5}, 4);
    const mapping::Map m = seen_board(12, 12, {{10, 10}});
    hp::CHILD_TASK = false;
    childtask::outgoing = childtask::Order{NOW, m.idx(5, 10), 77};
    CHECK(childtask::send(ct, m, split_body(tiles(m, SPLIT4), 2), NOW));
    CHECK(childtask::sent.empty());
}

PT_TEST(childtask__send_all_fog_boxed_sends_no_target)
{
    // fog (20..23, 20..23): 4 points, all inside the box of any one of them
    FakeCt ct(30, 30, {5, 5}, 4);
    std::vector<std::pair<int, int>> fog;
    for (int y = 20; y < 24; ++y)
        for (int x = 20; x < 24; ++x) fog.push_back({x, y});
    const mapping::Map m = seen_board(30, 30, fog);
    CHECK(childtask::send(ct, m, split_body(tiles(m, SPLIT4), 2), NOW));
    CHECK_EQ(childtask::sent.size(), std::size_t{1});
    ct.sent.clear();
    config::DEBUG = true;
    CHECK(childtask::send(ct, m, split_body(tiles(m, SPLIT4), 2), NOW));   // still sent: the symmetry, no target
    for (const auto& x : sonars(ct)) CHECK(!x.msg.has);
    CHECK_EQ(childtask::sent.size(), std::size_t{1});
    CHECK_EQ(ct.logs.at(0), std::string("TASK sent NS none 7"));
    CHECK_EQ(ct.logs.at(1), std::string("TASK boxes 1 none none - 4 0"));
}

PT_TEST(childtask__send_skips_the_parent_birth_box)
{
    // fog: two 4-point blobs; the parent's birth box covers the one the target would be in
    FakeCt ct(30, 30, {5, 5}, 4);
    const mapping::Map m = seen_board(30, 30, {{20, 20}, {22, 20}, {20, 22}, {22, 22}, {0, 20}});
    hp::TASK_K = 1;
    CHECK(childtask::send(ct, m, split_body(tiles(m, SPLIT4), 2), NOW));
    const int unboxed = childtask::sent.at(0);
    CHECK(unboxed % m.w >= 20);
    pt::reset();
    FakeCt ct2(30, 30, {5, 5}, 4);
    hp::TASK_K = 1;
    childtask::parent_birth = m.idx(21, 21);
    config::DEBUG = true;
    CHECK(childtask::send(ct2, m, split_body(tiles(m, SPLIT4), 2), NOW));
    CHECK_EQ(childtask::sent.at(0), m.idx(0, 20));
    CHECK_EQ(ct2.logs.at(1), std::string("TASK boxes 0 21,21 none - 5 1"));
}

PT_TEST(childtask__send_skips_the_enemy_spawn_box_only_before_ignore_rounds)
{
    // our team spawn (2, 2); FLIP_LR resolved: the enemy's is (27, 2), its box x 23..29, y 0..5 holds the 9-point
    // fog blob; a lone fog point (0, 20) is the only other. Their mirrors (odd x: never points) are fog too, so the
    // resolved symmetry keeps them.
    std::vector<std::pair<int, int>> fog{{0, 20}, {29, 20}};
    for (int y = 0; y < 6; ++y)
        for (int x = 24; x < 30; ++x) fog.push_back({x, y});
    for (int y : {0, 2, 4})
        for (int x : {1, 3, 5}) fog.push_back({x, y});
    for (int now : {50, 74, 75}) {
        pt::reset();
        FakeCt ct(30, 30, {5, 5}, 4);
        const mapping::Map m = seen_board(30, 30, fog, now);
        symmetry::sym.candidates = 1 << symmetry::FLIP_LR;
        childtask::team_spawn = m.idx(2, 2);
        config::DEBUG = true;
        CHECK(childtask::send(ct, m, split_body(tiles(m, SPLIT4), 2), now));
        if (now < 75) {
            CHECK_EQ(childtask::sent.at(0), m.idx(0, 20));
            CHECK_EQ(ct.logs.at(1), std::string("TASK boxes 0 none 2,2 27,2 10 1"));
        } else {
            CHECK(childtask::sent.at(0) % m.w >= 24);
            CHECK_EQ(ct.logs.at(1), std::string("TASK boxes 0 none 2,2 - 10 10"));
        }
    }
    // unresolved (FLIP_LR or ROT180): both mirrors boxed; ROT180's (27, 27) holds no fog here
    pt::reset();
    FakeCt ct(30, 30, {5, 5}, 4);
    const mapping::Map m = seen_board(30, 30, fog, 50);
    symmetry::sym.candidates = (1 << symmetry::FLIP_LR) | (1 << symmetry::ROT180);
    childtask::team_spawn = m.idx(2, 2);
    config::DEBUG = true;
    CHECK(childtask::send(ct, m, split_body(tiles(m, SPLIT4), 2), 50));
    CHECK_EQ(ct.logs.at(1), std::string("TASK boxes 0 none 2,2 27,2;27,27 10 1"));
    // symmetry off (candidates 0): all three
    pt::reset();
    FakeCt ct3(30, 30, {5, 5}, 4);
    symmetry::sym.candidates = 0;
    childtask::team_spawn = m.idx(2, 2);
    config::DEBUG = true;
    CHECK(childtask::send(ct3, m, split_body(tiles(m, SPLIT4), 2), 50));
    CHECK_EQ(ct3.logs.at(1), std::string("TASK boxes 0 none 2,2 27,2;2,27;27,27 10 1"));
}

PT_TEST(childtask__send_carries_our_birth_and_spawn_also_with_child_task_off)
{
    FakeCt ct(30, 30, {5, 5}, 4);
    const mapping::Map m = seen_board(30, 30);
    childtask::birth = m.idx(5, 9);
    childtask::team_spawn = m.idx(17, 9);
    hp::CHILD_TASK = false;
    childtask::outgoing = childtask::Order{NOW, m.idx(5, 10), 77};
    CHECK(childtask::send(ct, m, split_body(tiles(m, SPLIT4), 2), NOW));
    for (const auto& x : sonars(ct)) {
        CHECK(x.msg.atk);     // the order wins ax, ay: no birth tile
        CHECK(!x.msg.born);
        CHECK(x.msg.spawn_known);
        CHECK_EQ(x.msg.sbx, 2);
        CHECK_EQ(x.msg.sby, 1);
    }
    pt::reset();
    FakeCt ct2(30, 30, {5, 5}, 4);
    childtask::birth = m.idx(5, 9);   // a child that heard no TASK: no spawn
    CHECK(childtask::send(ct2, m, split_body(tiles(m, SPLIT4), 2), NOW));
    for (const auto& x : sonars(ct2)) {
        CHECK(x.msg.born);
        CHECK_EQ(x.msg.ax, 5);
        CHECK_EQ(x.msg.ay, 9);
        CHECK(!x.msg.spawn_known);
    }
}

PT_TEST(childtask__receive_child_keeps_birth_parent_birth_and_spawn_block)
{
    FakeCt ct(30, 30, {7, 9}, 3, 5);   // id 5: not the queen
    const mapping::Map m = seen_board(30, 30);
    ct.sonar_in = {childtask::word(m, 0b111, m.idx(9, 4), nullptr, m.idx(20, 21), m.idx(13, 20))};
    config::DEBUG = true;
    childtask::receive(ct, m, NOW);
    CHECK_EQ(childtask::birth, m.idx(7, 9));
    CHECK_EQ(childtask::parent_birth, m.idx(20, 21));
    CHECK_EQ(childtask::team_spawn, m.idx(12, 20));   // the centre of block (1, 2)
    CHECK(childtask::sent.empty());                    // a child does not inherit its parent's sent
    CHECK_EQ(ct.logs, (Strs{"TASK heard 7 9,4 20,21 12,20"}));
}

PT_TEST(childtask__receive_child_with_no_task_or_an_order_word)
{
    {
        FakeCt ct(30, 30, {7, 9}, 3, 5);
        const mapping::Map m = seen_board(30, 30);
        childtask::receive(ct, m, 10);
        CHECK_EQ(childtask::birth, m.idx(7, 9));
        CHECK_EQ(childtask::parent_birth, -1);
        CHECK_EQ(childtask::team_spawn, -1);
        CHECK(childtask::excluded_boxes(m, 10).empty());   // no parent box, no enemy boxes
    }
    // a tail-attack word: ax, ay are the order, no parent birth; the spawn still counts
    pt::reset();
    FakeCt ct(30, 30, {7, 9}, 3, 5);
    const mapping::Map m = seen_board(30, 30);
    const childtask::Order o{NOW, m.idx(9, 4), 300};
    ct.sonar_in = {childtask::word(m, 0b111, -1, &o, m.idx(20, 21), m.idx(13, 20))};
    config::DEBUG = true;
    childtask::receive(ct, m, NOW);
    CHECK_EQ(childtask::parent_birth, -1);
    CHECK_EQ(childtask::team_spawn, m.idx(12, 20));
    CHECK_EQ(ct.logs, (Strs{"TASK heard 7 none none 12,20", "TAIL heard 300 9,4"}));
    // spawn unknown in the word: -1
    pt::reset();
    FakeCt ct2(30, 30, {7, 9}, 3, 5);
    ct2.sonar_in = {childtask::word(m, 0b111, -1, nullptr, m.idx(20, 21), -1)};
    childtask::receive(ct2, m, NOW);
    CHECK_EQ(childtask::parent_birth, m.idx(20, 21));
    CHECK_EQ(childtask::team_spawn, -1);
}

PT_TEST(childtask__receive_birth_tile_off_the_map_is_none)
{
    FakeCt ct(12, 12, {5, 5}, 3, 5);
    const mapping::Map m = seen_board(12, 12);
    ct.sonar_in = {comm::encode_task(0b111, false, 0, 0, false, 40, 3, 0, true, false, 0, 0)};
    childtask::receive(ct, m, NOW);
    CHECK_EQ(childtask::parent_birth, -1);
}

PT_TEST(childtask__receive_starter_spawn_is_its_own_start_tile)
{
    // revision 2: a starter (first turn at round 0, no TASK word) is its lineage's root: the queen and any other id
    for (int id : {0, 1, 5}) {
        pt::reset();
        FakeCt ct(30, 30, {3, 4}, 3, id);
        const mapping::Map m = seen_board(30, 30);
        childtask::receive(ct, m, 0);
        CHECK_EQ(childtask::birth, m.idx(3, 4));
        CHECK_EQ(childtask::team_spawn, m.idx(3, 4));
        CHECK_EQ(childtask::parent_birth, -1);
    }
}

PT_TEST(childtask__receive_no_word_after_round_zero_has_no_spawn)
{
    // the rule is round-based: a non-queen at round 5, and the queen at a later first turn (not in games), both -1
    for (int id : {5, 0}) {
        pt::reset();
        FakeCt ct(30, 30, {3, 4}, 3, id);
        const mapping::Map m = seen_board(30, 30);
        childtask::receive(ct, m, 5);
        CHECK_EQ(childtask::birth, m.idx(3, 4));
        CHECK_EQ(childtask::team_spawn, -1);
    }
}

PT_TEST(childtask__receive_round_zero_word_takes_the_spawn_from_the_word)
{
    // a round-0 dragon that hears a TASK word behaves like a child, the queen included
    for (int id : {0, 5}) {
        pt::reset();
        FakeCt ct(30, 30, {3, 4}, 3, id);
        const mapping::Map m = seen_board(30, 30);
        ct.sonar_in = {childtask::word(m, 0b111, -1, nullptr, -1, m.idx(13, 20))};
        childtask::receive(ct, m, 0);
        CHECK_EQ(childtask::team_spawn, m.idx(12, 20));
    }
    // spawn unknown in the word: -1, not the birth tile
    pt::reset();
    FakeCt ct(30, 30, {3, 4}, 3, 5);
    const mapping::Map m = seen_board(30, 30);
    ct.sonar_in = {childtask::word(m, 0b111, -1, nullptr, m.idx(20, 21), -1)};
    childtask::receive(ct, m, 0);
    CHECK_EQ(childtask::team_spawn, -1);
    CHECK_EQ(childtask::parent_birth, m.idx(20, 21));
}
