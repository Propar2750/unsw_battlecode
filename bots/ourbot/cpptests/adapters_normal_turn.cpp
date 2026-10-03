// Golden-case adapters for normal_turn.py (Task 25; spec docs/specs/cpp-port/normal_turn.md).
#include "cases.hpp"
#include "normal_turn.hpp"

using mapping::Map;

REGISTER("normal_turn._load_rest", [](cases::CaseCtx&) -> Val {
    normal_turn::_load_rest();
    return Val::none();
});

REGISTER("normal_turn._claim", [](cases::CaseCtx& c) -> Val {
    normal_turn::_claim(c.int_arg(0));
    return Val::none();
});

REGISTER("normal_turn._below_limit", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(normal_turn::_below_limit(c.arg<unswbc::Controller>(0)));
});

REGISTER("normal_turn._trapped", [](cases::CaseCtx& c) -> Val {
    return c.enc(normal_turn::_trapped(c.arg<unswbc::Controller>(0), c.arg<Map>(1), c.int_arg(2), c.int_arg(3)));
});
