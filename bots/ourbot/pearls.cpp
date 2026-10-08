// Port of pearls.py. Spec docs/specs/cpp-port/pearls.md; #41 (the first-step room rule, re-ranking on this turn's
// sprint): spec 2026-10-06-sprint-checks-41 §6.2.
#include "pearls.hpp"
#include "checks.hpp"
#include "config.hpp"
#include "hyperparameters.hpp"
#include "pathfinding.hpp"
#include "safety.hpp"
#include <algorithm>
#include <cstdlib>
#include <map>
#include <set>
#include <string>
#include <utility>

namespace pearls {

namespace {
// dict.get(idx, -1)
int get_or_m1(const PyDict<int, int>& d, int idx) { return d.contains(idx) ? d.get(idx) : -1; }

// The first steps both searches' BFS leaves out: {n for d, n in enumerate(m.nbr[hb:hb + 4])} whose one step fails
// with_portal(no_room(pol)): enemy, friendly, the probe's avoid_dirs (every check runs). No room check here: room is
// per candidate (first_step), else the remembered search's veto could never fire. n can be -1 / -2.
std::set<int> first_step_avoid(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles,
                               const policy::Policy& pol)
{
    const int hb = head * 4;
    std::set<int> avoid;
    // enumerate(m.nbr[hb:hb + 4]): slice semantics, so only the in-range part is iterated (as routes::candidates)
    const int len = static_cast<int>(m.nbr.size());
    auto clamp = [len](int i) {
        if (i < 0) i += len;
        return i < 0 ? 0 : (i > len ? len : i);
    };
    const int lo = clamp(hb), hi = clamp(hb + 4);
    const checks::Spec first = checks::with_portal(checks::no_room(pol));   // P3: room is per candidate (spec §6.2)
    for (int k = lo; k < hi; ++k) {
        const int d = k - lo;
        const int n = m.nbr[static_cast<std::size_t>(k)];
        if (!checks::checks(m, first, body_tiles, head, d, now, pol).ok()) avoid.insert(n);
    }
    return avoid;
}

// The first-step room rule (spec 2026-10-06-sprint-checks-41 §6.2) on the body after the step d from head (grown on a
// pearl, #45). GO: take the candidate on. VETO: today's rule (fog_ok(pol).room) refuses its first step: veto it, as
// find_remembered_pearl always did. SKIP: only full room refuses it (the queen's fog with QUEEN_FOG_TILES+ tiles):
// skip it this turn, no veto for the step (find_nearest_pearl still applies its whole-path veto). A normal dragon is
// never SKIP (its full and fog_ok rooms are both R1).
enum class First { GO, VETO, SKIP };
First first_step(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int d, int now,
                 const policy::Policy& pol)
{
    const checks::Spec room_only{checks::Enemy::E0, checks::Friendly::F0, checks::full(pol).room, false};
    const checks::Result r = checks::checks(m, room_only, body_tiles, head, d, now, pol);
    if (r.ok()) return First::GO;
    if (!checks::room_ok(checks::fog_ok(pol).room, r.room_code, r.room_count)) return First::VETO;
    return First::SKIP;
}

// Spec 2026-10-08-friendly-shared-exit, DEBUG: "SHARED <producer> <round> <x,y> skip|take" in checks::log. skip: the
// flagged option today's order would have taken (idx) was passed over for an unflagged one; take: every acceptable
// option was flagged and today's answer (idx) was taken.
void shared_log(const char* producer, int now, const mapping::Map& m, int idx, bool take)
{
    if (config::DEBUG)
        checks::log.push_back(PyLogLine{std::string("SHARED ") + producer, now, m.xy_str(idx),
                                        std::string(take ? "take" : "skip")});
}
}  // namespace

PearlResult find_nearest_pearl(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles,
                               const policy::Policy& pol, movement::TurnPlan* turn)
{
    if (head < 0 || body_tiles.empty()) return std::nullopt;
    const std::set<int>& pearl_tiles = m.pearl_tiles;
    if (pearl_tiles.empty()) return std::nullopt;
    const checks::Spec full = checks::full(pol);                // the queen: E4 F0 R3; a normal dragon: E1 F1 R1
    const checks::Room veto_level = checks::fog_ok(pol).room;   // today's rule: the queen's R2, a normal dragon's R1
    const std::set<int> avoid = first_step_avoid(m, head, now, body_tiles, pol);
    // no danger: this turn's shared search; else a fresh one without those first steps
    const std::shared_ptr<pathfinding::Search> s =
        pathfinding::bfs(m, head, now, {}, 0, 0, nullptr, false, {}, &avoid, pol.cross_portals);
    std::vector<int> cands;
    const int base = now - 1;
    auto is_candidate = [&](int idx, int t) {
        if (pearl_tiles.count(idx) && m.probable_pearl(idx, base + t) && get_or_m1(claimed, idx) < now)
            cands.push_back(idx);
        return false;
    };
    s->run(is_candidate, hp::PEARL_RADIUS);
    struct Unknown {
        int idx;
        std::vector<int> path;   // tiles
        std::vector<int> dirs;
        movement::TurnPlan plan;
    };
    std::optional<Unknown> unknown;   // a normal dragon's fog fallback
    // spec 2026-10-08-friendly-shared-exit: the first ROOM pass whose plan ends in a shared last exit (today's answer),
    // held while the search looks on for an unflagged ROOM pass or the fog candidate. While it is held, no veto fires
    // (vetoes fire exactly for the candidates before today's answer).
    struct Held {
        int idx;
        std::vector<int> dirs;
        movement::TurnPlan plan;
    };
    std::optional<Held> held;
    std::map<int, First> rule;        // first direction -> the first-step room rule (one room search each)
    const int until = now + hp::PEARL_VETO_ROUNDS;
    for (int idx : cands) {
        const int d = s->first.get(idx);
        if (!rule.count(d)) rule[d] = first_step(m, body_tiles, head, d, now, pol);
        if (rule[d] == First::VETO) {   // P3: refused, as the remembered search refuses
            if (!held) veto.set(idx, until);
            continue;
        }
        const std::vector<int> path = s->path_tiles(idx).value();
        // P4: the whole path's end state, raw (#45: every pearl on the path grows the body, not only the target)
        const auto [code, count] =
            safety::_safety(m, safety::body_after(m, body_tiles, path, now), {}, now, false, full.room, pol);
        if (rule[d] == First::SKIP) {   // the queen's 25+ fog first step: never taken this turn, but her whole path
            if (!checks::room_ok(veto_level, code, count)) {   // still vetoes as before (spec §2)
                if (!held) veto.set(idx, until);
            } else if (config::DEBUG) {   // R3 alone refused it: RERANK pearl <now> <x,y> r3 (spec §11)
                checks::log.push_back(PyLogLine{std::string("RERANK pearl"), now, m.xy_str(idx), std::string("r3")});
            }
            continue;
        }
        if (code == safety::ROOM) {
            // S2 / S7: this turn's sprint must pass full(pol) where it ends
            const std::vector<int> dirs = s->path(idx).value();
            movement::TurnPlan plan = movement::plan_turn(m, body_tiles, head, dirs, now, {idx}, full, pol);
            if (!plan.steps.empty()) {
                // spec 2026-10-08-friendly-shared-exit: the first ROOM pass that is not flagged; a flagged one is held
                if (movement::plan_shared_exit(m, body_tiles, head, plan, now, pol)) {
                    if (!held) held = Held{idx, dirs, std::move(plan)};
                    continue;
                }
                if (held) shared_log("pearl", now, m, held->idx, false);
                if (turn) *turn = std::move(plan);
                return std::make_tuple(idx, s->dist.get(idx), dirs);
            }
            if (config::DEBUG)   // RERANK pearl <now> <x,y> <failed checks> (spec §11)
                checks::log.push_back(PyLogLine{std::string("RERANK pearl"), now, m.xy_str(idx),
                                                checks::fail_str(plan.failed)});
            continue;   // skipped this turn: no veto (spec §6.2)
        }
        if (!checks::room_ok(full.room, code, count)) {   // DEAD_END (both), or the queen's fog
            if (!checks::room_ok(veto_level, code, count)) {   // today's rule refuses: veto
                if (!held) veto.set(idx, until);
            } else if (config::DEBUG) {   // the queen's big fog, R3 alone refuses it: RERANK pearl <now> <x,y> r3 (§11)
                checks::log.push_back(PyLogLine{std::string("RERANK pearl"), now, m.xy_str(idx), std::string("r3")});
            }
            continue;                                                              // the queen's big fog: skip
        }
        // a normal dragon's fog: the fallback is the first such candidate whose turn plan passes (spec §0 ⚑10)
        if (!unknown.has_value()) {
            std::vector<int> dirs = s->path(idx).value();
            movement::TurnPlan plan = movement::plan_turn(m, body_tiles, head, dirs, now, {idx}, full, pol);
            if (!plan.steps.empty())
                unknown = Unknown{idx, path, std::move(dirs), std::move(plan)};
            else if (config::DEBUG)
                checks::log.push_back(PyLogLine{std::string("RERANK pearl"), now, m.xy_str(idx),
                                                checks::fail_str(plan.failed)});
        }
    }
    bool fog = false;   // the fog candidate is taken: its first step is ROOM (unchanged rule)
    if (unknown.has_value()) {
        const std::vector<int>& path = unknown->path;
        const std::vector<int> first(path.begin(), path.begin() + std::min<std::size_t>(1, path.size()));   // path[:1]
        fog = safety::safe_check(m, safety::body_after(m, body_tiles, first, now), {}, now, false, full.room, pol)
              == safety::ROOM;
    }
    // spec 2026-10-08-friendly-shared-exit: no unflagged ROOM pass. The fog candidate if it is taken and not flagged
    // (it beats a flagged ROOM pass); else the held flagged ROOM pass (today's answer); else the fog candidate as today.
    const bool fog_flag = fog && movement::plan_shared_exit(m, body_tiles, head, unknown->plan, now, pol);
    if (fog && !fog_flag) {
        if (held) shared_log("pearl", now, m, held->idx, false);
    } else if (held) {
        shared_log("pearl", now, m, held->idx, true);
        if (turn) *turn = std::move(held->plan);
        return std::make_tuple(held->idx, s->dist.get(held->idx), held->dirs);
    } else if (fog) {
        shared_log("pearl", now, m, unknown->idx, true);
    }
    if (fog) {
        if (turn) *turn = std::move(unknown->plan);
        return std::make_tuple(unknown->idx, s->dist.get(unknown->idx), unknown->dirs);
    }
    return std::nullopt;
}

PearlResult find_remembered_pearl(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles,
                                  const policy::Policy& pol, movement::TurnPlan* turn)
{
    if (head < 0 || body_tiles.empty()) return std::nullopt;
    const std::vector<int>& pearl = m.pearl;
    const std::vector<int>& last_seen = m.last_seen;
    const int near = hp::PEARL_RADIUS;
    const int budget = hp::MEMORY_PEARL_BUDGET - now;
    const int free = pathfinding::free_steps(static_cast<int>(body_tiles.size()));
    if (!_remembered_in_reach(m, head, now, free)) return std::nullopt;   // no BFS (spec cpu-cuts D1)
    const std::set<int> avoid = first_step_avoid(m, head, now, body_tiles, pol);
    const std::shared_ptr<pathfinding::Search> s =
        pathfinding::bfs(m, head, now, {}, 0, 0, nullptr, false, {}, &avoid, pol.cross_portals);
    std::vector<int> cands;
    auto is_candidate = [&](int idx, int t) {
        if (pearl.at(static_cast<std::size_t>(idx)) && t > near
            && -py_floordiv(-t, free) - last_seen.at(static_cast<std::size_t>(idx)) <= budget   // ceil(t / free) turns
            && get_or_m1(veto, idx) < now && get_or_m1(claimed, idx) < now)
            cands.push_back(idx);
        return false;
    };
    s->run(is_candidate, hp::MEMORY_PEARL_RADIUS);
    const checks::Spec full = checks::full(pol);   // the queen: E4 F0 R3; a normal dragon: E1 F1 R1
    std::map<int, First> rule;                     // first direction -> the first-step room rule (one room search each)
    const int until = now + hp::PEARL_VETO_ROUNDS;
    // spec 2026-10-08-friendly-shared-exit: the first pass whose plan ends in a shared last exit (today's answer), held
    // while the search looks on for an unflagged pass; no veto fires while it is held
    std::optional<std::tuple<int, std::vector<int>, movement::TurnPlan>> held;
    for (int idx : cands) {
        const int d = s->first.get(idx);
        if (!rule.count(d)) rule[d] = first_step(m, body_tiles, head, d, now, pol);
        if (rule[d] == First::VETO) {   // P5
            if (!held) veto.set(idx, until);   // refused: don't circle back for it next turn
            continue;
        }
        if (rule[d] == First::SKIP) {   // the queen's 25+ fog first step: R3 alone refuses it, no veto (spec §6.2)
            if (config::DEBUG)   // RERANK remembered <now> <x,y> r3 (spec §11)
                checks::log.push_back(PyLogLine{std::string("RERANK remembered"), now, m.xy_str(idx),
                                                std::string("r3")});
            continue;
        }
        // S2 / S7: this turn's sprint must pass full(pol) where it ends
        const std::vector<int> dirs = s->path(idx).value();
        movement::TurnPlan plan = movement::plan_turn(m, body_tiles, head, dirs, now, {idx}, full, pol);
        if (plan.steps.empty()) {
            if (config::DEBUG)   // RERANK remembered <now> <x,y> <failed checks> (spec §11)
                checks::log.push_back(PyLogLine{std::string("RERANK remembered"), now, m.xy_str(idx),
                                                checks::fail_str(plan.failed)});
            continue;   // skipped this turn: no veto (spec §6.2)
        }
        if (movement::plan_shared_exit(m, body_tiles, head, plan, now, pol)) {
            if (!held) held.emplace(idx, dirs, std::move(plan));
            continue;
        }
        if (held) shared_log("remembered", now, m, std::get<0>(*held), false);
        if (turn) *turn = std::move(plan);
        return std::make_tuple(idx, s->dist.get(idx), dirs);
    }
    if (held) {   // every pass is flagged: today's answer
        auto& [idx, dirs, plan] = *held;
        shared_log("remembered", now, m, idx, true);
        if (turn) *turn = std::move(plan);
        return std::make_tuple(idx, s->dist.get(idx), dirs);
    }
    return std::nullopt;
}

bool _remembered_in_reach(const mapping::Map& m, int head, int now, int free)
{
    const std::vector<int>& pearl = m.pearl;
    const std::vector<int>& last_seen = m.last_seen;
    const int lo = -py_floordiv(-(hp::PEARL_RADIUS + 1), free) + now - hp::MEMORY_PEARL_BUDGET;
    const int R = hp::MEMORY_PEARL_RADIUS;
    const int w = m.w, h = m.h;
    const int hy = py_floordiv(head, w), hx = py_mod(head, w);
    bool far = false;
    for (int i : m.pearl_tiles) {
        if (pearl.at(static_cast<std::size_t>(i)) && last_seen.at(static_cast<std::size_t>(i)) >= lo
            && get_or_m1(veto, i) < now && get_or_m1(claimed, i) < now) {
            const int iy = py_floordiv(i, w), ix = py_mod(i, w);
            const int dx = std::abs(ix - hx);
            const int dy = std::abs(iy - hy);
            if (std::min(dx, w - dx) + std::min(dy, h - dy) <= R) return true;
            far = true;
        }
    }
    if (!far) return false;
    for (const auto& kv : m._portals) {
        const std::vector<int>& ends = kv.second;
        if (ends.size() == 2) {
            for (int c : ends) {
                if (pathfinding::torus_dist(m, head, c >> 2) < R || pathfinding::torus_dist(m, head, m.geo(c)) < R)
                    return true;
            }
        }
    }
    return false;
}

}  // namespace pearls
