// Golden-case adapters for patrol.py (spec docs/specs/cpp-port/patrol.md).
#include "cases.hpp"
#include "patrol.hpp"
#include <vector>

using mapping::Map;
using Dirs = std::vector<int>;

REGISTER("patrol.target", [](cases::CaseCtx& c) -> Val {
    const policy::Policy& pol = c.has_kw("pol") ? c.pol_kw("pol") : policy::QUEEN;
    return c.enc(patrol::target(c.arg<Map>(0), c.arg<Dirs>(1), c.int_arg(2), c.int_arg(3), c.int_arg(4), pol));
});
