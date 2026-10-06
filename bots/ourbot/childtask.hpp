// The child task (spec docs/specs/2026-10-06-child-task.md §3-4): on a split turn the parent sends its split child
// one TASK word (its symmetry candidates and an unexplored target from fogclusters); the child, on its process's first
// turn, adopts the symmetry and keeps the target for its walk. C++ only: no Python counterpart.
#pragma once
#include "helper.hpp"
#include "mapping.hpp"
#include "selfbody.hpp"
#include <cstdint>
#include <vector>

namespace childtask {

// Per dragon process (like probable::target); reset() puts them back, pt::reset() calls it.
inline bool listened = false;   // receive() has run once (the process's first turn)
inline int target = -1;         // the tile heard from the parent; -1 none
inline int birth_round = -1;    // the round the target was heard

// Puts the state above back to its start values.
void reset();

// The direction the body faces: the d with m.nbr[neck * 4 + d] == head, neck = body[-2], head = body[-1] (tail
// first; portal links included, so a portal neck gives the side it was crossed through). Several such d (a map 2
// wide or high wraps onto the same tile): the lowest. -1: fewer than 2 tiles, an unknown (-1) neck or head, or no
// link from the neck to the head.
int facing(const mapping::Map& m, const std::vector<int>& body);

// The TASK word: mask = candidates (0, symmetry off, is sent as 0b111: no information), the target's (x, y) if
// target >= 0, else has = 0.
std::uint64_t word(const mapping::Map& m, int candidates, int target);

// main.cpp, after body.predict and the intel / probe send: if hp::CHILD_TASK and this turn's action (body.last_action,
// so every split path counts: normal, pocket, queen) was a split, send the TASK word once, in the direction opposite
// facing(body.predicted). It is printed last, so it overwrites the intel word or a probe in that one direction only.
// The target is fogclusters::target from the predicted head (the head after the split) with the resolved symmetry.
// No prediction, or facing -1: nothing is sent (DEBUG "TASK nofacing <now>"). DEBUG: "TASK sent <k> <x,y|none>
// <mask>". True iff a word was sent.
bool send(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now);

// main.cpp, between m.update and symmetry::sym.update, every turn; only the process's first call does anything (later
// calls return at once, so TASK words on later turns are ignored). Takes the first TASK word in the inbox:
// symmetry::sym.candidates &= mask unless that gives 0 (the child's own mask is kept); a one-bit result makes
// sym.update resolve this same turn. has = 1 with x < w and y < h: target = m.idx(x, y), birth_round = now (has = 1
// with x or y off the map: no target). DEBUG: "TASK heard <mask> <x,y|none>", or "TASK none" when no TASK word came.
// Not gated by hp::CHILD_TASK (with it off no parent sends one).
void receive(unswbc::Controller& ct, const mapping::Map& m, int now);

}  // namespace childtask
