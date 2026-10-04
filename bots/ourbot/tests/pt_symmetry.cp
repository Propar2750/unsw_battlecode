// Tests for symmetry.cpp (spec docs/specs/2026-10-04-symmetry.md). Most drive symmetry::sym.update on a Map
// whose arrays are set directly ("in view" = last_seen == now); the mapping re-read tests use FakeCt + m.update.
#include "check.hh"
#include "mapping.hpp"
#include "pt_fake.hh"
#include "symmetry.hpp"

using namespace pt;
using mapping::E;
using mapping::N;
using mapping::S;
using mapping::W;
using symmetry::FLIP_LR;
using symmetry::FLIP_TB;
using symmetry::ROT180;

namespace {

std::size_t slot(const mapping::Map& m, int x, int y, int d) { return static_cast<std::size_t>(m.idx(x, y) * 4 + d); }
std::size_t at(const mapping::Map& m, int x, int y) { return static_cast<std::size_t>(m.idx(x, y)); }

// Every field symmetry may write, to check that an update left the map alone.
struct Snapshot {
    std::vector<int> edge, portal_id, nbr, spawns, next_spawn, last_seen, pearl;
    std::set<int> pearl_tiles;
    explicit Snapshot(const mapping::Map& m)
        : edge(m.edge), portal_id(m.portal_id), nbr(m.nbr), spawns(m.spawns), next_spawn(m.next_spawn),
          last_seen(m.last_seen), pearl(m.pearl), pearl_tiles(m.pearl_tiles)
    {
    }
    bool operator==(const Snapshot&) const = default;
};

// Tile (x, y) seen on round r with all four edges open.
void see_open(mapping::Map& m, int x, int y, int r)
{
    m.last_seen[at(m, x, y)] = r;
    for (int d = 0; d < 4; ++d) m.set_edge(m.idx(x, y), d, 1, -1);
}

}  // namespace

// ---- mirror_idx / mirror_dir ----

PT_TEST(symmetry__mirror_idx_each_mapping)
{
    mapping::Map even(6, 4), odd(5, 3);
    CHECK_EQ(symmetry::mirror_idx(even, FLIP_LR, even.idx(1, 2)), even.idx(4, 2));
    CHECK_EQ(symmetry::mirror_idx(even, FLIP_TB, even.idx(1, 2)), even.idx(1, 1));
    CHECK_EQ(symmetry::mirror_idx(even, ROT180, even.idx(1, 2)), even.idx(4, 1));
    CHECK_EQ(symmetry::mirror_idx(odd, FLIP_LR, odd.idx(0, 0)), odd.idx(4, 0));
    CHECK_EQ(symmetry::mirror_idx(odd, FLIP_TB, odd.idx(0, 0)), odd.idx(0, 2));
    CHECK_EQ(symmetry::mirror_idx(odd, ROT180, odd.idx(0, 0)), odd.idx(4, 2));
    // odd dims: the middle column / row / tile is its own mirror
    CHECK_EQ(symmetry::mirror_idx(odd, FLIP_LR, odd.idx(2, 0)), odd.idx(2, 0));
    CHECK_EQ(symmetry::mirror_idx(odd, FLIP_TB, odd.idx(3, 1)), odd.idx(3, 1));
    CHECK_EQ(symmetry::mirror_idx(odd, ROT180, odd.idx(2, 1)), odd.idx(2, 1));
    // even dims under ROT180: no tile is its own mirror
    for (int i = 0; i < even.n; ++i) CHECK(symmetry::mirror_idx(even, ROT180, i) != i);
    // every mapping is its own inverse
    for (const mapping::Map* m : {&even, &odd})
        for (int c = 0; c < 3; ++c)
            for (int i = 0; i < m->n; ++i) CHECK_EQ(symmetry::mirror_idx(*m, c, symmetry::mirror_idx(*m, c, i)), i);
}

