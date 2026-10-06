// The child task (spec docs/specs/2026-10-06-child-task.md §3-5): on a split turn the parent sends its split child
// one TASK word (its symmetry candidates and an unexplored target from fogclusters); the child, on its process's first
// turn, adopts the symmetry and keeps the target, then walks to it (act: normal dragons, after the remembered pearl and
// before explore) for at most max(w, h) rounds. The walker is the reverted v29 push walker (tag v29, push.cpp) cut
// down to one goal, on the #41 movement API. C++ only: no Python counterpart.
#pragma once
#include "helper.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include "selfbody.hpp"
#include <cstdint>
#include <vector>

namespace childtask {

// Per dragon process (like probable::target); reset() puts them back, pt::reset() calls it.
inline bool listened = false;   // receive() has run once (the process's first turn)
inline int target = -1;         // the tile heard from the parent; -1 none
inline int birth_round = -1;    // the round the target was heard
inline bool done = false;       // the walk has ended for good (never restarts)
inline int blocked = 0;         // consecutive walk runs cut off by dragons or with an empty turn plan

// spec 2026-10-07-tail-attack §4-5: a tail-attack order. Only the round it carries counts.
struct Order {
    int round = -1;    // parent: the round it split for the tail attack; child: the round it heard the order
    int target = -1;   // E's head tile (parent: at plan time; child: as heard)
    int id = -1;       // E's dragon id
};
inline Order outgoing;   // normal_turn sets it on a tail-attack split; send() adds it to the TASK word that round
inline Order heard_order;   // receive() sets it from the first TASK word when that word has atk = 1 and an on-map tile

// Puts the state above back to its start values.
void reset();

// The direction the body faces: the d with m.nbr[neck * 4 + d] == head, neck = body[-2], head = body[-1] (tail
// first; portal links included, so a portal neck gives the side it was crossed through). Several such d (a map 2
// wide or high wraps onto the same tile): the lowest. -1: fewer than 2 tiles, an unknown (-1) neck or head, or no
// link from the neck to the head.
int facing(const mapping::Map& m, const std::vector<int>& body);

// Spec §3a (revision 2): the bit mask (bit d = slot d) of the sonar slots whose ray, simulated on m, would first hit
// the child if we split k segments off body `tiles` (tail first) this turn. Parent after the split = tiles[k..],
// child = tiles[0..k). Each ray starts at the parent's head and goes straight in its slot's direction, except the
// slot opposite facing(parent), which starts at the parent's tail (tiles[k]) and goes the way the tail points away
// from the body: the d with nbr[tiles[k + 1] * 4 + d] == tiles[k] (for a 2-tile parent that is the slot's own
// direction; a longer bent parent's tail can point elsewhere; no such d, or an unknown tail: that slot misses; seen
// in the revision-2 replays, as documentation/official/execution-order.md words it). It steps with nbr (wrap and linked
// portals; the direction is kept after a portal). Only sure rays count: every edge it crosses must be known
// (edge != 0) and lead somewhere (nbr >= 0: kelp, -1 and an unknown portal exit -2 are misses), and every tile it
// enters before the child must be in this turn's view (last_seen == now) and empty (occ 0; our own tiles have occ 0,
// so a parent tile is checked first and is a miss). The child tile itself needs no view. At most w + h steps. 0 when
// k < 1, the parent would keep fewer than 2 tiles, facing is -1 (an unknown head or neck), or no slot hits; a -1
// origin (unknown parent tail) misses that slot; -1 child tiles are never hit.
int ray_hits_child(const mapping::Map& m, const std::vector<int>& tiles, int k, int now);

// The TASK word: mask = candidates (0, symmetry off, is sent as 0b111: no information), the target's (x, y) if
// target >= 0, else has = 0. order (spec 2026-10-07-tail-attack §4): atk = 1 with its tile's (x, y) and id; nullptr
// or a target < 0: atk = 0.
std::uint64_t word(const mapping::Map& m, int candidates, int target, const Order* order = nullptr);

// main.cpp, after body.predict and the intel / probe send (spec §3c): if hp::CHILD_TASK and this turn's action
// (body.last_action, so every split path counts: rule 1, pocket, POCKET, HEAD, queen) was a split of k, send the TASK
// word on every slot in ray_hits_child(m, body.tiles, k, now) (body.tiles is still this turn's pre-split body). It is
// printed last, so on those slots it replaces the intel word or a probe; other slots are unchanged. The target is
// fogclusters::target from the head (the parent keeps it) with the resolved symmetry, computed only when a slot hits.
// No slot hits (only an ungated split): nothing is sent (DEBUG "TASK miss <now>"). DEBUG: "TASK sent <slots, e.g.
// NS> <x,y|none> <mask>", then "TASK map <w> <h> <k> <sizes a,b,c|-> <hex rows>" (the unexplored bitmap the target was
// computed from: one hex string per row joined by '/', x = 0 the high bit of the first digit). True iff sent.
// spec 2026-10-07-tail-attack §4: when outgoing.round == now the word carries that order, and it is sent even with
// hp::CHILD_TASK off (then has = 0: no fog target is computed, no "TASK map" line; DEBUG also "TAIL sent <slots> <id>
// <x,y>").
bool send(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now);

// main.cpp, between m.update and symmetry::sym.update, every turn; only the process's first call does anything (later
// calls return at once, so TASK words on later turns are ignored). Takes the first TASK word in the inbox:
// symmetry::sym.candidates &= mask unless that gives 0 (the child's own mask is kept); a one-bit result makes
// sym.update resolve this same turn. has = 1 with x < w and y < h: target = m.idx(x, y), birth_round = now (has = 1
// with x or y off the map: no target). DEBUG: "TASK heard <mask> <x,y|none>", or "TASK none" when no TASK word came.
// Not gated by hp::CHILD_TASK (with it off no parent sends one).
// spec 2026-10-07-tail-attack §5: that word's atk = 1 with ax < w and ay < h: heard_order = {now, m.idx(ax, ay), aid},
// DEBUG "TAIL heard <id> <x,y>".
void receive(unswbc::Controller& ct, const mapping::Map& m, int now);

// A portal rule crossing (v29 push::Crossing): the path (BFS steps, then the crossing direction), the tile it is
// crossed from, the direction and d = path length (BFS distance + 1; 1 on the head tile). tile -1: none.
struct Crossing {
    int tile = -1;
    int dir = -1;
    int d = -1;
    std::vector<int> path;
};
// v29 push::nearest_crossing, unchanged. The nearest unlinked portal crossing (a side with nbr == -2) at most max_d
// steps away (d as above), on the cached explorer BFS (pathfinding::bfs, fog open, pol.cross_portals). Nearest = BFS
// order; on a tile, the lowest direction. On the head tile a direction the portal probe refuses this turn
// (safety::portal_check, or portalprobe::probe.wall_dirs) is skipped (the next direction there, or a farther tile,
// may still qualify); other tiles are not probe-checked (plan_turn checks the steps). max_d < 1 or head < 0: none.
// The BFS runs only to max_d - 1 (the crossing step is the +1).
Crossing nearest_crossing(const mapping::Map& m, int head, int now, const policy::Policy& pol, int max_d);
// v29 push::crossing_bound, unchanged. The largest d the portal rule can take: factor * d < w_est (strict) and
// ceil(d / f) <= r, i.e. min((w_est - 1) / factor, r * f); w_est < 0 means W = infinity (only the time bound). 0
// (none) when factor <= 0, r <= 0 or f <= 0.
int crossing_bound(int w_est, int factor, int r, int f);

// One run of the walk (normal dragons; spec §5); true iff a move was sent (the turn returns "task"). False with no
// change: hp::CHILD_TASK off, no target, done, head < 0 or an empty body. Then, in order:
// - time: now > birth_round + max(w, h): done ("time"), false;
// - reached: the target in the 7x7 view (probable::in_view; a fog tile that turned out kelp counts): done, false;
// - plan: A* to the target (no node cap; it crosses linked portals, as NORMAL's cross_portals) gives W = the path
//   length; not found, the ignore_dragons re-run tells dragon-blocked (W = its length) from walled (W = infinity);
// - portal rule (TASK_PORTAL_FACTOR > 0): the nearest unlinked crossing with factor * d < W and ceil(d / f) <= R (R =
//   birth_round + max(w, h) - now, f = free steps) is sprinted to: movement::plan_turn on its path with
//   checks::full(NORMAL) (the crossing itself is plan_turn's blind first step when it is next to the head; farther
//   away the sprint stops before it); a non-empty plan is sent (blocked = 0, true); an empty one counts as blocked
//   as the walk's does;
// - can't get there: walled ("wall"), late (ceil(W / f) > R: "late"), or dragon-blocked: blocked += 1, false, and the
//   TASK_BLOCKED_TURNS-th run in a row is done ("blocked");
// - walk: plan_turn(path, {target}, checks::full(NORMAL)); non-empty: sent, blocked = 0, true; empty: counts as
//   blocked (DEBUG "RERANK task <now> <x,y> <failed checks>"), the TASK_BLOCKED_TURNS-th run in a row is done.
// A* TOO_COSTLY (no cap: can't happen): false, state unchanged. DEBUG: "TASK end <reached|time|wall|late|blocked>"
// once, when it ends.
bool act(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now);

}  // namespace childtask
