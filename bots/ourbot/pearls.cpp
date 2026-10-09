// Port of pearls.py. Spec docs/specs/cpp-port/pearls.md; #41 (the first-step room rule, re-ranking on this turn's
// sprint): spec 2026-10-06-sprint-checks-41 §6.2; ally_closer: spec 2026-10-08-ally-closer-pearl §1-§2;
// ally_rejected: spec 2026-10-09-ally-rejected-memory; a normal dragon's nearest pearl judged by ENOPTL alone: spec
// 2026-10-09-pearl-enoptl §Part 2.
#include "pearls.hpp"
#include "checks.hpp"
#include "config.hpp"
#include "enoptl.hpp"
#include "hyperparameters.hpp"
#include "pathfinding.hpp"
#include "pyfmt.hpp"
#include "safety.hpp"
#include <algorithm>
#include <cstddef>
#include <cstdlib>
#include <map>
#include <memory>
#include <optional>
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
// skip it this turn, no veto for the step (the queen's find_nearest_pearl still applies its whole-path veto). Used by
// the queen's nearest search and by find_remembered_pearl (not by a normal dragon's nearest search, spec
// 2026-10-09-pearl-enoptl). A normal dragon is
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
// ally_closer's per-turn cache (spec 2026-10-08-ally-closer-pearl §1 + amendment): (head, portals) -> its plain
// search, ally heads and ours alike, for the Map and round in _ally_m / _ally_now.
const mapping::Map* _ally_m = nullptr;
std::optional<int> _ally_now;
std::map<std::pair<int, bool>, std::shared_ptr<pathfinding::Search>> _ally_searches;

// The plain walking distance from start to pearl (no avoid set, no virtual body, radius PEARL_RADIUS), -1 if it is
// not reached within PEARL_RADIUS. One search per (start, portals) per turn.
int plain_dist(const mapping::Map& m, int start, int pearl, int now, bool portals)
{
    std::shared_ptr<pathfinding::Search>& s = _ally_searches[std::make_pair(start, portals)];
    if (!s) s = pathfinding::bfs(m, start, now, {}, hp::PEARL_RADIUS, 0, nullptr, false, {}, nullptr, portals);
    if (!s->dist.contains(pearl)) return -1;
    const int d = s->dist.get(pearl);
    return d > hp::PEARL_RADIUS ? -1 : d;   // the shared search may have run further for another caller
}
}  // namespace

void clear_ally_cache()
{
    _ally_searches.clear();
    _ally_m = nullptr;
    _ally_now = std::nullopt;
}

bool ally_closer(const mapping::Map& m, int head, int pearl, int now, bool portals)
{
    if (m.ally_heads.empty() || head < 0) return false;   // no ally in view: no search
    if (_ally_m != &m || _ally_now != now) {
        clear_ally_cache();
        _ally_m = &m;
        _ally_now = now;
    }
    const int ours = plain_dist(m, head, pearl, now, portals);
    if (ours < 0) return false;   // our plain walk doesn't reach it within PEARL_RADIUS: we keep it
    for (const int a : m.ally_heads) {   // a map under 7 wide can list a head twice: one search each
        const int d = plain_dist(m, a, pearl, now, portals);
        if (d < 0) continue;
        if (d < ours) return true;
        if (d == ours && (m.occ[static_cast<std::size_t>(a)] >> 5) < m.my_id) return true;   // tie: lower id
    }
    return false;
}

bool rejected_for_ally(const mapping::Map& m, int idx)
{
    // contains, not get_or_m1: -1 >= -1 would list every never-seen tile
    return ally_rejected.contains(idx) && ally_rejected.get(idx) >= m.last_seen.at(static_cast<std::size_t>(idx));
}

std::pair<double, double> _enoptl_values(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                                         const std::vector<int>& path, const std::vector<int>& dirs, std::size_t k,
                                         int now, const policy::Policy& pol)
{
    // step 4: the whole path's end body, every probable pearl on it eaten (#45)
    const double end_v =
        enoptl::value(m, safety::body_after(m, body_tiles, path, now), enoptl::crosses_portal(m, head, dirs), now, pol);
    if (k >= path.size()) return {end_v, end_v};   // step 5: reached this turn, one state
    const std::vector<int> stop(path.begin(), path.begin() + static_cast<std::ptrdiff_t>(k));        // path[:k]
    const std::vector<int> stop_dirs(dirs.begin(), dirs.begin() + static_cast<std::ptrdiff_t>(k));   // dirs[:k]
    const double now_v = enoptl::value(m, safety::body_after(m, body_tiles, stop, now),
                                       enoptl::crosses_portal(m, head, stop_dirs), now, pol);
    return {now_v, end_v};
}

