// The early push. Spec docs/specs/2026-10-05-early-push.md.
#include "push.hpp"
#include "config.hpp"
#include "hyperparameters.hpp"
#include "movement.hpp"
#include "portalprobe.hpp"
#include "probable.hpp"
#include "safety.hpp"
#include "symmetry.hpp"
#include <algorithm>
#include <limits>

namespace push {

namespace {
constexpr int INF = std::numeric_limits<int>::max();   // W of a walled goal

const char* leg_name(int l) { return l == MID ? "mid" : "end"; }

// ceil(a / b) for a >= 0, b >= 1
int ceil_div(int a, int b) { return (a + b - 1) / b; }

// The push has ended for good: why is "reached", "unreachable" or "time".
void finish(unswbc::Controller& ct, const char* why)
{
    done = true;
    if (config::DEBUG) ct.output_log("PUSH end", why);
}

// Walk to leg l of candidate c from now on (a new goal: blocked starts again).
void set_goal(unswbc::Controller& ct, const mapping::Map& m, int head, int c, int l)
{
    cand = c;
    leg = l;
    blocked = 0;
    if (config::DEBUG) {
        const int g = goal_tile(m, c, birth, l);
        ct.output_log("PUSH target", symmetry::NAMES[static_cast<std::size_t>(c)], leg_name(l), g,
                      pathfinding::torus_dist(m, head, g));
    }
}
}  // namespace

void reset()
{
    birth = -1;
    birth_round = -1;
    done = false;
    cand = -1;
    mid_done = false;
    leg = MID;
    blocked = 0;
    failed = 0;
}

void note_birth(int head, int now)
{
    if (birth >= 0 || head < 0) return;
    birth = head;
    birth_round = now;
}

int end_tile(const mapping::Map& m, int c, int b) { return symmetry::mirror_idx(m, c, b); }

int mid_tile(const mapping::Map& m, int c, int b)
{
    const int e = end_tile(m, c, b);
    const int x = (b % m.w + e % m.w) / 2, y = (b / m.w + e / m.w) / 2;   // b, e >= 0: no negative division
    return y * m.w + x;
}

int goal_tile(const mapping::Map& m, int c, int b, int l) { return l == MID ? mid_tile(m, c, b) : end_tile(m, c, b); }

int possible(int candidates, int failed_mask) { return (candidates == 0 ? 0b111 : candidates) & ~failed_mask & 0b111; }

int first_possible(int mask)
{
    for (int c : ORDER)
        if (mask & (1 << c)) return c;
    return -1;
}

int crossing_bound(int w_est, int factor, int r, int f)
{
    if (factor <= 0 || r <= 0 || f <= 0) return 0;
    const long long by_time = static_cast<long long>(r) * f;
    const long long by_walk = w_est < 0 ? by_time : (w_est - 1) / factor;   // factor * d < W  <=>  d <= (W-1)/factor
    return static_cast<int>(std::max(0LL, std::min(by_time, by_walk)));
}

Crossing nearest_crossing(const mapping::Map& m, int head, int now, const policy::Policy& pol, int max_d)
{
    Crossing c;
    if (head < 0 || max_d < 1) return c;
    const std::vector<int>& nbr = m.nbr;
    const std::size_t hb = static_cast<std::size_t>(head * 4);
    for (int d = 0; d < 4; ++d) {   // d = 1: on the head tile, unless the probe refuses that side this turn
        if (nbr[hb + static_cast<std::size_t>(d)] != -2) continue;
        if (safety::portal_check(d) || portalprobe::probe.wall_dirs.count(d) != 0) continue;
        c.tile = head;
        c.dir = d;
        c.d = 1;
        c.path = {d};
        return c;
    }
    if (max_d < 2) return c;
    auto s = pathfinding::bfs(m, head, now, {}, 0, 0, nullptr, false, {}, nullptr, pol.cross_portals);
    int found_dir = -1;
    auto crossing = [&](int idx, int) -> bool {
        const std::size_t b = static_cast<std::size_t>(idx * 4);
        for (int d = 0; d < 4; ++d)
            if (nbr[b + static_cast<std::size_t>(d)] == -2) {
                found_dir = d;
                return true;
            }
        return false;
    };
    s->run(crossing, max_d - 1);
    if (s->found < 0) return c;
    c.tile = s->found;
    c.dir = found_dir;
    c.d = s->dist.get(s->found) + 1;
    c.path = s->path(s->found).value();
    c.path.push_back(found_dir);
    return c;
}

bool act(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now,
         const policy::Policy& pol)
{
    if (!hp::PUSH || done || head < 0 || body_tiles.empty() || birth < 0) return false;
    if (now > hp::PUSH_UNTIL_ROUND || birth_round > hp::PUSH_UNTIL_ROUND) {   // time's up (or born too late)
        finish(ct, "time");
        return false;
    }
    const bool queen = &pol == &policy::QUEEN;
    const int f = pathfinding::free_steps(static_cast<int>(body_tiles.size()));
    const int r = hp::PUSH_UNTIL_ROUND - now;
    const int cap = m.w * m.h;
    // Each pass either returns or moves on: M -> E, or a candidate into failed. At most 3 candidates x 2 legs.
    while (true) {
        // 3-4: possible candidates; pick the first if none is held or the held one is ruled out
        const int mask = possible(symmetry::sym.candidates, failed);
        if (cand < 0 || (mask & (1 << cand)) == 0) {
            const int next = first_possible(mask);
            if (next < 0) {
                finish(ct, "unreachable");
                return false;
            }
            if (config::DEBUG && cand >= 0)
                ct.output_log("PUSH switch", symmetry::NAMES[static_cast<std::size_t>(cand)],
                              symmetry::NAMES[static_cast<std::size_t>(next)]);
            set_goal(ct, m, head, next, mid_done ? END : MID);
        }
        const int g = goal_tile(m, cand, birth, leg);
        // 5: reached once in view
        if (probable::in_view(m, head, g)) {
            if (config::DEBUG) ct.output_log("PUSH reached", leg_name(leg));
            if (leg == END) {
                finish(ct, "reached");
                return false;
            }
            mid_done = true;
            if (queen) {
                finish(ct, "reached");
                return false;
            }
            set_goal(ct, m, head, cand, END);
            continue;
        }
        // 6: plan; W = the path length (walled: infinite)
        auto [code, path] = pathfinding::astar(m, head, g, now, 0, cap, false, pol.cross_portals);
        if (code == pathfinding::TOO_COSTLY) return false;
        int w_est = INF;
        bool dragon_blocked = false;
        if (code == pathfinding::FOUND) {
            w_est = static_cast<int>(path->size());
        } else {
            auto [code2, path2] = pathfinding::astar(m, head, g, now, 0, cap, true, pol.cross_portals);
            if (code2 == pathfinding::TOO_COSTLY) return false;
            if (code2 == pathfinding::FOUND) {
                w_est = static_cast<int>(path2->size());
                dragon_blocked = true;
            }
        }
        // 7: portal rule (normal dragons): the nearest unlinked crossing with factor * d < W, in time
        if (!queen && hp::PUSH_PORTAL_FACTOR > 0) {
            const int bound = crossing_bound(w_est == INF ? -1 : w_est, hp::PUSH_PORTAL_FACTOR, r, f);
            const Crossing p = nearest_crossing(m, head, now, pol, bound);
            if (p.tile >= 0) {
                if (config::DEBUG) ct.output_log("PUSH portal", p.tile, p.dir, p.d, w_est == INF ? -1 : w_est);
                return !movement::sprint(ct, m, body_tiles, head, p.path, now, {}, true, pol).empty();
            }
        }
        // 8: can't get there: walled, late, or dragon-blocked PUSH_BLOCKED_TURNS runs in a row
        bool cant = false;
        if (w_est == INF) {
            if (config::DEBUG) ct.output_log("PUSH wall", leg_name(leg), g);
            cant = true;
        } else if (ceil_div(w_est, f) > r) {
            if (config::DEBUG) ct.output_log("PUSH late", leg_name(leg), w_est);
            cant = true;
        } else if (dragon_blocked) {
            blocked += 1;
            if (config::DEBUG) ct.output_log("PUSH blocked", g, blocked);
            if (blocked < hp::PUSH_BLOCKED_TURNS) return false;   // wait it out: the turn falls through
            cant = true;
        }
        if (cant) {
            if (leg == MID) {
                if (queen) {
                    finish(ct, "unreachable");
                    return false;
                }
                set_goal(ct, m, head, cand, END);
            } else {
                failed |= 1 << cand;   // step 3 switches to the next candidate
            }
            continue;
        }
        // 9: walk
        blocked = 0;
        return !movement::sprint(ct, m, body_tiles, head, path.value(), now, {}, true, pol).empty();
    }
}

}  // namespace push
