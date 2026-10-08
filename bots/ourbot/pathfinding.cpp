// Port of pathfinding.py (module spec docs/specs/cpp-port/pathfinding.md). Functions in the Python file's
// order; every line mirrors its Python counterpart (file:line in the comments).
#include "pathfinding.hpp"
#include "hyperparameters.hpp"
#include <algorithm>
#include <cstddef>
#include <cstdlib>
#include <functional>
#include <limits>
#include <queue>
#include <stdexcept>
#include <unordered_map>
#include <unordered_set>
#include <utility>

namespace pathfinding {

// pathfinding.py:57-74. A negative idx wraps once like Python list indexing (idx -1 is the last tile); still out
// of range throws (IndexError). The wrapped index goes to is_self / self_index / occ / last_seen, while
// body.seg.get and m.reserved see the raw idx, as in Python. Real callers pass idx >= 0 (a tile from nbr).
// allies_open: a dragon tile seen within max_age blocks only if its team bit is not m.my_team.
bool can_enter(const mapping::Map& m, int idx, int t, int now, int max_age, const VirtualBody* body,
               bool allies_open)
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
    const int v = m.occ[i];
    if (v != 0 && now - m.last_seen[i] <= max_age && !(allies_open && ((v >> 1) & 1) == m.my_team)) return false;
    return m.reserved.count(idx) == 0;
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

// spec 2026-10-08-spawn-tiebreak. One step of the path is one free sprint step: with k = free_steps(L) steps a turn,
// step s is made in turn j = ceil(s/k), and turn j ends round now + j - 1. The tile is under the body (head or one of
// the L - 1 segments behind it) at the end of every turn j with s <= k*j <= s + L - 1. A pearl spawns before the
// round's first turn, so a spawn due in round now + j is blocked by the body at the end of turn j: the window is
// now + ceil(s/k) <= ns <= now + floor((s + L - 1)/k). ns <= now (spawned or stale), 0 (unknown) and -1 (never) are
// never blocked. L is the turn-start length (pearls eaten on the way are ignored); L <= 0 gives an empty window.
// Floor division throughout (py_floordiv), so a nonsense s or L can't misround; ceil(a/k) = -floor(-a/k).
int spawn_penalty(const mapping::Map& m, int tile, int s, int now)
{
    const int ns = m.next_spawn[static_cast<std::size_t>(tile)];
    if (ns <= 0 || ns <= now) return 0;
    const int L = m.my_length;
    const int k = free_steps(L);                     // >= 1
    const int lo = now - py_floordiv(-s, k);         // now + ceil(s/k): the turn the step is made
    const int hi = now + py_floordiv(s + L - 1, k);  // the last turn the body still covers the tile
    return lo <= ns && ns <= hi ? 1 : 0;
}

namespace {
// pathfinding.py:320-321, _SKIP: the edge codes Search does not follow, by (known_only, portals). `any`
// false is Python's None ((False, True)): no edge is read at all. Codes: 0 unseen, 3 portal. A skipped 3 whose
// exit is seen this round is still followed (spec 2026-10-09-queen-seen-portals; Search's two loops check it).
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
               const std::set<int>* avoid_first, bool portals, bool allies_open, bool timed_bodies)
    : m(&m), start(start), now(now), max_age(max_age), body(body), known_only(known_only), portals(portals),
      allies_open(allies_open), timed_bodies(timed_bodies)
{
    dist.set(start, 0);
    parent.set(start, std::tuple<int, int>(-1, -1));
    first.set(start, -1);
    order.push_back(start);
    if (body == nullptr && !known_only) pen.set(start, 0);   // spec 2026-10-08-spawn-tiebreak: weighted only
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
    const bool weighted = body == nullptr && !known_only;    // spec 2026-10-08-spawn-tiebreak
    if (queue.empty()) throw std::out_of_range("pop from an empty deque");
    queue.pop_front();
    for (int d = 0; d < 4; ++d) {
        const int nxt = py_at(nbr, base + d);
        if (nxt < 0) {
            if (nxt == -2 && unlinked_unseen) unseen_skipped = true;
            continue;
        }
        if (edge != nullptr && in_skip(skip, py_at(*edge, base + d))) {
            const int code = py_at(*edge, base + d);
            if (code == 0) unseen_skipped = true;    // only known_only skips code 0
            // spec 2026-10-09-queen-seen-portals: without portals, a linked portal whose exit is seen now is open
            if (code != 3 || !mm.portal_exit_seen(base + d, now)) continue;
        }
        if (avoid.count(nxt) != 0 || dist.contains(nxt) || !can_enter(mm, nxt, 1, now, max_age, body, allies_open))
            continue;
        dist.set(nxt, 1);
        parent.set(nxt, std::tuple<int, int>(start, d));
        first.set(nxt, d);
        if (weighted) pen.set(nxt, spawn_penalty(mm, nxt, 1, now));   // one parent each: no choice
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
// Weighted (body nullptr, not known_only; spec 2026-10-08-spawn-tiebreak): a tile reached again from the layer before
// it switches to the new parent when that route has strictly fewer spawn_penalty tiles (a tie keeps the earlier,
// N/E/S/W BFS-order route), and a found tile does not return mid-layer: the rest of cur's layer is expanded first
// (no goal / cross calls, found is set), so the found tile's parent is final. Tiles join order / queue in the order a
// resumed run would have added them, so a later goal sees the same sequence; only parent / first / pen differ from an
// unweighted run. One gap: a later run's cross is never asked about edges out of that finished remainder (an
// unweighted run would ask on resume); no bot caller passes a cross to a weighted Search. A run stops only at a layer
// boundary (max_dist, a found layer finished, the goal pre-scan), so no relaxation is ever cut short.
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
    // timed bodies (spec 2026-10-05-room-timed-bodies): a dragon cell opens at depth t once now + t >= vacate + slack
    const bool timed = timed_bodies;
    const std::vector<int>& vacate = mm.vacate;
    const int slack = hp::BODY_VACATE_SLACK;
    const bool real = body == nullptr;
    // is_self and my_length - self_index > t - 1 together reduce to s >= 0 and
    // my_length - (head_seq - s) > t - 1 (pathfinding.py:267-270)
    const std::vector<int>& self_seq = mm.self_seq;
    const int head_seq = mm.head_seq, my_len = mm.my_length;
    const int blen = real ? 0 : body->length;
    const int my_team = mm.my_team;
    const bool open_allies = allies_open;
    const bool weighted = real && !known_only;      // spec 2026-10-08-spawn-tiebreak
    int found_t = -1;                               // weighted: the layer (step) being finished after a find
    while (!queue.empty()) {
        const int cur = queue.front();
        const int t = dist.get(cur) + 1;
        if (found >= 0 && t != found_t) return *this;   // weighted: the found layer is finished
        if (0 <= max_dist && max_dist < t) break;    // leave cur queued for a later, deeper query
        queue.pop_front();
        const int tm1 = t - 1;
        const int base = cur * 4;
        const int fc = first.get(cur);
        const int pc = weighted ? pen.get(cur) : 0;
        for (int d = 0; d < 4; ++d) {
            const int nxt = py_at(nbr, base + d);
            if (nxt < 0) {
                if (nxt == -2 && unlinked_unseen) unseen_skipped = true;   // an unlinked portal leads somewhere unseen
                continue;
            }
            if (edge != nullptr && in_skip(skip, py_at(*edge, base + d))) {
                const int code = py_at(*edge, base + d);
                if (code == 0) unseen_skipped = true;                       // an unseen edge was left out
                // (or, without portals, a portal edge, unless its exit is seen this round: spec
                // 2026-10-09-queen-seen-portals; nxt >= 0 here, so it is linked)
                if (code != 3 || !mm.portal_exit_seen(base + d, now)) continue;
            }
            if (dist.contains(nxt)) {
                if (cross && found < 0 && cross(cur, nxt)) found = nxt;
                // weighted: same layer, not yet expanded. It was enterable at step t (the own-body / occupancy /
                // reserved tests depend on nxt and t only), so only the route is compared; pc >= pen[nxt] can't win.
                if (weighted && dist.get(nxt) == t) {
                    const int pn = pen.get(nxt);
                    if (pc < pn) {
                        const int c = pc + spawn_penalty(mm, nxt, t, now);
                        if (c < pn) {
                            parent.set(nxt, std::tuple<int, int>(cur, d));
                            first.set(nxt, fc < 0 ? d : fc);
                            pen.set(nxt, c);
                        }
                    }
                }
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
            if (occ[ni] != 0 && now - last_seen[ni] <= max_age &&
                !(open_allies && ((occ[ni] >> 1) & 1) == my_team) &&
                !(timed && vacate[ni] != 0 && now + t >= vacate[ni] + slack))
                continue;                                    // allies_open: only an enemy blocks; timed: not yet vacated
            if (!reserved.empty() && reserved.count(nxt) != 0) continue;   // the ring round our queen's head
            dist.set(nxt, t);
            parent.set(nxt, std::tuple<int, int>(cur, d));
            first.set(nxt, fc < 0 ? d : fc);
            if (weighted) pen.set(nxt, pc + spawn_penalty(mm, nxt, t, now));
            order.push_back(nxt);
            queue.push_back(nxt);
            if (goal && found < 0 && goal(nxt, t)) found = nxt;
        }
        if (found >= 0) {
            if (!weighted) return *this;
            found_t = t;                            // finish this layer first (spec 2026-10-08-spawn-tiebreak)
        }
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

// pathfinding.py:417-483. The heap holds (f, -g, idx) tuples, all distinct (a tile is pushed again only
// with a smaller g), so a min priority_queue pops them in heapq's order. g, parent and closed are
// lookup-only. A dragon seen this round always blocks the first step (max(max_age, 0)). ignore_dragons: can_enter
// gets a max_age below any age (now - last_seen >= -1 > INT_MIN), so no occ tile blocks; is_self and m.reserved
// are checked as before.
std::tuple<int, std::optional<std::vector<int>>> astar(const mapping::Map& m, int start, int target, int now,
                                                       int max_age, int max_nodes, bool ignore_dragons)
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
            const int age = ignore_dragons ? std::numeric_limits<int>::min() : t > 1 ? max_age : std::max(max_age, 0);
            if (!can_enter(m, nxt, t, now, age)) continue;
            g[nxt] = t;
            parent[nxt] = std::tuple<int, int>(cur, d);
            heap.emplace(t + torus_dist(m, nxt, target), -t, nxt);
        }
    }
    return Result(UNREACHABLE, std::nullopt);
}

// pathfinding.py:486-560. Like astar, with can_enter (max_age 0, our real body) and torus_dist inlined
// as in Python. The best partial step is the expanded tile (not the start) with the smallest (h, -g),
// compared with a strict <, so the first expanded wins a tie. target % w / target // w raise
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
    std::unordered_map<int, int> g{{start, 0}};
    std::unordered_map<int, int> first{{start, -1}};
    std::unordered_set<int> closed;
    using Node = std::tuple<int, int, int>;        // (f, -g, idx): equal f pops the deeper node first
    std::priority_queue<Node, std::vector<Node>, std::greater<Node>> heap;
    heap.emplace(torus_dist(m, start, target), 0, start);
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
            const int dx = std::abs(py_mod(nxt, w) - tx);       // torus_dist, inlined
            const int dy = std::abs(py_floordiv(nxt, w) - ty);
            heap.emplace(t + std::min(dx, w - dx) + std::min(dy, h - dy), -t, nxt);
        }
    }
    return best;
}

}  // namespace pathfinding