PT_TEST(symmetry__mirror_dir_tables)
{
    CHECK_EQ((std::vector<int>{symmetry::mirror_dir(FLIP_LR, N), symmetry::mirror_dir(FLIP_LR, E),
                               symmetry::mirror_dir(FLIP_LR, S), symmetry::mirror_dir(FLIP_LR, W)}),
             (std::vector<int>{N, W, S, E}));
    CHECK_EQ((std::vector<int>{symmetry::mirror_dir(FLIP_TB, N), symmetry::mirror_dir(FLIP_TB, E),
                               symmetry::mirror_dir(FLIP_TB, S), symmetry::mirror_dir(FLIP_TB, W)}),
             (std::vector<int>{S, E, N, W}));
    CHECK_EQ((std::vector<int>{symmetry::mirror_dir(ROT180, N), symmetry::mirror_dir(ROT180, E),
                               symmetry::mirror_dir(ROT180, S), symmetry::mirror_dir(ROT180, W)}),
             (std::vector<int>{S, W, N, E}));
}

// The mirror of an edge slot is a real edge: the tile across the mirrored edge is the mirror of the tile across
// the original edge. Holds on every slot, wrap-around borders included, odd and even dims.
PT_TEST(symmetry__mirror_slot_is_the_mirrored_physical_edge)
{
    for (const auto& [w, h] : std::vector<XY>{{6, 4}, {5, 3}, {7, 6}}) {
        mapping::Map m(w, h);
        for (int c = 0; c < 3; ++c)
            for (int i = 0; i < m.n; ++i)
                for (int d = 0; d < 4; ++d) {
                    const int mi = symmetry::mirror_idx(m, c, i), md = symmetry::mirror_dir(c, d);
                    CHECK_EQ(m.geo(mi * 4 + md), symmetry::mirror_idx(m, c, m.geo(i * 4 + d)));
                }
    }
}

PT_TEST(symmetry__wrap_border_edge_mirrors_onto_itself)
{
    mapping::Map m(6, 4);
    // FLIP_LR: E of (5, 1) -> W of (0, 1), the same physical edge (5,1)-(0,1) seen from the other tile
    CHECK_EQ(symmetry::mirror_idx(m, FLIP_LR, m.idx(5, 1)), m.idx(0, 1));
    CHECK_EQ(symmetry::mirror_dir(FLIP_LR, E), W);
    CHECK_EQ(m.geo(m.idx(0, 1) * 4 + W), m.idx(5, 1));
    // FLIP_TB: N of (2, 0) -> S of (2, 3), the same physical edge (2,0)-(2,3)
    CHECK_EQ(symmetry::mirror_idx(m, FLIP_TB, m.idx(2, 0)), m.idx(2, 3));
    CHECK_EQ(symmetry::mirror_dir(FLIP_TB, N), S);
    CHECK_EQ(m.geo(m.idx(2, 3) * 4 + S), m.idx(2, 0));
    // ROT180: E of (5, 0) -> W of (0, 3): a different edge (the map is 4 high)
    CHECK_EQ(symmetry::mirror_idx(m, ROT180, m.idx(5, 0)), m.idx(0, 3));
    CHECK_EQ(symmetry::mirror_dir(ROT180, E), W);
}

// ---- narrowing down ----

PT_TEST(symmetry__kelp_vs_open_drops_exactly_that_candidate)
{
    mapping::Map m(8, 6);
    const int now = 5;
    m.last_seen[at(m, 1, 1)] = now;
    m.set_edge(m.idx(1, 1), E, 2, -1);                   // kelp E of (1, 1)
    m.set_edge(m.idx(6, 1), W, 1, -1);                   // FLIP_LR mirror: open
    m.set_edge(m.idx(1, 4), E, 2, -1);                   // FLIP_TB mirror: kelp (agrees)
    // ROT180 mirror W of (6, 4): unknown
    symmetry::sym.update(m, now);
    CHECK_EQ(symmetry::sym.candidates, (1 << FLIP_TB) | (1 << ROT180));
    CHECK_EQ(symmetry::sym.resolved(), -1);
    CHECK_EQ(symmetry::sym.resolved_round, -1);
    // next turn: the ROT180 mirror is seen open, while (1, 1) is no longer in view
    m.last_seen[at(m, 6, 4)] = now + 1;
    m.set_edge(m.idx(6, 4), W, 1, -1);
    symmetry::sym.update(m, now + 1);
    CHECK_EQ(symmetry::sym.candidates, 1 << FLIP_TB);
    CHECK_EQ(symmetry::sym.resolved(), FLIP_TB);
    CHECK_EQ(symmetry::sym.resolved_round, now + 1);
}

