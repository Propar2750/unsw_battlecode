// Port of movement.py. Spec docs/specs/cpp-port/movement.md.
#include "movement.hpp"
#include "actions.hpp"
#include "checks.hpp"
#include "config.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "pathfinding.hpp"
#include "portalprobe.hpp"
#include "pyfmt.hpp"
#include "pyutil.hpp"
#include "safety.hpp"
#include <algorithm>
#include <stdexcept>

namespace movement {

// movement.py:46-82. slot can be negative only for a negative head or d (no caller does): py_at wraps it
// as Python's list index does.
std::string why_not(const mapping::Map& m, int head, int d, int now, const policy::Policy& pol)
{
    const std::set<int>& walls = portalprobe::probe.wall_dirs;
    if (!walls.empty() && walls.count(d))
        return "portal";                    // the portal probe says: a dragon's head or body is on the exit
    const int slot = head * 4 + d;
    if (slot == m.self_wall)
        return "self";                      // our unseen neck is behind this unlinked portal (selfbody step 4b)
    const int nxt = py_at(m.nbr, slot);
    if (nxt == -1)
        return "kelp";
    if (!pol.cross_portals && py_at(m.edge, slot) == 3)
        return "portal";
    if (nxt == -2)
        return pol.cross_unknown_portals ? "" : "portal";
    if (m.is_self(nxt))
        return "self";
    const std::size_t i = static_cast<std::size_t>(nxt);
    if (m.occ[i] && now - m.last_seen[i] <= 0)     // can_enter's dragon rule (max_age 0)
        return "dragon";
    if (m.reserved.count(nxt))
        return "queen";
    return "";
}

// movement.py:85-87
bool can_move(const mapping::Map& m, int head, int d, int now, const policy::Policy& pol)
{
    return why_not(m, head, d, now, pol).empty();
}

// movement.py:90-98. Order: d, right, left, reverse.
int first_safe(const mapping::Map& m, int head, int d, int now, const policy::Policy& pol)
{
    for (int alt : {d, (d + 1) & 3, (d + 3) & 3, (d + 2) & 3})
        if (can_move(m, head, alt, now, pol))
            return alt;
    return -1;
}

// movement.py:101-117. N, E, S, W; the first adjacent enemy head seen this round.
int last_resort(const mapping::Map& m, int head, int now, const policy::Policy& pol)
{
    if (head < 0 || !pol.may_trade)
        return -1;
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& occ = m.occ;
    for (int d = 0; d < 4; ++d) {
        const int nxt = nbr[static_cast<std::size_t>(head * 4 + d)];
        if (nxt >= 0 && (occ[static_cast<std::size_t>(nxt)] & 4) != 0 && m.is_enemy(nxt, now, 0))   // bit 2: is_head
            return d;
    }
    return -1;
}

// movement.py:120-152. Linked exits first (returned at once), else the first unknown exit, N, E, S, W.
int portal_step(const mapping::Map& m, int head, int now)
{
    if (head < 0)
        return -1;
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& edge = m.edge;
    const int base = head * 4;
    int unknown = -1;
    for (int d = 0; d < 4; ++d) {
        const std::size_t s = static_cast<std::size_t>(base + d);
        if (edge[s] != 3)
            continue;
        const int n = nbr[s];
        if (n >= 0) {
            if (pathfinding::can_enter(m, n, 1, now))
                return d;
        } else if (n == -2 && unknown < 0 && static_cast<int>(s) != m.self_wall) {
            unknown = d;
        }
    }
    return unknown;
}

// movement.py:155-187
std::string trapped(unswbc::Controller& ct, const mapping::Map& m, int head, int now, const policy::Policy& pol)
{
    return std::get<0>(_trapped(ct, m, head, now, pol));
}

// #34 §3. Asked only of a dragon with no legal step (_trapped's callers), so every why_not is non-empty there.
// Spec 2026-10-05-queen-escape-split.md §A: of her own body only the neck (self_index 1, or the self_wall slot:
// the neck behind an unlinked portal) never moves; any other segment frees as she splits, so not certain.
bool certain_death(const mapping::Map& m, int head, int now, const policy::Policy& pol)
{
    if (head < 0)
        return false;
    for (int d = 0; d < 4; ++d) {
        const std::string reason = why_not(m, head, d, now, pol);
        if (reason.empty() || reason == "dragon")
            return false;
        if (reason == "self" && head * 4 + d != m.self_wall) {
            const int nxt = py_at(m.nbr, head * 4 + d);   // why_not's "self" here: m.is_self(nxt), so nxt >= 0
            if (nxt < 0 || m.self_index(nxt) != 1)
                return false;
        }
    }
    return true;
}

// Spec 2026-10-05-queen-early-distress.md. Q2 A: every dragon seen this round blocks (a later change may open a
// side whose friendly body is likely to move).
bool boxed_after(const mapping::Map& m, const std::vector<int>& post_body, int now)
{
    if (post_body.empty())
        return false;
    const int head = post_body.back();
    if (head < 0)
        return false;
    for (int d = 0; d < 4; ++d) {
        const int slot = head * 4 + d;
        const int nxt = py_at(m.nbr, slot);
        if (nxt < 0 || py_at(m.edge, slot) == 3)
            continue;                                 // kelp/wall, unknown exit, a portal she won't cross
        if (std::find(post_body.begin(), post_body.end(), nxt) != post_body.end())
            continue;                                 // her body after the move, tail included
        const std::size_t u = static_cast<std::size_t>(nxt);
        if (m.occ[u] != 0 && m.last_seen[u] == now)
            continue;                                 // a dragon seen this round
        return false;                                 // an open side
    }
    return true;
}

// Spec 2026-10-05-queen-escape-split.md §B. A split child takes her last k segments reversed: its head is old
// segment L-1, its tail old segment L-k, and its first step frees only that tail tile. So a side blocked by own
// segment i opens next round if the child is k = L - i long and can step. One child for every candidate, so the
// strict check is asked once.
int escape_split(const mapping::Map& m, int head, int now, int length)
{
    if (head < 0 || length < 4)
        return 0;
    int best = -1;                                    // the largest candidate i: she keeps the most
    for (int d = 0; d < 4; ++d) {
        const int slot = head * 4 + d;
        if (slot == m.self_wall || why_not(m, head, d, now, policy::QUEEN) != "self")
            continue;                                 // the self_wall slot has no tile: never a candidate
        const int nxt = py_at(m.nbr, slot);
        if (nxt < 0 || !m.is_self(nxt))
            continue;
        const int i = m.self_index(nxt);
        if (2 <= i && i <= length - 2 && i > best)    // she keeps i >= 2, the child L - i >= 2 (MIN_SIZE)
            best = i;
    }
    if (best < 0)
        return 0;
    int child = -1;                                   // the child's head: the tile of her old segment L-1
    for (int t = 0; t < m.n; ++t)
        if (m.is_self(t) && m.self_index(t) == length - 1) {
            child = t;
            break;
        }
    if (child < 0)
        return 0;                                     // tail tile unknown: not sure the child can step
    bool free_step = false;
    for (int d = 0; d < 4; ++d) {
        const int n = py_at(m.nbr, child * 4 + d);
        if (n < 0 || m.is_self(n))                    // kelp, unknown exit, or her body (the child's neck too)
            continue;
        const std::size_t u = static_cast<std::size_t>(n);
        if (m.occ[u] && now - m.last_seen[u] <= 0)    // a dragon seen this round (why_not's rule)
            continue;
        if (m.pearl[u] != 0)
            return 0;                                 // eating keeps the child's tail (segment i) in place
        free_step = true;
    }
    return free_step ? length - best : 0;
}

// #34 §3: a queen boxed in for sure splits off all she can (the child L - 2 survives her); a box a dragon may
// open buys turns with the 2-split. Spec 2026-10-05-queen-escape-split.md §B: before both, the escape split that
// frees a side held by her own segment. Normal dragons: all but 2, as before.
int trapped_split(const unswbc::Controller& ct, const mapping::Map& m, int head, int now, const policy::Policy& pol)
{
    if (&pol != &policy::QUEEN)
        return ct.get_length() - 2;
    const int k = escape_split(m, head, now, ct.get_length());
    if (k > 0)
        return k;
    return certain_death(m, head, now, pol) ? ct.get_length() - unswbc::Constants::MIN_SIZE
                                            : hp::QUEEN_FALLBACK_SPLIT;
}

// movement.py:190-211. Split (queen: then distress), else (queen) a portal step, else a trade, else nothing.
std::tuple<std::string, int> _trapped(unswbc::Controller& ct, const mapping::Map& m, int head, int now,
                                      const policy::Policy& pol)
{
    const bool queen = &pol == &policy::QUEEN;
    const int k = trapped_split(ct, m, head, now, pol);
    if (actions::may_split(ct, k, queen)) {   // only the queen may take the last slot (2026-10-04-queen-slot.md)
        actions::split(ct, k);
        if (queen)
            intel::board.call_distress(ct, m, head, now);
        return {"split", -1};
    }
    if (queen) {
        const int d = portal_step(m, head, now);
        if (d >= 0) {
            if (config::DEBUG)
                ct.output_log("QUEEN portal", now, d);
            actions::move(ct, py_at(DIRS, d));
            return {"portal", d};
        }
    }
    const int d = last_resort(m, head, now, pol);
    if (d >= 0) {
        actions::move(ct, py_at(DIRS, d));
        return {"trapped", d};
    }
    return {"none", -1};
}

// movement.py:214-239
int step(unswbc::Controller& ct, const mapping::Map& m, int head, int d, int now, const policy::Policy& pol)
{
    const std::string reason = why_not(m, head, d, now, pol);
    if (!reason.empty()) {
        if (config::DEBUG)
            ct.output_log("MOVE bad", now, "dir", d, reason, pol.name);
        int alt = first_safe(m, head, d, now, pol);
        if (alt < 0) {
            std::string what;
            std::tie(what, alt) = _trapped(ct, m, head, now, pol);
            if (config::DEBUG)
                ct.output_log("MOVE trapped", now, what, alt);
            return alt;
        }
        d = alt;
    }
    actions::move(ct, py_at(DIRS, d));
    return d;
}

// movement.py:242-343. Each step builds a new body list (body + [nxt], minus the tail unless a pearl is on
// nxt), so the entries of bodies never alias.
std::vector<int> sprint_steps(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                              const std::vector<int>& dirs, int now, const std::set<int>& targets, bool room_check,
                              const policy::Policy& pol, const std::vector<int>& ignore_heads, bool friendly)
{
    if (head < 0 || dirs.empty() || body_tiles.empty())
        return {};
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& edge = m.edge;
    const std::vector<int>& occ = m.occ;
    const std::vector<int>& last_seen = m.last_seen;
    const std::vector<int>& pearl = m.pearl;
    const std::set<int>& reserved = m.reserved;
    const int w = m.w, h = m.h, r = pol.sprint_radius;
    const bool bubble = r < unswbc::Constants::VISION_RADIUS;
    const bool no_portals = !pol.cross_portals;
    if (w == 0)
        throw std::domain_error("divmod(head, 0)");   // Python's ZeroDivisionError
    const int hy = head / w, hx = head % w;           // divmod: head >= 0, w > 0
    const int cap = std::min(static_cast<int>(dirs.size()), pathfinding::free_steps(static_cast<int>(body_tiles.size())));
    std::vector<int> body = body_tiles;
    std::vector<std::vector<int>> bodies;             // bodies[i]: our body after step i + 1
    int cur = head;
    for (int i = 0; i < cap; ++i) {
        const int d = dirs[static_cast<std::size_t>(i)];
        const int slot = cur * 4 + d;
        const int nxt = py_at(nbr, slot);
        if (no_portals && py_at(edge, slot) == 3)
            break;                                    // the queen never crosses a portal, linked or not
        if (nxt == -2 && i == 0) {
            // unknown landing: a 1-step sprint, nothing to check after it; never for the queen
            if (pol.cross_unknown_portals && !portalprobe::probe.wall_dirs.count(d) && slot != m.self_wall)
                return {d};
            return {};
        }
        if (nxt < 0 || (i != 0 && py_at(edge, slot) == 0) || last_seen[static_cast<std::size_t>(nxt)] != now
            || std::find(body.begin(), body.end(), nxt) != body.end() || occ[static_cast<std::size_t>(nxt)]
            || reserved.count(nxt))                   // in view, so occ is this round's; the queen's ring
            break;
        if (bubble) {                                 // wrapped Chebyshev <= r from the start head
            const int ny = nxt / w, nx = nxt % w;
            const int dx = py_mod(nx - hx, w), dy = py_mod(ny - hy, h);
            if ((dx > r && w - dx > r) || (dy > r && h - dy > r))
                break;
        }
        std::vector<int> next = body;                 // body = body + [nxt]: a new list
        next.push_back(nxt);
        if (!pearl[static_cast<std::size_t>(nxt)])
            next.erase(next.begin());
        body = std::move(next);
        bodies.push_back(body);
        cur = nxt;
    }
    return _shorter(m, body_tiles, bodies, static_cast<int>(bodies.size()), dirs, now, targets, room_check, pol,
                    ignore_heads, friendly);
}

// movement.py:346-357. ks: top down to max(top - SPRINT_MAX_CHECKS, 0) + 1, then 1.
std::vector<int> _shorter(const mapping::Map& m, const std::vector<int>& body_tiles,
                          const std::vector<std::vector<int>>& bodies, int top, const std::vector<int>& dirs, int now,
                          const std::set<int>& targets, bool room_check, const policy::Policy& pol,
                          const std::vector<int>& ignore_heads, bool friendly)
{
    if (top < 1)
        return {};
    std::vector<int> ks;
    const int stop = std::max(top - hp::SPRINT_MAX_CHECKS, 0);
    for (int k = top; k > stop; --k)
        ks.push_back(k);
    if (py_at(ks, -1) != 1)                           // empty ks (SPRINT_MAX_CHECKS <= 0) raises IndexError
        ks.push_back(1);
    for (int k : ks)
        if (_end_ok(m, body_tiles, bodies, k, now, targets, room_check, pol, ignore_heads, friendly)) {
            const std::size_t n = std::min(static_cast<std::size_t>(k), dirs.size());   // dirs[:k]
            return std::vector<int>(dirs.begin(), dirs.begin() + static_cast<std::ptrdiff_t>(n));
        }
    return {};
}

// movement.py:360-380. In order: pacing, enemy_check, friendly_check, safe_check.
bool _end_ok(const mapping::Map& m, const std::vector<int>& body_tiles, const std::vector<std::vector<int>>& bodies,
             int k, int now, const std::set<int>& targets, bool room_check, const policy::Policy& pol,
             const std::vector<int>& ignore_heads, bool friendly)
{
    const std::vector<int>& final = py_at(bodies, k - 1);
    const int end = py_at(final, -1);
    if (targets.count(end) && !py_at(m.pearl, end))
        return false;                                 // pace: don't stand on a pearl tile before it spawns
    const std::vector<int>& before = k >= 2 ? py_at(bodies, k - 2) : body_tiles;
    if (safety::enemy_check(m, end, now, before, checks::fog_ok(pol).enemy, ignore_heads))
        return false;
    if (friendly && safety::friendly_check(m, end, now, before, checks::fog_ok(pol).friendly))
        return false;                                 // the end boxes in an ally
    if (room_check) {
        const checks::Room rl = checks::fog_ok(pol).room;   // the queen's R2 reads fog as ROOM / DEAD_END
        const auto [raw, cnt] = safety::_safety(m, final, {}, now, false, rl, pol);
        if (checks::level_code(rl, raw, cnt) == safety::DEAD_END) return false;
    }
    return true;
}

// movement.py:383-408. Two or more steps: one sprint (actions::moves). Else step() with k[0] or dirs[0].
std::vector<int> sprint(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                        const std::vector<int>& dirs, int now, const std::set<int>& targets, bool room_check,
                        const policy::Policy& pol, const std::vector<int>& ignore_heads, bool friendly)
{
    std::vector<int> k = sprint_steps(m, body_tiles, head, dirs, now, targets, room_check, pol, ignore_heads, friendly);
    if (k.size() >= 2) {
        if (config::DEBUG)
            ct.output_log("SPRINT", now, py_str(k));
        std::vector<unswbc::Direction> ds;
        for (int d : k)
            ds.push_back(py_at(DIRS, d));
        actions::moves(ct, ds);
        portalprobe::probe.next_dir = k.size() < dirs.size() ? dirs[k.size()] : -1;
        return k;
    }
    if (dirs.empty())
        return {};
    const int sent = step(ct, m, head, !k.empty() ? k[0] : dirs[0], now, pol);
    portalprobe::probe.next_dir = (sent == dirs[0] && dirs.size() >= 2) ? dirs[1] : -1;
    if (sent < 0)
        return {};
    return {sent};
}

// Spec 2026-10-06-sprint-checks-41 §5. Stage A as sprint_steps, plus the known-portal blind first step (⚑1); stage B
// tries the ends of _shorter's order with pacing + checks::checks; nothing is sent.
TurnPlan plan_turn(const mapping::Map& m, const std::vector<int>& body_tiles, int head, const std::vector<int>& dirs,
                   int now, const std::set<int>& targets, const checks::Spec& spec, const policy::Policy& pol)
{
    TurnPlan plan;
    if (head < 0 || dirs.empty() || body_tiles.empty()) {
        plan.failed = checks::FAIL_NO_STEP;
        return plan;
    }
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& edge = m.edge;
    const std::vector<int>& occ = m.occ;
    const std::vector<int>& last_seen = m.last_seen;
    const std::vector<int>& pearl = m.pearl;
    const std::set<int>& reserved = m.reserved;
    const int w = m.w, h = m.h, r = pol.sprint_radius;
    const bool bubble = r < unswbc::Constants::VISION_RADIUS;
    const bool no_portals = !pol.cross_portals;
    if (w == 0)
        throw std::domain_error("divmod(head, 0)");   // Python's ZeroDivisionError, as sprint_steps
    const int hy = head / w, hx = head % w;
    const int cap =
        std::min(static_cast<int>(dirs.size()), pathfinding::free_steps(static_cast<int>(body_tiles.size())));
    std::vector<int> body = body_tiles;
    std::vector<std::vector<int>> bodies;             // bodies[i]: our body after step i + 1
    int cur = head;
    for (int i = 0; i < cap; ++i) {
        const int d = dirs[static_cast<std::size_t>(i)];
        const int slot = cur * 4 + d;
        const int nxt = py_at(nbr, slot);
        if (no_portals && py_at(edge, slot) == 3)
            break;                                    // the queen never crosses a portal, linked or not
        if (nxt == -2 && i == 0) {                    // unlinked portal: the probe's blind step, no checks
            if (pol.cross_unknown_portals && !portalprobe::probe.wall_dirs.count(d) && slot != m.self_wall) {
                plan.steps = {d};
                plan.next_dir = dirs.size() >= 2 ? dirs[1] : -1;
            } else {
                plan.failed = checks::FAIL_NO_STEP;
            }
            return plan;
        }
        // ⚑1: the first step through a known portal onto an exit not seen this round is a one-step end
        const bool blind = i == 0 && nxt >= 0 && py_at(edge, slot) == 3
                           && last_seen[static_cast<std::size_t>(nxt)] != now;
        if (blind) {
            if (portalprobe::probe.wall_dirs.count(d) || std::find(body.begin(), body.end(), nxt) != body.end()
                || reserved.count(nxt))
                break;                                // a remembered dragon on the exit doesn't block (why_not)
        } else if (nxt < 0 || (i != 0 && py_at(edge, slot) == 0) || last_seen[static_cast<std::size_t>(nxt)] != now
                   || std::find(body.begin(), body.end(), nxt) != body.end() || occ[static_cast<std::size_t>(nxt)]
                   || reserved.count(nxt)) {
            break;                                    // in view, so occ is this round's; the queen's ring
        }
        if (bubble) {                                 // wrapped Chebyshev <= r from the start head
            const int ny = nxt / w, nx = nxt % w;
            const int dx = py_mod(nx - hx, w), dy = py_mod(ny - hy, h);
            if ((dx > r && w - dx > r) || (dy > r && h - dy > r))
                break;
        }
        std::vector<int> next = body;                 // body = body + [nxt]: a new list
        next.push_back(nxt);
        if (!pearl[static_cast<std::size_t>(nxt)])
            next.erase(next.begin());
        body = std::move(next);
        bodies.push_back(body);
        cur = nxt;
        if (blind)
            break;                                    // nothing past an unseen exit is walked
    }
    const int top = static_cast<int>(bodies.size());
    if (top < 1) {
        plan.failed = checks::FAIL_NO_STEP;
        return plan;
    }
    // _shorter's order: top .. max(top - SPRINT_MAX_CHECKS, 0) + 1, then 1
    std::vector<int> ks;
    for (int k = top; k > std::max(top - hp::SPRINT_MAX_CHECKS, 0); --k)
        ks.push_back(k);
    if (py_at(ks, -1) != 1)                           // empty ks (SPRINT_MAX_CHECKS <= 0) throws, as _shorter did
        ks.push_back(1);
    unsigned failed = 0;
    for (int k : ks) {
        const std::vector<int>& after = bodies[static_cast<std::size_t>(k - 1)];
        const std::vector<int>& before = k >= 2 ? bodies[static_cast<std::size_t>(k - 2)] : body_tiles;
        const int end = after.back();
        unsigned f = checks::checks(m, spec, end, before, after, dirs[0], now, pol).failed;
        if (targets.count(end) && !py_at(pearl, end))
            f |= checks::FAIL_PACING;                 // pace: don't stand on a pearl tile before it spawns
        if (f == 0) {
            plan.steps.assign(dirs.begin(), dirs.begin() + k);
            plan.next_dir = k < static_cast<int>(dirs.size()) ? dirs[static_cast<std::size_t>(k)] : -1;
            return plan;
        }
        failed |= f;
    }
    plan.failed = failed;
    return plan;
}

// Spec §5: sends only the plan's steps; one step goes out as it is (never redirected, ⚑5); an empty plan sends nothing.
std::vector<int> sprint(unswbc::Controller& ct, const TurnPlan& plan, int now)
{
    if (plan.steps.empty())
        return {};
    if (plan.steps.size() >= 2) {
        if (config::DEBUG)
            ct.output_log("SPRINT", now, py_str(plan.steps));
        std::vector<unswbc::Direction> ds;
        for (int d : plan.steps)
            ds.push_back(py_at(DIRS, d));
        actions::moves(ct, ds);
    } else {
        actions::move(ct, py_at(DIRS, plan.steps[0]));
    }
    portalprobe::probe.next_dir = plan.next_dir;
    return plan.steps;
}

}  // namespace movement
