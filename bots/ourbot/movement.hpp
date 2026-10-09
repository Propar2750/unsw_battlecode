// Port of movement.py (module spec docs/specs/cpp-port/movement.md): the last check before a step is sent,
// the trapped ladder (split, portal, trade, nothing), and the free-step sprint: plan_turn builds and verifies this
// turn's sprint, sprint sends only what it verified (spec docs/specs/2026-10-06-sprint-checks-41.md §5). No state of
// its own.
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

// :46. Without pol.cross_portals (the queen) a portal edge is "portal" unless Map::portal_exit_seen(slot, now): a
// linked portal whose exit is seen this round is checked like an open edge (spec 2026-10-09-queen-seen-portals).
std::string why_not(const mapping::Map& m, int head, int d, int now, const policy::Policy& pol);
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
// nbr < 0 (kelp/wall, an unknown portal exit), a portal edge (edge == 3; even one whose exit is seen this round, which
// why_not lets her cross: spec 2026-10-09-queen-seen-portals leaves boxed_after as it was), a tile of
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
// :190. (what, the direction moved or -1). The queen is &pol == &policy::QUEEN (Python's `is`). The split may take the
// last unit slot only for the real queen: not while pseudoqueen::active (spec 2026-10-09-pseudo-queen §4), whose
// trapped split is then refused at the 63-dragon cap as a normal dragon's; a pseudo queen still calls distress after a
// split and takes the queen's portal step / last resort otherwise.
std::tuple<std::string, int> _trapped(unswbc::Controller& ct, const mapping::Map& m, int head, int now,
                                      const policy::Policy& pol);
// :214. The direction sent, or -1.
int step(unswbc::Controller& ct, const mapping::Map& m, int head, int d, int now, const policy::Policy& pol);
// #41 (spec docs/specs/2026-10-06-sprint-checks-41.md §5): this turn's verified sprint.
struct TurnPlan {
    std::vector<int> steps;   // this turn's directions; empty = nothing passes, send nothing
    int next_dir = -1;        // dirs[steps.size()] if the path goes on, else -1 (portalprobe's next_dir)
    unsigned failed = 0;      // steps empty: checks::FAIL_* bits of every end tried, or FAIL_NO_STEP; else 0
};
// The future state: what this turn may send along dirs, sending nothing and changing nothing but the per-turn caches.
// Stage A walks dirs for at most free_steps(length) steps and stops before a step that crosses a portal (the queen,
// unless its exit is seen this round, Map::portal_exit_seen: spec 2026-10-09-queen-seen-portals), lands on kelp, a
// tile not seen this round, our body, a dragon or a reserved tile, uses an edge never seen (after the first step) or
// leaves the bubble (pol.sprint_radius; measured from the start head to the tile, so a portal exit too; a pseudo queen,
// pseudoqueen::active with policy::QUEEN, gets NORMAL's sprint_radius instead: spec 2026-10-09-pseudo-queen §4b; every
// other rule, portals and check levels included, stays the queen's). Two
// first-step rules: an unlinked portal (nbr -2) is the probe's one blind step, unchecked (cross_unknown_portals, not a
// wall_dirs slot, not self_wall, else FAIL_NO_STEP);
// a known portal onto a tile not seen this round (edge 3, nbr >= 0, a remembered dragon on the exit does not block) is
// a one-step end that stage B checks (not a wall_dirs slot, not our body, not reserved). Stage B tries the ends
// top .. max(top - SPRINT_MAX_CHECKS, 0) + 1, then 1 (top = the steps stage A walked); an end passes with pacing (no
// unspawned target on it, else FAIL_PACING) and checks::checks(spec) on the body after its last step, with before =
// the body after the step before it (the start body for k = 1) and first_dir = dirs[0]. The first end that passes
// gives steps = dirs[:k]. None passes: steps empty, failed = the bits of every end tried. Stage A walks nothing (also
// head < 0, empty body, empty dirs): steps empty, failed = FAIL_NO_STEP. Throws std::out_of_range (Python's IndexError
// on ks[-1]) when stage A walked a step and hp::SPRINT_MAX_CHECKS <= 0.
TurnPlan plan_turn(const mapping::Map& m, const std::vector<int>& body_tiles, int head, const std::vector<int>& dirs,
                   int now, const std::set<int>& targets, const checks::Spec& spec, const policy::Policy& pol);
// Sends the plan and nothing else: 2+ steps one actions::moves (DEBUG "SPRINT" line), one step actions::move as it is
// (never step(): no why_not redirect, no trapped ladder), an empty plan sends nothing. A plan that was sent sets
// portalprobe::probe.next_dir = plan.next_dir. Returns the steps sent; `now` is only for the DEBUG line.
std::vector<int> sprint(unswbc::Controller& ct, const TurnPlan& plan, int now);

}  // namespace movement
