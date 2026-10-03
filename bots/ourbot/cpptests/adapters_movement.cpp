// Golden-case adapters for movement (Task 20; module spec docs/specs/cpp-port/movement.md).
#include "cases.hpp"
#include "mapping.hpp"
#include "movement.hpp"
#include "policy.hpp"
#include "world_codec.hpp"
#include <set>
#include <string>
#include <vector>

using mapping::Map;
using Bodies = std::vector<std::vector<int>>;

namespace {
// targets / ignore_heads: any iterable of tiles in Python, recorded as a tuple, list or set. The adapter
// keeps the values in order and the container kind, so the AFTER args re-encode as recorded.
struct Tiles {
    std::vector<int> v;
    Val::Kind kind = Val::Kind::Tuple;
    std::set<int> as_set() const { return std::set<int>(v.begin(), v.end()); }
};
}  // namespace
namespace cases {
template <> struct ArgCodec<Tiles> {
    static Tiles dec(const Val& v, CaseCtx&)
    {
        if (v.kind() == Val::Kind::Tuple) return Tiles{world::codec::dec_int_tuple(v), Val::Kind::Tuple};
        if (v.kind() == Val::Kind::Set) {
            const std::set<int> s = world::codec::Codec<std::set<int>>::dec(v);
            return Tiles{std::vector<int>(s.begin(), s.end()), Val::Kind::Set};
        }
        return Tiles{world::codec::Codec<std::vector<int>>::dec(v), Val::Kind::List};
    }
    static Val enc(const Tiles& x, const world::Args&)
    {
        if (x.kind == Val::Kind::Tuple) return world::codec::enc_int_tuple(x.v);
        if (x.kind == Val::Kind::Set) return world::codec::Codec<std::set<int>>::enc(x.as_set());
        return world::codec::Codec<std::vector<int>>::enc(x.v);
    }
};
}  // namespace cases

namespace {
// Positional i, else keyword `name`, else Python's default (an empty tuple / the bool given).
Tiles tiles_param(cases::CaseCtx& c, int i, const char* name)
{
    if (c.n_args() > i) return c.arg<Tiles>(i);
    return c.has_kw(name) ? c.kw<Tiles>(name) : Tiles{};
}
bool bool_param(cases::CaseCtx& c, int i, const char* name, bool dflt)
{
    if (c.n_args() > i) return c.bool_arg(i);
    return c.has_kw(name) ? c.kw<bool>(name) : dflt;
}
}  // namespace

REGISTER("movement.why_not", [](cases::CaseCtx& c) -> Val {
    return Val::str_(movement::why_not(c.arg<Map>(0), c.int_arg(1), c.int_arg(2), c.int_arg(3), c.pol_kw("pol")));
});

REGISTER("movement.can_move", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(movement::can_move(c.arg<Map>(0), c.int_arg(1), c.int_arg(2), c.int_arg(3), c.pol_kw("pol")));
});

REGISTER("movement.first_safe", [](cases::CaseCtx& c) -> Val {
    return Val::integer(movement::first_safe(c.arg<Map>(0), c.int_arg(1), c.int_arg(2), c.int_arg(3), c.pol_kw("pol")));
});

REGISTER("movement.last_resort", [](cases::CaseCtx& c) -> Val {
    return Val::integer(movement::last_resort(c.arg<Map>(0), c.int_arg(1), c.int_arg(2), c.pol_kw("pol")));
});

REGISTER("movement.portal_step", [](cases::CaseCtx& c) -> Val {
    return Val::integer(movement::portal_step(c.arg<Map>(0), c.int_arg(1), c.int_arg(2)));
});

namespace {
// pol: keyword-only in Python, positional in _trapped
const policy::Policy& pol_at(cases::CaseCtx& c, int i) { return c.n_args() > i ? c.pol_arg(i) : c.pol_kw("pol"); }
}  // namespace

REGISTER("movement.trapped", [](cases::CaseCtx& c) -> Val {
    return Val::str_(movement::trapped(c.arg<unswbc::Controller>(0), c.arg<Map>(1), c.int_arg(2), c.int_arg(3),
                                       c.pol_kw("pol")));
});

