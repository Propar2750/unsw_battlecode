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

}  // namespace safety