PT_TEST(symmetry__spawn_flag_mismatch_drops)
{
    mapping::Map m(8, 6);
    const int now = 5;
    m.last_seen[at(m, 1, 1)] = now;
    m.spawns[at(m, 1, 1)] = 1;
    m.spawns[at(m, 6, 1)] = 2;                           // FLIP_LR mirror never spawns
    m.spawns[at(m, 1, 4)] = 1;                           // FLIP_TB mirror spawns; ROT180 mirror unknown
    symmetry::sym.update(m, now);
    CHECK_EQ(symmetry::sym.candidates, (1 << FLIP_TB) | (1 << ROT180));
}

PT_TEST(symmetry__unknown_never_drops)
{
    mapping::Map m(8, 6);
    const int now = 5;
    see_open(m, 1, 1, now);
    m.spawns[at(m, 1, 1)] = 2;
    symmetry::sym.update(m, now);                        // every mirror fact is unknown
    CHECK_EQ(symmetry::sym.candidates, 0b111);
}

PT_TEST(symmetry__portal_ids_are_never_compared)
{
    mapping::Map m(8, 6);
    const int now = 5;
    m.last_seen[at(m, 1, 1)] = now;
    m.set_edge(m.idx(1, 1), E, 3, 3);                    // portal id 3
    m.set_edge(m.idx(6, 1), W, 3, 7);                    // FLIP_LR mirror: portal id 7
    m.set_edge(m.idx(6, 4), W, 1, -1);                   // ROT180 mirror: open, a real mismatch
    symmetry::sym.update(m, now);
    CHECK_EQ(symmetry::sym.candidates, (1 << FLIP_LR) | (1 << FLIP_TB));
}

PT_TEST(symmetry__tiles_out_of_view_are_not_compared)
{
    mapping::Map m(8, 6);
    m.last_seen[at(m, 1, 1)] = 3;                        // seen, but not this turn
    m.set_edge(m.idx(1, 1), E, 2, -1);
    m.set_edge(m.idx(6, 1), W, 1, -1);
    symmetry::sym.update(m, 5);
    CHECK_EQ(symmetry::sym.candidates, 0b111);
}

// ---- ambiguous / off ----

PT_TEST(symmetry__ambiguous_leaves_map_unchanged)
{
    mapping::Map m(8, 6);
    const int now = 5;
    see_open(m, 1, 1, now);
    m.spawns[at(m, 1, 1)] = 1;
    m.next_spawn[at(m, 1, 1)] = 9;
    m.pearl_tiles.insert(m.idx(1, 1));
    m.set_edge(m.idx(1, 1), E, 3, 4);
    m.set_edge(m.idx(3, 3), N, 3, 4);                    // a full portal pair
    m.last_seen[at(m, 6, 4)] = now;                      // ROT180 mirror of (1, 1): kelp N, a mismatch
    m.set_edge(m.idx(6, 4), N, 2, -1);
    const Snapshot before(m);
    symmetry::sym.update(m, now);
    CHECK_EQ(symmetry::sym.candidates, (1 << FLIP_LR) | (1 << FLIP_TB));
    CHECK_EQ(symmetry::sym.resolved(), -1);
    CHECK(Snapshot(m) == before);
}

PT_TEST(symmetry__mask_hits_zero_turns_off_without_filling)
{
    mapping::Map m(8, 6);
    const int now = 5;
    m.last_seen[at(m, 1, 1)] = now;
    m.set_edge(m.idx(1, 1), N, 2, -1);                   // kelp N of (1, 1)
    m.set_edge(m.idx(6, 1), N, 1, -1);                   // FLIP_LR mirror open
    m.set_edge(m.idx(1, 4), S, 1, -1);                   // FLIP_TB mirror open
    m.set_edge(m.idx(6, 4), S, 1, -1);                   // ROT180 mirror open
    m.spawns[at(m, 1, 1)] = 1;
    m.next_spawn[at(m, 1, 1)] = 9;
    const Snapshot before(m);
    symmetry::sym.update(m, now);
    CHECK_EQ(symmetry::sym.candidates, 0);
    CHECK_EQ(symmetry::sym.resolved(), -1);
    CHECK_EQ(symmetry::sym.resolved_round, -1);
    CHECK_EQ(symmetry::sym.off_round, now);
    CHECK(Snapshot(m) == before);
    // off for good: later turns change nothing, not even off_round
    see_open(m, 3, 3, now + 1);
    const Snapshot later(m);
    symmetry::sym.update(m, now + 1);
    CHECK(Snapshot(m) == later);
    CHECK_EQ(symmetry::sym.off_round, now);
}

