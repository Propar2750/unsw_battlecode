// Golden-case adapters for actions.py (spec docs/specs/cpp-port/actions.md).
#include "actions.hpp"
#include "cases.hpp"

REGISTER("actions.move", [](cases::CaseCtx& c) -> Val {
    actions::move(c.arg<unswbc::Controller>(0), c.arg<unswbc::Direction>(1));
    return Val::none();
});

REGISTER("actions.moves", [](cases::CaseCtx& c) -> Val {
    actions::moves(c.arg<unswbc::Controller>(0), c.arg<std::vector<unswbc::Direction>>(1));
    return Val::none();
});

REGISTER("actions.split", [](cases::CaseCtx& c) -> Val {
    actions::split(c.arg<unswbc::Controller>(0), c.int_arg(1));
    return Val::none();
});

REGISTER("actions.take", [](cases::CaseCtx& c) -> Val {
    return c.enc(actions::take());
});
