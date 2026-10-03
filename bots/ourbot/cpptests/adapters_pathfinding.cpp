// Golden-case adapters for pathfinding (Task 14; module spec docs/specs/cpp-port/pathfinding.md).
#include "cases.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include <optional>
#include <set>
#include <vector>

using mapping::Map;
using pathfinding::Search;
using pathfinding::VirtualBody;

// A VirtualBody argument that may be None (can_enter's and Search's body).
namespace cases {
template <> struct ArgCodec<std::optional<VirtualBody>> {
    static std::optional<VirtualBody> dec(const Val& v, CaseCtx& c)
    {
        if (v.is_none()) return std::nullopt;
        return ArgCodec<VirtualBody>::dec(v, c);
    }
    static Val enc(const std::optional<VirtualBody>& x, const world::Args& ids)
    {
        return x ? ArgCodec<VirtualBody>::enc(*x, ids) : Val::none();
    }
};
}  // namespace cases

namespace {
// Positional i, else keyword `name`, else Python's default.
bool given(cases::CaseCtx& c, int i, const char* name) { return c.n_args() > i || c.has_kw(name); }
int int_param(cases::CaseCtx& c, int i, const char* name, int dflt)
{
    if (c.n_args() > i) return c.int_arg(i);
    return c.has_kw(name) ? c.kw<int>(name) : dflt;
}
bool bool_param(cases::CaseCtx& c, int i, const char* name, bool dflt)
{
    if (c.n_args() > i) return c.bool_arg(i);
    return c.has_kw(name) ? c.kw<bool>(name) : dflt;
}
template <class T> T* opt_param(cases::CaseCtx& c, int i, const char* name)
{
    if (!given(c, i, name)) return nullptr;
    std::optional<T>& o = c.n_args() > i ? c.arg<std::optional<T>>(i) : c.kw<std::optional<T>>(name);
    return o ? &*o : nullptr;
}
}  // namespace

REGISTER("pathfinding.can_enter", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const int idx = c.int_arg(1), t = c.int_arg(2), now = c.int_arg(3);
    const int max_age = int_param(c, 4, "max_age", 0);
    const VirtualBody* body = opt_param<VirtualBody>(c, 5, "body");
    return Val::boolean(pathfinding::can_enter(m, idx, t, now, max_age, body));
});

REGISTER("pathfinding.VirtualBody.__init__", [](cases::CaseCtx& c) -> Val {
    c.init_self(VirtualBody(c.arg<std::vector<int>>(1)));
    return Val::none();
});

REGISTER("pathfinding.free_steps", [](cases::CaseCtx& c) -> Val {
    return Val::integer(pathfinding::free_steps(c.int_arg(0)));
});

REGISTER("pathfinding.tiles_to_dirs", [](cases::CaseCtx& c) -> Val {
    return c.enc(pathfinding::tiles_to_dirs(c.arg<Map>(0), c.int_arg(1), c.arg<std::vector<int>>(2)));
});

REGISTER("pathfinding.torus_dist", [](cases::CaseCtx& c) -> Val {
    return Val::integer(pathfinding::torus_dist(c.arg<Map>(0), c.int_arg(1), c.int_arg(2)));
});

REGISTER("pathfinding.Search.__init__", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(1);
    const int start = c.int_arg(2), now = c.int_arg(3);
    const int max_age = int_param(c, 4, "max_age", 0);
    const VirtualBody* body = opt_param<VirtualBody>(c, 5, "body");
    const bool known_only = bool_param(c, 6, "known_only", false);
    const std::set<int>* avoid_first = opt_param<std::set<int>>(c, 7, "avoid_first");
    const bool portals = bool_param(c, 8, "portals", true);
    c.init_self(Search(m, start, now, max_age, body, known_only, avoid_first, portals));
    return Val::none();
});

REGISTER("pathfinding.Search._expand_start", [](cases::CaseCtx& c) -> Val {
    c.arg<Search>(0)._expand_start(c.arg<std::set<int>>(1));
    return Val::none();
});

REGISTER("pathfinding.Search.reached", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(c.arg<Search>(0).reached(c.int_arg(1)));
});

REGISTER("pathfinding.Search.complete", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(c.arg<Search>(0).complete());
});

REGISTER("pathfinding.Search.path_tiles", [](cases::CaseCtx& c) -> Val {
    return c.enc(c.arg<Search>(0).path_tiles(c.int_arg(1)));
});

REGISTER("pathfinding.Search.path", [](cases::CaseCtx& c) -> Val {
    return c.enc(c.arg<Search>(0).path(c.int_arg(1)));
});
