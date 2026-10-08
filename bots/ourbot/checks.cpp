// checks module (spec docs/specs/2026-10-06-sprint-checks-41.md §3-4).
#include "checks.hpp"
#include "hyperparameters.hpp"
#include "safety.hpp"
#include <iostream>
#include <iterator>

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

Result checks(const mapping::Map& m, const Spec& spec, int end, const std::vector<int>& before,
              const std::vector<int>& after, int first_dir, int now, const policy::Policy& pol)
{
    Result r;   // every requested check runs, none skipped after a failure (spec §4)
    // spec 2026-10-08-queen-safety-bundle P2: her walls are the body after the move as the caller gives it (after),
    // not one step onto end from before
    if (safety::enemy_check(m, end, now, before, spec.enemy, {}, &after)) r.failed |= FAIL_ENEMY;
    if (safety::friendly_check(m, end, now, before, spec.friendly)) r.failed |= FAIL_FRIENDLY;
    if (spec.portal && first_dir >= 0 && safety::portal_check(first_dir)) r.failed |= FAIL_PORTAL;
    if (spec.room != Room::R0) {
        const auto [code, count] = safety::_safety(m, after, {}, now, false, spec.room, pol, spec.tier);
        r.room_code = code;
        r.room_count = count;
        if (!room_ok(spec.room, code, count)) r.failed |= FAIL_ROOM;
    }
    return r;
}

Result checks(const mapping::Map& m, const Spec& spec, const std::vector<int>& body, int head, int d, int now,
              const policy::Policy& pol)
{
    // an unknown head has no neighbours: py_at(nbr, head * 4 + d) would wrap to another tile, so end is -1 (as kelp)
    const int end = head < 0 ? -1 : py_at(m.nbr, head * 4 + d);
    const bool eat = end >= 0 && m.pearl[static_cast<std::size_t>(end)] != 0;   // #45: a pearl keeps the tail
    const std::vector<int> after = safety::final_body(body, {end}, eat);       // a negative end: room says DEAD_END
    return checks(m, spec, end, body, after, d, now, pol);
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
    for (std::size_t i = 0; i < std::size(NAMES); ++i)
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
