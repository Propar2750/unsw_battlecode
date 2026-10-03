// Golden-case adapters for safety (Task 19; module spec docs/specs/cpp-port/safety.md).
#include "cases.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "safety.hpp"
#include "world_codec.hpp"
#include <optional>
#include <set>
#include <string>
#include <tuple>
#include <vector>

using mapping::Map;

namespace {
// Positional i, else keyword `name`, else Python's default.
bool bool_param(cases::CaseCtx& c, int i, const char* name, bool dflt)
{
    if (c.n_args() > i) return c.bool_arg(i);
    return c.has_kw(name) ? c.kw<bool>(name) : dflt;
}
// pol: keyword-only in Python, positional only in _raw
const policy::Policy& pol_of(cases::CaseCtx& c) { return c.pol_kw("pol"); }

// _turn_cache's result, the dict itself written inline: keys as the world writes them, a (code, count)
// under a room key and a bool under an escape key.
Val enc_safety_cache(const PyDict<safety::SafetyKey, safety::SafetyVal, safety::SafetyKey::Hash>& d)
{
    Val::DictItems out;
    for (const auto& kv : d) {
        Val v = std::holds_alternative<bool>(kv.second)
                    ? Val::boolean(std::get<bool>(kv.second))
                    : world::codec::Codec<std::tuple<int, int>>::enc(std::get<std::tuple<int, int>>(kv.second));
        out.emplace_back(world::codec::Codec<safety::SafetyKey>::enc(kv.first), std::move(v));
    }
    return Val::dict(std::move(out));
}
}  // namespace

// ignore_heads: any iterable of tiles in Python; recorded as a tuple, list or set. The adapter keeps the
// container kind so the AFTER args re-encode as recorded; the port gets the values in their order.
struct IntIterable {
    std::vector<int> v;
    Val::Kind kind = Val::Kind::Tuple;
};
namespace cases {
template <> struct ArgCodec<IntIterable> {
    static IntIterable dec(const Val& v, CaseCtx&)
    {
        if (v.kind() == Val::Kind::Tuple) return IntIterable{world::codec::dec_int_tuple(v), Val::Kind::Tuple};
        if (v.kind() == Val::Kind::Set) {
            const std::set<int> s = world::codec::Codec<std::set<int>>::dec(v);
            return IntIterable{std::vector<int>(s.begin(), s.end()), Val::Kind::Set};
        }
        return IntIterable{world::codec::Codec<std::vector<int>>::dec(v), Val::Kind::List};
    }
    static Val enc(const IntIterable& x, const world::Args&)
    {
        if (x.kind == Val::Kind::Tuple) return world::codec::enc_int_tuple(x.v);
        if (x.kind == Val::Kind::Set) return world::codec::Codec<std::set<int>>::enc(std::set<int>(x.v.begin(), x.v.end()));
        return world::codec::Codec<std::vector<int>>::enc(x.v);
    }
};
}  // namespace cases

namespace {
std::vector<int> ignore_of(cases::CaseCtx& c)
{
    return c.has_kw("ignore_heads") ? c.kw<IntIterable>("ignore_heads").v : std::vector<int>{};
}
}  // namespace

REGISTER("safety.final_body", [](cases::CaseCtx& c) -> Val {
    const bool eat = bool_param(c, 2, "eat", true);
    return c.enc(safety::final_body(c.arg<std::vector<int>>(0), c.arg<std::vector<int>>(1), eat));
});

REGISTER("safety.clear_cache", [](cases::CaseCtx&) -> Val {
    safety::clear_cache();
    return Val::none();
});

REGISTER("safety._turn_cache", [](cases::CaseCtx& c) -> Val {
    return enc_safety_cache(safety::_turn_cache(c.arg<Map>(0), c.int_arg(1)));
});

REGISTER("safety._room_search", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const pathfinding::VirtualBody& vb = c.arg<pathfinding::VirtualBody>(1);
    const int head = c.int_arg(2), now = c.int_arg(3), max_age = c.int_arg(4), room = c.int_arg(5);
    const bool portals = bool_param(c, 6, "portals", true);
    return c.enc(safety::_room_search(m, vb, head, now, max_age, room, portals));
});

