// Heuristic explore, a normal dragon's explore step (spec docs/specs/2026-10-09-heuristic-explore.md). Every tile of
// this turn's 7x7 view that one search reaches is an end state (plus the unlinked-portal crossings next to them); each
// is scored in pearls and the best one is walked this turn with free steps only. Normal dragons only (the queen keeps
// explorer::explore_dir); normal_turn calls explore() where it called explorer::explore_dir before (hp::HEXPLORE).
//
// No per-dragon state: everything is re-scored from scratch every turn. Read-only on the Map; it fills the per-turn
// caches every caller fills (pathfinding's bfs cache, safety's room cache through ENOPTL) and sends nothing (the
// caller sends the returned plan with movement::sprint).
//
// One turn:
//   1. Search: pathfinding::bfs(m, head, now, {}, HEXPLORE_MAX_PATH, 0, nullptr, false, {}, nullptr,
//      pol.cross_portals), the cached search explorer::explore_dir uses (judgement call, spec §1.1): body nullptr is
//      our turn-start body from the Map's self layer, each segment opening as it vacates (segment k from the head
//      blocks while L - k > t - 1, so our tail is enterable from step 2), exactly what a VirtualBody of the turn-start
//      body gives; the cached Search is also the weighted one (spawn tiebreak), so of the equal-length paths to a
//      tile it keeps the one with the fewest spawn_penalty tiles, the path the spawn term below scores. Dragons seen
//      this round and kelp wall; unseen edges are followed; linked portals by pol.cross_portals (true for NORMAL).
//   2. frontier(): one multi-source BFS for the frontier term.
//   3. candidates(): tile candidates and crossing candidates, vetoes applied, every term but ENOPTL.
//   4. pick(): the best by score, ENOPTL computed lazily in upper-bound order (exact bound).
//   5. movement::plan_turn(m, body, head, dirs, now, {}, checks::none(), pol): stage A legality and free steps only.
//      An empty plan drops that candidate and pick() runs again on the rest (ENOPTL values already computed are
//      reused); none left: nullopt.
#pragma once
#include "mapping.hpp"
#include "movement.hpp"
#include "policy.hpp"
#include <optional>
#include <utility>
#include <vector>

