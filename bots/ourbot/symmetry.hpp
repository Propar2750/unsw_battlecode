// Map symmetry: works out which of the three mappings the map uses, then copies what we know about a tile onto
// its mirror tile. Spec docs/specs/2026-10-04-symmetry.md.
//
// Before it resolves it only narrows down (the Map is not changed). Once exactly one candidate is left it fills
// edges, spawn flags and pearl timings onto mirror tiles and links mirror portal pairs. It reads and writes only
// the Map, never the controller.
#pragma once
#include "mapping.hpp"
#include <array>

namespace symmetry {

// Mapping ids, also the bit index in Symmetry::candidates. Map-file names: y, x, xy.
inline constexpr int FLIP_LR = 0, FLIP_TB = 1, ROT180 = 2;
inline constexpr std::array<const char*, 3> NAMES{"FLIP_LR", "FLIP_TB", "ROT180"};   // DEBUG log names
// portal_id of a mirror-filled portal: "a portal, id not seen yet" (its nbr is -2, unknown exit).
inline constexpr int PORTAL_ID_UNKNOWN = -2;

// The mirror of tile idx under mapping c (0..2). Every mapping is its own inverse.
int mirror_idx(const mapping::Map& m, int c, int idx);
// The mirror of edge direction d (N E S W) under mapping c (0..2). With mirror_idx: the edge on side d of idx
// mirrors to the edge on side mirror_dir(c, d) of mirror_idx(c, idx) (wrap-around borders included).
int mirror_dir(int c, int d);

class Symmetry {
public:
    int candidates = 0b111;      // bit c set = candidate c still possible; 0 = off (contradiction)
    int resolved_round = -1;     // round it resolved; -1 not yet
    int off_round = -1;          // round the mask hit 0; -1 never (only for main's DEBUG log)
    int resolved() const;        // the one candidate left, or -1 (none yet, or off)
    // Once per turn, straight after m.update(ct, now): narrow down, or (once resolved) mirror-fill and link
    // mirror portal pairs. A no-op once off.
    void update(mapping::Map& m, int now);
    void reset();                // back to the start state (tests)
};

inline Symmetry sym;

}  // namespace symmetry
