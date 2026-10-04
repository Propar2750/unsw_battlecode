// Port of the v22 tests/trapboard.py: board builders for trap tests (carve open regions out of kelp, place
// bodies). Same names, in namespace pt. Porting guide: tests/PT_PORTING.md.
#pragma once
#include "mapping.hpp"
#include "pyutil.hpp"
#include <initializer_list>
#include <optional>
#include <set>
#include <stdexcept>
#include <tuple>
#include <utility>
#include <vector>

namespace pt {

// trapboard.py:4. Direction ints (N=0 E=1 S=2 W=3), as in mapping.
inline constexpr int N = 0, E = 1, S = 2, W = 3;

// trapboard.py:7. A w x h Map seen in round now, nothing spawning: last_seen = now, next_spawn = -1 everywhere.
inline mapping::Map blank(int w = 12, int h = 12, int now = 1)
{
    mapping::Map m(w, h);
    m.last_seen.assign(static_cast<std::size_t>(m.n), now);
    m.next_spawn.assign(static_cast<std::size_t>(m.n), -1);
    return m;
}

// trapboard.py:14. Every edge seen and open. The && overload takes a temporary: see_all(blank(16, 16, 300)).
inline mapping::Map& see_all(mapping::Map& m)
{
    for (int idx = 0; idx < m.n; ++idx)
        for (int d = 0; d < 4; ++d) m.set_edge(idx, d, 1, -1);
    return m;
}
inline mapping::Map see_all(mapping::Map&& m)
{
    see_all(m);
    return std::move(m);
}

// trapboard.py:21. Open the tiles in open_xy to each other; kelp between them and everything else.
// unseen: (x, y, d) edges left unwritten (so optimistic searches treat them as open); an unseen edge between
// two open tiles is still written from the other side, as in Python.
inline mapping::Map& carve(mapping::Map& m, const std::vector<std::pair<int, int>>& open_xy,
                           const std::vector<std::tuple<int, int, int>>& unseen = {})
{
    std::set<int> open_idx;
    for (const auto& [x, y] : open_xy) open_idx.insert(m.idx(x, y));
    std::set<std::pair<int, int>> skip;
    for (const auto& [x, y, d] : unseen) skip.insert({m.idx(x, y), d});
    for (int idx : open_idx) {
        for (int d = 0; d < 4; ++d) {
            if (skip.count({idx, d})) continue;
            const int nb = m.geo(idx * 4 + d);
            m.set_edge(idx, d, open_idx.count(nb) ? 1 : 2, -1);
        }
    }
    return m;
}
inline mapping::Map carve(mapping::Map&& m, const std::vector<std::pair<int, int>>& open_xy,
                          const std::vector<std::tuple<int, int, int>>& unseen = {})
{
    carve(m, open_xy, unseen);
    return std::move(m);
}

// An (x, y) or None, for tiles(): tiles(m, {{1, 1}, std::nullopt}).
struct MaybeXY {
    std::optional<std::pair<int, int>> xy;
    MaybeXY(int x, int y) : xy(std::pair<int, int>{x, y}) {}
    MaybeXY(std::pair<int, int> p) : xy(p) {}
    MaybeXY(std::nullopt_t) {}
};

// trapboard.py:37. Tile indices for a list of (x, y); None gives -1.
inline std::vector<int> tiles(const mapping::Map& m, const std::vector<std::pair<int, int>>& xys)
{
    std::vector<int> out;
    out.reserve(xys.size());
    for (const auto& [x, y] : xys) out.push_back(m.idx(x, y));
    return out;
}
inline std::vector<int> tiles(const mapping::Map& m, const std::vector<MaybeXY>& xys)
{
    std::vector<int> out;
    out.reserve(xys.size());
    for (const MaybeXY& p : xys) out.push_back(p.xy ? m.idx(p.xy->first, p.xy->second) : -1);
    return out;
}
// A braced list picks this one (it may hold std::nullopt).
inline std::vector<int> tiles(const mapping::Map& m, std::initializer_list<MaybeXY> xys)
{
    return tiles(m, std::vector<MaybeXY>(xys));
}

// trapboard.py:42. Write a real self layer for a tail-first tile list (no -1s): self_seq, head_seq, my_length.
// A -1 writes the last tile, as Python's self_seq[-1] does.
inline void stamp_self(mapping::Map& m, const std::vector<int>& body_tail_first)
{
    const int L = static_cast<int>(body_tail_first.size());
    for (int i = 0; i < L; ++i) py_at(m.self_seq, body_tail_first[static_cast<std::size_t>(i)]) = i;
    m.head_seq = L - 1;
    m.my_length = L;
}

// trapboard.py:50. A pearl seen on (x, y): sets m.pearl and m.pearl_tiles, as Map.update would. Returns its index.
inline int put_pearl(mapping::Map& m, int x, int y)
{
    const int idx = m.idx(x, y);
    m.pearl.at(static_cast<std::size_t>(idx)) = 1;
    m.pearl_tiles.insert(idx);
    return idx;
}

// trapboard.py:58. (x, y) is a spawn tile with its next spawn due in round rnd (in m.pearl_tiles). Returns its index.
inline int put_spawn(mapping::Map& m, int x, int y, int rnd)
{
    const int idx = m.idx(x, y);
    m.next_spawn.at(static_cast<std::size_t>(idx)) = rnd;
    m.pearl_tiles.insert(idx);
    return idx;
}

}  // namespace pt
