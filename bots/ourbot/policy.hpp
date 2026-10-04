// Port of policy.py (state only so far): which rules a dragon plays by, NORMAL or the stricter QUEEN.
// Fields in Policy._fields order (policy.py:34-51). NORMAL and QUEEN are built from hp at static-init
// time, as on import (policy.py:78-81), and compared by identity: &pol == &policy::QUEEN.
#pragma once
#include <cstddef>
#include <string>
#include <utility>
#include <variant>
#include <vector>

namespace policy {

// One Policy field value: a str (name), a bool or an int.
using PolicyValue = std::variant<bool, int, std::string>;

struct Policy {
    std::string name;            // "NORMAL" / "QUEEN", for logs
    bool may_split;
    bool may_trade;
    int room_tiles;
    bool unseen_counts_as_room;
    bool allow_unknown_no_path;
    int fog_room_tiles;
    bool cross_unknown_portals;
    bool fear_all_enemy_heads;
    int unsure_enemy_extra;
    bool avoid_reported_enemies;
    int sprint_radius;
    bool cross_portals;
    bool avoid_portal_tiles;
    bool avoid_boxing_allies;
    int explore_ally_penalty;

    // policy.py:60-76. Member functions keep Policy an aggregate; the fields above stay in _fields order.
    std::vector<PolicyValue> _values() const;                                              // policy.py:60
    Policy _replace(const std::vector<std::pair<std::string, PolicyValue>>& changes) const; // policy.py:63
    bool operator==(const Policy& other) const;                                            // __eq__ policy.py:70
    std::size_t hash() const;                                                              // __hash__ policy.py:73
    std::string repr() const;                                                              // __repr__ policy.py:76
};

// Policy.__init__(*values) (policy.py:53): exactly 16 values in _fields order, else TypeError (std::invalid_argument).
Policy init(const std::vector<PolicyValue>& values);
// policy.for_id (policy.py:84): QUEEN for ids 0 and 1 (and below), else NORMAL. Returns the globals themselves.
const Policy& for_id(int dragon_id);

// NORMAL and QUEEN are dynamically initialised (policy.cpp: a std::string member). Other translation
// units must bind them by reference (`const Policy& POL = policy::QUEEN;`) and never copy them by value
// at namespace scope: a namespace-scope copy in another .cpp may be initialised before policy.cpp runs
// (static-init order across translation units is unspecified) and would copy an empty Policy.
extern const Policy NORMAL;
extern const Policy QUEEN;

}  // namespace policy
