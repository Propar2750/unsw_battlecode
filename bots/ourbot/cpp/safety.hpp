// Port of safety.py (state only so far): the per-turn safety, enemy_check and friendly_check caches, and
// the DEBUG friendly_log. Every cache resets on (Map identity, round), each with its own Map/round
// (safety.py:42-69).
#pragma once
#include "mapping.hpp"
#include "pyutil.hpp"
#include <optional>
#include <string>
#include <tuple>
#include <variant>
#include <vector>

namespace safety {

// _safety_cache key (safety.py:47). Python keeps two key shapes in ONE dict:
//   _raw (safety.py:171):          (tuple(final), pol.room_tiles, pol.cross_portals)
//   escape_check (safety.py:269):  ("escape", tuple(final_tiles), pol.room_tiles, pol.unseen_counts_as_room,
//                                   pol.cross_portals)
// The world encoding writes them in insertion order, interleaved, so C++ holds ONE PyDict with this tagged
// key, never two maps (task-7b-addendum ruling 2; it overrides spec §6.3's "two maps": two maps cannot
// reproduce the interleaved order byte for byte).
struct SafetyKey {
    bool escape = false;                 // the "escape" shape
    std::vector<int> body;               // tuple(final) / tuple(final_tiles), tail first
    int room_tiles = 0;
    bool unseen_counts_as_room = false;  // escape keys only; always false in a room key
    bool cross_portals = false;
    bool operator==(const SafetyKey&) const = default;
    struct Hash {
        std::size_t operator()(const SafetyKey& k) const
        {
            return PyHash{}(std::make_tuple(k.escape, PyHash{}(k.body), k.room_tiles, k.unseen_counts_as_room,
                                            k.cross_portals));
        }
    };
};
// A room key's value is _room_search's (code, tiles reached); an escape key's is escape_check's bool.
using SafetyVal = std::variant<std::tuple<int, int>, bool>;

// _enemy_cache key (safety.py:577, and enemy_check_pre's at :662 with ignore ()):
// (idx, tuple(body_tiles), pol.name, tuple(sorted(ignore_heads)))
struct EnemyKey {
    int idx = 0;
    std::vector<int> body;               // tuple(body_tiles)
    std::string name;                    // pol.name
    std::vector<int> ignore;             // tuple(sorted(ignore_heads))
    bool operator==(const EnemyKey&) const = default;
    struct Hash {
        std::size_t operator()(const EnemyKey& k) const
        {
            return PyHash{}(std::make_tuple(k.idx, PyHash{}(k.body), k.name, PyHash{}(k.ignore)));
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

}  // namespace safety
