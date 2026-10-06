// checks module (spec docs/specs/2026-10-06-sprint-checks-41.md §3-4).
#include "checks.hpp"
#include "hyperparameters.hpp"
#include "safety.hpp"
#include <iostream>

namespace checks {

Spec full(const policy::Policy& pol)
{
    if (&pol == &policy::QUEEN) return Spec{Enemy::E4, Friendly::F0, Room::R3, false};
    return Spec{Enemy::E1, Friendly::F1, Room::R1, false};
}

Spec fog_ok(const policy::Policy& pol)
{
    Spec s = full(pol);
    if (s.room == Room::R3) s.room = Room::R2;
    return s;
}

Spec no_room(const policy::Policy& pol)
{
    Spec s = full(pol);
    s.room = Room::R0;
    return s;
}

Spec none() { return Spec{}; }

Spec with_portal(Spec s)
{
    s.portal = true;
    return s;
}

int room_tiles(Room r)
{
    return r == Room::R2 || r == Room::R3 ? hp::QUEEN_ROOM_TILES : hp::ROOM_TILES;
}

int level_code(Room r, int code, int count)
{
    if (r == Room::R2 && code == safety::UNCERTAIN_DEAD_END)
        return count >= hp::QUEEN_FOG_TILES ? safety::ROOM : safety::DEAD_END;
    return code;
}

bool room_ok(Room r, int code, int count)
{
    switch (r) {
        case Room::R0: return true;
        case Room::R1: return code != safety::DEAD_END;
        case Room::R2: return level_code(r, code, count) == safety::ROOM;
        case Room::R3: return code == safety::ROOM;
    }
    return false;
}

std::string fail_str(unsigned failed)
{
    if (failed == 0) return "ok";
    static const char* const NAMES[] = {"enemy", "friendly", "portal", "room", "pacing", "no_step"};
    std::string out;
    for (unsigned i = 0; i < 6; ++i)
        if (failed & (1u << i)) {
            if (!out.empty()) out += ',';
            out += NAMES[i];
        }
    return out;
}

void flush_log()
{
    for (const PyLogLine& line : log) {
        std::string out = "LOG";
        for (const PyLogItem& it : line) {
            out += ' ';
            out += std::holds_alternative<int>(it) ? std::to_string(std::get<int>(it)) : std::get<std::string>(it);
        }
        std::cout << out << '\n';
    }
    log.clear();
}

}  // namespace checks
