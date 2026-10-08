// Check levels and presets for the end checks (spec docs/specs/2026-10-06-sprint-checks-41.md §3-4). Every enemy /
// friendly / room check names its level; the presets are the dragon's own levels. No safety.hpp include here
// (safety.hpp includes this file for the level enums).
#pragma once
#include "mapping.hpp"
#include "policy.hpp"
#include "pyutil.hpp"
#include <string>
#include <vector>

namespace checks {

// Each level includes the one before it (spec §3).
enum class Enemy { E0, E1, E2, E3, E4 };   // off, #26 length rule, all heads, + sonar reports, + portal-side tiles
enum class Friendly { F0, F1 };           // off, don't close an ally head's last open side
enum class Room { R0, R1, R2, R3 };       // off, fog passes, fog passes from QUEEN_FOG_TILES tiles, ROOM only

struct Spec {
    Enemy enemy = Enemy::E0;
    Friendly friendly = Friendly::F0;
    Room room = Room::R0;
    bool portal = false;   // the move's first step must not be one of portalprobe's avoid_dirs
    int tier = 0;          // the queen's room tier (safety::_raw): 0 = her default, tier 1; other dragons ignore it
    bool operator==(const Spec&) const = default;
};

Spec full(const policy::Policy& pol);      // &pol == &policy::QUEEN: E4 F0 R3; else E1 F1 R1. portal off
Spec fog_ok(const policy::Policy& pol);    // full(pol), but the queen's room is R2 (today's levels for both)
Spec no_room(const policy::Policy& pol);   // full(pol) with R0
Spec none();                               // E0 F0 R0
Spec with_portal(Spec s);                  // s with portal on

// fail bits: checks() sets the first four, movement::plan_turn adds pacing and no_step
inline constexpr unsigned FAIL_ENEMY = 1, FAIL_FRIENDLY = 2, FAIL_PORTAL = 4, FAIL_ROOM = 8;
inline constexpr unsigned FAIL_PACING = 16, FAIL_NO_STEP = 32;

// What checks() found: the FAIL_* bit of every check that failed, and the raw room search result when a room level
// was asked for (so a caller can test a second level on it: R2 and R3 share a tile goal).
struct Result {
    unsigned failed = 0;   // FAIL_* bit of every check that failed
    int room_code = -1;    // raw room code when spec.room != R0, else -1
    int room_count = 0;    // tiles the room search reached (with room_code)
    bool ok() const { return failed == 0; }
};

// An end state: our head ends on `end`; before = our body before the last step, after = after it (tail first);
// first_dir = the move's first step from the head, or -1 (then no portal check). The enemy check's walls are `after`
// (spec 2026-10-08-queen-safety-bundle P2: the true body after the whole move; for one free step it equals
// final_body(before, {end}), the old walls), the room check searches from `after`, the friendly check reads before.
// Every requested check runs, none is skipped after a failure, in this order: enemy, friendly, portal (spec.portal
// and first_dir >= 0), room. end < 0 (kelp, an unlinked portal): enemy and friendly pass, and the room check sees a
// negative head: DEAD_END, which R1-R3 fail. pol is read for cross_portals (the room search) and, with spec.tier,
// the queen's room tier only.
Result checks(const mapping::Map& m, const Spec& spec, int end, const std::vector<int>& before,
              const std::vector<int>& after, int first_dir, int now, const policy::Policy& pol);
// One step from head in direction d: end = m.nbr[head * 4 + d], before = body, after = body + [end] minus the tail
// unless a pearl is on end (#45), first_dir = d. head < 0 (an unknown head) has no neighbours: end = -1, as for kelp
// (the rule above), and no other tile is read.
Result checks(const mapping::Map& m, const Spec& spec, const std::vector<int>& body, int head, int d, int now,
              const policy::Policy& pol);

// The room search's tile goal at level r: QUEEN_ROOM_TILES for R2 and R3, else ROOM_TILES (R0 counts as R1).
int room_tiles(Room r);
// The code a code-reading site sees at level r: R2 turns fog (UNCERTAIN_DEAD_END) into ROOM when count >=
// QUEEN_FOG_TILES, else DEAD_END (the queen's rule that safety used to force); every other level and code: unchanged.
int level_code(Room r, int code, int count);
// R0: true; R1: code != DEAD_END; R2: level_code(R2, code, count) == ROOM; R3: code == ROOM.
bool room_ok(Room r, int code, int count);
// "ok" for 0, else the failed checks joined by ',' in bit order: enemy, friendly, portal, room, pacing, no_step.
std::string fail_str(unsigned failed);

// DEBUG: RERANK lines from producers that have no Controller (routes, pearls). The turn functions print and clear
// it with flush_log() (same "LOG ..." format as explorer::flush_log).
inline std::vector<PyLogLine> log;
void flush_log();

}  // namespace checks
