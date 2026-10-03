// Golden-case adapters for defendqueen.py (spec docs/specs/cpp-port/defendqueen.md).
#include "cases.hpp"
#include "defendqueen.hpp"

using mapping::Map;

REGISTER("defendqueen.threats", [](cases::CaseCtx& c) -> Val {
    return c.enc(defendqueen::threats(c.arg<Map>(0), c.int_arg(1), c.int_arg(2)));
});

REGISTER("defendqueen.defend", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(defendqueen::defend(c.arg<unswbc::Controller>(0), c.arg<Map>(1), c.arg<selfbody::SelfBody>(2),
                                            c.int_arg(3)));
});
