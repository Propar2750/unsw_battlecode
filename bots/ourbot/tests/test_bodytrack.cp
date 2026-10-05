// Hand tests for bodytrack (docs/specs/2026-10-05-body-tracking.md §4): the vacate round per cell of another
// dragon. Boards: 16x16, every edge open, the 7x7 window round (8, 8) seen this round (NOW) and every other tile
// seen last round, as Map::update leaves them; other dragons' parts set straight into occ with pack_occ.
// The last two tests drive Map::update with the fake controller (window order, our own cells).
#include "bodytrack.hpp"
#include "check.hh"
#include "mapping.hpp"
#include "pt_fake.hh"
#include <vector>

namespace {
constexpr int NOW = 300;
constexpr int PID = 9;
constexpr int A = 7, B = 8;                                 // two other dragons' ids

std::size_t u(int i) { return static_cast<std::size_t>(i); }

// The 7x7 window round (cx, cy), row-major from the top left (Map::update's order), seen at NOW.
void see_window(mapping::Map& m, int cx, int cy)
{
    m.window.clear();
    for (int r = 0; r < 7; ++r)
        for (int c = 0; c < 7; ++c) {
            const int i = m.idx((cx - 3 + c + m.w) % m.w, (cy - 3 + r + m.h) % m.h);
            m.window.push_back(i);
            m.last_seen[u(i)] = NOW;
        }
}
mapping::Map board()
{
    mapping::Map m(16, 16);
    m.my_id = 5;
    m.my_team = 0;
    m.last_seen.assign(u(m.n), NOW - 1);
    for (int i = 0; i < m.n; ++i)
        for (int d = 0; d < 4; ++d) m.set_edge(i, d, 1, -1);
    see_window(m, 8, 8);
    return m;
}
// A part of dragon `id` (enemy team) at (x, y): a body segment faces the next segment toward the head, a head
// faces its heading.
void part(mapping::Map& m, int x, int y, int id, bool head, int facing)
{
    m.occ[u(m.idx(x, y))] = static_cast<int>(mapping::pack_occ(1, head ? 1 : 0, facing, id));
}
// Dragon `id` lying west to east on row y from x0 (tail) to x0 + len - 1 (head), heading E.
void row_dragon(mapping::Map& m, int x0, int y, int len, int id)
{
    for (int k = 0; k < len; ++k) part(m, x0 + k, y, id, k == len - 1, mapping::E);
}
int vac(const mapping::Map& m, int x, int y) { return m.vacate[u(m.idx(x, y))]; }
int vid(const mapping::Map& m, int x, int y) { return m.vacate_id[u(m.idx(x, y))]; }
void carry(mapping::Map& m, int x, int y, int round, int id)
{
    m.vacate[u(m.idx(x, y))] = round;
    m.vacate_id[u(m.idx(x, y))] = id;
}
}  // namespace

// The constructor sizes vacate / vacate_id to n, zeroed (0 = no label); window is empty until Map::update.
TEST(bodytrack_map_fields_start_empty)
{
    mapping::Map m(16, 16);
    CHECK_EQ(m.vacate.size(), u(m.n));
    CHECK_EQ(m.vacate_id.size(), u(m.n));
    CHECK(m.window.empty());
    for (int i = 0; i < m.n; ++i) CHECK_EQ(m.vacate[u(i)], 0);
    mapping::Map e;                                         // the default Map: every array empty
    CHECK(e.vacate.empty() && e.vacate_id.empty() && e.window.empty());
}

// A confirmed tail is labelled now + 1 and segment k from the tail now + k + 1, up to and including the head,
// all with the dragon's id.
TEST(bodytrack_confirmed_tail_labels_the_chain)
{
    mapping::Map m = board();
    row_dragon(m, 6, 8, 4, A);                              // tail (6, 8) .. head (9, 8)
    CHECK(bodytrack::confirmed_tail(m, m.idx(6, 8), NOW));
    CHECK(!bodytrack::confirmed_tail(m, m.idx(7, 8), NOW)); // (6, 8) faces it: not the tail
    CHECK(!bodytrack::confirmed_tail(m, m.idx(9, 8), NOW)); // a head is never a tail
    bodytrack::update(m, NOW);
    for (int k = 0; k < 4; ++k) {
        CHECK_EQ(vac(m, 6 + k, 8), NOW + k + 1);
        CHECK_EQ(vid(m, 6 + k, 8), A);
    }
    CHECK_EQ(vac(m, 5, 8), 0);                              // nothing else labelled
    CHECK_EQ(vac(m, 10, 8), 0);
}

