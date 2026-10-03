// Golden-case adapters for merge.py (spec docs/specs/cpp-port/merge.md; merging only so far).
#include "cases.hpp"
#include "merge.hpp"

REGISTER("merge.merging", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(merge::merging(c.int_arg(0)));
});