REGISTER("movement._trapped", [](cases::CaseCtx& c) -> Val {
    return c.enc(movement::_trapped(c.arg<unswbc::Controller>(0), c.arg<Map>(1), c.int_arg(2), c.int_arg(3),
                                    pol_at(c, 4)));
});

REGISTER("movement.step", [](cases::CaseCtx& c) -> Val {
    return Val::integer(movement::step(c.arg<unswbc::Controller>(0), c.arg<Map>(1), c.int_arg(2), c.int_arg(3),
                                       c.int_arg(4), c.pol_kw("pol")));
});

// sprint_steps(m, body_tiles, head, dirs, now, targets=(), room_check=False, *, pol, ignore_heads=(), friendly=True)
REGISTER("movement.sprint_steps", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const std::vector<int>& body = c.arg<std::vector<int>>(1);
    const int head = c.int_arg(2);
    const std::vector<int>& dirs = c.arg<std::vector<int>>(3);
    const int now = c.int_arg(4);
    const std::set<int> targets = tiles_param(c, 5, "targets").as_set();
    const bool room_check = bool_param(c, 6, "room_check", false);
    const std::vector<int> ignore = tiles_param(c, 99, "ignore_heads").v;
    const bool friendly = bool_param(c, 99, "friendly", true);
    return c.enc(movement::sprint_steps(m, body, head, dirs, now, targets, room_check, c.pol_kw("pol"), ignore, friendly));
});

// _shorter(m, body_tiles, bodies, top, dirs, now, targets, room_check, pol, ignore_heads=(), friendly=True)
REGISTER("movement._shorter", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const std::vector<int>& body = c.arg<std::vector<int>>(1);
    const Bodies& bodies = c.arg<Bodies>(2);
    const int top = c.int_arg(3);
    const std::vector<int>& dirs = c.arg<std::vector<int>>(4);
    const int now = c.int_arg(5);
    const std::set<int> targets = c.arg<Tiles>(6).as_set();
    const bool room_check = c.bool_arg(7);
    const policy::Policy& pol = pol_at(c, 8);
    const std::vector<int> ignore = tiles_param(c, 9, "ignore_heads").v;
    const bool friendly = bool_param(c, 10, "friendly", true);
    return c.enc(movement::_shorter(m, body, bodies, top, dirs, now, targets, room_check, pol, ignore, friendly));
});

// _end_ok(m, body_tiles, bodies, k, now, targets, room_check, pol, ignore_heads=(), friendly=True)
REGISTER("movement._end_ok", [](cases::CaseCtx& c) -> Val {
    const Map& m = c.arg<Map>(0);
    const std::vector<int>& body = c.arg<std::vector<int>>(1);
    const Bodies& bodies = c.arg<Bodies>(2);
    const int k = c.int_arg(3), now = c.int_arg(4);
    const std::set<int> targets = c.arg<Tiles>(5).as_set();
    const bool room_check = c.bool_arg(6);
    const policy::Policy& pol = pol_at(c, 7);
    const std::vector<int> ignore = tiles_param(c, 8, "ignore_heads").v;
    const bool friendly = bool_param(c, 9, "friendly", true);
    return Val::boolean(movement::_end_ok(m, body, bodies, k, now, targets, room_check, pol, ignore, friendly));
});

// sprint(ct, m, body_tiles, head, dirs, now, targets=(), room_check=False, *, pol, ignore_heads=(), friendly=True)
REGISTER("movement.sprint", [](cases::CaseCtx& c) -> Val {
    unswbc::Controller& ct = c.arg<unswbc::Controller>(0);
    const Map& m = c.arg<Map>(1);
    const std::vector<int>& body = c.arg<std::vector<int>>(2);
    const int head = c.int_arg(3);
    const std::vector<int>& dirs = c.arg<std::vector<int>>(4);
    const int now = c.int_arg(5);
    const std::set<int> targets = tiles_param(c, 6, "targets").as_set();
    const bool room_check = bool_param(c, 7, "room_check", false);
    const std::vector<int> ignore = tiles_param(c, 99, "ignore_heads").v;
    const bool friendly = bool_param(c, 99, "friendly", true);
    return c.enc(movement::sprint(ct, m, body, head, dirs, now, targets, room_check, c.pol_kw("pol"), ignore, friendly));
});
