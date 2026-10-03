// Golden-case adapters for merge.py (spec docs/specs/cpp-port/merge.md).
#include "cases.hpp"
#include "merge.hpp"

REGISTER("merge.merging", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(merge::merging(c.int_arg(0)));
});

REGISTER("merge.suicide_now", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(merge::suicide_now(c.arg<unswbc::Controller>(0), c.arg<mapping::Map>(1), c.int_arg(2)));
});

REGISTER("merge.walk", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(merge::walk(c.arg<unswbc::Controller>(0), c.arg<mapping::Map>(1),
                                    c.arg<std::vector<int>>(2), c.int_arg(3), c.int_arg(4)));
});

REGISTER("merge.walk_dir", [](cases::CaseCtx& c) -> Val {
    return Val::integer(merge::walk_dir(c.arg<mapping::Map>(0), c.arg<std::vector<int>>(1), c.int_arg(2),
                                        c.int_arg(3), c.int_arg(4), c.int_arg(5)));
});
