// Golden-case adapters for queen_turn.py (spec docs/specs/cpp-port/queen_turn.md).
#include "cases.hpp"
#include "queen_turn.hpp"
#include <vector>

using mapping::Map;
using Tiles = std::vector<int>;

REGISTER("queen_turn._load_rest", [](cases::CaseCtx&) -> Val {
    queen_turn::_load_rest();
    return Val::none();
});
REGISTER("queen_turn.execute_turn", [](cases::CaseCtx& c) -> Val {
    return Val::str_(queen_turn::execute_turn(c.arg<unswbc::Controller>(0), c.arg<Map>(1),
                                              c.arg<selfbody::SelfBody>(2), c.int_arg(3)));
});
REGISTER("queen_turn._split_safe", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(queen_turn::_split_safe(c.arg<Map>(0), c.arg<Tiles>(1), c.int_arg(2), c.int_arg(3),
                                                c.int_arg(4)));
});
REGISTER("queen_turn._patrol", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(queen_turn::_patrol(c.arg<unswbc::Controller>(0), c.arg<Map>(1), c.arg<Tiles>(2),
                                            c.int_arg(3), c.int_arg(4)));
});
REGISTER("queen_turn._idle", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(queen_turn::_idle(c.arg<unswbc::Controller>(0), c.arg<Map>(1), c.arg<Tiles>(2),
                                          c.int_arg(3), c.int_arg(4), c.int_arg(5)));
});
REGISTER("queen_turn.first_turn", [](cases::CaseCtx& c) -> Val {
    return Val::str_(queen_turn::first_turn(c.arg<unswbc::Controller>(0), c.arg<Map>(1), c.arg<Tiles>(2),
                                            c.int_arg(3), c.int_arg(4), c.int_arg(5)));
});
REGISTER("queen_turn._fallback", [](cases::CaseCtx& c) -> Val {
    return Val::str_(queen_turn::_fallback(c.arg<unswbc::Controller>(0), c.arg<Map>(1), c.arg<Tiles>(2),
                                           c.int_arg(3), c.int_arg(4), c.int_arg(5)));
});
REGISTER("queen_turn._least_risky", [](cases::CaseCtx& c) -> Val {
    return Val::integer(queen_turn::_least_risky(c.arg<Map>(0), c.arg<Tiles>(1), c.int_arg(2), c.int_arg(3)));
});
