// Golden-case adapters for splitting.py (spec docs/specs/cpp-port/splitting.md).
// _most_pearls takes callables and has no cases (cpptests/no_cases.txt); test_splitting.cpp covers it.
#include "cases.hpp"
#include "splitting.hpp"
#include <vector>

using mapping::Map;
using Dirs = std::vector<int>;

REGISTER("splitting.decide", [](cases::CaseCtx& c) -> Val {
    return Val::integer(splitting::decide(c.arg<unswbc::Controller>(0), c.arg<Map>(1), c.arg<selfbody::SelfBody>(2),
                                          c.int_arg(3), c.pol_kw("pol")));
});

REGISTER("splitting.is_candidate", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(splitting::is_candidate(c.arg<Map>(0), c.int_arg(1), c.int_arg(2), c.int_arg(3)));
});

REGISTER("splitting.head_pearls", [](cases::CaseCtx& c) -> Val {
    return Val::integer(splitting::head_pearls(c.arg<Map>(0), c.arg<Dirs>(1), c.int_arg(2), c.int_arg(3), c.int_arg(4)));
});

REGISTER("splitting.tail_pearls", [](cases::CaseCtx& c) -> Val {
    return Val::integer(splitting::tail_pearls(c.arg<Map>(0), c.arg<Dirs>(1), c.int_arg(2), c.int_arg(3)));
});
