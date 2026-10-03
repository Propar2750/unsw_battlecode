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

namespace cases {
template <> struct ArgCodec<std::optional<routes::Route>> {   // _send_route's r: None or a Route
    static std::optional<routes::Route> dec(const Val& v, CaseCtx& c)
    {
        if (v.is_none()) return std::nullopt;
        return ArgCodec<routes::Route>::dec(v, c);
    }
    static Val enc(const std::optional<routes::Route>& x, const world::Args& ids)
    {
        return x ? ArgCodec<routes::Route>::enc(*x, ids) : Val::none();
    }
};
}  // namespace cases

REGISTER("normal_turn._portal_yield", [](cases::CaseCtx& c) -> Val {
    return c.enc(normal_turn::_portal_yield(c.arg<unswbc::Controller>(0), c.arg<Map>(1),
                                            c.arg<std::vector<int>>(2), c.int_arg(3), c.int_arg(4), c.int_arg(5)));
});

REGISTER("normal_turn.execute_turn", [](cases::CaseCtx& c) -> Val {
    return c.enc(normal_turn::execute_turn(c.arg<unswbc::Controller>(0), c.arg<Map>(1),
                                           c.arg<selfbody::SelfBody>(2), c.int_arg(3)));
});

REGISTER("normal_turn.first_turn", [](cases::CaseCtx& c) -> Val {
    return c.enc(normal_turn::first_turn(c.arg<unswbc::Controller>(0), c.arg<Map>(1), c.arg<std::vector<int>>(2),
                                         c.int_arg(3), c.int_arg(4), c.int_arg(5)));
});

REGISTER("normal_turn._in_pocket", [](cases::CaseCtx& c) -> Val {
    return c.enc(normal_turn::_in_pocket(c.arg<unswbc::Controller>(0), c.arg<Map>(1), c.arg<std::vector<int>>(2),
                                         c.int_arg(3), c.int_arg(4)));
});

REGISTER("normal_turn._send_route", [](cases::CaseCtx& c) -> Val {
    // friendly: positional 6, else keyword, else Python's default True
    const bool friendly = c.n_args() > 6 ? c.bool_arg(6) : (c.has_kw("friendly") ? c.kw<bool>("friendly") : true);
    return Val::boolean(normal_turn::_send_route(c.arg<unswbc::Controller>(0), c.arg<Map>(1),
                                                 c.arg<std::vector<int>>(2), c.int_arg(3), c.int_arg(4),
                                                 c.arg<std::optional<routes::Route>>(5), friendly));
});

REGISTER("normal_turn._fallback", [](cases::CaseCtx& c) -> Val {
    return c.enc(normal_turn::_fallback(c.arg<unswbc::Controller>(0), c.arg<Map>(1), c.arg<std::vector<int>>(2),
                                        c.int_arg(3), c.int_arg(4), c.int_arg(5)));
});