// Length 2: tail now + 1, head now + 2.
TEST(bodytrack_length_two)
{
    mapping::Map m = board();
    row_dragon(m, 7, 7, 2, A);
    bodytrack::update(m, NOW);
    CHECK_EQ(vac(m, 7, 7), NOW + 1);
    CHECK_EQ(vac(m, 8, 7), NOW + 2);
}

// A kelp edge by the tail is fine (nothing can be behind it); a neighbour out of view is not: the tail is not
// confirmed and the chain stays unlabelled.
TEST(bodytrack_tail_neighbour_out_of_view_is_not_labelled)
{
    mapping::Map k = board();
    row_dragon(k, 6, 8, 3, A);
    k.set_edge(k.idx(6, 8), mapping::N, 2, -1);             // kelp N of the tail: still confirmed
    CHECK_EQ(k.nbr[u(k.idx(6, 8) * 4 + mapping::N)], -1);
    bodytrack::update(k, NOW);
    CHECK_EQ(vac(k, 6, 8), NOW + 1);

    mapping::Map m = board();
    row_dragon(m, 5, 8, 3, A);                              // tail on the window's west column (5, 8)
    CHECK_EQ(m.last_seen[u(m.idx(4, 8))], NOW - 1);         // its W neighbour is out of view
    CHECK(!bodytrack::confirmed_tail(m, m.idx(5, 8), NOW));
    bodytrack::update(m, NOW);
    for (int x = 5; x < 8; ++x) CHECK_EQ(vac(m, x, 8), 0);
}

// Head next to its own tail, facing it (a dragon may head for its own tail): the head is not a predecessor, so
// the tail is still confirmed. U shape: tail (6, 8) -> (6, 7) -> (7, 7) -> head (7, 8) facing W at the tail.
TEST(bodytrack_head_facing_its_own_tail)
{
    mapping::Map m = board();
    part(m, 6, 8, A, false, mapping::N);
    part(m, 6, 7, A, false, mapping::E);
    part(m, 7, 7, A, false, mapping::S);
    part(m, 7, 8, A, true, mapping::W);
    CHECK(bodytrack::confirmed_tail(m, m.idx(6, 8), NOW));
    bodytrack::update(m, NOW);
    CHECK_EQ(vac(m, 6, 8), NOW + 1);
    CHECK_EQ(vac(m, 6, 7), NOW + 2);
    CHECK_EQ(vac(m, 7, 7), NOW + 3);
    CHECK_EQ(vac(m, 7, 8), NOW + 4);
}

// An unknown portal exit (nbr -2) by the tail: the predecessor may be behind it, so no label.
TEST(bodytrack_unknown_portal_exit_by_the_tail_is_not_labelled)
{
    mapping::Map m = board();
    row_dragon(m, 7, 8, 3, A);
    m.set_edge(m.idx(7, 8), mapping::S, 3, PID);            // one endpoint only
    CHECK_EQ(m.nbr[u(m.idx(7, 8) * 4 + mapping::S)], -2);
    CHECK(!bodytrack::confirmed_tail(m, m.idx(7, 8), NOW));
    bodytrack::update(m, NOW);
    for (int x = 7; x < 10; ++x) CHECK_EQ(vac(m, x, 8), 0);
}

// A body crossing a linked portal: the tail is confirmed through it and the walk follows nbr across. Tail (7, 8)
// faces S through the portal to (12, 12) (in view), which faces E to the head (13, 12). An exit out of view stops
// the walk there.
TEST(bodytrack_walk_follows_a_linked_portal)
{
    mapping::Map m = board();
    m.set_edge(m.idx(7, 8), mapping::S, 3, PID);
    m.set_edge(m.idx(12, 12), mapping::N, 3, PID);
    const int exit = m.nbr[u(m.idx(7, 8) * 4 + mapping::S)];
    CHECK_EQ(exit, m.idx(12, 12));
    part(m, 7, 8, A, false, mapping::S);
    part(m, 12, 12, A, false, mapping::E);
    part(m, 13, 12, A, true, mapping::E);
    m.last_seen[u(m.idx(12, 12))] = NOW;
    m.last_seen[u(m.idx(13, 12))] = NOW;
    bodytrack::update(m, NOW);
    CHECK_EQ(vac(m, 7, 8), NOW + 1);
    CHECK_EQ(vac(m, 12, 12), NOW + 2);
    CHECK_EQ(vac(m, 13, 12), NOW + 3);

    m.vacate.assign(u(m.n), 0);
    m.last_seen[u(m.idx(12, 12))] = NOW - 1;                // the exit out of view: the tail is not sure either
    bodytrack::update(m, NOW);
    CHECK_EQ(vac(m, 7, 8), 0);
    CHECK_EQ(vac(m, 12, 12), 0);
}

