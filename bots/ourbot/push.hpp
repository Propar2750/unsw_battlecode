// The early push (spec docs/specs/2026-10-05-early-push.md): each young dragon walks to M, the midpoint of its birth
// tile B and B's mirror E, then on to E, trying the symmetry candidates ROT180, FLIP_LR, FLIP_TB in turn, until
// round PUSH_UNTIL_ROUND. The step before explore (normal dragons and the queen; the queen stops at M, plans without
// portals and never takes the portal rule). C++ only: no Python counterpart.
#pragma once
#include "helper.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include <array>
#include <vector>

namespace push {

// Legs: the goal being walked to.
inline constexpr int MID = 0;   // M, the midpoint of B and E
inline constexpr int END = 1;   // E, the mirror of B
// The order candidates are tried in (symmetry ids; the order of the two flips was left open by the user).
inline constexpr std::array<int, 3> ORDER{2, 0, 1};   // symmetry::ROT180, FLIP_LR, FLIP_TB

// Per dragon process (like probable::target); reset() puts them back, pt::reset() calls it.
inline int birth = -1;         // B: the head tile on the first turn with a head; -1 not noted yet
inline int birth_round = -1;   // the round B was noted
inline bool done = false;      // the push has ended for good
inline int cand = -1;          // the current candidate (a symmetry id); -1 none picked yet
inline bool mid_done = false;  // some M has been reached (in view)
inline int leg = MID;          // the goal now being walked to
inline int blocked = 0;        // consecutive runs where only dragons cut the current goal off
inline int failed = 0;         // bit mask (bit = symmetry id) of the candidates given up (their E cut off)

// Puts the state above back to its start values.
void reset();
// main.cpp, every turn straight after symmetry::sym.update: notes B = head and its round on the first call with
// head >= 0; later calls (and calls with head < 0) change nothing.
void note_birth(int head, int now);

// E for candidate c (a symmetry id): symmetry::mirror_idx(m, c, b). b on a mirror axis gives E == b.
int end_tile(const mapping::Map& m, int c, int b);
// M for candidate c: the midpoint of b and E in plain map coordinates, no wrap, integer division:
// ((bx + ex) / 2, (by + ey) / 2). ROT180: the centre ((w-1)/2, (h-1)/2); FLIP_LR: ((w-1)/2, by); FLIP_TB:
// (bx, (h-1)/2). Rounds down (towards x = 0 / y = 0) on an even w / h.
int mid_tile(const mapping::Map& m, int c, int b);
// The goal tile of leg l (MID or END) for candidate c.
int goal_tile(const mapping::Map& m, int c, int b, int l);
// The candidates still possible: the symmetry mask (0, a contradiction, counts as all three) minus failed. A
// resolved symmetry is a one-bit mask, so only the resolved candidate (or none, if it failed) is left.
int possible(int candidates, int failed_mask);
// The first candidate of mask in ORDER, or -1 if mask has none.
int first_possible(int mask);

// A portal rule crossing: the path (BFS steps, then the crossing direction), the tile it is crossed from, the
// direction and d = path length (BFS distance + 1; 1 on the head tile). tile -1: none.
struct Crossing {
    int tile = -1;
    int dir = -1;
    int d = -1;
    std::vector<int> path;
};
// The nearest unlinked portal crossing (a side with nbr == -2) at most max_d steps away (d as above), on the cached
// explorer BFS (pathfinding::bfs, fog open, pol.cross_portals). Nearest = BFS order; on a tile, the lowest direction.
// On the head tile a direction the portal probe refuses this turn (safety::portal_check, or
// portalprobe::probe.wall_dirs) is skipped (the next direction there, or a farther tile, may still qualify); other
// tiles are not probe-checked (the sprint checks the steps). max_d < 1 or head < 0: none. The BFS runs only to
// max_d - 1 (the crossing step is the +1).
Crossing nearest_crossing(const mapping::Map& m, int head, int now, const policy::Policy& pol, int max_d);
// The largest d the portal rule can take: factor * d < w_est (strict) and ceil(d / f) <= r, i.e.
// min((w_est - 1) / factor, r * f); w_est < 0 means W = infinity (only the time bound). 0 (none) when factor <= 0,
// r <= 0 or f <= 0.
int crossing_bound(int w_est, int factor, int r, int f);

// One run of the step; true iff a move was sent (the turn returns "push"). False with no change: PUSH off, done, head
// < 0, an empty body, or B not noted (birth < 0). now > PUSH_UNTIL_ROUND or born after it: done, false. Otherwise
// (spec steps 3-9): pick / switch the candidate (leg = mid_done ? END : MID, blocked = 0; none left: done); a goal in
// the 7x7 view is reached (M: mid_done, the queen ends, a dragon moves on to E this run; E: done); A* to the goal
// (pol.cross_portals; the ignore_dragons re-run tells dragon-blocked from walled) gives W; the portal rule (not the
// queen; PUSH_PORTAL_FACTOR > 0) sprints to the nearest crossing with factor * d < W and ceil(d / f) <= R; walled,
// late (ceil(W / f) > R) or blocked PUSH_BLOCKED_TURNS runs in a row is "can't get there" (M: on to E this run, the
// queen ends; E: the candidate fails, on to the next this run); else it sprints along the path with the room check.
// A refused sprint returns false with the candidate / leg / mid_done / failed unchanged (blocked is already 0 on a
// FOUND path). A* TOO_COSTLY (can't happen with the w * h node cap): false, state unchanged. A new goal (a new
// candidate or leg) starts with blocked = 0. Queen = &pol == &policy::QUEEN.
bool act(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now,
         const policy::Policy& pol);

}  // namespace push
