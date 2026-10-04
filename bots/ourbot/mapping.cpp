// Port of mapping.py (tag v22): one dragon's map memory. Module spec: docs/specs/cpp-port/mapping.md.
// Functions are in mapping.py's order; each cites the Python lines it ports.
#include "mapping.hpp"
#include "helper.hpp"
#include <stdexcept>

namespace mapping {

// mapping.py:87-89
int64_t pack_occ(int64_t team, int64_t is_head, int64_t d, int64_t dragon_id)
{
    return 1 | (team << 1) | (is_head << 2) | (d << 3) | (dragon_id << 5);
}

// mapping.py:92-94. >> on a negative val floors (C++20 arithmetic shift), as in Python.
std::tuple<int64_t, int64_t, int64_t, int64_t> unpack_occ(int64_t val)
{
    return {(val >> 1) & 1, (val >> 2) & 1, (val >> 3) & 3, val >> 5};
}

// mapping.py:142-217
Map::Map(int w_, int h_, bool lazy)
{
    w = w_;
    h = h_;
    n = w * h;
    // static layer
    edge.assign(static_cast<std::size_t>(4 * n), 0);
    portal_id.assign(static_cast<std::size_t>(4 * n), -1);
    spawns.assign(static_cast<std::size_t>(n), 0);
    // dynamic layer
    last_seen.assign(static_cast<std::size_t>(n), -1);
    pearl.assign(static_cast<std::size_t>(n), 0);
    next_spawn.assign(static_cast<std::size_t>(n), 0);
    occ.assign(static_cast<std::size_t>(n), 0);
    // identity, self layer (defaults in the header: my_id = my_team = -1, head_seq = my_length = 0)
    self_seq.assign(static_cast<std::size_t>(n), -1);

    if (lazy) {
        // no row built: every slot reads -1 until build_rows / build_all
        nbr.assign(static_cast<std::size_t>(4 * n), -1);
        _built.assign(static_cast<std::size_t>(h), 0);
        _todo = h;
        complete = false;
        return;
    }
    _built.assign(static_cast<std::size_t>(h), 1);
    _todo = 0;
    complete = true;

    // Python builds these with slices (mapping.py:202-216); the values per slot are the same:
    // N/S the whole board shifted by one row (wrapping), E/W each row shifted by one tile (wrapping in the row).
    // Python's `for y in range(0, n, w)` raises ValueError for w == 0 (range step 0): kept as a throw.
    if (w == 0) throw std::invalid_argument("range() arg 3 must not be zero");
    // h == 0 with w > 0: nbr[N::4] = <w values> into an empty extended slice raises ValueError (mapping.py:204).
    if (h == 0) throw std::invalid_argument("attempt to assign sequence to extended slice of size 0");
    nbr.assign(static_cast<std::size_t>(4 * n), 0);
    for (int i = 0; i < n; ++i) {
        const int x = i % w, y0 = i - x;                 // i >= 0, w > 0
        nbr[static_cast<std::size_t>(4 * i + N)] = i < w ? n - w + i : i - w;
        nbr[static_cast<std::size_t>(4 * i + S)] = i < n - w ? i + w : i - (n - w);
        nbr[static_cast<std::size_t>(4 * i + E)] = x < w - 1 ? i + 1 : y0;
        nbr[static_cast<std::size_t>(4 * i + W)] = x > 0 ? i - 1 : y0 + w - 1;
    }
}

// mapping.py:223-225
int Map::idx(int x, int y) const
{
    return y * w + x;
}

// mapping.py:227-229
std::tuple<int, int> Map::xy(int i) const
{
    return {py_mod(i, w), py_floordiv(i, w)};
}

// mapping.py:231-244
int Map::geo(int slot) const
{
    const int i = slot >> 2;
    const int d = slot & 3;
    if (d & 1) {                                         // E / W: wrap within the row
        const int y0 = i - py_mod(i, w);
        return y0 + py_mod(i - y0 + (d == E ? 1 : -1), w);
    }
    return py_mod(i + (d == S ? w : -w), n);             // N / S: wrap top <-> bottom
}

// mapping.py:250-266
void Map::build_rows(int y, int r)
{
    if (complete) return;
    if (2 * r + 1 >= h) {
        build_all();
        return;
    }
    for (int yy = y - r; yy < y + r + 1; ++yy) {
        const int row = py_mod(yy, h);
        if (!_built[static_cast<std::size_t>(row)]) _build_row(row);
    }
}

// mapping.py:268-279
void Map::build_all()
{
    if (complete) return;
    for (int y = 0; y < h; ++y)
        if (!_built[static_cast<std::size_t>(y)]) _build_row(y);
}

// mapping.py:281-305. Python's ids is range(n) or list(range(n)) at every call, so ids[k] == k.
// Overwrites the whole row and marks it built; no "already built" check, as in Python (_todo drops every call).
void Map::_build_row(int y)
{
    const int y0 = y * w;
    const int b = 4 * y0;
    const int up = py_mod(y - 1, h) * w;
    const int down = py_mod(y + 1, h) * w;
    for (int x = 0; x < w; ++x) {
        nbr[static_cast<std::size_t>(b + 4 * x + N)] = up + x;      // nbr[b+N:e:4] = ids[up:up+w]
        nbr[static_cast<std::size_t>(b + 4 * x + S)] = down + x;    // nbr[b+S:e:4] = ids[down:down+w]
    }
    for (int x = 0; x < w - 1; ++x)
        nbr[static_cast<std::size_t>(b + 4 * x + E)] = y0 + 1 + x;  // x = 0 .. w-2: one east
    nbr[static_cast<std::size_t>(b + 4 * (w - 1) + E)] = y0;        // x = w-1 wraps to x = 0
    for (int x = 1; x < w; ++x)
        nbr[static_cast<std::size_t>(b + 4 * x + W)] = y0 + x - 1;  // x = 1 .. w-1: one west
    nbr[static_cast<std::size_t>(b + W)] = y0 + w - 1;              // x = 0 wraps to x = w-1
    _built[static_cast<std::size_t>(y)] = 1;
    _todo -= 1;
    if (!_todo) complete = true;
}

// mapping.py:307-313 (tiles >= 0 at every call: t // w is plain division)
void Map::_build_rows_of(const std::vector<int>& tiles)
{
    for (const int t : tiles) {
        const int y = t / w;
        if (!_built[static_cast<std::size_t>(y)]) _build_row(y);
    }
}

// mapping.py:319-364
void Map::set_edge(int i, int d, int edge_type, int pid)
{
    const int slot1 = i * 4 + d;
    // Skip if already written with the same data
    if (edge[static_cast<std::size_t>(slot1)] == edge_type && portal_id[static_cast<std::size_t>(slot1)] == pid)
        return;

    // Both slots for this physical edge
    const int d2 = (d + 2) & 3;
    const int idx2 = geo(slot1);
    const int slot2 = idx2 * 4 + d2;

    edge[static_cast<std::size_t>(slot1)] = edge_type;
    edge[static_cast<std::size_t>(slot2)] = edge_type;
    portal_id[static_cast<std::size_t>(slot1)] = pid;
    portal_id[static_cast<std::size_t>(slot2)] = pid;

    if (!complete) {                                     // lazy map: rows before writes
        if (!_built[static_cast<std::size_t>(i / w)]) _build_row(i / w);
        if (!_built[static_cast<std::size_t>(idx2 / w)]) _build_row(idx2 / w);
    }

    if (edge_type == 1) {
        // open: nbr points to the geometric neighbour
        nbr[static_cast<std::size_t>(slot1)] = idx2;
        nbr[static_cast<std::size_t>(slot2)] = i;
    } else if (edge_type == 2) {
        // kelp: blocked
        nbr[static_cast<std::size_t>(slot1)] = -1;
        nbr[static_cast<std::size_t>(slot2)] = -1;
    } else if (edge_type == 3) {
        // portal: link or mark as unknown exit
        _register_portal(pid, slot1, slot2, d);
    }
}

// mapping.py:366-394. A third endpoint is appended and [0], [1] are linked again (as Python).
void Map::_register_portal(int pid, int slot1, int slot2, int d)
{
    const int canon = (d == N || d == W) ? slot1 : slot2;
    if (!_portals.contains(pid)) {
        // First endpoint: mark as unknown exit
        _portals.set(pid, std::vector<int>{canon});
        nbr[static_cast<std::size_t>(slot1)] = -2;
        nbr[static_cast<std::size_t>(slot2)] = -2;
        return;
    }
    std::vector<int>& endpoints = _portals.get(pid);
    for (const int c : endpoints)
        if (c == canon) return;                          // same endpoint seen again: nothing to do
    endpoints.push_back(canon);
    // Now we have both endpoints (or a third one): link [0] and [1]
    _link_portal_pair(endpoints[0], endpoints[1], d);
}

// mapping.py:396-472. d_opp comes from endpoint a and is used for both endpoints; d_hint is unused.
void Map::_link_portal_pair(int canon_a, int canon_b, int d_hint)
{
    (void)d_hint;
    const int d_a = canon_a & 3;
    const int d_opp = (d_a + 2) & 3;
    const int idx_a_canon = canon_a >> 2;
    const int idx_a_other = geo(canon_a);
    const int slot_a_opp = idx_a_other * 4 + d_opp;

    const int idx_b_canon = canon_b >> 2;
    const int idx_b_other = geo(canon_b);
    const int slot_b_opp = idx_b_other * 4 + d_opp;

    if (!complete)                                       // lazy map: rows before writes
        _build_rows_of({idx_a_canon, idx_a_other, idx_b_canon, idx_b_other});

    if (d_a == N || d_a == W) {
        // N: A's N-side -> B's above, A's S-side -> B's below (and B -> A).
        // W: A's W-side -> B's west neighbour, A's E-side -> B's canon tile (and B -> A).
        nbr[static_cast<std::size_t>(canon_a)] = idx_b_other;
        nbr[static_cast<std::size_t>(slot_a_opp)] = idx_b_canon;
        nbr[static_cast<std::size_t>(canon_b)] = idx_a_other;
        nbr[static_cast<std::size_t>(slot_b_opp)] = idx_a_canon;
    }
}

// mapping.py:478-483
bool Map::probable_pearl(int i, int now) const
{
    if (pearl[static_cast<std::size_t>(i)]) return true;
    const int ns = next_spawn[static_cast<std::size_t>(i)];
    return 0 < ns && ns <= now && last_seen[static_cast<std::size_t>(i)] < ns;
}

// mapping.py:489-492
bool Map::is_self(int i) const
{
    const int s = self_seq[static_cast<std::size_t>(i)];
    return s >= 0 && head_seq - s < my_length;
}

// mapping.py:494-496
int Map::self_index(int i) const
{
    return head_seq - self_seq[static_cast<std::size_t>(i)];
}

// mapping.py:498-501
bool Map::is_friend(int i, int now, int max_age) const
{
    const int v = occ[static_cast<std::size_t>(i)];
    return v != 0 && ((v >> 1) & 1) == my_team && now - last_seen[static_cast<std::size_t>(i)] <= max_age;
}

// mapping.py:503-506
bool Map::is_enemy(int i, int now, int max_age) const
{
    const int v = occ[static_cast<std::size_t>(i)];
    return v != 0 && ((v >> 1) & 1) != my_team && now - last_seen[static_cast<std::size_t>(i)] <= max_age;
}

// mapping.py:508-513
bool Map::blocked_by_dragon(int i, int now, int max_age) const
{
    if (is_self(i)) return true;
    const int v = occ[static_cast<std::size_t>(i)];
    return v != 0 && now - last_seen[static_cast<std::size_t>(i)] <= max_age;
}

namespace {
int dir_int(unswbc::Direction d)
{
    switch (d.value) {
    case unswbc::Direction::NORTH: return N;
    case unswbc::Direction::EAST: return E;
    case unswbc::Direction::SOUTH: return S;
    default: return W;
    }
}
}  // namespace

// mapping.py:550-628, the raw-lines path, on the C++ helper's objects:
//   - tile i of the window is idxs[i] (row-major from the top left, wrapped round the head);
//   - has_pearl / pearl_time come from the i-th tile in get_tiles() (the i-th tile line);
//   - the dragon part and the edges are the tile at idxs[i]'s position (Python's parts dict is keyed by
//     position; the helper attaches the edge-line tokens by window position);
//   - our own head's facing is ct.get_dir() (the DIR line, mapping.py:603), never the part's facing.
void Map::update(unswbc::Controller& ct, int round_num)
{
    const int my_id_ = my_id = ct.get_id();
    const int my_team_ = my_team = ct.get_team().value == unswbc::Team::A ? 0 : 1;
    self_view.clear();
    enemy_view.clear();
    ally_heads.clear();

    const unswbc::Position pos = ct.get_position();
    const int x0 = pos.x - 3, y0 = pos.y - 3;
    int cols[7], rows[7];
    for (int c = 0; c < 7; ++c) cols[c] = py_mod(x0 + c, w);
    for (int r = 0; r < 7; ++r) rows[r] = py_mod(y0 + r, h);
    const std::vector<unswbc::Tile>& tiles = ct.get_tiles();

    for (int i = 0; i < 49; ++i) {
        const int x = cols[i % 7], y = rows[i / 7];
        const int ix = y * w + x;
        const std::size_t u = static_cast<std::size_t>(ix);
        last_seen[u] = round_num;
        const unswbc::Tile& line = tiles.at(static_cast<std::size_t>(i));   // Python: hps[i] / pts[i]
        const bool has_pearl = line.has_pearl();
        pearl[u] = has_pearl ? 1 : 0;
        const int pt = line.get_pearl_time();
        if (pt == -1) {
            next_spawn[u] = -1;
            spawns[u] = 2;
            if (has_pearl) pearl_tiles.insert(ix);
            else pearl_tiles.erase(ix);
        } else {
            next_spawn[u] = round_num + pt;              // 0 here also reads as "unknown" (copied)
            if (spawns[u] == 0) spawns[u] = 1;
            pearl_tiles.insert(ix);
        }

        const unswbc::Tile* tile = ct.get_tile(unswbc::Position(x, y));
        if (tile == nullptr) throw std::runtime_error("vision is missing expected tile");
        const unswbc::DragonPart* p = tile->get_dragon();
        if (p == nullptr) {
            occ[u] = 0;
        } else if (p->get_id() == my_id_) {
            occ[u] = 0;
            self_view.set(ix, p->is_head() ? dir_int(ct.get_dir()) : dir_int(p->get_dir()));
        } else {
            const int team = p->get_team().value == unswbc::Team::A ? 0 : 1;
            const int is_head = p->is_head() ? 1 : 0;
            occ[u] = static_cast<int>(pack_occ(team, is_head, dir_int(p->get_dir()), p->get_id()));
            if (team != my_team_) enemy_view.push_back(ix);
            else if (is_head) ally_heads.push_back(ix);
        }

        // static layer: a tile whose four edges are known has nothing to add
        const std::size_t base = u * 4;
        if (edge[base] && edge[base + 1] && edge[base + 2] && edge[base + 3]) continue;
        for (int d = 0; d < 4; ++d) {                    // N, E, S, W
            const unswbc::Edge& e = tile->edges[static_cast<std::size_t>(d)];
            switch (e.get_edge_type()) {
            case unswbc::EdgeType::EMPTY: set_edge(ix, d, 1, -1); break;
            case unswbc::EdgeType::KELP: set_edge(ix, d, 2, -1); break;
            case unswbc::EdgeType::PORTAL: set_edge(ix, d, 3, e.get_portal_id()); break;
            }
        }
    }
}

}  // namespace mapping
