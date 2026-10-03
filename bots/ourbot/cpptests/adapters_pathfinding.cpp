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
// But Python may instead have run a FRESH object that merely encodes like the cached one (bfs with
// avoid_first), leaving the cache untouched. So the runner runs the case both ways (ctx.fresh_twin() false:
// the cached object; true: this adapter treats the twin as absent and runs the argument itself); each run
// starts from a clean reload of BEFORE, and the case passes if either fully matches (tools/cppport/README.md).
std::shared_ptr<Search> cached_twin(cases::CaseCtx& c, const Search& a)
{
    if (a.m == nullptr || a.m != pathfinding::_cache_m || pathfinding::_cache_now != a.now) return nullptr;
    if (a.body != nullptr || a.known_only) return nullptr;
    const pathfinding::CacheKey key(a.start, a.max_age, a.portals);
    if (!pathfinding::_cache.contains(key)) return nullptr;
    std::shared_ptr<Search> s = pathfinding::_cache.get(key);
    if (world::encode(*s, c.identity()).str() != world::encode(a, c.identity()).str()) return nullptr;
    c.note_twin();
    if (c.fresh_twin()) return nullptr;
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

// VirtualBody(tiles) keeps the very sequence it was given, and a pytest (test_virtual_body_matches_the_old_
// loops_on_random_bodies) passes a tuple: Python's self then holds tiles=(..). The bot passes a list at every
// call site, and C++'s tiles is a vector. These two adapter-only types remember the container kind, so such
// a case compares every field (tiles' values included) instead of being dropped; the port is untouched.
struct IntSeq {                 // a Python list or tuple of ints
    std::vector<int> v;
    bool tuple = false;
};
struct VirtualBodyInit {        // a constructed VirtualBody, and whether Python's tiles is a tuple
    VirtualBody vb;
    bool tuple = false;
};
namespace cases {
template <> struct ArgCodec<IntSeq> {
    static IntSeq dec(const Val& v, CaseCtx&)
    {
        if (v.kind() == Val::Kind::Tuple) return IntSeq{world::codec::dec_int_tuple(v), true};
        return IntSeq{world::codec::Codec<std::vector<int>>::dec(v), false};
    }
    static Val enc(const IntSeq& x, const world::Args&)
    {
        return x.tuple ? world::codec::enc_int_tuple(x.v) : world::codec::Codec<std::vector<int>>::enc(x.v);
    }
};
template <> struct ArgCodec<VirtualBodyInit> {
    static VirtualBodyInit dec(const Val& v, CaseCtx&)
    {
        Val::Fields fields = v.fields();
        bool tuple = false;
        for (auto& f : fields)
            if (f.first == "tiles" && f.second.kind() == Val::Kind::Tuple) {
                f.second = world::codec::Codec<std::vector<int>>::enc(world::codec::dec_int_tuple(f.second));
                tuple = true;
            }
        VirtualBodyInit out;
        world::decode(Val::obj(v.obj_type(), std::move(fields)), out.vb);
        out.tuple = tuple;
        return out;
    }
    static Val enc(const VirtualBodyInit& x, const world::Args&)
    {
        const Val v = world::encode(x.vb);
        if (!x.tuple) return v;
        Val::Fields fields = v.fields();
        for (auto& f : fields)
            if (f.first == "tiles") f.second = world::codec::enc_int_tuple(x.vb.tiles);
        return Val::obj(v.obj_type(), std::move(fields));
    }
};
}  // namespace cases

REGISTER("pathfinding.VirtualBody.__init__", [](cases::CaseCtx& c) -> Val {
    const IntSeq& tiles = c.arg<IntSeq>(1);
    c.init_self(VirtualBodyInit{VirtualBody(tiles.v), tiles.tuple});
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