PT_TEST(symmetry__candidates_zero_is_a_noop)
{
    mapping::Map m(8, 6);
    see_open(m, 1, 1, 5);
    m.spawns[at(m, 1, 1)] = 1;
    m.next_spawn[at(m, 1, 1)] = 9;
    m.set_edge(m.idx(1, 1), E, 3, 4);
    m.set_edge(m.idx(3, 3), N, 3, 4);
    symmetry::sym.candidates = 0;
    const Snapshot before(m);
    symmetry::sym.update(m, 5);
    CHECK(Snapshot(m) == before);
    CHECK_EQ(symmetry::sym.resolved_round, -1);
    CHECK_EQ(symmetry::sym.off_round, -1);               // only the turn the mask drops to 0 sets it
}

// ---- resolution: edges ----

PT_TEST(symmetry__resolution_backfills_open_and_kelp_edges)
{
    mapping::Map m(8, 6);
    // (1, 1) seen on round 3 (not in view now): N open, E kelp, S open, W kelp
    m.last_seen[at(m, 1, 1)] = 3;
    m.set_edge(m.idx(1, 1), N, 1, -1);
    m.set_edge(m.idx(1, 1), E, 2, -1);
    m.set_edge(m.idx(1, 1), S, 1, -1);
    m.set_edge(m.idx(1, 1), W, 2, -1);
    m.set_edge(m.idx(6, 1), S, 2, -1);                   // the mirror's S is already known (kelp): kept
    // (2, 3)-(2, 4) is known but neither tile was ever seen: not a source
    m.set_edge(m.idx(2, 3), S, 1, -1);
    symmetry::sym.candidates = 1 << FLIP_LR;
    symmetry::sym.update(m, 5);
    CHECK_EQ(symmetry::sym.resolved(), FLIP_LR);
    CHECK_EQ(symmetry::sym.resolved_round, 5);
    // N of (6, 1) open, nbr on both sides
    CHECK_EQ(m.edge[slot(m, 6, 1, N)], 1);
    CHECK_EQ(m.nbr[slot(m, 6, 1, N)], m.idx(6, 0));
    CHECK_EQ(m.edge[slot(m, 6, 0, S)], 1);
    CHECK_EQ(m.nbr[slot(m, 6, 0, S)], m.idx(6, 1));
    // E of (1, 1) kelp -> W of (6, 1) kelp (and E of (5, 1))
    CHECK_EQ(m.edge[slot(m, 6, 1, W)], 2);
    CHECK_EQ(m.nbr[slot(m, 6, 1, W)], -1);
    CHECK_EQ(m.edge[slot(m, 5, 1, E)], 2);
    CHECK_EQ(m.nbr[slot(m, 5, 1, E)], -1);
    // W of (1, 1) kelp -> E of (6, 1) kelp (and W of (7, 1))
    CHECK_EQ(m.edge[slot(m, 6, 1, E)], 2);
    CHECK_EQ(m.edge[slot(m, 7, 1, W)], 2);
    // the known mirror edge is not overwritten
    CHECK_EQ(m.edge[slot(m, 6, 1, S)], 2);
    CHECK_EQ(m.nbr[slot(m, 6, 1, S)], -1);
    CHECK_EQ(m.edge[slot(m, 6, 2, N)], 2);
    // the unseen tiles' edge is not copied
    CHECK_EQ(m.edge[slot(m, 5, 3, S)], 0);
    CHECK_EQ(m.edge[slot(m, 5, 4, N)], 0);
    // last_seen of the mirror is never written
    CHECK_EQ(m.last_seen[at(m, 6, 1)], -1);
}

