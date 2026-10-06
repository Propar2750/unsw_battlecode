// find_nearest_probable_pearl. Spec docs/specs/2026-10-04-probable-pearl.md Part B.
#include "probable.hpp"
#include "checks.hpp"
#include "config.hpp"
#include "hyperparameters.hpp"
#include "movement.hpp"
#include "pathfinding.hpp"
#include "pearls.hpp"
#include "policy.hpp"
#include <algorithm>
#include <cstdlib>
#include <limits>
#include <string>

namespace probable {

namespace {
const policy::Policy& POL = policy::NORMAL;   // normal dragons only (bound by reference: see policy.hpp)

// dict.get(idx, -1)
int get_or_m1(const PyDict<int, int>& d, int idx) { return d.contains(idx) ? d.get(idx) : -1; }

// Forget the target (and its blocked count).
void drop()
{
    target = -1;
    blocked = 0;
}

// Blacklist t through now + PROBABLE_BLACKLIST_ROUNDS and forget it.
void blacklist_target(unswbc::Controller& ct, int t, int now)
{
    blacklist.set(t, now + hp::PROBABLE_BLACKLIST_ROUNDS);
    if (config::DEBUG) ct.output_log("PROBABLE blacklist", t);
    drop();
}

// "x,y" of tile idx, for the DEBUG lines (as pearls' and explorer's).
std::string _xy(const mapping::Map& m, int idx)
{
    return std::to_string(idx % m.w) + "," + std::to_string(idx / m.w);
}
}  // namespace

bool in_view(const mapping::Map& m, int head, int i)
{
    const int w = m.w, h = m.h;
    const int dx0 = std::abs(py_mod(i, w) - py_mod(head, w));
    const int dy0 = std::abs(py_floordiv(i, w) - py_floordiv(head, w));
    return std::min(dx0, w - dx0) <= 3 && std::min(dy0, h - dy0) <= 3;
}

const char* excluded(int i, int now)
{
    if (get_or_m1(blacklist, i) >= now) return "black";
    if (get_or_m1(pearls::veto, i) >= now) return "veto";
    if (get_or_m1(pearls::claimed, i) >= now) return "claim";
    return "";
}

int rule(const mapping::Map& m, int head, int i, int now, int length)
{
    const std::size_t u = static_cast<std::size_t>(i);
    const int ns = m.next_spawn.at(u);
    if (ns > 0) {
        const int d = pathfinding::torus_dist(m, head, i);
        const int free = pathfinding::free_steps(length);
        const int eat = now - 1 - py_floordiv(-d, free);   // now - 1 + ceil(d / free)
        if (ns <= std::min(eat, now + hp::PROBABLE_SPAWN_HORIZON)) return SPAWN;
    }
    // A never-seen tile is in pearl_tiles only through symmetry's copied timer: it counts by that timer (rule i)
    // alone, never as stale (the mirror tells us when it spawns, not that a pearl is there now).
    const int seen = m.last_seen.at(u);
    if (seen >= 0 && now - seen >= hp::PROBABLE_STALE_ROUNDS) return STALE;
    return NO_RULE;
}

int pick(const mapping::Map& m, int head, int now, int length)
{
    if (head < 0) return -1;
    int best = -1, best_dist = std::numeric_limits<int>::max();
    for (int i : m.pearl_tiles) {   // ascending: a strict < keeps the lower index on a tie
        if (in_view(m, head, i) || *excluded(i, now) != '\0' || rule(m, head, i, now, length) == NO_RULE) continue;
        const int d = pathfinding::torus_dist(m, head, i);
        if (d < best_dist) {
            best = i;
            best_dist = d;
        }
    }
    return best;
}

bool act(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now)
{
    if (head < 0 || body_tiles.empty()) return false;
    const int length = static_cast<int>(body_tiles.size());
    if (target >= 0) {
        if (in_view(m, head, target)) {   // the near-pearl steps own it from here
            if (config::DEBUG) ct.output_log("PROBABLE drop", "view");
            drop();
            return false;
        }
        const char* why = excluded(target, now);
        if (*why != '\0') {
            if (config::DEBUG) ct.output_log("PROBABLE drop", why);
            drop();
        }
    }
    if (target < 0) {
        target = pick(m, head, now, length);
        blocked = 0;
        if (target < 0) return false;
        if (config::DEBUG)
            ct.output_log("PROBABLE target", target, rule(m, head, target, now, length) == SPAWN ? "i" : "ii",
                          pathfinding::torus_dist(m, head, target));
    }
    // no node cap (spec 2026-10-06-sprint-checks-41 §6.4): A* closes each tile once, so the old cap of w * h never
    // bit and TOO_COSTLY can't come back
    const auto [code, path] = pathfinding::astar(m, head, target, now, 0, -1);
    if (code == pathfinding::FOUND) {
        // S9 (spec §6.4): this turn's sprint must pass full(NORMAL) = E1 F1 R1; else it counts as blocked. {target}:
        // the pacing rule, as every other pearl sprint (rarely fires: a sprint only enters tiles seen this round, and
        // the target is out of view)
        const movement::TurnPlan plan =
            movement::plan_turn(m, body_tiles, head, path.value(), now, {target}, checks::full(POL), POL);
        if (!plan.steps.empty()) {
            blocked = 0;
            movement::sprint(ct, plan, now);
            return true;
        }
        const int t = target;
        blocked += 1;   // path found, no end passes: wait it out on fallback moves, as for a dragon cut-off
        if (config::DEBUG) {
            ct.output_log("RERANK probable", now, _xy(m, t), checks::fail_str(plan.failed));
            ct.output_log("PROBABLE blocked", t, blocked);
        }
        if (blocked >= hp::PROBABLE_BLOCKED_TURNS) blacklist_target(ct, t, now);
        return false;
    }
    if (code == pathfinding::UNREACHABLE) {
        const int t = target;
        if (std::get<0>(pathfinding::astar(m, head, t, now, 0, -1, true)) == pathfinding::UNREACHABLE) {
            if (config::DEBUG) ct.output_log("PROBABLE wall", t);
            blacklist_target(ct, t, now);
            return false;
        }
        blocked += 1;   // only dragons cut it off: wait it out on fallback moves
        if (config::DEBUG) ct.output_log("PROBABLE blocked", t, blocked);
        if (blocked >= hp::PROBABLE_BLOCKED_TURNS) blacklist_target(ct, t, now);
        return false;
    }
    return false;   // TOO_COSTLY: unreachable without a node cap
}

}  // namespace probable
