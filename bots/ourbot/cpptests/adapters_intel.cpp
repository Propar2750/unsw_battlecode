// Golden-case adapters for intel.py (spec docs/specs/cpp-port/intel.md). Every method case binds self to
// &intel.board (the C++ global itself).
#include "cases.hpp"
#include "intel.hpp"
#include <tuple>

using intel::Intel;
using mapping::Map;

REGISTER("intel._cheb", [](cases::CaseCtx& c) -> Val {
    return Val::integer(intel::_cheb(c.arg<Map>(0), c.int_arg(1), c.int_arg(2)));
});

REGISTER("intel._manh", [](cases::CaseCtx& c) -> Val {
    return Val::integer(intel::_manh(c.arg<Map>(0), c.int_arg(1), c.int_arg(2)));
});

REGISTER("intel.Intel.__init__", [](cases::CaseCtx& c) -> Val {
    c.init_self(Intel());
    return Val::none();
});

REGISTER("intel.Intel.reset", [](cases::CaseCtx& c) -> Val {
    c.arg<Intel>(0).reset();
    return Val::none();
});

REGISTER("intel.Intel._hear_claim", [](cases::CaseCtx& c) -> Val {
    c.arg<Intel>(0)._hear_claim(c.int_arg(1), c.int_arg(2), c.int_arg(3), c.int_arg(4), c.int_arg(5));
    return Val::none();
});

REGISTER("intel.Intel.ring", [](cases::CaseCtx& c) -> Val {
    return c.enc(c.arg<Intel>(0).ring(c.arg<Map>(1), c.int_arg(2)));
});

REGISTER("intel.Intel._offer", [](cases::CaseCtx& c) -> Val {
    c.arg<Intel>(0)._offer(c.int_arg(1), c.int_arg(2), c.int_arg(3));
    return Val::none();
});

REGISTER("intel.Intel._look", [](cases::CaseCtx& c) -> Val {
    c.arg<Intel>(0)._look(c.arg<Map>(1), c.int_arg(2));
    return Val::none();
});

REGISTER("intel.Intel.update", [](cases::CaseCtx& c) -> Val {
    c.arg<Intel>(0).update(c.arg<unswbc::Controller>(1), c.arg<Map>(2), c.int_arg(3), c.pol_arg(4));
    return Val::none();
});