PT_TEST(symmetry__after_resolution_only_tiles_in_view_fill)
{
    mapping::Map m(8, 6);
    symmetry::sym.candidates = 1 << FLIP_LR;
    symmetry::sym.update(m, 5);                          // resolves on an empty map
    CHECK_EQ(symmetry::sym.resolved_round, 5);
    m.last_seen[at(m, 1, 1)] = 4;                        // old reading, appeared after resolution: not a source
    m.set_edge(m.idx(1, 1), N, 2, -1);
    see_open(m, 2, 3, 6);                                // in view on round 6
    symmetry::sym.update(m, 6);
    CHECK_EQ(symmetry::sym.resolved_round, 5);
    CHECK_EQ(m.edge[slot(m, 6, 1, N)], 0);
    for (int d = 0; d < 4; ++d) CHECK_EQ(m.edge[slot(m, 5, 3, d)], 1);
}

PT_TEST(symmetry__axis_tile_fills_its_own_other_side)
{
    mapping::Map m(7, 5);                                // FLIP_LR axis is column 3
    m.last_seen[at(m, 3, 2)] = 5;
    m.set_edge(m.idx(3, 2), E, 2, -1);                   // W of (3, 2) unknown
    m.set_edge(m.idx(3, 2), N, 1, -1);                   // N mirrors onto itself: nothing to do
    symmetry::sym.candidates = 1 << FLIP_LR;
    symmetry::sym.update(m, 5);
    CHECK_EQ(m.edge[slot(m, 3, 2, W)], 2);
    CHECK_EQ(m.edge[slot(m, 2, 2, E)], 2);
    CHECK_EQ(m.edge[slot(m, 3, 2, N)], 1);
    CHECK_EQ(m.nbr[slot(m, 3, 2, N)], m.idx(3, 1));
}

PT_TEST(symmetry__wrap_border_edge_is_its_own_mirror)
{
    mapping::Map m(8, 6);
    m.last_seen[at(m, 7, 2)] = 5;
    m.set_edge(m.idx(7, 2), E, 2, -1);                   // (7, 2)-(0, 2), wrapping
    const Snapshot before(m);
    symmetry::sym.candidates = 1 << FLIP_LR;
    symmetry::sym.update(m, 5);
    CHECK(Snapshot(m) == before);                        // its FLIP_LR mirror is itself, already known
}

// ---- resolution: portals ----

PT_TEST(symmetry__portal_fills_as_unknown_id)
{
    mapping::Map m(8, 6);
    m.last_seen[at(m, 1, 1)] = 5;
    m.set_edge(m.idx(1, 1), E, 3, 4);                    // one endpoint of id 4, partner unseen
    symmetry::sym.candidates = 1 << FLIP_LR;
    symmetry::sym.update(m, 5);
    for (const std::size_t s : {slot(m, 6, 1, W), slot(m, 5, 1, E)}) {
        CHECK_EQ(m.edge[s], 3);
        CHECK_EQ(m.portal_id[s], symmetry::PORTAL_ID_UNKNOWN);
        CHECK_EQ(m.nbr[s], -2);
    }
    CHECK(!m._portals.contains(symmetry::PORTAL_ID_UNKNOWN));
    CHECK_EQ(m._portals.size(), 1u);
}

// For every mapping and both edge orientations: a real pair A-B makes the mirror pair A'-B' linked exactly as if
// we had seen A' and B' with a real id (a second Map registers them through set_edge on the mirror's own sides,
// so the S/E -> N/W re-canonicalisation is checked against _register_portal's).
PT_TEST(symmetry__portal_pair_pass_links_the_mirror_pair)
{
    for (int c = 0; c < 3; ++c)
        for (const int d : {N, W}) {
            pt::reset();
            mapping::Map m(8, 6), ref(8, 6);
            const XY a{1, 1}, b{2, 4};
            for (const XY& t : {a, b}) {
                m.last_seen[at(m, t.first, t.second)] = 5;
                m.set_edge(m.idx(t.first, t.second), d, 3, 4);
                ref.set_edge(ref.idx(t.first, t.second), d, 3, 4);
            }
            for (const XY& t : {a, b})
                ref.set_edge(symmetry::mirror_idx(ref, c, ref.idx(t.first, t.second)), symmetry::mirror_dir(c, d), 3, 9);
            symmetry::sym.candidates = 1 << c;
            symmetry::sym.update(m, 5);
            if (!(m.edge == ref.edge && m.nbr == ref.nbr)) std::fprintf(stderr, "mapping %d, side %d\n", c, d);
            CHECK(m.edge == ref.edge);
            CHECK(m.nbr == ref.nbr);
            // idempotent: a second turn writes the same values
            symmetry::sym.update(m, 6);
            CHECK(m.nbr == ref.nbr);
        }
}

