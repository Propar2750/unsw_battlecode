// ENOPTL, the expected number of pearls to lose: a score for one end state of a move or a split. Spec
// docs/specs/2026-10-09-enoptl.md (round 3 answers are the latest decisions). Callers: a normal dragon's fallback
// (fallback::fallback_dir, spec 2026-10-09-enoptl-fallback): step_value per direction, split_value for the L - 2
// split; a normal dragon's nearest pearl (pearls::find_nearest_pearl, spec 2026-10-09-pearl-enoptl §Part 2): value
// of this turn's stop and of the path's end; heurexplore (off, hp::HEXPLORE false). Read-only: it writes no state
// (the room search fills safety's per-turn cache, as every room check does; split_value leaves every cache as it
// found it).
//
// An end state is our body at the end of the turn, tail first, head last (as checks::checks' `after`), and L = its
// size (every entry, -1 ones included: a -1 is a segment whose tile we don't know, but it still counts). The head
// end_body.back() decides the kind of end state:
//   >= 0  an ordinary end tile: every term below.
//   -1    kelp: the move kills us. T1 = L, every other term 0 (T2/T3/T4: we are dead, so no enemy, room or ally
//         box; T6: no portal leads into kelp). (Spec §2.2 edge cases: T1 = L, T3 = 0.)
//   -2    a portal with an unknown exit: we are somewhere we can't see. T1 = 0 (not a trap), T2 = 0 (no tile to reach),
//         T3 = L/3 (the room search sees a negative head: DEAD_END with 0 tiles), T4 over the body we leave behind,
//         T6 by the crossed_portal flag (a step through the portal sets it).
// The terms (spec §1; T5, the crowd term, removed by spec 2026-10-09-pearl-enoptl Part 1), each a double >= 0;
// total() = their plain sum; value() = max(0, total()), a clamp that never changes the number now:
//   T1 trap    L if certaintrap::timed(m, end_body, now) (our own body transparent), else 0.
//   T2 enemy   the worst enemy head (spec §3): max over heads of max(0, L - est) * (1 - min(add, 3) / 3).
//   T3 room    0 if T1 fired, else (L / 3) * (1 - min(room, T) / T), T = checks::room_tiles(checks::full(pol).room).
//   T4 friends sum over the ally heads the end state closes in of friend_loss(friend_len) (spec §5).
//   T6 portal  ENOPTL_ALPHA_CROSS * L if crossed_portal, else ENOPTL_ALPHA_ADJ * L if the head is portal-adjacent
//              (safety::portal_side), else 0 (spec §7).
#pragma once
#include "mapping.hpp"
#include "policy.hpp"
#include <vector>

