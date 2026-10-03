// Golden-case adapters for fallback.py (spec docs/specs/cpp-port/fallback.md).
#include "cases.hpp"
#include "fallback.hpp"
#include <vector>

using mapping::Map;
using Dirs = std::vector<int>;

// body_tiles: a tuple or a list in Python (SelfBody.tiles); the world codec reads a list.
REGISTER("fallback._pick", [](cases::CaseCtx& c) -> Val {
    return c.enc(fallback::_pick(c.arg<Map>(0), c.arg<Dirs>(1), c.int_arg(2), c.int_arg(3), c.arg<Dirs>(4),
                                 c.pol_kw("pol")));
});
REGISTER("fallback.fallback_dir", [](cases::CaseCtx& c) -> Val {
    const int heading = c.n_args() > 4 ? c.int_arg(4) : (c.has_kw("heading") ? c.kw<int>("heading") : 0);
    const bool avoid = c.n_args() > 5 ? c.bool_arg(5) : (c.has_kw("avoid_heads") ? c.kw<bool>("avoid_heads") : true);
    return c.enc(fallback::fallback_dir(c.arg<Map>(0), c.arg<Dirs>(1), c.int_arg(2), c.int_arg(3), heading, avoid,
                                        c.pol_kw("pol")));
});
REGISTER("fallback._decide", [](cases::CaseCtx& c) -> Val {
    return c.enc(fallback::_decide(c.arg<Map>(0), c.arg<Dirs>(1), c.int_arg(2), c.int_arg(3), c.arg<Dirs>(4),
                                   c.bool_arg(5), c.pol_arg(6)));
});
REGISTER("fallback.first_turn_dir", [](cases::CaseCtx& c) -> Val {
    const int heading = c.n_args() > 4 ? c.int_arg(4) : (c.has_kw("heading") ? c.kw<int>("heading") : 0);
    return c.enc(fallback::first_turn_dir(c.arg<Map>(0), c.arg<Dirs>(1), c.int_arg(2), c.int_arg(3), heading,
                                          c.pol_kw("pol")));
});