// Two dragons touching: B's parts facing A's tail don't make it not a tail, and each chain keeps its own id.
// A: tail (6, 8) .. head (8, 8). B: tail (6, 10) -> (6, 9) facing N at A's tail -> (6, 8) is A's: B's walk stops.
TEST(bodytrack_touching_dragons_keep_apart)
{
    mapping::Map m = board();
    row_dragon(m, 6, 8, 3, A);
    part(m, 6, 10, B, false, mapping::N);
    part(m, 6, 9, B, false, mapping::N);
    CHECK(bodytrack::confirmed_tail(m, m.idx(6, 8), NOW));
    bodytrack::update(m, NOW);
    CHECK_EQ(vac(m, 6, 8), NOW + 1);
    CHECK_EQ(vid(m, 6, 8), A);
    CHECK_EQ(vac(m, 8, 8), NOW + 3);
    CHECK_EQ(vac(m, 6, 10), NOW + 1);                       // B's tail
    CHECK_EQ(vid(m, 6, 10), B);
    CHECK_EQ(vac(m, 6, 9), NOW + 2);
    CHECK_EQ(vid(m, 6, 9), B);
}

// Carried labels against the view (step 1).
TEST(bodytrack_carried_label_kept_while_same_id_and_later)
{
    mapping::Map m = board();
    row_dragon(m, 5, 8, 3, A);                              // tail on the window edge: no fresh labels
    carry(m, 6, 8, NOW + 3, A);
    bodytrack::update(m, NOW);
    CHECK_EQ(vac(m, 6, 8), NOW + 3);
    CHECK_EQ(vid(m, 6, 8), A);
    CHECK_EQ(vac(m, 7, 8), NOW + 4);                        // step 3: the walk from it labels the next segment
    CHECK_EQ(vid(m, 7, 8), A);
    CHECK_EQ(vac(m, 5, 8), 0);                              // nothing behind it
}

TEST(bodytrack_carried_label_cleared_on_id_change)
{
    mapping::Map m = board();
    part(m, 8, 8, B, true, mapping::N);                     // e.g. a split child's head where A's label was
    carry(m, 8, 8, NOW + 3, A);
    bodytrack::update(m, NOW);
    CHECK_EQ(vac(m, 8, 8), 0);
}

TEST(bodytrack_carried_label_cleared_when_due_and_still_there)
{
    mapping::Map m = board();
    part(m, 8, 8, A, true, mapping::N);
    part(m, 9, 9, A, true, mapping::N);
    carry(m, 8, 8, NOW, A);                                 // free from our turn now, still held: ate or split
    carry(m, 9, 9, NOW - 4, A);
    bodytrack::update(m, NOW);
    CHECK_EQ(vac(m, 8, 8), 0);
    CHECK_EQ(vac(m, 9, 9), 0);
}

TEST(bodytrack_carried_label_cleared_on_empty_cell)
{
    mapping::Map m = board();
    carry(m, 8, 8, NOW + 5, A);
    bodytrack::update(m, NOW);
    CHECK_EQ(vac(m, 8, 8), 0);
}

// Labels outside the window are left as they are, whatever occ says (consumers judge them by last_seen).
TEST(bodytrack_out_of_window_label_untouched)
{
    mapping::Map m = board();
    carry(m, 0, 0, NOW - 5, A);                             // due long ago, empty cell: still not touched
    carry(m, 15, 15, NOW + 2, B);
    bodytrack::update(m, NOW);
    CHECK_EQ(vac(m, 0, 0), NOW - 5);
    CHECK_EQ(vid(m, 0, 0), A);
    CHECK_EQ(vac(m, 15, 15), NOW + 2);
}

