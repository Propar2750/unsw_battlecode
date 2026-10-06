// policy.py:78-81. hp:: are inline variables with constant initialisers (constant-initialised before
// any dynamic initialisation), so reading them here at static-init time is safe. A Policy holds only the movement
// and split knobs (spec 2026-10-06-sprint-checks-41 §10); the enemy, friendly and room rules are checks:: levels,
// and their hp knobs (ROOM_TILES, QUEEN_ROOM_TILES, QUEEN_FOG_TILES, QUEEN_UNSURE_EXTRA) are read when a check runs.
#include "policy.hpp"
#include "helper.hpp"
#include "hyperparameters.hpp"
#include <stdexcept>

namespace policy {

const Policy NORMAL{"NORMAL", true, true, true, unswbc::Constants::VISION_RADIUS, true, hp::EXPLORE_ALLY_PENALTY};
const Policy QUEEN{"QUEEN", true, false, false, hp::QUEEN_SPRINT_RADIUS, false, 0};

}  // namespace policy

namespace policy {

namespace {

constexpr int N_FIELDS = 7;
// policy.py:34-51 (_fields), in order, less the enemy, friendly and room rules (checks::Enemy / Friendly / Room
// levels now, #41).
const char* const FIELD_NAMES[N_FIELDS] = {
    "name", "may_split", "may_trade", "cross_unknown_portals", "sprint_radius", "cross_portals",
    "explore_ally_penalty"};

using FieldRef = std::variant<std::string*, bool*, int*>;

FieldRef field_ref(Policy& p, int i)
{
    switch (i) {
        case 0: return &p.name;
        case 1: return &p.may_split;
        case 2: return &p.may_trade;
        case 3: return &p.cross_unknown_portals;
        case 4: return &p.sprint_radius;
        case 5: return &p.cross_portals;
        case 6: return &p.explore_ally_penalty;
    }
    throw std::out_of_range("Policy field index");
}

// setattr(self, f, v). Python stores any object; here the value must have the field's type (the bot never
// passes anything else), otherwise std::invalid_argument.
void set_field(Policy& p, int i, const PolicyValue& v)
{
    FieldRef r = field_ref(p, i);
    if (auto* s = std::get_if<std::string*>(&r)) {
        if (auto* x = std::get_if<std::string>(&v)) { **s = *x; return; }
    } else if (auto* b = std::get_if<bool*>(&r)) {
        if (auto* x = std::get_if<bool>(&v)) { **b = *x; return; }
    } else if (auto* n = std::get_if<int*>(&r)) {
        if (auto* x = std::get_if<int>(&v)) { **n = *x; return; }
    }
    throw std::invalid_argument(std::string("Policy.") + FIELD_NAMES[i] + ": value of the wrong type");
}

PolicyValue get_field(const Policy& p, int i)
{
    FieldRef r = field_ref(const_cast<Policy&>(p), i);
    if (auto* s = std::get_if<std::string*>(&r)) return **s;
    if (auto* b = std::get_if<bool*>(&r)) return **b;
    return **std::get_if<int*>(&r);
}

// Python repr of a str (CPython unicode_repr for the ASCII range).
std::string py_str_repr(const std::string& s)
{
    char quote = '\'';
    if (s.find('\'') != std::string::npos && s.find('"') == std::string::npos) quote = '"';
    std::string o(1, quote);
    for (unsigned char c : s) {
        if (c == static_cast<unsigned char>(quote) || c == '\\') { o += '\\'; o += static_cast<char>(c); }
        else if (c == '\t') o += "\\t";
        else if (c == '\n') o += "\\n";
        else if (c == '\r') o += "\\r";
        else if (c < 0x20 || c == 0x7f) {
            static const char* hex = "0123456789abcdef";
            o += "\\x"; o += hex[c >> 4]; o += hex[c & 15];
        } else o += static_cast<char>(c);
    }
    o += quote;
    return o;
}

}  // namespace

std::vector<PolicyValue> Policy::_values() const
{
    std::vector<PolicyValue> out;
    for (int i = 0; i < N_FIELDS; ++i) out.push_back(get_field(*this, i));
    return out;
}

Policy Policy::_replace(const std::vector<std::pair<std::string, PolicyValue>>& changes) const
{
    // bad = set(changes) - set(self._fields); any -> ValueError, before anything is built
    for (const auto& c : changes) {
        bool known = false;
        for (int i = 0; i < N_FIELDS; ++i) known |= (c.first == FIELD_NAMES[i]);
        if (!known) throw std::invalid_argument("unknown Policy fields: " + c.first);
    }
    // Policy(*(changes.get(f, getattr(self, f)) for f in _fields)): always a NEW object
    Policy out = *this;
    for (int i = 0; i < N_FIELDS; ++i)
        for (const auto& c : changes)
            if (c.first == FIELD_NAMES[i]) set_field(out, i, c.second);
    return out;
}

bool Policy::operator==(const Policy& o) const
{
    return name == o.name && may_split == o.may_split && may_trade == o.may_trade &&
           cross_unknown_portals == o.cross_unknown_portals && sprint_radius == o.sprint_radius &&
           cross_portals == o.cross_portals && explore_ally_penalty == o.explore_ally_penalty;
}

std::size_t Policy::hash() const
{
    // Any hash consistent with __eq__ (Python's is hash-seed dependent and never observable): mix every field.
    std::size_t h = std::hash<std::string>{}(name);
    auto mix = [&h](std::size_t x) { h ^= x + static_cast<std::size_t>(0x9e3779b9u) + (h << 6) + (h >> 2); };
    mix(may_split); mix(may_trade); mix(cross_unknown_portals); mix(static_cast<std::size_t>(sprint_radius));
    mix(cross_portals); mix(static_cast<std::size_t>(explore_ally_penalty));
    return h;
}

std::string Policy::repr() const
{
    std::string o = "Policy(";
    for (int i = 0; i < N_FIELDS; ++i) {
        if (i) o += ", ";
        o += FIELD_NAMES[i];
        o += '=';
        PolicyValue v = get_field(*this, i);
        if (auto* s = std::get_if<std::string>(&v)) o += py_str_repr(*s);
        else if (auto* b = std::get_if<bool>(&v)) o += *b ? "True" : "False";
        else o += std::to_string(std::get<int>(v));
    }
    return o + ")";
}

Policy init(const std::vector<PolicyValue>& values)
{
    if (static_cast<int>(values.size()) != N_FIELDS)
        throw std::invalid_argument("Policy takes " + std::to_string(N_FIELDS) + " values, got " + std::to_string(values.size()));
    Policy p{};
    for (int i = 0; i < N_FIELDS; ++i) set_field(p, i, values[static_cast<std::size_t>(i)]);
    return p;
}

const Policy& for_id(int dragon_id)
{
    return dragon_id <= 1 ? QUEEN : NORMAL;
}

}  // namespace policy
