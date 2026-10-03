// Golden-case adapters for pathfinding (Task 14; module spec docs/specs/cpp-port/pathfinding.md).
#include "cases.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include <memory>
#include <optional>
#include <set>
#include <string>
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
// A goal / cross argument: the tracer skips calls with a callable, so a recorded one is always None.
void require_none(cases::CaseCtx& c, int i, const char* name)
{
    if (!given(c, i, name)) return;
    const std::optional<int>& v = c.n_args() > i ? c.arg<std::optional<int>>(i) : c.kw<std::optional<int>>(name);
    if (v) throw cases::AdapterError{std::string(name) + " is not None"};
}

// The tracer writes a Search argument inline even when it is the cached Search in pathfinding._cache, so
// a resumed cached Search shows up as a changed AFTER world. The argument is taken for the cached object
// when the cache belongs to its Map and round, it could be cached (no body, not known_only), its key is
// there, and both encode the same. The adapter then calls the method on the cached object and copies the
// result back into the argument (spec pathfinding.md, "Waivers and test-harness notes").
std::shared_ptr<Search> cached_twin(cases::CaseCtx& c, const Search& a)
{
    if (a.m == nullptr || a.m != pathfinding::_cache_m || pathfinding::_cache_now != a.now) return nullptr;
    if (a.body != nullptr || a.known_only) return nullptr;
    const pathfinding::CacheKey key(a.start, a.max_age, a.portals);
    if (!pathfinding::_cache.contains(key)) return nullptr;
    std::shared_ptr<Search> s = pathfinding::_cache.get(key);
    if (world::encode(*s, c.identity()).str() != world::encode(a, c.identity()).str()) return nullptr;
    return s;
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

REGISTER("pathfinding.Search.dist_to", [](cases::CaseCtx& c) -> Val {
    Search& a = c.arg<Search>(0);
    const int idx = c.int_arg(1);
    const std::shared_ptr<Search> twin = cached_twin(c, a);
    const int d = (twin ? *twin : a).dist_to(idx);
    if (twin) a = *twin;
    return Val::integer(d);
});

REGISTER("pathfinding.Search.run", [](cases::CaseCtx& c) -> Val {
    Search& a = c.arg<Search>(0);
    require_none(c, 1, "goal");
    const int max_dist = int_param(c, 2, "max_dist", -1);
    require_none(c, 3, "cross");
    const std::shared_ptr<Search> twin = cached_twin(c, a);
    (twin ? *twin : a).run({}, max_dist, {});
    if (twin) a = *twin;
    return c.enc(a);
});

REGISTER("pathfinding.clear_cache", [](cases::CaseCtx&) -> Val {
    pathfinding::clear_cache();
    return Val::none();
});

REGISTER("pathfinding.bfs", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const int start = c.int_arg(1), now = c.int_arg(2);
    require_none(c, 3, "goal");
    const int max_dist = int_param(c, 4, "max_dist", -1);
    const int max_age = int_param(c, 5, "max_age", 0);
    const VirtualBody* body = opt_param<VirtualBody>(c, 6, "body");
    const bool known_only = bool_param(c, 7, "known_only", false);
    require_none(c, 8, "cross");
    const std::set<int>* avoid_first = opt_param<std::set<int>>(c, 9, "avoid_first");
    const bool portals = bool_param(c, 10, "portals", true);
    const std::shared_ptr<Search> s =
        pathfinding::bfs(m, start, now, {}, max_dist, max_age, body, known_only, {}, avoid_first, portals);
    return c.enc(*s);
});

REGISTER("pathfinding.astar", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const int start = c.int_arg(1), target = c.int_arg(2), now = c.int_arg(3);
    const int max_age = int_param(c, 4, "max_age", 0);
    const int max_nodes = int_param(c, 5, "max_nodes", -1);
    return c.enc(pathfinding::astar(m, start, target, now, max_age, max_nodes));
});
