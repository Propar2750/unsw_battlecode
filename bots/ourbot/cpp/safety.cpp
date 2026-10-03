// Port of safety.py (module spec docs/specs/cpp-port/safety.md). Functions in the Python file's order; every
// line mirrors its Python counterpart (file:line in the comments).
#include "safety.hpp"
#include "config.hpp"
#include "enemy_length.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "portalprobe.hpp"
#include <algorithm>
#include <cstdlib>
#include <string>

namespace safety {

// safety.py:31-39. tiles[-keep:] takes the whole list when keep > len(tiles) (an empty path, eating).
std::vector<int> final_body(const std::vector<int>& body_tiles, const std::vector<int>& path_tiles, bool eat)
{
    const std::size_t keep = body_tiles.size() + (eat ? 1 : 0);
    std::vector<int> tiles(body_tiles);
    tiles.insert(tiles.end(), path_tiles.begin(), path_tiles.end());
    if (keep == 0) return {};
    const std::size_t from = keep >= tiles.size() ? 0 : tiles.size() - keep;
    return std::vector<int>(tiles.begin() + static_cast<std::ptrdiff_t>(from), tiles.end());
}

// safety.py:72-88. friendly_log is not touched.
void clear_cache()
{
    _safety_cache.clear();
    _safety_m = nullptr;
    _safety_now = std::nullopt;
    _enemy_cache.clear();
    _enemy_m = nullptr;
    _enemy_now = std::nullopt;
    _friendly_cache.clear();
    _friendly_heads.clear();
    _friendly_m = nullptr;
    _friendly_now = std::nullopt;
}

// safety.py:91-98
PyDict<SafetyKey, SafetyVal, SafetyKey::Hash>& _turn_cache(const mapping::Map& m, int now)
{
    if (_safety_m != &m || _safety_now != now) {
        _safety_cache.clear();
        _safety_m = &m;
        _safety_now = now;
    }
    return _safety_cache;
}

// safety.py:101-136. trail counts every goal call (count += 1 first); the count is returned.
std::tuple<int, int> _room_search(const mapping::Map& m, const pathfinding::VirtualBody& vb, int head, int now,
                                  int max_age, int room, bool portals)
{
    const int gap = hp::TRAIL_GAP;
    const int length = vb.length;
    const PyDict<int, int>& seg = vb.seg;
    const int known = vb.known_prefix;
    int count = 0;

    auto trail = [&](int idx, int t) -> bool {
        // a trail tile our body has already left, with spare steps: follow the trail back round
        // or ROOM_TILES tiles reached: room to keep moving
        count += 1;
        if (seg.contains(idx)) {
            const int k = seg.get(idx);
            if (1 <= k && k <= known && (t - 1) - (length - k) >= gap) return true;
        }
        return count >= room;
    };

    pathfinding::Search search(m, head, now, max_age, &vb, true, nullptr, portals);
    search.run(trail);
    int code;
    if (search.found >= 0)
        code = ROOM;
    else if (search.unseen_skipped)
        code = UNKNOWN_NO_PATH;
    else
        code = NO_WAY_BACK;
    return {code, count};
}

// safety.py:139-155
std::tuple<int, int> _safety(const mapping::Map& m, const std::vector<int>& body_tiles,
                             const std::vector<int>& path_tiles, int now, bool eat, const policy::Policy& pol)
{
    if (body_tiles.empty()) return {NO_WAY_BACK, 0};
    const std::tuple<int, int> res = _raw(m, final_body(body_tiles, path_tiles, eat), now, pol);
    if (std::get<0>(res) == UNKNOWN_NO_PATH && !pol.allow_unknown_no_path)
        return {std::get<1>(res) >= pol.fog_room_tiles ? ROOM : NO_WAY_BACK, std::get<1>(res)};
    return res;
}

// safety.py:158-176. The early returns come before _turn_cache (no reset).
std::tuple<int, int> _raw(const mapping::Map& m, const std::vector<int>& final, int now, const policy::Policy& pol)
{
    if (final.empty()) return {NO_WAY_BACK, 0};
    const int head = final.back();
    if (head < 0) return {NO_WAY_BACK, 0};
    auto& cache = _turn_cache(m, now);
    SafetyKey key;
    key.body = final;
    key.room_tiles = pol.room_tiles;
    key.cross_portals = pol.cross_portals;
    if (cache.contains(key)) return std::get<std::tuple<int, int>>(cache.get(key));
    const pathfinding::VirtualBody vb(final);
    const std::tuple<int, int> res = _room_search(m, vb, head, now, 0, pol.room_tiles, pol.cross_portals);
    cache.set(key, SafetyVal(res));
    return res;
}

// safety.py:179-194
std::tuple<int, int> trap_class(const mapping::Map& m, const std::vector<int>& body_tiles, int now,
                                const policy::Policy& pol)
{
    return _raw(m, body_tiles, now, pol);
}

// safety.py:197-226
int safe_check(const mapping::Map& m, const std::vector<int>& body_tiles, const std::vector<int>& path_tiles,
               int now, bool eat, const policy::Policy& pol)
{
    return std::get<0>(_safety(m, body_tiles, path_tiles, now, eat, pol));
}

}  // namespace safety
