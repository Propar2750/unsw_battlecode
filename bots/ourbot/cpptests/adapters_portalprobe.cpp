// Golden-case adapters for portalprobe.py (spec docs/specs/cpp-port/portalprobe.md). Every method case binds
// self to &portalprobe.probe (the C++ global itself).
#include "cases.hpp"
#include "portalprobe.hpp"
#include <vector>

using mapping::Map;
using portalprobe::Probe;

REGISTER("portalprobe.Probe.__init__", [](cases::CaseCtx& c) -> Val {
    c.init_self(Probe());
    return Val::none();
});

REGISTER("portalprobe.Probe.reset", [](cases::CaseCtx& c) -> Val {
    c.arg<Probe>(0).reset();
    return Val::none();
});

REGISTER("portalprobe.Probe.read", [](cases::CaseCtx& c) -> Val {
    c.arg<Probe>(0).read(c.arg<unswbc::Controller>(1), c.arg<Map>(2), c.int_arg(3), c.pol_arg(4));
    return Val::none();
});

REGISTER("portalprobe.Probe.send", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(c.arg<Probe>(0).send(c.arg<unswbc::Controller>(1), c.arg<Map>(2),
                                             c.arg<selfbody::SelfBody>(3), c.int_arg(4), c.pol_arg(5)));
});

REGISTER("portalprobe._stuck", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(portalprobe::_stuck(c.arg<Map>(0), c.arg<std::vector<int>>(1), c.int_arg(2), c.int_arg(3)));
});

REGISTER("portalprobe._hits_self", [](cases::CaseCtx& c) -> Val {
    return Val::integer(portalprobe::_hits_self(c.arg<Map>(0), c.arg<std::vector<int>>(1), c.int_arg(2), c.int_arg(3),
                                                c.int_arg(4)));
});
