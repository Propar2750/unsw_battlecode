// Golden-case adapters for defense.py (spec docs/specs/cpp-port/defense.md).
#include "cases.hpp"
#include "defense.hpp"

using mapping::Map;

REGISTER("defense.end_tiles", [](cases::CaseCtx& c) -> Val {
    return c.enc(defense::end_tiles(c.arg<Map>(0), c.arg<std::vector<int>>(1), c.int_arg(2), c.int_arg(3),
                                    c.int_arg(4)));
});

REGISTER("defense.threat_heads", [](cases::CaseCtx& c) -> Val {
    return c.enc(defense::threat_heads(c.arg<Map>(0), c.arg<defense::Ends>(1), c.int_arg(2),
                                       c.arg<std::vector<safety::Reach>>(3)));
});

REGISTER("defense.distances", [](cases::CaseCtx& c) -> Val {
    return c.enc(defense::distances(c.arg<Map>(0), c.arg<std::vector<int>>(1), c.arg<defense::Ends>(2),
                                    c.arg<std::vector<int>>(3), c.int_arg(4)));
});

REGISTER("defense.choose", [](cases::CaseCtx& c) -> Val {
    return c.enc(defense::choose(c.arg<Map>(0), c.arg<defense::Ends>(1), c.arg<std::set<int>>(2),
                                 c.arg<defense::Dist>(3), c.int_arg(4)));
});

REGISTER("defense.defend", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(defense::defend(c.arg<unswbc::Controller>(0), c.arg<Map>(1), c.arg<selfbody::SelfBody>(2),
                                        c.int_arg(3)));
});