namespace enoptl {

// The five terms of one end state (T1-T4, T6; no T5). total() is their sum, never negative (every term is >= 0).
struct Terms {
    double trap = 0, enemy = 0, room = 0, friends = 0, portal = 0;
    double total() const;
};

// Every term of the end state end_body (tail first, head last) reached this turn, round now, by a dragon playing by
// pol (&pol == &policy::QUEEN: the queen's room goal, and sonar-reported enemies in T2). crossed_portal: some step of
// the move went through a portal edge. Term by term:
//   T1  certaintrap::timed (its header has the rules). Kelp head (-1): L. Unknown portal exit (-2): 0.
//   T2  Enemy heads: every enemy head in this turn's view (m.enemy_view, head bit, last_seen == now, each tile
//       once), with seen = its enemy_length::enemies.table length and sure flag; no record (never live: the table is
//       updated for every enemy in view) -> seen = its segments in view (occ id), unsure. The queen only: also every
//       intel::board.reported tile, with (seen, sure) = intel::board.reported_len at the same index ((0, unsure) if
//       that vector is shorter); a reported tile that is an in-view head already scored is skipped (our own record
//       wins; intel drops in-view tiles anyway). A normal dragon ignores reports even if the vectors are filled.
//       Per head h: req = the smallest l from MIN_SIZE up with safety::reach_steps(m, h, head, l, post, now) > 0,
//       post = the end body's tiles (>= 0). The search stops at the first l whose sprint reaches the step cap
//       (ceil(l/4) free steps, at least 1, plus l - 2 paid ones >= SPRINT_ATTACK_MAX_STEPS: l = 5 today), since a
//       longer enemy reaches nothing more. No l reaches: no threat. sure and req > seen: no threat (too short).
//       Else add = max(0, req - seen), est = max(seen, req), value = max(0, L - est) * (1 - min(add, 3) / 3):
//       weights 1, 2/3, 1/3, 0 for add 0, 1, 2, 3+. An enemy as long as us or longer scores 0 (a head-on kills both;
//       L - est is the net cost), never negative. T2 = the largest value; no heads, head < 0: 0.
//   T3  0 if T1 fired or head == -1. Else room = the tile count of safety::_raw(m, end_body, now, level, pol) with
//       level = checks::full(pol).room (R1 normal, R3 queen; tier 0: the queen's search walls allies), whatever the
//       code (ROOM, UNCERTAIN_DEAD_END and DEAD_END all count what was reached). Its goal is
//       max(T, L + ROOM_LENGTH_MARGIN) >= T, so room >= T gives 0. T <= 0 (a tuned-out goal): 0. Head -2: room 0,
//       T3 = L/3. Untimed (other dragons wall at every depth), cached per turn by safety's cache.
//   T4  For each ally head (h, open) of safety::_ally_heads(m, now) (ally heads in view with an open side that
//       isn't our turn-start body; independent of hp::FRIENDLY_CHECK) whose every open neighbour is an end-body
//       tile: friend_loss(max(friend_len, MIN_SIZE)), friend_len = tiles in view (last_seen == now) whose occ id is
//       that ally's (a lower bound; every dragon is at least MIN_SIZE long, so a lone visible head counts as 2).
//       Allies closed in add up. An open neighbour -2 (unknown portal exit) is never an end-body tile, so an ally
//       with one is never closed in. Head -1: 0.
//   T5  none: the crowd term (-ENOPTL_RECOVERY * ceil(L / 2) when ally heads in view outnumbered enemy heads) is
//       removed (spec 2026-10-09-pearl-enoptl Part 1). Allies in view no longer lower the number, so a crowded
//       area no longer clamps every end state to 0, and a step that boxes in an ally pays T4 in full whatever the
//       crowd.
//   T6  crossed_portal: ENOPTL_ALPHA_CROSS * L; else safety::portal_side(head, now) (false for head < 0; a portal
//       whose exit is seen this round doesn't count, spec 2026-10-09-queen-seen-portals): ENOPTL_ALPHA_ADJ * L;
//       else 0.
// end_body empty: all 0. L counts -1 entries; -1 entries before the head are skipped as tiles (post sets, T4).
// A -1 head always reads as kelp here: a caller with an unknown head goes through step_value / split_value (which
// return 0 for it) or doesn't call.
Terms terms(const mapping::Map& m, const std::vector<int>& end_body, bool crossed_portal, int now,
            const policy::Policy& pol);

// max(0, terms(...).total()).
double value(const mapping::Map& m, const std::vector<int>& end_body, bool crossed_portal, int now,
             const policy::Policy& pol);

// value() of one step from head in direction d (N 0, E 1, S 2, W 3) with body = our turn-start body, tail first.
// end = m.nbr[head * 4 + d]; crossed_portal = the edge is a portal (m.edge 3, exit known or not). end >= 0: end body
// = safety::body_after(m, body, {end}, now) (a probable pearl on end keeps the tail, so L grows by 1). end < 0 (-1
// kelp, -2 unknown portal exit): body minus its tail plus end (length unchanged), scored as terms() above. Edge cases:
// body empty or head < 0 (an unknown head): 0. d outside 0..3: 0. It doesn't check that the step is legal: a step
// into a dragon or onto our own neck is scored as an ordinary end state.
double step_value(const mapping::Map& m, const std::vector<int>& body, int head, int d, int now,
                  const policy::Policy& pol);

// The split by k (spec §1, "Split by k"), tiles = our body tail first, L = its size. Child (length k): its spawn
// body, our last k segments reversed, head on our old tail: tail first [tiles[k-1], ..., tiles[0]]. Parent (L - k):
// tiles[k..L-1], head unchanged. Returns max(0, child) + max(0, parent), each with T6 = 0 (neither moves) and
// crossed_portal false. k outside [MIN_SIZE, L - MIN_SIZE] (the engine would refuse it): 0; that covers tiles empty
// too. A part whose head is unknown (-1: the child's when tiles[0] is -1, the parent's when tiles.back() is) scores
// 0 (nothing to score, as an unknown head in step_value), not kelp.
// Each half sees the other as an ally body (spec 2026-10-09-enoptl-fallback §3, user answer 6):
//   T1  the other half's tiles block the timed trap check, segment j from its tail (tail 0) opening at depth t once
//       now + t >= now + j + 1 + hp::BODY_VACATE_SLACK (bodytrack's rule for a confirmed tail).
//   T2  they block enemy sprints (safety::reach_steps), as any dragon seen this round.
//   T3  they block the room search (untimed), as any dragon seen this round.
//   T4  not extended: read on the real Map (an ally closed in only by both halves together still isn't
//       counted; the other half is not an extra ally head in view).
// Approach: a copy of m (one per call), the other half labelled on it as one ally dragon of our team and id seen
// this round (occ with the head bit on its head, last_seen = now, vacate / vacate_id as above; not added to
// ally_heads); T1 / T2 / T3 read the copy, T4 / T6 read m. The copy is labelled with the parent to score the
// child, then the parent's tiles get m's values back and the child is labelled to score the parent.
// Caches: every per-turn cache keyed on a Map's address that the scoring can reach (safety's room / escape, enemy
// and friendly caches, pathfinding's bfs cache) is moved aside for the call and put back after it (swap in, swap
// out): the copy's searches start from empty caches, so a copy at a reused address never reads an earlier
// result; the copy's results are dropped when the call ends; and the real Map's caches come back exactly as they
// were (no entry lost or added, the same keyed Map and round), so a later check on m answers as if split_value had
// never run. Only safety's room cache is filled today (T3).
// Behaviour of the timing: the scored half reaches the other half's segment j along the body, through its own
// transparent tiles, at depth >= j + 2, exactly when slack 1 opens it. So with hp::BODY_VACATE_SLACK 1 and an
// unbroken body (consecutive tiles adjacent, none -1) every cell of the other half is still reached, as when it was
// our own open cell, so T1 seals nothing off that the old rule didn't. T1 can still change through depths (a tile
// reached later than before tries another dragon's timed cell beyond it later). The room search (T3) and the enemy
// reach (T2) are where the other half mostly shows. With a slack of 2 or more, the other half's tail opens one depth
// after a 2-long child in a 1-wide corridor tries it, and the BFS doesn't wait (certaintrap::timed's known limit):
// trap.
double split_value(const mapping::Map& m, const std::vector<int>& tiles, int k, int now,
                   const policy::Policy& pol);

// True if some step of dirs, walked from head, uses a portal edge (m.edge 3, exit linked or not): the
// crossed_portal flag of a multi-step move (shared by heurexplore and pearls::find_nearest_pearl). The walk follows
// m.nbr; a step onto a negative tile ends it (only a crossing's last step, -2, can leave the known tiles; a -1 kelp
// step crosses nothing). dirs empty or head < 0: false. dirs entries must be 0..3.
bool crosses_portal(const mapping::Map& m, int head, const std::vector<int>& dirs);

// A dead dragon of this length drops ceil(length / 2) pearls (every second segment from the head) and our team eats
// a share ENOPTL_RECOVERY of them: the net loss is length - ENOPTL_RECOVERY * ceil(length / 2). length < MIN_SIZE
// (no real dragon): 0. Examples at 0.979: 2 -> 1.021, 3 -> 1.042, 4 -> 2.042, 10 -> 5.105.
double friend_loss(int length);

}  // namespace enoptl
