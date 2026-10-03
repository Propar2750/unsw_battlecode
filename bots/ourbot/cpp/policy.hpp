// Port of policy.py (state only so far): which rules a dragon plays by, NORMAL or the stricter QUEEN.
// Fields in Policy._fields order (policy.py:34-51). NORMAL and QUEEN are built from hp at static-init
// time, as on import (policy.py:78-81), and compared by identity: &pol == &policy::QUEEN.
#pragma once
#include <string>

namespace policy {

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
};

extern const Policy NORMAL;
extern const Policy QUEEN;

}  // namespace policy
