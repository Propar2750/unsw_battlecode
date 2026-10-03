// Golden-case adapters for attacking.py (spec docs/specs/cpp-port/attacking.md).
#include "attacking.hpp"
#include "cases.hpp"
#include <optional>
#include <vector>

using mapping::Map;
using Dirs = std::vector<int>;

REGISTER("attacking.sprint_attack_viable", [](cases::CaseCtx& c) -> Val {
    return c.enc(attacking::sprint_attack_viable(c.arg<Map>(0), c.arg<Dirs>(1), c.int_arg(2), c.int_arg(3), c.int_arg(4)));
});

REGISTER("attacking.simulate", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(attacking::simulate(c.arg<Map>(0), c.arg<Dirs>(1), c.arg<Dirs>(2)));
});

REGISTER("attacking.find_attack", [](cases::CaseCtx& c) -> Val {
    return c.enc(attacking::find_attack(c.arg<Map>(0), c.arg<Dirs>(1), c.int_arg(2), c.int_arg(3), c.int_arg(4)));
});

REGISTER("attacking.attack", [](cases::CaseCtx& c) -> Val {
    attacking::attack(c.arg<unswbc::Controller>(0), c.arg<Dirs>(1));
    return Val::none();
});

REGISTER("attacking.enemy_queen_head", [](cases::CaseCtx& c) -> Val {
    return Val::integer(attacking::enemy_queen_head(c.arg<Map>(0), c.int_arg(1)));
});

REGISTER("attacking.kill_queen", [](cases::CaseCtx& c) -> Val {
    return c.enc(attacking::kill_queen(c.arg<Map>(0), c.arg<Dirs>(1), c.int_arg(2), c.int_arg(3)));
});

REGISTER("attacking.chase_path", [](cases::CaseCtx& c) -> Val {
    return c.enc(attacking::chase_path(c.arg<Map>(0), c.int_arg(1), c.int_arg(2), c.int_arg(3)));
});
