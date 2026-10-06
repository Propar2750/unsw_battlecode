// Port of movement.py (module spec docs/specs/cpp-port/movement.md): the last check before a step is sent,
// the trapped ladder (split, portal, trade, nothing), and the free-step sprint. No state of its own.
#pragma once
#include "checks.hpp"
#include "helper.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include <array>
#include <set>
#include <string>
#include <tuple>
#include <vector>

namespace movement {

// movement.py:42. Index with py_at: Python's DIRS[d] wraps a negative d.
inline const std::array<unswbc::Direction, 4> DIRS = {
    unswbc::Direction(unswbc::Direction::NORTH), unswbc::Direction(unswbc::Direction::EAST),
    unswbc::Direction(unswbc::Direction::SOUTH), unswbc::Direction(unswbc::Direction::WEST)};

// movement.py:43. DIR_INT[direction] as in Python: N=0 E=1 S=2 W=3.
struct DirInt {
    int operator[](unswbc::Direction d) const
    {
        return d.value == unswbc::Direction::NORTH ? 0
             : d.value == unswbc::Direction::EAST  ? 1
             : d.value == unswbc::Direction::SOUTH ? 2
                                                   : 3;
    }
};
inline constexpr DirInt DIR_INT{};

std::string why_not(const mapping::Map& m, int head, int d, int now, const policy::Policy& pol);       // :46
bool can_move(const mapping::Map& m, int head, int d, int now, const policy::Policy& pol);             // :85
int first_safe(const mapping::Map& m, int head, int d, int now, const policy::Policy& pol);            // :90
int last_resort(const mapping::Map& m, int head, int now, const policy::Policy& pol);                 // :101
int portal_step(const mapping::Map& m, int head, int now);                                             // :120
// #34 (spec docs/specs/2026-10-04-queen-death-34.md §3): a box nothing can open. True iff every direction's
// why_not is non-empty and none is "dragon" (each side is kelp/wall, a portal she won't cross, or her neck);
// a side blocked by any dragon seen this round (ally or enemy) may open, so false. A "self" side counts only if
// it is the neck (self_index 1) or the self_wall slot; any other own segment frees as she splits, so false
// (spec docs/specs/2026-10-05-queen-escape-split.md §A). head < 0: false.
bool certain_death(const mapping::Map& m, int head, int now, const policy::Policy& pol);
// Spec docs/specs/2026-10-05-queen-early-distress.md: after her move this turn, is she boxed in? post_body is her
// body after the move (tail first, head last). True iff every side of the new head (post_body.back()) is blocked:
// nbr < 0 (kelp/wall, an unknown portal exit), a portal edge (edge == 3, she never crosses one), a tile of
// post_body (her tail included), or a dragon seen this round (occ != 0 && last_seen == now), ally or enemy, even
// one about to move. Our own old tiles have occ 0: post_body covers what she still holds. Empty post_body or a
// head < 0: false.
bool boxed_after(const mapping::Map& m, const std::vector<int>& post_body, int now);
// Spec docs/specs/2026-10-05-queen-escape-split.md §B, queen only, asked by trapped_split (she has no legal step).
// The k (0 = none) that makes the own segment i on a side of her head the child's tail, so the child's first step
// frees that tile and she can step there next round. Candidates: sides whose why_not is "self" with a tile (never
// the self_wall slot) holding segment i, 2 <= i <= length-2 (so she keeps >= 2 and the child >= MIN_SIZE; her tail
// i = length-1 is not one). The largest i wins (she keeps the most): k = length - i. Strict child check: the
// child's head (the tile of her old segment length-1) needs >= 1 free step (nbr >= 0, not her body, no dragon seen
// this round) and no free step with a pearl (eating would keep its tail in place); else 0. Also 0: head < 0,
// length < 4, or her tail tile unknown. Another dragon on a side does not stop it. Not guaranteed: the child picks
// its own step and dragons moving between her and the child can take the freed tile.
int escape_split(const mapping::Map& m, int head, int now, int length);
// The k _trapped splits off: the queen escape_split's k if > 0, else L - MIN_SIZE (she keeps 2) on certain_death,
// else QUEEN_FALLBACK_SPLIT; a normal dragon L - 2. Whether the split is allowed is may_split's call.
int trapped_split(const unswbc::Controller& ct, const mapping::Map& m, int head, int now, const policy::Policy& pol);
// :155. "split", "portal", "trapped" or "none".
std::string trapped(unswbc::Controller& ct, const mapping::Map& m, int head, int now, const policy::Policy& pol);
// :190. (what, the direction moved or -1). The queen is &pol == &policy::QUEEN (Python's `is`).
std::tuple<std::string, int> _trapped(unswbc::Controller& ct, const mapping::Map& m, int head, int now,
                                      const policy::Policy& pol);
// :214. The direction sent, or -1.
int step(unswbc::Controller& ct, const mapping::Map& m, int head, int d, int now, const policy::Policy& pol);
// :242. The prefix of dirs to send this turn. Python's targets=() and room_check=False come before the
// keyword-only pol, so they have no C++ default; targets is only tested for membership.
std::vector<int> sprint_steps(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                              const std::vector<int>& dirs, int now, const std::set<int>& targets, bool room_check,
                              const policy::Policy& pol, const std::vector<int>& ignore_heads = {},
                              bool friendly = true);
// :346. dirs[:k] for the longest k <= top whose end passes _end_ok, or []. Throws (Python's IndexError on
// ks[-1]) when hp::SPRINT_MAX_CHECKS <= 0.
std::vector<int> _shorter(const mapping::Map& m, const std::vector<int>& body_tiles,
                          const std::vector<std::vector<int>>& bodies, int top, const std::vector<int>& dirs, int now,
                          const std::set<int>& targets, bool room_check, const policy::Policy& pol,
                          const std::vector<int>& ignore_heads = {}, bool friendly = true);
// :360. Whether a sprint of k steps (bodies[k - 1] after it) may end the turn there.
bool _end_ok(const mapping::Map& m, const std::vector<int>& body_tiles, const std::vector<std::vector<int>>& bodies,
             int k, int now, const std::set<int>& targets, bool room_check, const policy::Policy& pol,
             const std::vector<int>& ignore_heads = {}, bool friendly = true);
// :383. Sends this turn's part of a planned path; the directions sent. Sets portalprobe::probe.next_dir.
std::vector<int> sprint(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                        const std::vector<int>& dirs, int now, const std::set<int>& targets, bool room_check,
                        const policy::Policy& pol, const std::vector<int>& ignore_heads = {}, bool friendly = true);

// #41 (spec docs/specs/2026-10-06-sprint-checks-41.md §5): this turn's verified sprint. The old API above stays until
// every caller has moved to plan_turn + sprint(plan) (Task 12).
struct TurnPlan {
    std::vector<int> steps;   // this turn's directions; empty = nothing passes, send nothing
    int next_dir = -1;        // dirs[steps.size()] if the path goes on, else -1 (portalprobe's next_dir)
    unsigned failed = 0;      // steps empty: checks::FAIL_* bits of every end tried, or FAIL_NO_STEP; else 0
};
// The future state: what this turn may send along dirs, sending nothing and changing nothing but the per-turn caches.
// Stage A walks dirs as sprint_steps does (free steps; in view; not kelp, our body, a dragon or a reserved tile; no
// unseen edge after the first step; inside the bubble; no portal for the queen) with two first-step rules: an
// unlinked portal (nbr -2) is the probe's one blind step, unchecked (cross_unknown_portals, not a wall_dirs slot, not
// self_wall, else FAIL_NO_STEP); a known portal onto a tile not seen this round (edge 3, nbr >= 0, a remembered dragon
// on the exit does not block) is a one-step end that stage B checks (not a wall_dirs slot, not our body, not
// reserved). Stage B tries the ends of _shorter's order (top .. max(top - SPRINT_MAX_CHECKS, 0) + 1, then 1); an end
// passes with pacing (no unspawned target on it, else FAIL_PACING) and checks::checks(spec) with first_dir = dirs[0].
// The first end that passes gives steps = dirs[:k]. None passes: steps empty, failed = the bits of every end tried.
// Stage A walks nothing (also head < 0, empty body, empty dirs): steps empty, failed = FAIL_NO_STEP. Throws (as
// _shorter did, Python's IndexError on ks[-1]) when stage A walked a step and hp::SPRINT_MAX_CHECKS <= 0.
TurnPlan plan_turn(const mapping::Map& m, const std::vector<int>& body_tiles, int head, const std::vector<int>& dirs,
                   int now, const std::set<int>& targets, const checks::Spec& spec, const policy::Policy& pol);
// Sends the plan and nothing else: 2+ steps one actions::moves (DEBUG "SPRINT" line), one step actions::move as it is
// (never step(): no why_not redirect, no trapped ladder), an empty plan sends nothing. A plan that was sent sets
// portalprobe::probe.next_dir = plan.next_dir. Returns the steps sent; `now` is only for the DEBUG line.
std::vector<int> sprint(unswbc::Controller& ct, const TurnPlan& plan, int now);

}  // namespace movement
