// Map symmetry. Spec docs/specs/2026-10-04-symmetry.md.
// Sections: mirror helpers, narrowing down (spec §1), mirror-fill (§2), portal-pair pass (§3), update.
#include "symmetry.hpp"
#include <bit>
#include <vector>

namespace symmetry {

using mapping::N;
using mapping::E;
using mapping::S;
using mapping::W;

// ---- mirror helpers ----

// FLIP_LR (x, y) -> (w-1-x, y); FLIP_TB (x, y) -> (x, h-1-y); ROT180 both.
int mirror_idx(const mapping::Map& m, int c, int idx)
{
    const int x = idx % m.w, y = idx / m.w;              // idx >= 0
    const int mx = c == FLIP_TB ? x : m.w - 1 - x;
    const int my = c == FLIP_LR ? y : m.h - 1 - y;
    return my * m.w + mx;
}

// FLIP_LR swaps E and W, FLIP_TB swaps N and S, ROT180 swaps both. On a wrap border the mirror is the same
// physical edge seen from the other tile: E of (w-1, y) under FLIP_LR is W of (0, y).
int mirror_dir(int c, int d)
{
    static constexpr int TABLE[3][4] = {
        {N, W, S, E},                                    // FLIP_LR
        {S, E, N, W},                                    // FLIP_TB
        {S, W, N, E},                                    // ROT180
    };
    return TABLE[c][d];
}

namespace {

// The canonical slot of a physical edge, as _register_portal stores it in _portals: the N- or W-side slot.
// An S or E slot becomes the neighbour tile's N or W slot.
int canonical_slot(const mapping::Map& m, int slot)
{
    const int d = slot & 3;
    if (d == N || d == W) return slot;
    return m.geo(slot) * 4 + ((d + 2) & 3);
}

// The canonical slot of the mirror of a canonical slot. Needed because mirroring can turn N into S (FLIP_TB,
// ROT180) or W into E (FLIP_LR, ROT180).
int mirror_slot(const mapping::Map& m, int c, int slot)
{
    return canonical_slot(m, mirror_idx(m, c, slot >> 2) * 4 + mirror_dir(c, slot & 3));
}

// Both slots of the physical edge at slot become "a portal, id not seen yet" with an unknown exit. Not
// registered in _portals: m.update registers the real id once we see the tile (mapping.cpp re-reads it).
void write_unknown_portal(mapping::Map& m, int slot)
{
    const int slot2 = m.geo(slot) * 4 + (((slot & 3) + 2) & 3);
    for (const int s : {slot, slot2}) {
        const std::size_t u = static_cast<std::size_t>(s);
        m.edge[u] = 3;
        m.portal_id[u] = PORTAL_ID_UNKNOWN;
        m.nbr[u] = -2;
    }
}

// ---- narrowing down (spec §1) ----

// The candidates in mask that tile i and its mirror do not contradict. Two facts contradict when both are known
// (non-zero) and differ: an edge type (open / kelp / portal; portal ids are never compared) or the spawn flag.
int narrow(const mapping::Map& m, int mask, int i)
{
    for (int c = 0; c < 3; ++c) {
        if (!(mask & (1 << c))) continue;
        const int mi = mirror_idx(m, c, i);
        bool differs = false;
        for (int d = 0; d < 4 && !differs; ++d) {
            const int e = m.edge[static_cast<std::size_t>(i * 4 + d)];
            const int me = m.edge[static_cast<std::size_t>(mi * 4 + mirror_dir(c, d))];
            differs = e && me && e != me;
        }
        const int sp = m.spawns[static_cast<std::size_t>(i)], msp = m.spawns[static_cast<std::size_t>(mi)];
        if (differs || (sp && msp && sp != msp)) mask &= ~(1 << c);
    }
    return mask;
}

// ---- mirror-fill (spec §2) ----

// Tile i's known edges onto its mirror's unknown edges. A known mirror edge is never overwritten, so real
// observations win over copies, and an edge that is its own mirror (on the axis) is skipped.
void fill_edges(mapping::Map& m, int c, int i, int mi)
{
    for (int d = 0; d < 4; ++d) {
        const int e = m.edge[static_cast<std::size_t>(i * 4 + d)];
        const int md = mirror_dir(c, d);
        const int ms = mi * 4 + md;
        if (e == 0 || m.edge[static_cast<std::size_t>(ms)] != 0) continue;
        if (e == 3) write_unknown_portal(m, ms);         // portal ids do not mirror
        else m.set_edge(mi, md, e, -1);                  // open or kelp: nbr on both sides
    }
}

// Tile i's spawn flag and pearl timer (a timer still to come only) onto its mirror. Never whether a pearl is there now. A tile and its mirror share one countdown.
// Never writes pearl[] or last_seen[]: the mirror stays unseen for the explorer, and probable_pearl(mi) turns
// true once the shared countdown passes.
void fill_spawn(mapping::Map& m, int i, int mi, int now)
{
    const std::size_t u = static_cast<std::size_t>(i), mu = static_cast<std::size_t>(mi);
    if (m.spawns[mu] == 0) m.spawns[mu] = m.spawns[u];
    if (m.spawns[u] == 2) {                              // never spawns: not a pearl tile
        if (m.next_spawn[mu] == 0) m.next_spawn[mu] = -1;
        return;
    }
    // Only between two spawning tiles (a known spawns[mi] == 2 would be a broken assumption: left alone).
    if (m.spawns[u] != 1 || m.spawns[mu] != 1) return;
    if (m.last_seen[u] <= m.last_seen[mu]) return;      // our reading is not newer (same turn: both are fresh)
    // Only a timer still to come is copied. A reading whose spawn already passed (an old one, copied when the
    // symmetry resolves) would make probable_pearl(mi) true at once: that would say the mirror holds a pearl
    // now, which the mirror never tells us (spawns fail on blocked tiles, pearls get eaten).
    if (m.next_spawn[u] <= now) return;
    // The mirror's own countdown fired while nobody watched it (probable_pearl's timing test): that guess came
    // from a real sighting of the mirror, so a copied timer does not overwrite it.
    const int mns = m.next_spawn[mu];
    if (0 < mns && mns <= now && m.last_seen[mu] < mns) return;
    m.next_spawn[mu] = m.next_spawn[u];
    m.pearl_tiles.insert(mi);
}

void fill_from(mapping::Map& m, int c, int i, int now)
{
    const int mi = mirror_idx(m, c, i);
    fill_edges(m, c, i, mi);
    fill_spawn(m, i, mi, now);
}

// ---- portal-pair pass (spec §3) ----

// For every portal pair we know, the mirror pair: an unknown mirror endpoint becomes an unknown-id portal, and
// once both mirror endpoints are portals they are linked. _link_portal_pair writes the same nbr values every
// time, so running it each turn is safe; it also relinks an endpoint m.update has just reset to -2 (a real id
// registered on a mirror-filled slot). A pair that is its own mirror relinks itself the same way.
// Pairs are [0] and [1] of each id, as _register_portal links them; a third endpoint is ignored.
void link_mirror_pairs(mapping::Map& m, int c)
{
    for (const auto& kv : m._portals) {
        const std::vector<int>& ends = kv.second;
        if (ends.size() < 2) continue;
        const int ma = mirror_slot(m, c, ends[0]), mb = mirror_slot(m, c, ends[1]);
        for (const int s : {ma, mb})
            if (m.edge[static_cast<std::size_t>(s)] == 0) write_unknown_portal(m, s);
        // A mirror endpoint seen as open or kelp would be a broken assumption: not linked.
        if (m.edge[static_cast<std::size_t>(ma)] == 3 && m.edge[static_cast<std::size_t>(mb)] == 3)
            m._link_portal_pair(ma, mb, 0);
    }
}

}  // namespace

// ---- Symmetry ----

int Symmetry::resolved() const
{
    return std::has_single_bit(static_cast<unsigned>(candidates)) ? std::countr_zero(static_cast<unsigned>(candidates))
                                                                   : -1;
}

void Symmetry::update(mapping::Map& m, int now)
{
    if (candidates == 0) return;                         // off: a contradiction was found, never fill
    if (resolved_round < 0) {
        // Narrow down on the tiles in view. No history is needed: of any tile pair, the second one seen is in
        // view on the turn it is seen, and its mirror is the first.
        for (int i = 0; i < m.n && candidates != 0; ++i)
            if (m.last_seen[static_cast<std::size_t>(i)] == now) candidates = narrow(m, candidates, i);
        if (candidates == 0) {
            off_round = now;
            return;
        }
        if (resolved() < 0) return;                      // 2+ left: the map is not changed
        // Resolved this turn: fill from every tile we have ever seen (unseen tiles hold nothing of their own).
        resolved_round = now;
        for (int i = 0; i < m.n; ++i)
            if (m.last_seen[static_cast<std::size_t>(i)] >= 0) fill_from(m, resolved(), i, now);
    } else {
        // Later turns: only tiles in view can hold new facts.
        for (int i = 0; i < m.n; ++i)
            if (m.last_seen[static_cast<std::size_t>(i)] == now) fill_from(m, resolved(), i, now);
    }
    link_mirror_pairs(m, resolved());
}

void Symmetry::reset()
{
    *this = Symmetry();
}

}  // namespace symmetry
