// Golden-case adapters for movement (Task 20; module spec docs/specs/cpp-port/movement.md).
#include "cases.hpp"
#include "mapping.hpp"
#include "movement.hpp"
#include "policy.hpp"
#include <string>
#include <vector>

using mapping::Map;

REGISTER("movement.why_not", [](cases::CaseCtx& c) -> Val {
    return Val::str_(movement::why_not(c.arg<Map>(0), c.int_arg(1), c.int_arg(2), c.int_arg(3), c.pol_kw("pol")));
});

REGISTER("movement.can_move", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(movement::can_move(c.arg<Map>(0), c.int_arg(1), c.int_arg(2), c.int_arg(3), c.pol_kw("pol")));
});

REGISTER("movement.first_safe", [](cases::CaseCtx& c) -> Val {
    return Val::integer(movement::first_safe(c.arg<Map>(0), c.int_arg(1), c.int_arg(2), c.int_arg(3), c.pol_kw("pol")));
});

REGISTER("movement.last_resort", [](cases::CaseCtx& c) -> Val {
    return Val::integer(movement::last_resort(c.arg<Map>(0), c.int_arg(1), c.int_arg(2), c.pol_kw("pol")));
});

REGISTER("movement.portal_step", [](cases::CaseCtx& c) -> Val {
    return Val::integer(movement::portal_step(c.arg<Map>(0), c.int_arg(1), c.int_arg(2)));
});