REGISTER("safety._safety", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const std::vector<int>& body = c.arg<std::vector<int>>(1);
    const std::vector<int>& path = c.arg<std::vector<int>>(2);
    const int now = c.int_arg(3);
    const bool eat = bool_param(c, 4, "eat", true);
    return c.enc(safety::_safety(m, body, path, now, eat, pol_of(c)));
});

REGISTER("safety._raw", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const std::vector<int>& fin = c.arg<std::vector<int>>(1);
    const int now = c.int_arg(2);
    return c.enc(safety::_raw(m, fin, now, c.pol_arg(3)));
});

REGISTER("safety.trap_class", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const std::vector<int>& body = c.arg<std::vector<int>>(1);
    const int now = c.int_arg(2);
    return c.enc(safety::trap_class(m, body, now, pol_of(c)));
});

REGISTER("safety.safe_check", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const std::vector<int>& body = c.arg<std::vector<int>>(1);
    const std::vector<int>& path = c.arg<std::vector<int>>(2);
    const int now = c.int_arg(3);
    const bool eat = bool_param(c, 4, "eat", true);
    return Val::integer(safety::safe_check(m, body, path, now, eat, pol_of(c)));
});

REGISTER("safety.escape_check", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const std::vector<int>& fin = c.arg<std::vector<int>>(1);
    const int now = c.int_arg(2);
    return Val::boolean(safety::escape_check(m, fin, now, pol_of(c)));
});

REGISTER("safety._seen_length", [](cases::CaseCtx& c) -> Val {
    return Val::integer(safety::_seen_length(c.arg<Map>(0), c.arg<std::set<int>>(1), c.int_arg(2)));
});

REGISTER("safety._can_reach", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const int h = c.int_arg(1), idx = c.int_arg(2), length = c.int_arg(3);
    const std::set<int>& post_set = c.arg<std::set<int>>(4);
    return Val::boolean(safety::_can_reach(m, h, idx, length, post_set, c.int_arg(5)));
});

REGISTER("safety.reach_set", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const int h = c.int_arg(1), length = c.int_arg(2);
    const std::set<int>& blocked = c.arg<std::set<int>>(3);
    return c.enc(safety::reach_set(m, h, length, blocked, c.int_arg(4)));
});

REGISTER("safety.reach_length", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const int h = c.int_arg(1);
    return c.enc(safety::reach_length(m, h, c.pol_arg(2)));
});

REGISTER("safety.reported_danger", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(safety::reported_danger(c.arg<Map>(0), c.int_arg(1)));
});

REGISTER("safety.portal_side", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(safety::portal_side(c.arg<Map>(0), c.int_arg(1)));
});

REGISTER("safety.enemy_check", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const int idx = c.int_arg(1), now = c.int_arg(2);
    const std::vector<int>& body = c.arg<std::vector<int>>(3);
    return Val::boolean(safety::enemy_check(m, idx, now, body, pol_of(c), ignore_of(c)));
});

REGISTER("safety.enemy_reaches", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const int now = c.int_arg(1);
    const std::set<int>& blocked = c.arg<std::set<int>>(2);
    return c.enc(safety::enemy_reaches(m, now, blocked, pol_of(c), ignore_of(c)));
});

REGISTER("safety.enemy_check_pre", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const int idx = c.int_arg(1), now = c.int_arg(2);
    const std::vector<int>& body = c.arg<std::vector<int>>(3);
    const std::vector<safety::Reach>& reaches = c.arg<std::vector<safety::Reach>>(4);
    const bool reported = c.has_kw("reported") ? c.kw<bool>("reported") : true;
    return Val::boolean(safety::enemy_check_pre(m, idx, now, body, reaches, pol_of(c), reported));
});

REGISTER("safety._ally_heads", [](cases::CaseCtx& c) -> Val {
    return c.enc(safety::_ally_heads(c.arg<Map>(0), c.int_arg(1)));
});

REGISTER("safety.portal_check", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(safety::portal_check(c.int_arg(0)));
});

REGISTER("safety.friendly_check", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const int idx = c.int_arg(1), now = c.int_arg(2);
    const std::vector<int>& body = c.arg<std::vector<int>>(3);
    return Val::boolean(safety::friendly_check(m, idx, now, body, pol_of(c)));
});