// A fresh tail overrides a carried label, and the fresh walk overrides carried labels on the chain; a carried
// walk doesn't overwrite a fresh label.
TEST(bodytrack_fresh_tail_overrides_carried)
{
    mapping::Map m = board();
    row_dragon(m, 6, 8, 4, A);
    carry(m, 6, 8, NOW + 6, A);
    carry(m, 7, 8, NOW + 9, A);
    bodytrack::update(m, NOW);
    for (int k = 0; k < 4; ++k) CHECK_EQ(vac(m, 6 + k, 8), NOW + k + 1);

    // walk() directly: a carried walk skips a cell a fresh walk labelled this turn.
    mapping::Map w = board();
    row_dragon(w, 6, 8, 3, A);
    std::vector<int> fresh;
    bodytrack::walk(w, w.idx(6, 8), NOW + 1, NOW, true, fresh);
    CHECK_EQ(vac(w, 8, 8), NOW + 3);
    CHECK_EQ(fresh.size(), u(3));
    bodytrack::walk(w, w.idx(6, 8), NOW + 7, NOW, false, fresh);
    CHECK_EQ(vac(w, 6, 8), NOW + 1);
    CHECK_EQ(vac(w, 8, 8), NOW + 3);
    std::vector<int> none;                                  // nothing fresh: a carried walk writes
    bodytrack::walk(w, w.idx(7, 8), NOW + 7, NOW, false, none);
    CHECK_EQ(vac(w, 7, 8), NOW + 7);
    CHECK_EQ(vac(w, 8, 8), NOW + 8);
    CHECK(none.empty());
}

// walk() from a cell that isn't another dragon's part in view writes nothing; a ring of segments (no head, no
// tail: never a real dragon) ends at the 49-step cap.
TEST(bodytrack_walk_edges)
{
    mapping::Map m = board();
    std::vector<int> fresh;
    bodytrack::walk(m, m.idx(8, 8), NOW + 1, NOW, true, fresh);     // empty cell
    CHECK_EQ(vac(m, 8, 8), 0);
    part(m, 0, 0, A, false, mapping::E);                            // out of view
    bodytrack::walk(m, m.idx(0, 0), NOW + 1, NOW, true, fresh);
    CHECK_EQ(vac(m, 0, 0), 0);
    CHECK(fresh.empty());

    part(m, 7, 7, A, false, mapping::E);
    part(m, 8, 7, A, false, mapping::S);
    part(m, 8, 8, A, false, mapping::W);
    part(m, 7, 8, A, false, mapping::N);
    carry(m, 7, 7, NOW + 1, A);
    bodytrack::update(m, NOW);                                      // terminates
    CHECK(vac(m, 7, 7) > NOW && vac(m, 8, 7) > NOW && vac(m, 8, 8) > NOW && vac(m, 7, 8) > NOW);
}

// Map::update fills window: the 49 idxs in its loop order (row-major from the top left, wrapped), refilled
// (not appended) every turn.
PT_TEST(bodytrack_map_update_fills_window)
{
    mapping::Map m(9, 9);
    pt::FakeCt ct(9, 9, {4, 4});
    m.update(ct, 1);
    CHECK_EQ(m.window.size(), u(49));
    for (int i = 0; i < 49; ++i) CHECK_EQ(m.window[u(i)], m.idx(1 + i % 7, 1 + i / 7));
    ct.head_xy = {0, 0};
    m.update(ct, 2);
    CHECK_EQ(m.window.size(), u(49));
    CHECK_EQ(m.window[0], m.idx(6, 6));                     // (-3, -3) wrapped
    CHECK_EQ(m.window[48], m.idx(3, 3));
}

// End to end through Map::update: our own cells are never labelled (occ 0), another dragon in view is.
PT_TEST(bodytrack_own_cells_never_labelled)
{
    mapping::Map m(16, 16);
    pt::FakeCt ct(16, 16, {8, 8}, 3, 5);
    ct.set_body({{8, 8}, {8, 9}, {8, 10}});                 // ours: tail (8, 10), nothing behind it
    ct.place({{8, 6}, {7, 6}, {6, 6}}, 7, pt::Team::B);     // theirs: tail (6, 6)
    m.update(ct, NOW);
    bodytrack::update(m, NOW);
    for (int y = 8; y <= 10; ++y) {
        CHECK_EQ(vac(m, 8, y), 0);
        CHECK_EQ(m.occ[u(m.idx(8, y))], 0);
    }
    CHECK_EQ(vac(m, 6, 6), NOW + 1);
    CHECK_EQ(vac(m, 7, 6), NOW + 2);
    CHECK_EQ(vac(m, 8, 6), NOW + 3);
    CHECK_EQ(vid(m, 8, 6), 7);
}