PT_TEST(symmetry__portal_pair_linked_without_seeing_its_tiles)
{
    // The pair's tiles are not seen (no fill_from): the pass itself writes the unknown endpoints and links them.
    mapping::Map m(8, 6), ref(8, 6);
    m.set_edge(m.idx(1, 1), N, 3, 4);
    m.set_edge(m.idx(2, 4), N, 3, 4);
    ref.set_edge(ref.idx(1, 1), N, 3, 4);
    ref.set_edge(ref.idx(2, 4), N, 3, 4);
    ref.set_edge(ref.idx(1, 4), S, 3, 9);                // FLIP_TB mirrors, from their S sides
    ref.set_edge(ref.idx(2, 1), S, 3, 9);
    symmetry::sym.candidates = 1 << FLIP_TB;
    symmetry::sym.update(m, 5);
    CHECK(m.edge == ref.edge);
    CHECK(m.nbr == ref.nbr);
    CHECK_EQ(m.portal_id[slot(m, 1, 5, N)], symmetry::PORTAL_ID_UNKNOWN);
    CHECK_EQ(m.portal_id[slot(m, 1, 4, S)], symmetry::PORTAL_ID_UNKNOWN);
}

PT_TEST(symmetry__self_mirror_pair_is_unchanged)
{
    mapping::Map m(8, 6);
    m.set_edge(m.idx(1, 1), N, 3, 4);                    // FLIP_LR: N of (1, 1) <-> N of (6, 1)
    m.set_edge(m.idx(6, 1), N, 3, 4);
    const Snapshot before(m);
    symmetry::sym.candidates = 1 << FLIP_LR;
    symmetry::sym.update(m, 5);
    CHECK(Snapshot(m) == before);
}

// ---- resolution: spawn flags and pearl timing ----

PT_TEST(symmetry__pearl_timing_copied_to_unseen_mirror)
{
    mapping::Map m(8, 6);
    const int now = 20;
    const std::size_t i = at(m, 1, 1), mi = at(m, 6, 1);
    m.last_seen[i] = now;
    m.spawns[i] = 1;
    m.next_spawn[i] = 25;
    m.pearl_tiles.insert(m.idx(1, 1));
    symmetry::sym.candidates = 1 << FLIP_LR;
    symmetry::sym.update(m, now);
    CHECK_EQ(m.spawns[mi], 1);
    CHECK_EQ(m.next_spawn[mi], 25);
    CHECK(m.pearl_tiles.count(m.idx(6, 1)) == 1);
    CHECK_EQ(m.pearl[mi], 0);
    CHECK_EQ(m.last_seen[mi], -1);
    CHECK(!m.probable_pearl(m.idx(6, 1), 24));
    CHECK(m.probable_pearl(m.idx(6, 1), 25));            // the shared countdown passes: probably a pearl there
}

PT_TEST(symmetry__pearl_timing_newer_reading_replaces_pending_countdown)
{
    mapping::Map m(8, 6);
    const int now = 20;
    const std::size_t i = at(m, 1, 1), mi = at(m, 6, 1);
    m.last_seen[i] = now;
    m.spawns[i] = 1;
    m.next_spawn[i] = 25;
    m.last_seen[mi] = 10;                                // the mirror's countdown has not fired yet
    m.spawns[mi] = 1;
    m.next_spawn[mi] = 30;
    m.pearl[mi] = 1;
    symmetry::sym.candidates = 1 << FLIP_LR;
    symmetry::sym.update(m, now);
    CHECK_EQ(m.next_spawn[mi], 25);
    CHECK(m.pearl_tiles.count(m.idx(6, 1)) == 1);
    CHECK_EQ(m.pearl[mi], 1);                            // pearl[] is never written
    CHECK_EQ(m.last_seen[mi], 10);
}

