// Port of portalprobe.py: a sonar through every portal edge next to our head, read on the next turn.
// Spec docs/specs/cpp-port/portalprobe.md.
#pragma once
#include "helper.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include "pyutil.hpp"
#include "selfbody.hpp"
#include <set>
#include <tuple>
#include <vector>

namespace portalprobe {

// portalprobe.py:48-63. Fields in __slots__ order with reset() values, so Probe() is Probe.__init__ (:51).
class Probe {
public:
    std::vector<int> sent;                                // Python tuple of direction ints
    int sent_from = -1;
    int self_expected = 0;
    std::set<int> wall_dirs;                              // Python set
    std::set<int> avoid_dirs;                             // Python set
    std::vector<std::tuple<int, int, int, int>> peers;    // (d, length, stuck, intent)
    int next_dir = -1;
    std::vector<PyLogLine> log;                           // DEBUG lines main prints

    void reset();                                                                                  // :54
    void read(unswbc::Controller& ct, mapping::Map& m, int now, const policy::Policy& pol);       // :65
    bool send(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now,
              const policy::Policy& pol);                                                          // :124
};

// portalprobe.py:149. True if no non-portal step from head is free next turn.
bool _stuck(const mapping::Map& m, const std::vector<int>& tiles, int head, int now);
// portalprobe.py:166. 1 if the probe from head in direction d should stop on our own body, else 0.
int _hits_self(const mapping::Map& m, const std::vector<int>& tiles, int head, int d, int now);

inline Probe probe;   // portalprobe.py:185

}  // namespace portalprobe
