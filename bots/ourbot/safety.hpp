// Port of safety.py (module spec docs/specs/cpp-port/safety.md): the room check (safe_check, trap_class,
// escape_check), enemy_check / friendly_check on one move, and their per-turn caches. Every cache resets on
// (Map identity, round), each with its own Map/round (safety.py:42-69).
#pragma once
#include "checks.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "pyutil.hpp"
#include <optional>
#include <set>
#include <string>
#include <tuple>
#include <variant>
#include <vector>

namespace safety {

// safety.py:26-28: safe_check's codes
inline constexpr int ROOM = 0;
inline constexpr int UNCERTAIN_DEAD_END = 1;
inline constexpr int DEAD_END = 2;
// safety.py:231: segment index of the parent's tiles in escape_check's search (never frees)
inline constexpr int BLOCKED = -(1 << 30);

// _safety_cache key (safety.py:47). Python keeps two key shapes in ONE dict:
//   _raw (safety.py:171):          (tuple(final), room goal, pol.cross_portals)
//   escape_check (safety.py:269):  ("escape", tuple(final_tiles), room goal, fog counts, pol.cross_portals)
// The room goal is checks::room_tiles(level) and "fog counts" is level == R1 (spec 2026-10-06-sprint-checks-41 §9):
// levels with one goal share entries, since the cache holds raw codes.
// allies_open (C++ only, spec 2026-10-07-queen-room-allies): a room key's search looked through our own dragons (_raw
// with policy::QUEEN at tier 2 or above); always false in an escape key.
// The world encoding writes them in insertion order, interleaved, so C++ holds ONE PyDict with this tagged
// key, never two maps (task-7b-addendum ruling 2; it overrides spec §6.3's "two maps": two maps cannot
// reproduce the interleaved order byte for byte).
struct SafetyKey {
    bool escape = false;                 // the "escape" shape
    std::vector<int> body;               // tuple(final) / tuple(final_tiles), tail first
    int room_tiles = 0;                  // the level's tile goal: checks::room_tiles(level)
    bool unseen_counts_as_room = false;  // escape keys only (level R1); always false in a room key
    bool cross_portals = false;
    bool allies_open = false;            // room keys only: _raw's pol is QUEEN, tier >= 2
    bool operator==(const SafetyKey&) const = default;
    struct Hash {
        std::size_t operator()(const SafetyKey& k) const
        {
            return PyHash{}(std::make_tuple(k.escape, PyHash{}(k.body), k.room_tiles, k.unseen_counts_as_room,
                                            k.cross_portals, k.allies_open));
        }
    };
};
// A room key's value is _room_search's (code, tiles reached); an escape key's is escape_check's bool.
using SafetyVal = std::variant<std::tuple<int, int>, bool>;

// _enemy_cache key (safety.py:577, and enemy_check_pre's at :662 with ignore ()):
// (idx, tuple(body_tiles), level, tuple(sorted(ignore_heads))). The level replaces pol.name (spec
// 2026-10-06-sprint-checks-41 §9): E1 and E4 answer differently for the same idx and body.
// post (spec 2026-10-08-queen-safety-bundle P2): body is the caller's body AFTER the move (post_body), not the body
// before the last step; keyed apart, since the same list means different bodies in the two shapes.
struct EnemyKey {
    int idx = 0;
    std::vector<int> body;               // tuple(body_tiles), or the post body when post
    int level = 0;                       // checks::Enemy
    std::vector<int> ignore;             // tuple(sorted(ignore_heads))
    bool post = false;                   // body is a post body (P2)
    bool operator==(const EnemyKey&) const = default;
    struct Hash {
        std::size_t operator()(const EnemyKey& k) const
        {
            return PyHash{}(std::make_tuple(k.idx, PyHash{}(k.body), k.level, PyHash{}(k.ignore), k.post));
        }
    };
};

// _friendly_cache key (safety.py:793): (idx, tuple(body_tiles))
struct FriendlyKey {
    int idx = 0;
    std::vector<int> body;               // tuple(body_tiles)
    bool operator==(const FriendlyKey&) const = default;
    struct Hash {
        std::size_t operator()(const FriendlyKey& k) const { return PyHash{}(std::make_tuple(k.idx, PyHash{}(k.body))); }
    };
};

// safety.py:47-49
inline PyDict<SafetyKey, SafetyVal, SafetyKey::Hash> _safety_cache;
inline const mapping::Map* _safety_m = nullptr;      // compared by identity
inline std::optional<int> _safety_now;
// safety.py:54-56
inline PyDict<EnemyKey, bool, EnemyKey::Hash> _enemy_cache;
inline const mapping::Map* _enemy_m = nullptr;
inline std::optional<int> _enemy_now;
// safety.py:62-65
inline PyDict<FriendlyKey, bool, FriendlyKey::Hash> _friendly_cache;
inline std::vector<std::tuple<int, std::vector<int>>> _friendly_heads;   // _ally_heads: [(H, open neighbours)]
inline const mapping::Map* _friendly_m = nullptr;
inline std::optional<int> _friendly_now;
// safety.py:69: DEBUG ("FRIENDLY", round, idx, "x,y") per new flag, for main to log and empty
inline std::vector<PyLogLine> friendly_log;

// enemy_reaches' entries: (h, length, reach_set)
using Reach = std::tuple<int, int, std::set<int>>;

// Python's keyword-only pol follows eat=True, which C++ can't default: eat has no default in _safety and
// safe_check (the Python order is kept).
std::vector<int> final_body(const std::vector<int>& body_tiles, const std::vector<int>& path_tiles,
                            bool eat = true);                                                    // safety.py:31
// Issue #45: our body after walking path_tiles, tail first, head last (as final_body). Step s (1-based) appends its
// tile and drops the tail unless m.probable_pearl(tile, now - 1 + s): every pearl on the path grows the body by one.
// An empty path returns body_tiles.
std::vector<int> body_after(const mapping::Map& m, const std::vector<int>& body_tiles,
                            const std::vector<int>& path_tiles, int now);
// Spec 2026-10-08-queen-safety-bundle P2: the engine-true body after ONE turn's sprint along path_tiles (a tile per
// step, in order), tail first, head last. L = body_tiles.size() when the move starts; its first free_steps(L) steps
// are free. Step s appends its tile, then drops the tail unless the tile holds a pearl (m.pearl; a pearl tile entered
// a second time in the same path is not eaten again); a paid step (s > free_steps(L)) then drops one more tail
// segment, so a pearl on a paid step keeps the length. -1 tiles stay in the body as -1 (they drop like any segment).
// The body never drops below one segment (the head): a path the dragon could not pay for doesn't crash, the caller's
// legality checks decide. Nothing is checked (walls, bodies). An empty path returns body_tiles; for one free step the
// result equals final_body(body_tiles, {tile}, m.pearl[tile] != 0) (an empty body_tiles gives [tile] there, final_body
// gives []). A negative path tile is appended as is and never holds a pearl.
std::vector<int> sprint_body(const mapping::Map& m, const std::vector<int>& body_tiles,
                             const std::vector<int>& path_tiles);
void clear_cache();                                                                              // safety.py:72
PyDict<SafetyKey, SafetyVal, SafetyKey::Hash>& _turn_cache(const mapping::Map& m, int now);     // safety.py:91
// safety.py:101. allies_open (spec 2026-10-07-queen-room-allies): passed to the Search, so an ally tile seen
// within max_age is open room, not a wall; an enemy still blocks.
std::tuple<int, int> _room_search(const mapping::Map& m, const pathfinding::VirtualBody& vb, int head, int now,
                                  int max_age, int room, bool portals = true, bool allies_open = false);
// The room checks take a checks::Room level for the tile goal (checks::room_tiles) and return RAW codes: nothing
// rewrites fog any more. A site that reads codes applies its level's pass rule itself, through checks::level_code
// (R2: fog is ROOM from QUEEN_FOG_TILES tiles, else DEAD_END) or checks::room_ok. pol is read for cross_portals, and
// (_raw, so safe_check / trap_class / checks) for the queen's room tier (spec 2026-10-07-queen-room-tiers-distress
// B1): &pol == &policy::QUEEN at tier 0 or 1 (the default) walls allies and frees her own body as she moves (v38's
// rule); tier 2 and above also looks through allies (allies_open, v39's rule) while her own body still frees as she
// moves: there is no tier 3 (spec revision 4), a tier >= 3 is tier 2. Any other pol ignores tier (allies wall, own
// body frees). escape_check and split_trapped have no tier.
// (code, tiles reached); an empty body is (DEAD_END, 0).
std::tuple<int, int> _safety(const mapping::Map& m, const std::vector<int>& body_tiles,
                             const std::vector<int>& path_tiles, int now, bool eat, checks::Room level,
                             const policy::Policy& pol, int tier = 0);                           // safety.py:139
std::tuple<int, int> _raw(const mapping::Map& m, const std::vector<int>& final, int now, checks::Room level,
                          const policy::Policy& pol, int tier = 0);                              // safety.py:158
std::tuple<int, int> trap_class(const mapping::Map& m, const std::vector<int>& body_tiles, int now,
                                checks::Room level, const policy::Policy& pol, int tier = 0);    // safety.py:179
int safe_check(const mapping::Map& m, const std::vector<int>& body_tiles, const std::vector<int>& path_tiles,
               int now, bool eat, checks::Room level, const policy::Policy& pol, int tier = 0);  // safety.py:197
// escape_check: a fog end with ESCAPE_FOG_TILES+ tiles counts as a way out at R1 (and R0, which counts as R1) only;
// R2 and R3 need ROOM.
bool escape_check(const mapping::Map& m, const std::vector<int>& final_tiles, int now, checks::Room level,
                  const policy::Policy& pol);                                                    // safety.py:234
// issue #28: true only when the child split off our tail (k segments; head tiles[0], body tail first
// tiles[k-1..0]) is sure to have no room on its first turn. The parent (tiles[k:], >= 0) is held still and
// blocks; a dragon seen this round blocks the first step, but no later one (max_age -1). Every first step from
// tiles[0] is tried: kelp, the child's body, the parent and a dragon seen this round are skipped; a portal with an unknown exit (nbr -2) is not a sure trap (false); a pearl
// on the step grows the child by one. Any room-search code but DEAD_END (ROOM, or fog UNCERTAIN_DEAD_END) is a
// way out (false). tiles empty or an unknown tail (tiles[0] < 0): false. -1 tiles in the child or the parent
// are skipped (neither body nor blocked). k is clamped to [0, len(tiles)]. Not cached. level only gives the tile goal.
bool split_trapped(const mapping::Map& m, const std::vector<int>& tiles, int k, int now, checks::Room level,
                   const policy::Policy& pol);
// Spec 2026-10-06-defense-r05 §3: _can_reach's sprint search from enemy head h (length `length`), returning the
// step j (1..SPRINT_ATTACK_MAX_STEPS) at which it first enters idx, or 0 if it can't. The first ceil(length/4)
// steps are free (at least 1), each later one costs 1 and needs length > 2 before it; a pearl entered adds 1
// (not one on idx). Kelp and unknown portal exits (nbr < 0) stop it; unseen edges and linked portals don't. It
// never walks through post_set or a dragon seen this round, but idx itself may be in either. h == idx: 0.
int reach_steps(const mapping::Map& m, int h, int idx, int length, const std::set<int>& post_set, int now);
// reach_steps(...) > 0: the same answer for every caller
bool _can_reach(const mapping::Map& m, int h, int idx, int length, const std::set<int>& post_set,
                int now);                                                                        // safety.py:335
std::set<int> reach_set(const mapping::Map& m, int h, int length, const std::set<int>& blocked,
                        int now);                                                                // safety.py:396
// An enemy head's length for a reach test: its table length (an unsure one gets + QUEEN_UNSURE_EXTRA from E2 up).
// No record: nullopt at E0/E1, 4 * SPRINT_ATTACK_MAX_STEPS from E2 up (every head is feared).
std::optional<int> reach_length(const mapping::Map& m, int h, checks::Enemy level);              // safety.py:441
// safety.py:458. True if a sonar-reported enemy tile r could see idx (wrapped Chebyshev VISION_RADIUS) and could
// reach it (#34): idx == r, or _can_reach(m, r, idx, 4 * SPRINT_ATTACK_MAX_STEPS, post_set, now), post_set being
// our body after the move. Report age is ignored. idx < 0 or no reports: false.
bool reported_danger(const mapping::Map& m, int idx, const std::set<int>& post_set, int now);
// True if b is inside the wrapped 7x7 box around a (wrapped Chebyshev distance <= VISION_RADIUS on both axes): a
// dragon on one could see the other. Symmetric; a == b is true. Both must be tiles (>= 0).
bool in_view_box(const mapping::Map& m, int a, int b);
// True if some sonar-reported enemy tile (intel::board.reported) is inside the wrapped 7x7 box (Chebyshev
// VISION_RADIUS) around idx. Report age is ignored. idx < 0 or no reports: false. Public since #37 (find_trade).
bool _report_near(const mapping::Map& m, int idx);
bool portal_side(const mapping::Map& m, int idx);                                                // safety.py:489
// R0.5 certain death (spec 2026-10-06-defense-r05 §2), over the whole map, once per turn: dead[t] = 1 for a tile a
// dragon on it is sure to be trapped on by kelp and enemy dragons. Size m.n. A side of t (slot t*4+d) is a wall if
// it is kelp (edge 2), an open edge (1) into an enemy tile seen this round (m.is_enemy(n, now, 0)) or an open edge
// with nbr < 0; fog (edge 0) and portals (edge 3, exit known or not) are open for good; any other open edge is open
// until the tile across it dies. A tile with at most 1 open side dies, and each neighbour across one of its open
// edges loses that side (one queue pass, O(4n)). So 3- or 4-walled tiles, 1-wide corridors and tree-shaped pockets
// sealed by kelp / enemies die back to their mouth; a pocket holding a loop, or anything with a fog or portal side,
// never dies. Enemy tiles seen this round are walls: never dead themselves. Our own body, allies and stale enemy
// sightings are ordinary open tiles. Two open slots of t into the same neighbour (tiny wrapped maps) are two sides.
std::vector<char> certain_death(const mapping::Map& m, int now);
// The enemy levels (spec 2026-10-06-sprint-checks-41 §3, §9): E0 never flags; E1 a head seen this round that can
// sprint onto idx while m.my_length (our length at turn start, before any pearl on idx) is greater than its length
// (#26); E2 every head, the length test skipped; E3 also a tile a sonar-reported enemy could see and reach; E4 also
// a portal-side tile.
// The walls our own body puts up (the reach and the E3 report test) are our body after the move: by default
// final_body(body_tiles, {idx}) (one step onto idx from body_tiles, a pearl on idx keeping the tail); with post_body
// (spec 2026-10-08-queen-safety-bundle P2) its tiles >= 0 instead, so a multi-step move passes its true body after the
// path (sprint_body: her neck walls, vacated tail tiles don't); body_tiles is then unused. An empty body (either way)
// walls idx only. For one free step onto idx, post_body = final_body(body_tiles, {idx}) gives the same answer.
bool enemy_check(const mapping::Map& m, int idx, int now, const std::vector<int>& body_tiles,
                 checks::Enemy level, const std::vector<int>& ignore_heads = {},
                 const std::vector<int>* post_body = nullptr);                                   // safety.py:508
std::vector<Reach> enemy_reaches(const mapping::Map& m, int now, const std::set<int>& blocked,
                                 checks::Enemy level,
                                 const std::vector<int>& ignore_heads = {});                     // safety.py:607
// enemy_check's rule, with each head's reach precomputed by enemy_reaches. reported false leaves out the E3 and E4
// extra dangers (the caller adds them). post_body as enemy_check's (P2).
bool enemy_check_pre(const mapping::Map& m, int idx, int now, const std::vector<int>& body_tiles,
                     const std::vector<Reach>& reaches, checks::Enemy level, bool reported = true,
                     const std::vector<int>* post_body = nullptr);                               // safety.py:629
std::vector<std::tuple<int, std::vector<int>>> _ally_heads(const mapping::Map& m, int now);     // safety.py:685
bool portal_check(int d);                                                                        // safety.py:723
// The friendly levels (spec 2026-10-06-sprint-checks-41 §3, §9): F0 never flags; F1 flags idx when the end would
// close the last open neighbour of an ally head. hp::FRIENDLY_CHECK is the master switch: off, nothing flags.
bool friendly_check(const mapping::Map& m, int idx, int now, const std::vector<int>& body_tiles,
                    checks::Friendly level);                                                     // safety.py:735

}  // namespace safety
