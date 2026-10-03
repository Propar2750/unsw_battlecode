// Port of queen_turn.py. Spec docs/specs/cpp-port/queen_turn.md.
#include "queen_turn.hpp"
#include "actions.hpp"
#include "config.hpp"
#include "defense.hpp"
#include "explorer.hpp"
#include "fallback.hpp"
#include "hyperparameters.hpp"
#include "movement.hpp"
#include "patrol.hpp"
#include "pearls.hpp"
#include "policy.hpp"
#include "pyutil.hpp"
#include "routes.hpp"
#include "safety.hpp"
#include "splitting.hpp"
#include <algorithm>
#include <optional>
#include <set>
#include <stdexcept>
#include <tuple>

namespace queen_turn {

namespace {
const policy::Policy& POL = policy::QUEEN;

// _CODE_RANK (queen_turn.py:80): a dict lookup; any other code is a KeyError.
void _load_rest()
{
    if (_rest) return;
    _rest = true;   // the lazy imports and gc calls have no C++ counterpart
}

bool _split_safe(const mapping::Map& m, const std::vector<int>& tiles, int head, int k, int now)
{
    if (head < 0 || tiles.empty()) return false;
    // [-1] + tiles[k:-1] with Python slice bounds (tiles is non-empty here)
    const int n = static_cast<int>(tiles.size());
    int lo = k < 0 ? std::max(k + n, 0) : std::min(k, n);
    const int hi = n - 1;
    std::vector<int> body{-1};
    for (int i = lo; i < hi; ++i) body.push_back(tiles[static_cast<std::size_t>(i)]);
    return !safety::enemy_check(m, head, now, body, POL);
}

int _least_risky(const mapping::Map& m, const std::vector<int>& tiles, int head, int now)
{
    if (head < 0) return -1;
    std::vector<int> legal;
    for (int d = 0; d < 4; ++d)
        if (movement::why_not(m, head, d, now, POL).empty()) legal.push_back(d);
    if (legal.empty() || tiles.empty()) return legal.empty() ? -1 : legal[0];
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& pearl = m.pearl;
    int best = -1;
    std::optional<std::tuple<bool, int, int>> best_key;
    for (int d : legal) {
        const int nxt = py_at(nbr, head * 4 + d);
        const auto [code, count] = safety::_safety(m, tiles, {nxt}, now, py_at(pearl, nxt) != 0, policy::NORMAL);
        const std::tuple<bool, int, int> key{safety::enemy_check(m, nxt, now, tiles, POL), _code_rank(code), -count};
        if (!best_key.has_value() || key < *best_key) {
            best = d;
            best_key = key;
        }
    }
    return best;
}

}  // namespace queen_turn