namespace {
// The candidates find_nearest_pearl judges, nearest first, and the search that found them.
struct Nearest {
    std::shared_ptr<pathfinding::Search> s;
    std::vector<int> cands;
};

// Today's candidate search (both branches): the first steps first_step_avoid leaves out, then the shared BFS (a fresh
// one if any first step is left out) within PEARL_RADIUS; a candidate is a pearl tile, probable when reached, not
// claimed by another dragon this round.
Nearest nearest_candidates(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles,
                           const policy::Policy& pol)
{
    const std::set<int>& pearl_tiles = m.pearl_tiles;
    const std::set<int> avoid = first_step_avoid(m, head, now, body_tiles, pol);
    // no danger: this turn's shared search; else a fresh one without those first steps
    Nearest out{pathfinding::bfs(m, head, now, {}, 0, 0, nullptr, false, {}, &avoid, pol.cross_portals), {}};
    const int base = now - 1;
    auto is_candidate = [&](int idx, int t) {
        if (pearl_tiles.count(idx) && m.probable_pearl(idx, base + t) && get_or_m1(claimed, idx) < now)
            out.cands.push_back(idx);
        return false;
    };
    out.s->run(is_candidate, hp::PEARL_RADIUS);
    return out;
}

// An ally is closer: skipped as if claimed, no veto, no plan (spec 2026-10-08-ally-closer-pearl §2); remembered for
// the out-of-view searches (spec 2026-10-09-ally-rejected-memory §2).
bool skip_for_ally(const mapping::Map& m, int head, int idx, int now, const policy::Policy& pol)
{
    if (!ally_closer(m, head, idx, now, pol.cross_portals)) return false;
    ally_rejected.set(idx, now);
    return true;
}

// A normal dragon (spec 2026-10-09-pearl-enoptl §Part 2): ENOPTL is the whole check, steps 1-7.
PearlResult nearest_by_enoptl(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles,
                              const policy::Policy& pol, const Nearest& near, movement::TurnPlan* turn)
{
    const pathfinding::Search& s = *near.s;
    const int until = now + hp::PEARL_VETO_ROUNDS;
    for (int idx : near.cands) {
        if (skip_for_ally(m, head, idx, now, pol)) continue;                       // step 1
        const std::vector<int> dirs = s.path(idx).value();
        // step 3: stage A only (checks::none(): every end passes but for pacing)
        movement::TurnPlan plan = movement::plan_turn(m, body_tiles, head, dirs, now, {idx}, checks::none(), pol);
        if (plan.steps.empty()) continue;                                          // no legal first step: no veto
        const std::vector<int> path = s.path_tiles(idx).value();
        const auto [now_v, end_v] = _enoptl_values(m, body_tiles, head, path, dirs, plan.steps.size(), now, pol);
        const bool take = std::max(now_v, end_v) < hp::PEARL_ENOPTL_MAX;          // step 6
        const bool refuse_end = !take && end_v >= hp::PEARL_ENOPTL_MAX;           // step 7
        if (config::DEBUG)   // PEARL enoptl <now> <x,y> now=<v> end=<v> <take|skip|veto>
            checks::log.push_back(PyLogLine{std::string("PEARL enoptl"), now, m.xy_str(idx),
                                            "now=" + py_fixed3(now_v), "end=" + py_fixed3(end_v),
                                            std::string(take ? "take" : refuse_end ? "veto" : "skip")});
        if (take) {
            if (turn) *turn = std::move(plan);
            return std::make_tuple(idx, s.dist.get(idx), dirs);
        }
        if (refuse_end) veto.set(idx, until);                                      // only now_v failed: no veto
    }
    return std::nullopt;
}

// The queen: today's rules (spec 2026-10-06-sprint-checks-41 §6.2), unchanged by spec 2026-10-09-pearl-enoptl.
PearlResult nearest_queen(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles,
                          const policy::Policy& pol, const Nearest& near, movement::TurnPlan* turn)
{
    const pathfinding::Search& s = *near.s;
    const checks::Spec full = checks::full(pol);                // the queen: E4 F0 R3
    const checks::Room veto_level = checks::fog_ok(pol).room;   // today's rule: the queen's R2
    std::map<int, First> rule;        // first direction -> the first-step room rule (one room search each)
    const int until = now + hp::PEARL_VETO_ROUNDS;
    for (int idx : near.cands) {
        if (skip_for_ally(m, head, idx, now, pol)) continue;
        const int d = s.first.get(idx);
        if (!rule.count(d)) rule[d] = first_step(m, body_tiles, head, d, now, pol);
        if (rule[d] == First::VETO) {   // P3: refused, as the remembered search refuses
            veto.set(idx, until);
            continue;
        }
        const std::vector<int> path = s.path_tiles(idx).value();
        // P4: the whole path's end state, raw (#45: every pearl on the path grows the body, not only the target)
        const auto [code, count] =
            safety::_safety(m, safety::body_after(m, body_tiles, path, now), {}, now, false, full.room, pol);
        if (rule[d] == First::SKIP) {   // the queen's 25+ fog first step: never taken this turn, but her whole path
            if (!checks::room_ok(veto_level, code, count)) veto.set(idx, until);   // still vetoes as before (spec §2)
            else if (config::DEBUG)   // R3 alone refused it: RERANK pearl <now> <x,y> r3 (spec §11)
                checks::log.push_back(PyLogLine{std::string("RERANK pearl"), now, m.xy_str(idx), std::string("r3")});
            continue;
        }
        if (code == safety::ROOM) {
            // S2 / S7: this turn's sprint must pass full(pol) where it ends
            const std::vector<int> dirs = s.path(idx).value();
            movement::TurnPlan plan = movement::plan_turn(m, body_tiles, head, dirs, now, {idx}, full, pol);
            if (!plan.steps.empty()) {
                if (turn) *turn = std::move(plan);
                return std::make_tuple(idx, s.dist.get(idx), dirs);
            }
            if (config::DEBUG)   // RERANK pearl <now> <x,y> <failed checks> (spec §11)
                checks::log.push_back(PyLogLine{std::string("RERANK pearl"), now, m.xy_str(idx),
                                                checks::fail_str(plan.failed)});
            continue;   // skipped this turn: no veto (spec §6.2)
        }
        // not ROOM: R3 refuses every other code (so the old fog fallback, a normal dragon's, never applied to her)
        if (!checks::room_ok(veto_level, code, count)) veto.set(idx, until);   // today's rule refuses: veto
        else if (config::DEBUG)   // the queen's big fog, R3 alone refuses it: RERANK pearl <now> <x,y> r3 (§11)
            checks::log.push_back(PyLogLine{std::string("RERANK pearl"), now, m.xy_str(idx), std::string("r3")});
    }
    return std::nullopt;
}
}  // namespace

