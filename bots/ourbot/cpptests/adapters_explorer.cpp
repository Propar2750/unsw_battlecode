// Golden-case adapters for explorer.py (spec docs/specs/cpp-port/explorer.md).
#include "cases.hpp"
#include "explorer.hpp"
#include <vector>

using mapping::Map;
using Dirs = std::vector<int>;

REGISTER("explorer.explore_dir", [](cases::CaseCtx& c) -> Val {
    return c.enc(explorer::explore_dir(c.arg<Map>(0), c.arg<Dirs>(1), c.int_arg(2), c.int_arg(3), c.int_arg(4),
                                       c.pol_kw("pol")));
});
REGISTER("explorer._sort", [](cases::CaseCtx& c) -> Val {
    explorer::_sort(c.arg<Map>(0), c.arg<std::vector<explorer::Cand>>(1), c.int_arg(2), c.int_arg(3), c.int_arg(4),
                    c.pol_kw("pol"));
    return Val::none();
});
