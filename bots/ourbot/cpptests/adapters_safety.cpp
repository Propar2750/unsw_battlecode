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