PT_TEST(symmetry__pearl_timing_newer_timer_replaces_mirror_countdown_that_fired_unseen)
{
    // Only timers are mirrored, never "a pearl is there now": the mirror's fired countdown is replaced.
    mapping::Map m(8, 6);
    const int now = 20;
    const std::size_t i = at(m, 1, 1), mi = at(m, 6, 1);
    m.last_seen[i] = now;
    m.spawns[i] = 1;
    m.next_spawn[i] = 25;
    m.last_seen[mi] = 10;
    m.spawns[mi] = 1;
    m.next_spawn[mi] = 15;                               // fired at 15, out of our sight
    m.pearl_tiles.insert(m.idx(6, 1));
    symmetry::sym.candidates = 1 << FLIP_LR;
    symmetry::sym.update(m, now);
    CHECK_EQ(m.next_spawn[mi], 25);
    CHECK(!m.probable_pearl(m.idx(6, 1), now));
}

PT_TEST(symmetry__pearl_timing_past_timer_not_copied_on_resolution)
{
    // A stale reading (its spawn already passed) would make the unseen mirror a probable pearl at once: not copied.
    mapping::Map m(8, 6);
    const int now = 20;
    const std::size_t i = at(m, 1, 1), mi = at(m, 6, 1);
    m.last_seen[i] = 5;
    m.spawns[i] = 1;
    m.next_spawn[i] = 12;
    m.pearl_tiles.insert(m.idx(1, 1));
    m.set_edge(m.idx(1, 1), N, 2, -1);                   // seen tiles also show the mapping in a full pass
    symmetry::sym.candidates = 1 << FLIP_LR;
    symmetry::sym.update(m, now);
    CHECK_EQ(symmetry::sym.resolved_round, now);
    CHECK_EQ(m.spawns[mi], 1);                           // the spawn flag is still copied
    CHECK_EQ(m.next_spawn[mi], 0);
    CHECK(m.pearl_tiles.count(m.idx(6, 1)) == 0);
    CHECK(!m.probable_pearl(m.idx(6, 1), now));
}

PT_TEST(symmetry__pearl_timing_timer_due_this_round_not_copied)
{
    mapping::Map m(8, 6);
    const int now = 20;
    const std::size_t i = at(m, 1, 1), mi = at(m, 6, 1);
    m.last_seen[i] = now;
    m.spawns[i] = 1;
    m.next_spawn[i] = now;                               // pearl_time 0: not a timer still to come
    symmetry::sym.candidates = 1 << FLIP_LR;
    symmetry::sym.update(m, now);
    CHECK_EQ(m.next_spawn[mi], 0);
    CHECK(m.pearl_tiles.count(m.idx(6, 1)) == 0);
}

PT_TEST(symmetry__pearl_timing_older_reading_not_copied)
{
    mapping::Map m(8, 6);
    const int now = 20;
    const std::size_t i = at(m, 1, 1), mi = at(m, 6, 1);
    m.last_seen[i] = 5;
    m.spawns[i] = 1;
    m.next_spawn[i] = 8;
    m.last_seen[mi] = 10;
    m.spawns[mi] = 1;
    m.next_spawn[mi] = 12;
    symmetry::sym.candidates = 1 << FLIP_LR;
    symmetry::sym.update(m, now);
    CHECK_EQ(m.next_spawn[mi], 12);                      // (1, 1)'s reading is older: not copied
    // (6, 1)'s reading is newer, but its spawn (12) already passed: not a timer still to come, not copied
    CHECK_EQ(m.next_spawn[i], 8);
    CHECK(m.pearl_tiles.empty());
}

PT_TEST(symmetry__pearl_timing_same_turn_not_copied)
{
    mapping::Map m(8, 6);
    const int now = 20;
    const std::size_t i = at(m, 1, 1), mi = at(m, 6, 1);
    for (const std::size_t t : {i, mi}) {
        m.last_seen[t] = now;
        m.spawns[t] = 1;
    }
    m.next_spawn[i] = 25;
    m.next_spawn[mi] = 26;
    symmetry::sym.candidates = 1 << FLIP_LR;
    symmetry::sym.update(m, now);
    CHECK_EQ(m.next_spawn[i], 25);
    CHECK_EQ(m.next_spawn[mi], 26);
}

PT_TEST(symmetry__never_spawning_tile_copies_flag_not_pearl_tile)
{
    mapping::Map m(8, 6);
    const int now = 20;
    const std::size_t i = at(m, 1, 1), mi = at(m, 6, 1);
    m.last_seen[i] = now;
    m.spawns[i] = 2;
    m.next_spawn[i] = -1;
    symmetry::sym.candidates = 1 << FLIP_LR;
    symmetry::sym.update(m, now);
    CHECK_EQ(m.spawns[mi], 2);
    CHECK_EQ(m.next_spawn[mi], -1);
    CHECK(m.pearl_tiles.empty());
    CHECK_EQ(m.last_seen[mi], -1);
}

