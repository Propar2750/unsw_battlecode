// Golden-case adapters for policy.py (spec docs/specs/cpp-port/policy.md).
#include "cases.hpp"
#include "policy.hpp"

namespace {

// Field index -> kind of value: 's' str, 'b' bool, 'i' int (policy.py:34-51 order).
const char FIELD_KINDS[] = "sbbibbibbibibbbi";
const char* const FIELD_NAMES[] = {
    "name", "may_split", "may_trade", "room_tiles", "unseen_counts_as_room", "allow_unknown_no_path",
    "fog_room_tiles", "cross_unknown_portals", "fear_all_enemy_heads", "unsure_enemy_extra",
    "avoid_reported_enemies", "sprint_radius", "cross_portals", "avoid_portal_tiles", "avoid_boxing_allies",
    "explore_ally_penalty"};

Val enc_value(const policy::PolicyValue& v)
{
    if (auto* s = std::get_if<std::string>(&v)) return Val::str_(*s);
    if (auto* b = std::get_if<bool>(&v)) return Val::boolean(*b);
    return Val::integer(std::get<int>(v));
}

}  // namespace

REGISTER("policy.Policy.__init__", [](cases::CaseCtx& c) -> Val {
    std::vector<policy::PolicyValue> values;
    for (int i = 1; i < c.n_args(); ++i) {
        const char kind = i - 1 < 16 ? FIELD_KINDS[i - 1] : 'i';
        if (kind == 's') values.push_back(c.arg<std::string>(i));
        else if (kind == 'b') values.push_back(c.bool_arg(i));
        else values.push_back(c.int_arg(i));
    }
    c.init_self(policy::init(values));
    return Val::none();
});

REGISTER("policy.Policy._values", [](cases::CaseCtx& c) -> Val {
    std::vector<Val> out;
    for (const auto& v : c.pol_arg(0)._values()) out.push_back(enc_value(v));
    return Val::tuple(out);
});

REGISTER("policy.Policy._replace", [](cases::CaseCtx& c) -> Val {
    std::vector<std::pair<std::string, policy::PolicyValue>> changes;
    for (const std::string& name : c.kw_names()) {
        char kind = 'i';
        for (int i = 0; i < 16; ++i) if (name == FIELD_NAMES[i]) kind = FIELD_KINDS[i];
        if (kind == 's') changes.emplace_back(name, c.kw<std::string>(name));
        else if (kind == 'b') changes.emplace_back(name, c.kw<bool>(name));
        else changes.emplace_back(name, c.kw<int>(name));
    }
    return c.enc(c.pol_arg(0)._replace(changes));
});

REGISTER("policy.Policy.__eq__", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(c.pol_arg(0) == c.pol_arg(1));
});

REGISTER("policy.for_id", [](cases::CaseCtx& c) -> Val {
    return Val::ref(&policy::for_id(c.int_arg(0)) == &policy::QUEEN ? "QUEEN" : "NORMAL");
});
