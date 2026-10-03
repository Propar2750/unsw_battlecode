// Port of normal_turn.py. Spec docs/specs/cpp-port/normal_turn.md.
#include "normal_turn.hpp"
#include "config.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "movement.hpp"

namespace normal_turn {

void _load_rest()
{
    if (_rest) return;
    _rest = true;   // the gc calls and lazy imports have no C++ effect
}

void _claim(int idx)
{
    if (hp::PEARL_CLAIMS) intel::board.claim = idx;
}

bool _below_limit(unswbc::Controller& ct) { return ct.get_unit_count() < unit_limit; }

std::string _trapped(unswbc::Controller& ct, const mapping::Map& m, int head, int now)
{
    const std::string what = movement::trapped(ct, m, head, now, POL);
    if (config::DEBUG) ct.output_log("TRAPPED", now, what, ct.get_length());
    return what;
}

}  // namespace normal_turn
