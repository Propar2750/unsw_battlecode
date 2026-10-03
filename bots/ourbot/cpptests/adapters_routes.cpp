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
}  // namespace cases

namespace {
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
