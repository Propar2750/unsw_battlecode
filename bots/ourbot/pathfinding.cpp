// Port of pathfinding.py (module spec docs/specs/cpp-port/pathfinding.md). Functions in the Python file's
// order; every line mirrors its Python counterpart (file:line in the comments).
#include "pathfinding.hpp"
#include <algorithm>
#include <cstddef>
#include <cstdlib>
#include <functional>
#include <queue>
#include <stdexcept>
#include <unordered_map>
#include <unordered_set>
#include <utility>

namespace pathfinding {

// pathfinding.py:57-74. A negative idx wraps once like Python list indexing (idx -1 is the last tile); still out
// of range throws (IndexError). The wrapped index goes to is_self / self_index / occ / last_seen, while
// body.seg.get and m.reserved see the raw idx, as in Python. Real callers pass idx >= 0 (a tile from nbr).
bool can_enter(const mapping::Map& m, int idx, int t, int now, int max_age, const VirtualBody* body)
{
    const int n = static_cast<int>(m.occ.size());
    const int w = idx < 0 ? idx + n : idx;           // py_at's wrap, shared by the four per-tile arrays
    if (body == nullptr) {
        if (w < 0 || w >= n) throw std::out_of_range("can_enter");   // is_self(idx): self_seq[idx]
        if (m.is_self(w) && m.my_length - m.self_index(w) > t - 1) return false;
    } else {
        if (body->seg.contains(idx)) {
            const int k = body->seg.get(idx);
            if (body->length - k > t - 1) return false;
        }
    }
    if (w < 0 || w >= n) throw std::out_of_range("can_enter");       // m.occ[idx]
    const std::size_t i = static_cast<std::size_t>(w);
    return !(m.occ[i] != 0 && now - m.last_seen[i] <= max_age) && m.reserved.count(idx) == 0;
}

// pathfinding.py:94-104. dict(zip(tiles, range(L - 1, -1, -1))): a repeated tile keeps its first slot and
// takes its last (head-side) index, as PyDict::set overwrites in place. -1 is a key exactly when -1 is in
// tiles, so tiles[::-1].index(-1) always finds one (Python's ValueError path can't be reached).
VirtualBody::VirtualBody(std::vector<int> tiles) : tiles(std::move(tiles))
{
    const int L = length = static_cast<int>(this->tiles.size());
    for (int i = 0; i < L; ++i) seg.set(this->tiles[static_cast<std::size_t>(i)], L - 1 - i);
    if (seg.contains(-1)) {
        seg.erase(-1);
        int k = 0;                                   // tiles[::-1].index(-1)
        while (this->tiles[static_cast<std::size_t>(L - 1 - k)] != -1) ++k;
        known_prefix = k;
    } else {
        known_prefix = L;
    }
}

namespace {
// pathfinding.py:320-321, _SKIP: the edge codes Search does not follow, by (known_only, portals). `any`
// false is Python's None ((False, True)): no edge is read at all. Codes: 0 unseen, 3 portal.
struct Skip {
    bool any;
    bool unseen;     // 0 in the tuple: known_only
    bool portal;     // 3 in the tuple: not portals
};
Skip _SKIP(bool known_only, bool portals) { return Skip{known_only || !portals, known_only, !portals}; }
// edge[base + d] in skip
bool in_skip(const Skip& skip, int code) { return (code == 0 && skip.unseen) || (code == 3 && skip.portal); }
}  // namespace

// pathfinding.py:135-152. start = -1 still writes key -1 into dist / parent / first / order; the queue
// stays empty. avoid_first is used only if truthy (non-empty) and start >= 0.
Search::Search(const mapping::Map& m, int start, int now, int max_age, const VirtualBody* body, bool known_only,
               const std::set<int>* avoid_first, bool portals)
    : m(&m), start(start), now(now), max_age(max_age), body(body), known_only(known_only), portals(portals)
{
    dist.set(start, 0);
    parent.set(start, std::tuple<int, int>(-1, -1));
    first.set(start, -1);
    order.push_back(start);
    if (start >= 0) queue.push_back(start);
    if (avoid_first != nullptr && !avoid_first->empty() && start >= 0) _expand_start(*avoid_first);
}

// pathfinding.py:154-183
void Search::_expand_start(const std::set<int>& avoid)
{
    const mapping::Map& mm = *m;
    const std::vector<int>& nbr = mm.nbr;
    const Skip skip = _SKIP(known_only, portals);
    const std::vector<int>* edge = skip.any ? &mm.edge : nullptr;
    const bool unlinked_unseen = known_only && portals;    // without portals an unlinked portal is kelp
    const int base = start * 4;
    if (queue.empty()) throw std::out_of_range("pop from an empty deque");
    queue.pop_front();
    for (int d = 0; d < 4; ++d) {
        const int nxt = py_at(nbr, base + d);
        if (nxt < 0) {
            if (nxt == -2 && unlinked_unseen) unseen_skipped = true;
            continue;
        }
        if (edge != nullptr && in_skip(skip, py_at(*edge, base + d))) {
            if (py_at(*edge, base + d) == 0) unseen_skipped = true;    // only known_only skips code 0
            continue;
        }
        if (avoid.count(nxt) != 0 || dist.contains(nxt) || !can_enter(mm, nxt, 1, now, max_age, body)) continue;
        dist.set(nxt, 1);
        parent.set(nxt, std::tuple<int, int>(start, d));
        first.set(nxt, d);
        order.push_back(nxt);
        queue.push_back(nxt);
    }
}

// pathfinding.py:185-186
bool Search::reached(int idx) const { return dist.contains(idx); }

// pathfinding.py:188-190
bool Search::complete() const { return queue.empty(); }

// pathfinding.py:205-214. parent.get throws on a missing key (Python's KeyError); the chain always ends
// at start, so it can't.
std::optional<std::vector<int>> Search::path_tiles(int idx) const
{
    if (!parent.contains(idx)) return std::nullopt;
    std::vector<int> tiles;
    while (idx != start) {
        tiles.push_back(idx);
        idx = std::get<0>(parent.get(idx));
    }
    std::reverse(tiles.begin(), tiles.end());
    return tiles;
}

// pathfinding.py:216-225
std::optional<std::vector<int>> Search::path(int idx) const
{
    if (!parent.contains(idx)) return std::nullopt;
    std::vector<int> dirs;
    while (idx != start) {
        const auto [p, d] = parent.get(idx);
        idx = p;
        dirs.push_back(d);
    }
    std::reverse(dirs.begin(), dirs.end());
    return dirs;
}

// pathfinding.py:192-203. Runs only when idx is unreached and the queue is not empty.
int Search::dist_to(int idx)
{
    std::optional<int> d;
    if (dist.contains(idx)) d = dist.get(idx);
    if (!d && !queue.empty()) {
        run([idx](int i, int) { return i == idx; });
        if (dist.contains(idx)) d = dist.get(idx);
    }
    return d ? *d : -1;
}

// pathfinding.py:227-317 (spec §6.2). The goal is checked first on order[1:] (the tiles already reached,
// in BFS order) up to max_dist, then on each new tile while found < 0; all four neighbours of a node are
// finished before the found check. can_enter is inlined as in Python (296-307), reading the same fields
// once. Tile indexes from nbr are >= 0; nbr / edge reads use py_at because cur may be the start tile.
Search& Search::run(const Goal& goal, int max_dist, const Cross& cross)
{
    found = -1;
    if (goal) {
        const std::size_t n = order.size();
        for (std::size_t i = 1; i < n; ++i) {        // skip the start tile
            const int idx = order[i];
            const int t = dist.get(idx);
            if (0 <= max_dist && max_dist < t) return *this;
            if (goal(idx, t)) {
                found = idx;
                return *this;
            }
        }
    }
    const mapping::Map& mm = *m;
    const std::vector<int>& nbr = mm.nbr;
    // edge codes not followed: 0 (unseen) for known_only, 3 (portal) without portals;
    // with neither, no edge is read at all
    const Skip skip = _SKIP(known_only, portals);
    const std::vector<int>* edge = skip.any ? &mm.edge : nullptr;
    const bool unlinked_unseen = known_only && portals;    // without portals an unlinked portal is kelp
    const std::vector<int>& occ = mm.occ;
    const std::vector<int>& last_seen = mm.last_seen;
    const std::set<int>& reserved = mm.reserved;
    const bool real = body == nullptr;
    // is_self and my_length - self_index > t - 1 together reduce to s >= 0 and
    // my_length - (head_seq - s) > t - 1 (pathfinding.py:267-270)
    const std::vector<int>& self_seq = mm.self_seq;
    const int head_seq = mm.head_seq, my_len = mm.my_length;
    const int blen = real ? 0 : body->length;
    while (!queue.empty()) {
        const int cur = queue.front();
        const int t = dist.get(cur) + 1;
        if (0 <= max_dist && max_dist < t) break;    // leave cur queued for a later, deeper query
        queue.pop_front();
        const int tm1 = t - 1;
        const int base = cur * 4;
        const int fc = first.get(cur);
        for (int d = 0; d < 4; ++d) {
            const int nxt = py_at(nbr, base + d);
            if (nxt < 0) {
                if (nxt == -2 && unlinked_unseen) unseen_skipped = true;   // an unlinked portal leads somewhere unseen
                continue;
            }
            if (edge != nullptr && in_skip(skip, py_at(*edge, base + d))) {
                if (py_at(*edge, base + d) == 0) unseen_skipped = true;     // an unseen edge was left out
                continue;                                                   // (or, without portals, a portal edge)
            }
            if (dist.contains(nxt)) {
                if (cross && found < 0 && cross(cur, nxt)) found = nxt;
                continue;
            }
            const std::size_t ni = static_cast<std::size_t>(nxt);
            if (real) {
                const int sq = self_seq[ni];
                if (sq >= 0 && my_len - (head_seq - sq) > tm1) continue;
            } else if (body->seg.contains(nxt)) {
                const int k = body->seg.get(nxt);
                if (blen - k > tm1) continue;
            }
            if (occ[ni] != 0 && now - last_seen[ni] <= max_age) continue;
            if (!reserved.empty() && reserved.count(nxt) != 0) continue;   // the ring round our queen's head
            dist.set(nxt, t);
            parent.set(nxt, std::tuple<int, int>(cur, d));
            first.set(nxt, fc < 0 ? d : fc);
            order.push_back(nxt);
            queue.push_back(nxt);
            if (goal && found < 0 && goal(nxt, t)) found = nxt;
        }
        if (found >= 0) return *this;
    }
    return *this;
}

// pathfinding.py:330-335
void clear_cache()
{
    _cache.clear();
    _cache_m = nullptr;
    _cache_now = std::nullopt;
}

// pathfinding.py:338-375 (spec §6.3). body, known_only or a truthy avoid_first: a fresh Search, not cached,
// and the cache is not even looked at. Otherwise the cache resets when the Map (by identity) or the round
// changes, and a cached Search resumes where it stopped: a Map edited mid-turn leaves its results stale
// until (m, now) changes, as in Python. _cache_m is compared by address, like Python's `is`; a new Map
// could reuse a freed Map's address, but the bot has one Map per process, so it can't happen.
std::shared_ptr<Search> bfs(const mapping::Map& m, int start, int now, const Goal& goal, int max_dist, int max_age,
                            const VirtualBody* body, bool known_only, const Cross& cross,
                            const std::set<int>* avoid_first, bool portals)
{
    if (body != nullptr || known_only || (avoid_first != nullptr && !avoid_first->empty())) {
        auto s = std::make_shared<Search>(m, start, now, max_age, body, known_only, avoid_first, portals);
        s->run(goal, max_dist, cross);
        return s;
    }
    if (_cache_m != &m || _cache_now != now) {      // None != now too
        _cache.clear();
        _cache_m = &m;
        _cache_now = now;
    }
    const CacheKey key(start, max_age, portals);
    std::shared_ptr<Search> s;
    if (_cache.contains(key)) {
        s = _cache.get(key);
    } else {
        s = std::make_shared<Search>(m, start, now, max_age, nullptr, false, nullptr, portals);
        _cache.set(key, s);
    }
    s->run(goal, max_dist, cross);                  // s keeps the Search alive even if a goal clears the cache
    return s;
}

// pathfinding.py:378-385. length + 3 can be negative (a nonsense length), so floor division.
int free_steps(int length)
{
    return std::max(1, py_floordiv(length + 3, 4));
}

// pathfinding.py:388-406. The for/else: no direction leads to t -> None. A start of -1 would index nbr from
// the end in Python, so nbr goes through py_at.
std::optional<std::vector<int>> tiles_to_dirs(const mapping::Map& m, int start, const std::vector<int>& tiles)
{
    const std::vector<int>& nbr = m.nbr;
    std::vector<int> dirs;
    int cur = start;
    for (int t : tiles) {
        const int b = cur * 4;
        bool hit = false;
        for (int d = 0; d < 4; ++d) {
            if (py_at(nbr, b + d) == t) {
                dirs.push_back(d);
                hit = true;
                break;
            }
        }
        if (!hit) return std::nullopt;
        cur = t;
    }
    return dirs;
}

// pathfinding.py:409-414. a, b may be negative: Python's % and //. w == 0 raises ZeroDivisionError there.
int torus_dist(const mapping::Map& m, int a, int b)
{
    const int w = m.w, h = m.h;
    if (w == 0) throw std::domain_error("torus_dist: integer division or modulo by zero");
    const int dx = std::abs(py_mod(a, w) - py_mod(b, w));
    const int dy = std::abs(py_floordiv(a, w) - py_floordiv(b, w));
    return std::min(dx, w - dx) + std::min(dy, h - dy);
}

// C++ only (#13). Every directed slot with edge 3 and nbr >= 0 is a linked portal side: entry slot >> 2,
// exit nbr, 1 step. A slot with nbr -2 (other end unknown) or -1 is skipped. A third endpoint seen for one
// id keeps its geometric nbr (mapping links only [0] and [1]): it is collected like a portal, but a step to
// a neighbour never beats walking, so it never lowers a guess. Costs start at 1 + torus_dist(exit, target)
// and are relaxed through other portals (exit -> entry on foot, then that portal's cost) until nothing
// changes: Bellman-Ford with non-negative steps, at most k rounds for k slots. Then every slot whose cost
// is >= torus_dist(entry, target) is dropped (it can't beat walking from any tile, nor help another
// chain). Slots of one tile are adjacent in slot order, so the smallest cost per entry is a running min.
// No linked portal (or none that helps): empty. target must be a tile (>= 0). A 0-wide Map has no slots: empty.
std::vector<std::pair<int, int>> portal_costs(const mapping::Map& m, int target)
{
    std::vector<int> entry, exit, cost;
    const int slots = static_cast<int>(m.edge.size());
    for (int s = 0; s < slots; ++s) {
        const int x = m.nbr[static_cast<std::size_t>(s)];
        if (m.edge[static_cast<std::size_t>(s)] != 3 || x < 0) continue;
        entry.push_back(s >> 2);
        exit.push_back(x);
        cost.push_back(1 + torus_dist(m, x, target));
    }
    const std::size_t k = entry.size();
    for (bool changed = true; changed;) {
        changed = false;
        for (std::size_t s = 0; s < k; ++s)
            for (std::size_t q = 0; q < k; ++q) {
                const int c = 1 + torus_dist(m, exit[s], entry[q]) + cost[q];
                if (c < cost[s]) {
                    cost[s] = c;
                    changed = true;
                }
            }
    }
    std::vector<std::pair<int, int>> out;
    for (std::size_t s = 0; s < k; ++s) {
        if (cost[s] >= torus_dist(m, entry[s], target)) continue;
        if (!out.empty() && out.back().first == entry[s])
            out.back().second = std::min(out.back().second, cost[s]);
        else
            out.emplace_back(entry[s], cost[s]);
    }
    return out;
}

// C++ only (#13). min(torus_dist(idx, target), torus_dist(idx, e) + c for (e, c) in costs): empty costs give
// torus_dist exactly. Occupancy is ignored (a blocked exit still gives a lower bound). Admissible and
// consistent when costs comes from portal_costs(m, target): a grid step changes every term by at most 1,
// and a portal hop e -> x has h(e) <= its cost <= 1 + h(x).
int portal_h(const mapping::Map& m, int idx, int target, const std::vector<std::pair<int, int>>& costs)
{
    int best = torus_dist(m, idx, target);
    for (const auto& [e, c] : costs)
        if (c < best) best = std::min(best, torus_dist(m, idx, e) + c);
    return best;
}

// pathfinding.py:417-483. The heap holds (f, -g, idx) tuples, all distinct (a tile is pushed again only
// with a smaller g), so a min priority_queue pops them in heapq's order. g, parent and closed are
// lookup-only. A dragon seen this round always blocks the first step (max(max_age, 0)).
std::tuple<int, std::optional<std::vector<int>>> astar(const mapping::Map& m, int start, int target, int now,
                                                       int max_age, int max_nodes)
{
    using Result = std::tuple<int, std::optional<std::vector<int>>>;
    if (start < 0 || target < 0) return Result(UNREACHABLE, std::nullopt);
    if (start == target) return Result(FOUND, std::vector<int>{});
    const std::vector<int>& nbr = m.nbr;
    std::unordered_map<int, int> g{{start, 0}};
    std::unordered_map<int, std::tuple<int, int>> parent{{start, std::tuple<int, int>(-1, -1)}};
    std::unordered_set<int> closed;
    using Node = std::tuple<int, int, int>;        // (f, -g, idx): equal f pops the deeper node first
    std::priority_queue<Node, std::vector<Node>, std::greater<Node>> heap;
    heap.emplace(torus_dist(m, start, target), 0, start);
    int expanded = 0;
    while (!heap.empty()) {
        const int ng = std::get<1>(heap.top());
        int cur = std::get<2>(heap.top());
        heap.pop();
        if (closed.count(cur) != 0) continue;
        expanded += 1;
        if (0 <= max_nodes && max_nodes < expanded) return Result(TOO_COSTLY, std::nullopt);
        if (cur == target) {
            std::vector<int> dirs;
            while (cur != start) {
                const auto [p, d] = parent.at(cur);
                cur = p;
                dirs.push_back(d);
            }
            std::reverse(dirs.begin(), dirs.end());
            return Result(FOUND, std::move(dirs));
        }
        closed.insert(cur);
        const int t = 1 - ng;
        const int base = cur * 4;
        for (int d = 0; d < 4; ++d) {
            const int nxt = py_at(nbr, base + d);
            if (nxt < 0 || closed.count(nxt) != 0) continue;
            const auto gi = g.find(nxt);
            if (t >= (gi == g.end() ? t + 1 : gi->second)) continue;
            // a dragon seen this round is still there for our first step (collisions are
            // checked before anything moves); later steps follow max_age
            if (!can_enter(m, nxt, t, now, t > 1 ? max_age : std::max(max_age, 0))) continue;
            g[nxt] = t;
            parent[nxt] = std::tuple<int, int>(cur, d);
            heap.emplace(t + torus_dist(m, nxt, target), -t, nxt);
        }
    }
    return Result(UNREACHABLE, std::nullopt);
}

// pathfinding.py:486-560. Like astar, with can_enter (max_age 0, our real body) inlined as in Python.
// The guess h is portal_h (#13, C++ only): torus_dist, or less through a known linked portal that beats
// walking (portal_costs, once per call). With no such portal it is torus_dist, inlined as in Python, so
// the answers are Python's. h stays consistent, so a closed tile never needs reopening. The best partial
// step is the expanded tile (not the start) with the smallest (h, -g) = (f - g, -g), so it ranks by the
// same h; compared with a strict <, so the first expanded wins a tie. target % w / target // w raise
// ZeroDivisionError for a 0-wide map in Python: std::domain_error here.
int astar_toward(const mapping::Map& m, int start, int target, int now, const std::function<bool(int)>& goal,
                 int max_nodes, const std::set<int>* avoid_first)
{
    if (start < 0 || target < 0) return -1;
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& occ = m.occ;
    const std::vector<int>& last_seen = m.last_seen;
    const std::vector<int>& self_seq = m.self_seq;
    const int head_seq = m.head_seq, my_len = m.my_length;
    const std::set<int>& reserved = m.reserved;
    const int w = m.w, h = m.h;
    if (w == 0) throw std::domain_error("astar_toward: integer division or modulo by zero");
    const int tx = py_mod(target, w), ty = py_floordiv(target, w);
    const std::vector<std::pair<int, int>> costs = portal_costs(m, target);
    std::unordered_map<int, int> g{{start, 0}};
    std::unordered_map<int, int> first{{start, -1}};
    std::unordered_set<int> closed;
    using Node = std::tuple<int, int, int>;        // (f, -g, idx): equal f pops the deeper node first
    std::priority_queue<Node, std::vector<Node>, std::greater<Node>> heap;
    heap.emplace(portal_h(m, start, target, costs), 0, start);
    int best = -1;                                   // partial answer: first dir, (h, -g)
    std::optional<std::tuple<int, int>> best_key;
    int expanded = 0;
    const bool avoid = avoid_first != nullptr && !avoid_first->empty();
    while (!heap.empty()) {
        const auto [f, ng, cur] = heap.top();
        heap.pop();
        if (closed.count(cur) != 0) continue;
        expanded += 1;
        if (expanded > max_nodes) break;
        if (cur != start) {
            if (goal(cur)) return first.at(cur);
            const std::tuple<int, int> key(f + ng, ng);      // h = f - g
            if (!best_key || key < *best_key) {
                best = first.at(cur);
                best_key = key;
            }
        }
        closed.insert(cur);
        const int t = 1 - ng;
        const int fc = first.at(cur);
        const int base = cur * 4;
        for (int d = 0; d < 4; ++d) {
            const int nxt = py_at(nbr, base + d);
            if (nxt < 0 || closed.count(nxt) != 0) continue;
            const auto gi = g.find(nxt);
            if (t >= (gi == g.end() ? t + 1 : gi->second)) continue;
            if (t == 1 && avoid && avoid_first->count(nxt) != 0) continue;
            const std::size_t ni = static_cast<std::size_t>(nxt);
            const int sq = self_seq[ni];                         // can_enter, inlined
            if (sq >= 0 && my_len - (head_seq - sq) >= t) continue;
            if (occ[ni] != 0 && now - last_seen[ni] <= 0) continue;
            if (!reserved.empty() && reserved.count(nxt) != 0) continue;
            g[nxt] = t;
            first[nxt] = t == 1 ? d : fc;
            int hn;                                              // portal_h; torus_dist inlined without portals
            if (costs.empty()) {
                const int dx = std::abs(py_mod(nxt, w) - tx);
                const int dy = std::abs(py_floordiv(nxt, w) - ty);
                hn = std::min(dx, w - dx) + std::min(dy, h - dy);
            } else {
                hn = portal_h(m, nxt, target, costs);
            }
            heap.emplace(t + hn, -t, nxt);
        }
    }
    return best;
}

}  // namespace pathfinding