namespace heurexplore {

// Two scores (or upper bounds) within this are equal (as fallback's ENOPTL ties): sums of the weights can differ in
// the last bits for the same counts.
inline constexpr double TIE = 1e-9;

// One end state (spec §1-2). A tile candidate ends on `end` (>= 0) after walking `tiles`; a crossing candidate walks
// `tiles` to `from` and then steps through the unlinked portal `cross` (end -2).
struct Cand {
    std::vector<int> tiles;      // path tiles from the head, head not included (a crossing: the path to `from`)
    std::vector<int> dirs;       // the path's directions; a crossing adds `cross` last (dirs.size() = path length)
    int end = -1;                // the end tile; -2 for a crossing
    int from = -1;               // tile candidate: end; crossing: the tile it crosses from (the head or a candidate)
    int cross = -1;              // the crossing direction; -1 for a tile candidate
    bool crossed_portal = false; // some step uses a portal edge (m.edge 3): always true for a crossing
    std::vector<int> end_body;   // our body at the end, tail first (a crossing: head -2, length unchanged)
    int fresh = 0;               // never-seen tiles in the 7x7 square round the end head (0 for a crossing)
    int stale = 0;               // seen tiles there not seen for more than HEXPLORE_STALE_ROUNDS (0 for a crossing)
    int progress = 0;            // frontier[head] - frontier[end] (crossing: frontier[head] - 0); 0 if either is -1
    int spawn = 0;               // spawn_sum(tiles): the crossing step adds 0
    double ub = 0;               // upper(): the score without the ENOPTL term
    double enoptl = 0;           // enoptl::value of the end state, valid when scored
    bool scored = false;         // enoptl computed (pick() computes it lazily)
    double score() const { return ub - enoptl; }
};

// What explore() chose this turn (for normal_turn to send and log).
struct Choice {
    Cand cand;                   // the winner
    movement::TurnPlan plan;     // its stage-A plan, never empty
    int n_cands = 0;             // candidates after the vetoes
    int n_scored = 0;            // of those, how many had ENOPTL computed (the bound skips the rest)
};

// Spec §2 frontier: f[t] = steps from t to the nearest never-seen tile (last_seen == -1), for every tile t, -1 where
// none can be reached. One multi-source BFS from the never-seen tiles (distance 0) and every tile with an unlinked
// portal side (nbr -2: distance at most 1, the crossing is unexplored), walking the edges backwards: edge u -> v
// exists when nbr[u*4+d] = v >= 0 (an unseen edge too: the Search's optimistic rule), and, if !pol.cross_portals,
// a portal edge (edge 3) only when Map::portal_exit_seen (the Search's rule). Walking the reverse edges makes f[t] the
// forward distance from t even where an edge is one-way (spec: "use the reverse edges"); with the symmetric edges
// set_edge writes it is the same thing. No dragon or body walls (they move), kelp walls (nbr -1), no radius cap.
// Edge cases: no source anywhere: every entry -1. A source tile is 0 even with a -2 side. m.n == 0: empty.
std::vector<int> frontier(const mapping::Map& m, int now, const policy::Policy& pol);

// Spec §2 new / stale: (new, stale) over the distinct tiles of the wrapped 7x7 square (Chebyshev <= VISION_RADIUS,
// no portals) round tile end: new = last_seen == -1; stale = last_seen >= 0 and now - last_seen >
// hp::HEXPLORE_STALE_ROUNDS. A map under 7 wide or high wraps onto itself: each tile counts once. end < 0 or not a
// tile of m: (0, 0).
std::pair<int, int> discovery(const mapping::Map& m, int end, int now);

// Spec §2 spawn: sum over s = 1..tiles.size() of pathfinding::spawn_penalty(m, tiles[s-1], s, now): 1 per step that
// leaves our body on a tile when its next pearl spawns (free_steps(L) steps a turn, L = m.my_length). An empty path:
// 0. A -1 / -2 entry (no tile) adds 0.
int spawn_sum(const mapping::Map& m, const std::vector<int>& tiles, int now);

// Spec §3 UB: W_NEW * fresh + W_STALE * stale + W_FRONTIER * progress - W_SPAWN * spawn. ENOPTL >= 0, so score <= UB.
double upper(const Cand& c);

// The tiebreak order of two candidates with equal scores (spec §3): shorter path (dirs.size()), then first direction
// == heading, then lower `from` (a tile candidate's end tile, a crossing's from-tile), then lower `cross` (a tile
// candidate's -1 before a crossing; only reachable with equal path lengths, which can't happen for one tile).
// True when a comes first. Total and strict (equal keys: false).
bool before(const Cand& a, const Cand& b, int heading);

// a beats b: a's score is higher by more than TIE, or within TIE and before(a, b). Both must be scored.
bool better(const Cand& a, const Cand& b, int heading);

// Spec §1: this turn's candidates, each with every term but ENOPTL (scored false), in collection order: tile
// candidates in m.window order, then crossing candidates (the head's, then each tile candidate's, by d).
// Tile candidates: each idx of m.window once, not the head, that the search (above) reaches within
// HEXPLORE_MAX_PATH steps (the cached Search may have been run deeper by another caller: deeper tiles are left out).
// Path = the search's path; end body = safety::body_after(m, body, tiles, now) (a probable pearl on the way keeps
// the tail, so ENOPTL sees the longer body); crossed_portal = a step's slot has m.edge 3. Occupied tiles (a dragon
// seen this round, our own segment still there at that depth, a reserved tile) are never reached, so never
// candidates; our own tail is reached from step 2.
// Crossing candidates (only when pol.cross_unknown_portals, as explorer and plan_turn's blind step; judgement call,
// NORMAL has it): for the head and every tile candidate t (vetoed ones included: their crossings share the first
// step, so they are vetoed too), each d with m.nbr[t*4+d] == -2: dirs = path(t) + d, end body =
// body_after(m, body, tiles(t), now) minus its tail plus -2 (enoptl's unknown-exit convention), crossed_portal true,
// fresh = stale = 0, progress = frontier[head] - 0 (0 if frontier[head] is -1).
// Vetoes (spec §1.4): a candidate whose first direction is in portalprobe::probe.wall_dirs or for which
// safety::portal_check (the probe's avoid_dirs) is true is dropped. No other filter.
// fr: frontier(m, now, pol) for this turn. Edge cases: head < 0 or body empty: empty. m.window empty (no
// Map::update yet): only the head's crossings. Every candidate's path has at least one step.
std::vector<Cand> candidates(const mapping::Map& m, const std::vector<int>& body, int head, int now,
                             const std::vector<int>& fr, const policy::Policy& pol);

// Sorts cands by ub descending (exact), ties by before(): the order pick() evaluates ENOPTL in. Stable.
void sort_ub(std::vector<Cand>& cands, int heading);

// Spec §3 choice. The index of the best candidate not dropped (dropped[i] != 0; dropped may be shorter than cands:
// missing entries are not dropped), or -1 if none. bounded (the bot's way; cands must be in sort_ub order): ENOPTL is
// computed in that order, and the walk stops before the first candidate whose ub < best score - TIE (its score can't
// reach the best: score <= ub); equal ub (within TIE) is still computed. !bounded: every candidate is scored (the
// tests' reference, any order). Computed ENOPTL values are stored in the candidates (scored true) and reused, so a
// second call after a drop computes only what the bound now needs. No threshold: a best score below 0 still wins.
// ENOPTL = enoptl::value(m, end_body, crossed_portal, now, policy::NORMAL) (clamped >= 0, NORMAL whatever pol is:
// spec §2).
int pick(const mapping::Map& m, std::vector<Cand>& cands, const std::vector<char>& dropped, int heading, int now,
         bool bounded);

// How many candidates have ENOPTL computed.
int n_scored(const std::vector<Cand>& cands);

// Spec §1-4: this turn's explore. The best candidate whose plan (plan_turn, checks::none(), at most free_steps(L)
// steps, no paid steps) is not empty; an empty plan drops that candidate and the next best is taken. nullopt (nothing
// sent, nothing to send): head < 0, body empty, no candidate (boxed in, every first step vetoed, nothing reachable),
// or every candidate's plan empty. heading: our facing (the second tiebreak). pol is the dragon's policy (NORMAL).
std::optional<Choice> explore(const mapping::Map& m, const std::vector<int>& body, int head, int now, int heading,
                              const policy::Policy& pol);

}  // namespace heurexplore
