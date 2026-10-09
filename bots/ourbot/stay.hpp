// Spec docs/specs/2026-10-09-queen-stay.md §S1: the queen's stay. She has no "pass": a SPLIT 2 is her whole action and
// her head does not move, so her current head tile is an end tile reached in 0 steps. She keeps L - 2; the child is
// her last 2 segments (it takes its own turn later this round). She acts first in the round (lowest id), so a distress
// call she makes on a stay turn is heard and obeyed by the named ally in the same round. No state.
#pragma once
#include "helper.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include <utility>
#include <vector>

namespace stay {

inline constexpr int K = 2;   // the stay's split size (MIN_SIZE)

// True if she may stay this turn: ct.get_length() >= 4 (she keeps at least 2), tiles non-empty with every tile known
// (>= 0; an unsure body, possible for a pseudo queen, never stays) and actions::may_split(ct, K, false). So at
// unit_limit - 1 dragons (the last slot, kept for the trapped / escape split) or more: false. Length 2-3: false.
bool can(const unswbc::Controller& ct, const std::vector<int>& tiles);
// Her body after the stay: tiles[K:] (tail first, head last), the first K tiles leave with the child. The head tile
// is kept as the last entry. tiles.size() <= K: empty.
std::vector<int> body(const std::vector<int>& tiles);
// The allies a distress call from head can name, in N, E, S, W order: (side, dragon id) for each side d of head whose
// neighbour (nbr >= 0) holds a dragon seen this round (last_seen == now) of our team (m.my_team) that is not us
// (ct.get_id()): Intel::call_distress's candidate test. Enemies, our own body, stale sightings, kelp and unknown
// portal exits are not listed. One ally on two sides is listed twice. head < 0: empty.
std::vector<std::pair<int, int>> allies_next_to(const unswbc::Controller& ct, const mapping::Map& m, int head,
                                                int now);
// The stay's room check (revision 2): the code of the stay end body(tiles) on a copy of m where every tile holding
// dragon `id` seen this round (occ >> 5 == id, last_seen == now) is cleared (occ 0): the named ally is assumed to obey
// the distress order by dying, its whole body gone. Everything else as tier 1: other allies and enemies seen this
// round are walls, her own body frees as she moves. safety::_room_search(copy, VirtualBody(body), head, now, 0,
// checks::room_tiles(R2), pol.cross_portals, false), uncached (a different board), then checks::level_code(R2, ...):
// ROOM, or DEAD_END (fog under QUEEN_FOG_TILES tiles included). m is not changed. head is the stay end (tiles' last).
// body(tiles) empty: DEAD_END. An id with no tile seen this round clears nothing (her room as it is, at tier 1).
int room_without(const mapping::Map& m, const std::vector<int>& tiles, int head, int id, int now,
                 const policy::Policy& pol);
// Sends the stay (actions::split(ct, K)). side >= 0: intel::board.call_distress(ct, m, head, now, side) names the ally
// on that side of her head (none there: no call, the split still goes out); side < 0: no call, intel::board.distress
// is left as it was. DEBUG: "QUEEN stay <round> <where> <L> <side|->", where = "fallback" or "defense", L =
// ct.get_length() at turn start, "-" for side < 0. The caller checks can() first.
void act(unswbc::Controller& ct, const mapping::Map& m, int head, int now, const char* where, int side);

}  // namespace stay
