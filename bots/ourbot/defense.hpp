// Port of defense.py (module spec docs/specs/cpp-port/defense.md): the queen's defense, hiding where an
// enemy she fears has the hardest time reaching her.
#pragma once
#include "helper.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include "pyutil.hpp"
#include "safety.hpp"
#include "selfbody.hpp"
#include <set>
#include <stdexcept>
#include <string>
#include <tuple>
#include <vector>

namespace defense {

// defense.py:50. A reference, never a namespace-scope copy (static-init order; see policy.hpp).
inline const policy::Policy& POL = policy::QUEEN;

// end_tiles' dict: tile -> (path, body before the last step, body after), bodies tail first. Insertion order
// is the BFS order and steers choose (order[e]) and distances (dist's order).
using End = std::tuple<std::vector<int>, std::vector<int>, std::vector<int>>;
using Ends = PyDict<int, End>;
// distances' dict: end tile -> fewest walking steps of any threat, in ends order.
using Dist = PyDict<int, int>;

// defense.py:53. True if an action was sent.
bool defend(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now);
// defense.py:99
Ends end_tiles(const mapping::Map& m, const std::vector<int>& tiles, int head, int now, int length);
// defense.py:135
std::vector<int> threat_heads(const mapping::Map& m, const Ends& ends, int now,
                              const std::vector<safety::Reach>& reaches);
// defense.py:156
Dist distances(const mapping::Map& m, const std::vector<int>& threats, const Ends& ends,
               const std::vector<int>& tiles, int now);
// defense.py:199. (hiding tile, its trap class, tiles its room search reached, room searches run).
std::tuple<int, int, int, int> choose(const mapping::Map& m, const Ends& ends, const std::set<int>& flagged,
                                      const Dist& dist, int now);

// defense.py:233, a constant dict: TRAP_NAMES[code] for safety's codes; any other code throws (KeyError).
struct TrapNames {
    std::string operator[](int code) const
    {
        if (code == safety::ROOM) return "ROOM";
        if (code == safety::UNKNOWN_NO_PATH) return "MAYBE";
        if (code == safety::NO_WAY_BACK) return "TRAPPED";
        throw std::out_of_range("TRAP_NAMES");
    }
};
inline constexpr TrapNames TRAP_NAMES{};

}  // namespace defense
