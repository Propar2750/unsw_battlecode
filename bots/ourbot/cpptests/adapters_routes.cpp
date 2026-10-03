// Golden-case adapters for routes (Task 22; module spec docs/specs/cpp-port/routes.md).
#include "cases.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "routes.hpp"
#include "world_codec.hpp"
#include <memory>
#include <optional>
#include <set>
#include <string>
#include <tuple>
#include <vector>

using mapping::Map;
using pathfinding::Search;

namespace {
// A Python list or tuple of ints (body_tiles, seq, cands, targets): the adapter keeps the container kind so
// the AFTER args re-encode as recorded; the port gets a vector.
struct RoutesIntSeq {
    std::vector<int> v;
    bool tuple = false;
};
}  // namespace
namespace cases {
template <> struct ArgCodec<RoutesIntSeq> {
    static RoutesIntSeq dec(const Val& v, CaseCtx&)
    {
        if (v.kind() == Val::Kind::Tuple) return RoutesIntSeq{world::codec::dec_int_tuple(v), true};
        return RoutesIntSeq{world::codec::Codec<std::vector<int>>::dec(v), false};
    }
    static Val enc(const RoutesIntSeq& x, const world::Args&)
    {
        return x.tuple ? world::codec::enc_int_tuple(x.v) : world::codec::Codec<std::vector<int>>::enc(x.v);
    }
};
template <> struct ArgCodec<std::optional<RoutesIntSeq>> {   // None or a list / tuple (_leg's body_tiles)
    static std::optional<RoutesIntSeq> dec(const Val& v, CaseCtx& c)
    {
        if (v.is_none()) return std::nullopt;
        return ArgCodec<RoutesIntSeq>::dec(v, c);
    }
    static Val enc(const std::optional<RoutesIntSeq>& x, const world::Args& ids)
    {
        return x ? ArgCodec<RoutesIntSeq>::enc(*x, ids) : Val::none();
    }
};
}  // namespace cases

namespace {
// Positional i, else keyword `name`, else Python's default.
bool bool_param(cases::CaseCtx& c, int i, const char* name, bool dflt)
{
    if (c.n_args() > i) return c.bool_arg(i);
    return c.has_kw(name) ? c.kw<bool>(name) : dflt;
}
std::vector<int>& seq_arg(cases::CaseCtx& c, int i) { return c.arg<RoutesIntSeq>(i).v; }
}  // namespace

REGISTER("routes.Route.__init__", [](cases::CaseCtx& c) -> Val {
    c.init_self(routes::Route(seq_arg(c, 1), seq_arg(c, 2), c.int_arg(3), c.int_arg(4), c.int_arg(5),
                              seq_arg(c, 6), c.arg<double>(7)));
    return Val::none();
});

REGISTER("routes._advance", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    std::vector<int>& body = c.arg<std::vector<int>>(1);
    std::set<int>& eaten = c.arg<std::set<int>>(2);
    const std::vector<int>& path = c.arg<std::vector<int>>(3);
    return Val::integer(routes::_advance(m, body, eaten, path, c.int_arg(4), c.int_arg(5)));
});

REGISTER("routes._leg", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const int a = c.int_arg(1), b = c.int_arg(2), now = c.int_arg(3);
    routes::Legs& legs = c.arg<routes::Legs>(4);
    const std::vector<int>* body = nullptr;
    if (c.n_args() > 5 || c.has_kw("body_tiles")) {
        std::optional<RoutesIntSeq>& o =
            c.n_args() > 5 ? c.arg<std::optional<RoutesIntSeq>>(5) : c.kw<std::optional<RoutesIntSeq>>("body_tiles");
        if (o) body = &o->v;
    }
    const bool portals = bool_param(c, 6, "portals", true);
    return c.enc(routes::_leg(m, a, b, now, legs, body, portals));
});

namespace {
// ranked's list of (est, r, -rank, seq): seq is a tuple
Val enc_ranked(const std::vector<routes::Ranked>& xs)
{
    std::vector<Val> out;
    for (const auto& [est, r, nrank, seq] : xs)
        out.push_back(Val::tuple({world::codec::Codec<double>::enc(est), Val::integer(r), Val::integer(nrank),
                                  world::codec::enc_int_tuple(seq)}));
    return Val::list(std::move(out));
}
}  // namespace

REGISTER("routes.ranked", [](cases::CaseCtx& c) -> Val {
    return enc_ranked(routes::ranked(c.arg<Map>(0), c.arg<Search>(1), seq_arg(c, 2)));
});

REGISTER("routes.candidates", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const int head = c.int_arg(1), now = c.int_arg(2);
    const std::vector<int>& body = seq_arg(c, 3);
    const bool friendly = c.has_kw("friendly") ? c.kw<bool>("friendly") : true;
    const bool claims = c.has_kw("claims") ? c.kw<bool>("claims") : true;
    const auto [s, cands] = routes::candidates(m, head, now, body, c.pol_kw("pol"), friendly, claims);
    return Val::tuple({c.enc(*s), c.enc(cands)});
});

REGISTER("routes.walk", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const Search& s = c.arg<Search>(1);
    const std::vector<int>& seq = seq_arg(c, 2);
    const std::vector<int>& body = seq_arg(c, 3);
    const int now = c.int_arg(4);
    routes::Legs& legs = c.arg<routes::Legs>(5);
    const bool portals = bool_param(c, 6, "portals", true);
    return c.enc(routes::walk(m, s, seq, body, now, legs, portals));
});

REGISTER("routes.plan", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const int head = c.int_arg(1), now = c.int_arg(2);
    const std::vector<int>& body = seq_arg(c, 3);
    const bool in_pocket = c.bool_arg(4), can_split_later = c.bool_arg(5);
    const std::optional<routes::Route> r = routes::plan(m, head, now, body, in_pocket, can_split_later, c.pol_kw("pol"));
    return r ? c.enc(*r) : Val::none();
});