PearlResult find_nearest_pearl(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles,
                               const policy::Policy& pol, movement::TurnPlan* turn)
{
    if (head < 0 || body_tiles.empty()) return std::nullopt;
    if (m.pearl_tiles.empty()) return std::nullopt;
    const Nearest near = nearest_candidates(m, head, now, body_tiles, pol);
    if (&pol == &policy::QUEEN) return nearest_queen(m, head, now, body_tiles, pol, near, turn);
    return nearest_by_enoptl(m, head, now, body_tiles, pol, near, turn);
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
            && get_or_m1(veto, idx) < now && get_or_m1(claimed, idx) < now
            && !rejected_for_ally(m, idx))   // spec 2026-10-09-ally-rejected-memory §3
            cands.push_back(idx);
        return false;
    };
    s->run(is_candidate, hp::MEMORY_PEARL_RADIUS);
    const checks::Spec full = checks::full(pol);   // the queen: E4 F0 R3; a normal dragon: E1 F1 R1
    std::map<int, First> rule;                     // first direction -> the first-step room rule (one room search each)
    const int until = now + hp::PEARL_VETO_ROUNDS;
    for (int idx : cands) {
        const int d = s->first.get(idx);
        if (!rule.count(d)) rule[d] = first_step(m, body_tiles, head, d, now, pol);
        if (rule[d] == First::VETO) {   // P5
            veto.set(idx, until);       // refused: don't circle back for it next turn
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
            && get_or_m1(veto, i) < now && get_or_m1(claimed, i) < now
            && !rejected_for_ally(m, i)) {   // as the search (spec 2026-10-09-ally-rejected-memory §3)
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
