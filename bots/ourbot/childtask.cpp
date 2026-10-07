// The child task. Spec docs/specs/2026-10-06-child-task.md §3-5; target memory: spec 2026-10-07-child-task-memory.
#include "childtask.hpp"
#include "checks.hpp"
#include "communication.hpp"
#include "config.hpp"
#include "fogclusters.hpp"
#include "hyperparameters.hpp"
#include "movement.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "portalprobe.hpp"
#include "probable.hpp"
#include "safety.hpp"
#include "symmetry.hpp"
#include <algorithm>
#include <cstdlib>
#include <limits>
#include <optional>
#include <string>
#include <variant>

namespace childtask {

namespace {
const policy::Policy& POL = policy::NORMAL;   // the walk is for normal dragons only (bound by reference: policy.hpp)
constexpr int INF = std::numeric_limits<int>::max();   // W of a walled target

// "x,y" of tile t, or "none"
std::string xy_or_none(const mapping::Map& m, int t) { return t >= 0 ? m.xy_str(t) : "none"; }

// DEBUG "TASK map": the unexplored bitmap (fogclusters::unexplored, every tile) as one hex string per row, rows
// joined by '/'; in a row, x = 0 is the high bit of the first digit, padded with 0 bits to a whole digit.
std::string fog_hex(const mapping::Map& m, int resolved)
{
    std::string out;
    for (int y = 0; y < m.h; ++y) {
        if (y) out += '/';
        for (int x0 = 0; x0 < m.w; x0 += 4) {
            int v = 0;
            for (int b = 0; b < 4; ++b)
                if (x0 + b < m.w && fogclusters::unexplored(m, resolved, y * m.w + x0 + b)) v |= 8 >> b;
            out += "0123456789abcdef"[v];
        }
    }
    return out;
}

// "x,y;x,y" of the tiles, "-" if none (DEBUG "TASK boxes")
std::string tiles_str(const mapping::Map& m, const std::vector<int>& ts)
{
    std::string s;
    for (std::size_t i = 0; i < ts.size(); ++i) s += (i ? ";" : "") + m.xy_str(ts[i]);
    return s.empty() ? "-" : s;
}

// "a,b,c" of the cluster sizes, "-" if none
std::string sizes_str(const std::vector<int>& sizes)
{
    std::string s;
    for (std::size_t i = 0; i < sizes.size(); ++i) s += (i ? "," : "") + std::to_string(sizes[i]);
    return s.empty() ? "-" : s;
}

// ceil(a / b) for a >= 0, b >= 1
int ceil_div(int a, int b) { return (a + b - 1) / b; }

// The walk has ended for good: why is "reached", "time", "wall", "late" or "blocked".
void finish(unswbc::Controller& ct, const char* why)
{
    done = true;
    blocked = 0;
    if (config::DEBUG) ct.output_log("TASK end", why);
}

// An empty turn plan or a dragon cut-off: one more blocked run; the TASK_BLOCKED_TURNS-th in a row ends the walk.
void count_blocked(unswbc::Controller& ct)
{
    blocked += 1;
    if (blocked >= hp::TASK_BLOCKED_TURNS) finish(ct, "blocked");
}
}  // namespace

void reset()
{
    listened = false;
    target = -1;
    birth_round = -1;
    done = false;
    blocked = 0;
    heard = -1;
    retargets = 0;
    outgoing = Order{};
    heard_order = Order{};
    birth = -1;
    team_spawn = -1;
    parent_birth = -1;
    sent.clear();
}

int facing(const mapping::Map& m, const std::vector<int>& body)
{
    if (body.size() < 2) return -1;
    const int head = body[body.size() - 1], neck = body[body.size() - 2];
    if (head < 0 || neck < 0) return -1;
    for (int d = 0; d < 4; ++d)
        if (m.nbr[static_cast<std::size_t>(neck * 4 + d)] == head) return d;
    return -1;
}

int ray_hits_child(const mapping::Map& m, const std::vector<int>& tiles, int k, int now)
{
    const int n = static_cast<int>(tiles.size());
    if (k < 1 || n - k < 2) return 0;
    const int f = facing(m, tiles);   // the parent's head and neck are the body's
    if (f < 0) return 0;
    const auto child_begin = tiles.begin(), child_end = tiles.begin() + k;
    const int back = (f + 2) & 3;
    int mask = 0;
    // the tail slot's ray goes the way the parent's tail points away from its body: the d with
    // nbr[tiles[k + 1] * 4 + d] == tiles[k] (engine, seen in the revision-2 replays: 42/42 such pings from a tail)
    int away = -1;
    if (tiles[static_cast<std::size_t>(k)] >= 0 && tiles[static_cast<std::size_t>(k + 1)] >= 0)
        for (int d = 0; d < 4 && away < 0; ++d)
            if (m.nbr[static_cast<std::size_t>(tiles[static_cast<std::size_t>(k + 1)] * 4 + d)] == tiles[static_cast<std::size_t>(k)])
                away = d;
    for (int slot_d = 0; slot_d < 4; ++slot_d) {
        const bool tail = slot_d == back;
        const int d = tail ? away : slot_d;   // the direction the ray travels
        int cur = tail ? (away < 0 ? -1 : tiles[static_cast<std::size_t>(k)]) : tiles[static_cast<std::size_t>(n - 1)];
        for (int step = 0; cur >= 0 && step < m.w + m.h; ++step) {
            const std::size_t slot = static_cast<std::size_t>(cur * 4 + d);
            const int nx = m.nbr[slot];
            if (nx < 0 || m.edge[slot] == 0) break;                      // kelp, -1, -2, or an edge never seen
            if (std::find(child_begin, child_end, nx) != child_end) {     // the first thing it meets is the child
                mask |= 1 << slot_d;
                break;
            }
            if (std::find(child_end, tiles.end(), nx) != tiles.end()) break;   // the parent itself
            const std::size_t u = static_cast<std::size_t>(nx);
            if (m.last_seen[u] != now || m.occ[u] != 0) break;          // out of view (not sure), or another dragon
            cur = nx;
        }
    }
    return mask;
}

std::uint64_t word(const mapping::Map& m, int candidates, int t, const Order* order, int birth_tile, int spawn_tile)
{
    const int mask = candidates == 0 ? 0b111 : candidates;
    const bool atk = order != nullptr && order->target >= 0;   // spec 2026-10-07-tail-attack §4
    // spec 2026-10-07-child-task-memory: without an order, ax, ay carry our birth tile
    const bool born = !atk && birth_tile >= 0;
    const int a = atk ? order->target : born ? birth_tile : -1;
    const int ax = a >= 0 ? a % m.w : 0;
    const int ay = a >= 0 ? a / m.w : 0;
    const int aid = atk ? order->id : 0;
    const bool spawn = spawn_tile >= 0;
    const int sbx = spawn ? spawn_tile % m.w / fogclusters::TASK_BOX : 0;
    const int sby = spawn ? spawn_tile / m.w / fogclusters::TASK_BOX : 0;
    if (t < 0) return communication::encode_task(mask, false, 0, 0, atk, ax, ay, aid, born, spawn, sbx, sby);
    return communication::encode_task(mask, true, t % m.w, t / m.w, atk, ax, ay, aid, born, spawn, sbx, sby);
}

int block_centre(const mapping::Map& m, int bx, int by)
{
    if (bx < 0 || by < 0) return -1;
    const int side = fogclusters::TASK_BOX, half = side / 2;
    return m.idx(std::min(side * bx + half, m.w - 1), std::min(side * by + half, m.h - 1));
}

std::vector<int> enemy_boxes(const mapping::Map& m, int spawn, int candidates, int now)
{
    std::vector<int> out;
    if (now >= hp::ENEMY_IGNORE_ROUNDS || spawn < 0) return out;
    for (int c = 0; c < 3; ++c)
        if (candidates == 0 || (candidates & (1 << c)) != 0) out.push_back(symmetry::mirror_idx(m, c, spawn));
    return out;
}

std::vector<int> excluded_boxes(const mapping::Map& m, int now)
{
    std::vector<int> out = sent;
    if (parent_birth >= 0) out.push_back(parent_birth);
    for (int c : enemy_boxes(m, team_spawn, symmetry::sym.candidates, now)) out.push_back(c);
    return out;
}

bool send(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now)
{
    const bool order = outgoing.round == now;   // spec 2026-10-07-tail-attack §4: this turn's tail-attack split
    if ((!hp::CHILD_TASK && !order) || !body.last_action || body.last_action->kind != "split" || body.tiles.empty())
        return false;
    const int slots = ray_hits_child(m, body.tiles, body.last_action->k, now);
    if (slots == 0) {   // only an ungated split (pocket, POCKET, HEAD, queen fallback) gets here
        if (config::DEBUG) ct.output_log("TASK miss", now);
        return false;
    }
    fogclusters::Target t;
    if (hp::CHILD_TASK) t = fogclusters::target(m, symmetry::sym.resolved(), excluded_boxes(m, now));
    const std::uint64_t w = word(m, symmetry::sym.candidates, t.tile, order ? &outgoing : nullptr, birth, team_spawn);
    std::string names;
    for (int d = 0; d < 4; ++d)
        if (slots & (1 << d)) {
            ct.send_sonar(movement::DIRS[static_cast<std::size_t>(d)], w);
            names += "NESW"[d];
        }
    const int n_sent = static_cast<int>(sent.size());   // the boxes this target skipped (DEBUG)
    if (t.tile >= 0) sent.push_back(t.tile);   // spec 2026-10-07-child-task-memory: only a sent word with a target
    const int mask = symmetry::sym.candidates == 0 ? 0b111 : symmetry::sym.candidates;
    if (config::DEBUG) {
        ct.output_log("TASK sent", names, xy_or_none(m, t.tile), mask);
        if (hp::CHILD_TASK) {
            ct.output_log("TASK boxes", n_sent, xy_or_none(m, parent_birth), xy_or_none(m, team_spawn),
                          tiles_str(m, enemy_boxes(m, team_spawn, symmetry::sym.candidates, now)), t.before, t.after);
            ct.output_log("TASK map", m.w, m.h, t.k, sizes_str(t.sizes), fog_hex(m, symmetry::sym.resolved()));
        }
        if (order) ct.output_log("TAIL sent", names, outgoing.id, xy_or_none(m, outgoing.target));
    }
    return true;
}

void receive(unswbc::Controller& ct, const mapping::Map& m, int now)
{
    if (listened) return;
    listened = true;
    // spec 2026-10-07-child-task-memory: our birth tile; the queen's is the team spawn
    const unswbc::Position pos = ct.get_position();
    birth = m.idx(pos.x, pos.y);
    const bool queen = &policy::for_id(ct.get_id()) == &policy::QUEEN;
    if (queen) team_spawn = birth;
    for (std::uint64_t w : ct.get_sonar_messages()) {
        const std::optional<communication::Decoded> dec = communication::decode(w);
        if (!dec || !std::holds_alternative<communication::TaskMsg>(*dec)) continue;
        const communication::TaskMsg& msg = std::get<communication::TaskMsg>(*dec);
        const int both = symmetry::sym.candidates & msg.mask;
        if (both != 0) symmetry::sym.candidates = both;   // 0: a contradiction, keep our own
        if (msg.has && msg.x < m.w && msg.y < m.h) {
            target = m.idx(msg.x, msg.y);
            heard = target;
            birth_round = now;
        }
        if (msg.born && msg.ax < m.w && msg.ay < m.h) parent_birth = m.idx(msg.ax, msg.ay);   // off the map: none
        const int spawn = msg.spawn_known ? block_centre(m, msg.sbx, msg.sby) : -1;
        if (!queen) team_spawn = spawn;
        if (config::DEBUG)
            ct.output_log("TASK heard", msg.mask, xy_or_none(m, target), xy_or_none(m, parent_birth),
                          xy_or_none(m, spawn));
        if (msg.atk && msg.ax < m.w && msg.ay < m.h) {   // spec 2026-10-07-tail-attack §5
            heard_order = Order{now, m.idx(msg.ax, msg.ay), msg.aid};
            if (config::DEBUG) ct.output_log("TAIL heard", heard_order.id, xy_or_none(m, heard_order.target));
        }
        return;
    }
    if (config::DEBUG) ct.output_log("TASK none");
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

int wall_kind(const mapping::Map& m, int head, int tgt)
{
    if (head < 0 || tgt < 0) return WALL_TRUE;
    std::vector<char> seen(static_cast<std::size_t>(m.n), 0);
    std::vector<int> q{head};
    seen[static_cast<std::size_t>(head)] = 1;
    bool portal = false;
    for (std::size_t i = 0; i < q.size(); ++i) {
        const int t = q[i];
        if (t == tgt) return WALL_SELF;
        for (int d = 0; d < 4; ++d) {
            const int nx = m.nbr[static_cast<std::size_t>(t * 4 + d)];
            if (nx == -2) portal = true;
            if (nx < 0 || seen[static_cast<std::size_t>(nx)]) continue;
            seen[static_cast<std::size_t>(nx)] = 1;
            q.push_back(nx);
        }
    }
    return portal ? WALL_PORTAL : WALL_TRUE;
}

int retarget_pick(const mapping::Map& m, int head, int now, int around)
{
    if (head < 0 || around < 0) return -1;
    const int R = std::max(0, hp::TASK_RETARGET_RADIUS);
    const int ax = around % m.w, ay = around / m.w;
    std::vector<int> depth(static_cast<std::size_t>(m.n), -1);
    std::vector<int> q{head};
    depth[static_cast<std::size_t>(head)] = 0;
    int best = -1, best_d = 0;
    for (std::size_t i = 0; i < q.size(); ++i) {
        const int t = q[i];
        const int dx = t % m.w - ax, dy = t / m.w - ay;
        if (t != head && std::abs(dx) <= R && std::abs(dy) <= R) {
            const int d = dx * dx + dy * dy;
            if (best < 0 || d < best_d || (d == best_d && t < best)) {
                best = t;
                best_d = d;
            }
        }
        const int step = depth[static_cast<std::size_t>(t)] + 1;
        for (int dd = 0; dd < 4; ++dd) {
            const int nx = m.nbr[static_cast<std::size_t>(t * 4 + dd)];
            if (nx < 0 || depth[static_cast<std::size_t>(nx)] >= 0) continue;
            if (!pathfinding::can_enter(m, nx, step, now, 0)) continue;   // A*'s first-run blocking at this depth
            depth[static_cast<std::size_t>(nx)] = step;
            q.push_back(nx);
        }
    }
    return best;
}

bool act(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now)
{
    if (!hp::CHILD_TASK || target < 0 || done || head < 0 || body_tiles.empty()) return false;
    const int deadline = birth_round + hp::TASK_TIME_FACTOR * std::max(m.w, m.h);
    if (now > deadline) {
        finish(ct, "time");
        return false;
    }
    if (probable::in_view(m, head, target)) {
        finish(ct, "reached");
        return false;
    }
    const int f = pathfinding::free_steps(static_cast<int>(body_tiles.size()));
    const int r = deadline - now;
    // plan: W = the path length (walled: infinite); no node cap (A* closes each tile once)
    auto [code, path] = pathfinding::astar(m, head, target, now, 0, -1);
    if (code == pathfinding::TOO_COSTLY) return false;
    int w_est = INF;
    bool dragon_blocked = false;
    if (code == pathfinding::FOUND) {
        w_est = static_cast<int>(path->size());
    } else {
        auto [code2, path2] = pathfinding::astar(m, head, target, now, 0, -1, true);
        if (code2 == pathfinding::TOO_COSTLY) return false;
        if (code2 == pathfinding::FOUND) {
            w_est = static_cast<int>(path2->size());
            dragon_blocked = true;
        }
    }
    // portal rule: the nearest unlinked crossing with factor * d < W, in time
    if (hp::TASK_PORTAL_FACTOR > 0) {
        const int bound = crossing_bound(w_est == INF ? -1 : w_est, hp::TASK_PORTAL_FACTOR, r, f);
        const Crossing p = nearest_crossing(m, head, now, POL, bound);
        if (p.tile >= 0) {
            if (config::DEBUG) ct.output_log("TASK portal", p.tile, p.dir, p.d, w_est == INF ? -1 : w_est);
            const movement::TurnPlan plan = movement::plan_turn(m, body_tiles, head, p.path, now, {}, checks::full(POL), POL);
            if (!plan.steps.empty()) {
                blocked = 0;
                movement::sprint(ct, plan, now);
                return true;
            }
            if (config::DEBUG) ct.output_log("RERANK task", now, m.xy_str(p.tile), checks::fail_str(plan.failed));
            count_blocked(ct);
            return false;
        }
    }
    // can't get there: walled, late, or dragon-blocked TASK_BLOCKED_TURNS runs in a row
    if (w_est == INF) {   // revision 3, R3.1 / R3.2
        const int kind = wall_kind(m, head, target);
        if (kind == WALL_SELF && retargets < hp::TASK_RETARGETS) {
            const int nt = retarget_pick(m, head, now, heard >= 0 ? heard : target);
            if (nt >= 0) {
                if (config::DEBUG) ct.output_log("TASK retarget", m.xy_str(target), m.xy_str(nt));
                target = nt;
                retargets += 1;
                blocked = 0;
                return act(ct, m, body_tiles, head, now);   // the walk goes on this run (retargets bound the depth)
            }
        }
        if (kind == WALL_PORTAL) {
            if (config::DEBUG) ct.output_log("TASK wallblocked", m.xy_str(target), blocked + 1);
            count_blocked(ct);
            return false;
        }
        finish(ct, "wall");
        return false;
    }
    if (ceil_div(w_est, f) > r) {
        finish(ct, "late");
        return false;
    }
    if (dragon_blocked) {
        if (config::DEBUG) ct.output_log("TASK blocked", m.xy_str(target), blocked + 1);
        count_blocked(ct);
        return false;   // wait it out: the turn falls through
    }
    // walk: this turn's sprint must pass full(NORMAL) = E1 F1 R1; {target}: pacing, as every other far-target sprint
    const movement::TurnPlan plan =
        movement::plan_turn(m, body_tiles, head, path.value(), now, {target}, checks::full(POL), POL);
    if (!plan.steps.empty()) {
        blocked = 0;
        movement::sprint(ct, plan, now);
        return true;
    }
    if (config::DEBUG) ct.output_log("RERANK task", now, m.xy_str(target), checks::fail_str(plan.failed));
    count_blocked(ct);
    return false;
}

}  // namespace childtask