// ---- mapping.cpp: a fully-known tile with an unknown-id portal is re-read (spec §4) ----

PT_TEST(symmetry__mapping_rereads_unknown_id_portal)
{
    FakeCt ct(20, 20, {5, 5});                           // view x 2..8
    ct.portals[{8, 5, E}] = 7;                           // the edge (8, 5)-(9, 5); (9, 5) is out of view
    mapping::Map m(20, 20);
    // (8, 5)'s four edges are known; E is a mirror-filled portal with no id yet
    for (const int d : {N, S, W}) m.set_edge(m.idx(8, 5), d, 1, -1);
    for (const std::size_t s : {slot(m, 8, 5, E), slot(m, 9, 5, W)}) {
        m.edge[s] = 3;
        m.portal_id[s] = symmetry::PORTAL_ID_UNKNOWN;
        m.nbr[s] = -2;
    }
    m.update(ct, 1);
    CHECK_EQ(m.portal_id[slot(m, 8, 5, E)], 7);
    CHECK_EQ(m.portal_id[slot(m, 9, 5, W)], 7);
    CHECK(m._portals.contains(7));
    CHECK_EQ(m.nbr[slot(m, 8, 5, E)], -2);               // one endpoint so far: exit unknown
}

// The spec §4 case: we see A (pair id 7 with B) and B' (pair id 9 with A'), never A' with its real id until it
// is mirror-filled. Seeing A' later registers its real id, which links A'-B'; the pair pass then links A-B.
PT_TEST(symmetry__mirror_filled_portal_gets_real_id_and_both_pairs_link)
{
    FakeCt ct(20, 20, {3, 5});
    // FLIP_LR: x -> 19 - x
    const XYD A{4, 5, E}, B{4, 15, E};                   // (4,5)-(5,5) and (4,15)-(5,15)
    const XYD A2{15, 5, W}, B2{15, 15, W};               // their mirrors (14,5)-(15,5) and (14,15)-(15,15)
    ct.portals[A] = 7;
    ct.portals[B] = 7;
    ct.portals[A2] = 9;
    ct.portals[B2] = 9;
    mapping::Map m(20, 20);
    symmetry::sym.candidates = 1 << FLIP_LR;
    m.update(ct, 1);                                     // sees A only (x 0..6, y 2..8)
    symmetry::sym.update(m, 1);
    CHECK_EQ(m.portal_id[slot(m, 15, 5, W)], symmetry::PORTAL_ID_UNKNOWN);
    ct.head_xy = {16, 15};                               // sees B' only (x 13..19, y 12..18)
    m.update(ct, 2);
    symmetry::sym.update(m, 2);
    CHECK_EQ(m.portal_id[slot(m, 4, 15, E)], symmetry::PORTAL_ID_UNKNOWN);
    CHECK_EQ(m.nbr[slot(m, 4, 15, E)], -2);              // no pair known yet
    ct.head_xy = {16, 5};                                // sees A' (mirror-filled: all four edges known)
    m.update(ct, 3);
    CHECK_EQ(m.portal_id[slot(m, 15, 5, W)], 9);         // re-read: real id
    symmetry::sym.update(m, 3);
    // compare with a map that has seen all four with real ids
    mapping::Map ref(20, 20);
    for (const auto& [t, pid] : std::vector<std::pair<XYD, int>>{{A, 7}, {B, 7}, {A2, 9}, {B2, 9}})
        ref.set_edge(ref.idx(std::get<0>(t), std::get<1>(t)), std::get<2>(t), 3, pid);
    for (const XYD& t : {A, B, A2, B2}) {
        const int x = std::get<0>(t), y = std::get<1>(t), d = std::get<2>(t);
        const std::size_t s = slot(m, x, y, d);
        const std::size_t s2 = static_cast<std::size_t>(m.geo(static_cast<int>(s)) * 4 + ((d + 2) & 3));
        CHECK_EQ(m.nbr[s], ref.nbr[s]);
        CHECK_EQ(m.nbr[s2], ref.nbr[s2]);
        CHECK(m.nbr[s] >= 0);
    }
}
