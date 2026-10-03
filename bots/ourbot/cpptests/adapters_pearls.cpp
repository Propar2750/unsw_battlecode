// Golden-case adapters for pearls.py (spec docs/specs/cpp-port/pearls.md).
#include "cases.hpp"
#include "pearls.hpp"
#include <vector>

using mapping::Map;
using Dirs = std::vector<int>;

REGISTER("pearls.find_nearest_pearl", [](cases::CaseCtx& c) -> Val {
    return c.enc(pearls::find_nearest_pearl(c.arg<Map>(0), c.int_arg(1), c.int_arg(2), c.arg<Dirs>(3), c.pol_kw("pol")));
});

REGISTER("pearls.find_remembered_pearl", [](cases::CaseCtx& c) -> Val {
    return c.enc(pearls::find_remembered_pearl(c.arg<Map>(0), c.int_arg(1), c.int_arg(2), c.arg<Dirs>(3), c.pol_kw("pol")));
});

REGISTER("pearls._remembered_in_reach", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(pearls::_remembered_in_reach(c.arg<Map>(0), c.int_arg(1), c.int_arg(2), c.int_arg(3)));
});
