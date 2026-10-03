// Port of movement.py. Spec docs/specs/cpp-port/movement.md.
#include "movement.hpp"
#include "actions.hpp"
#include "config.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "pathfinding.hpp"
#include "portalprobe.hpp"
#include "pyutil.hpp"

namespace movement {

// movement.py:46-82. slot can be negative only for a negative head or d (no caller does): py_at wraps it
// as Python's list index does.
std::string why_not(const mapping::Map& m, int head, int d, int now, const policy::Policy& pol)
{
    const std::set<int>& walls = portalprobe::probe.wall_dirs;
    if (!walls.empty() && walls.count(d))
        return "portal";                    // the portal probe says: a dragon's head or body is on the exit
    const int slot = head * 4 + d;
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
        } else if (n == -2 && unknown < 0) {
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

// movement.py:190-211. Split (queen: then distress), else (queen) a portal step, else a trade, else nothing.
std::tuple<std::string, int> _trapped(unswbc::Controller& ct, const mapping::Map& m, int head, int now,
                                      const policy::Policy& pol)
{
    const bool queen = &pol == &policy::QUEEN;
    const int k = queen ? hp::QUEEN_FALLBACK_SPLIT : ct.get_length() - 2;
    if (ct.can_split(k)) {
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

}  // namespace movement
