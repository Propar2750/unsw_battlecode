// Golden-case adapters for defense.py (spec docs/specs/cpp-port/defense.md).
#include "cases.hpp"
#include "defense.hpp"

using mapping::Map;

REGISTER("defense.end_tiles", [](cases::CaseCtx& c) -> Val {
    return c.enc(defense::end_tiles(c.arg<Map>(0), c.arg<std::vector<int>>(1), c.int_arg(2), c.int_arg(3),
                                    c.int_arg(4)));
});
