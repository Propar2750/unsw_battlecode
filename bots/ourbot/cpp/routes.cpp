// Port of routes.py. Spec docs/specs/cpp-port/routes.md.
#include "routes.hpp"
#include "hyperparameters.hpp"
#include "pearls.hpp"
#include "safety.hpp"
#include <algorithm>
#include <functional>
#include <stdexcept>
#include <utility>

namespace routes {

Route::Route(std::vector<int> path_, std::vector<int> targets_, int kind_, int pearls_, int steps_,
             std::vector<int> final_, double score_)
{
    first_dir = path_.at(0);   // path[0]: IndexError on an empty path, before anything else is set
    path = std::move(path_);
    targets = std::move(targets_);
    kind = kind_;
    pearls = pearls_;
    steps = steps_;
    final = std::move(final_);
    score = score_;
}

std::tuple<std::shared_ptr<pathfinding::Search>, std::vector<int>> candidates(
    const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles, const policy::Policy& pol,
    bool friendly, bool claims)
{
    const int hb = head * 4;
    // m.nbr[hb:hb + 4] with Python's slice bounds (a negative start or stop counts from the end, then clamps)
    const int len = static_cast<int>(m.nbr.size());
    auto clamp = [len](int i) {
        if (i < 0) i += len;
        return i < 0 ? 0 : (i > len ? len : i);
    };
    const int lo = clamp(hb), hi = clamp(hb + 4);
    std::set<int> avoid;
    for (int k = lo; k < hi; ++k) {
        const int d = k - lo;   // enumerate's index within the slice
        const int n = m.nbr[static_cast<std::size_t>(k)];
        if ((friendly && safety::portal_check(d)) || safety::enemy_check(m, n, now, body_tiles, pol) ||
            (friendly && safety::friendly_check(m, n, now, body_tiles, pol)))
            avoid.insert(n);
    }
    std::shared_ptr<pathfinding::Search> s =
        pathfinding::bfs(m, head, now, {}, 0, 0, nullptr, false, {}, &avoid, pol.cross_portals);
    const int base = now - 1;
    const int cap = hp::ROUTE_CANDIDATES;
    std::vector<int> cands;
    // taken(idx, -1): pearls.claimed.get, or _NO_CLAIMS.get (always -1) without claims
    auto taken = [claims](int idx) {
        return (claims && pearls::claimed.contains(idx)) ? pearls::claimed.get(idx) : -1;
    };
    const pathfinding::Goal is_candidate = [&](int idx, int t) {
        if (m.pearl_tiles.count(idx) != 0 && m.probable_pearl(idx, base + t) && taken(idx) < now) {
            cands.push_back(idx);
            return static_cast<int>(cands.size()) >= cap;
        }
        return false;
    };
    s->run(is_candidate, hp::PEARL_RADIUS);
    return {s, cands};
}

std::vector<Ranked> ranked(const mapping::Map& m, const pathfinding::Search& s, const std::vector<int>& cands)
{
    const PyDict<int, int>& dist = s.dist;
    const int nc = static_cast<int>(cands.size());
    // pair: {(a, b): torus_dist(a, b) for a in cands for b in cands if a != b}, by candidate position.
    // pair_ok false where a == b: Python has no such key (a KeyError if a permutation asked for it).
    std::vector<std::vector<int>> pair(static_cast<std::size_t>(nc), std::vector<int>(static_cast<std::size_t>(nc), 0));
    std::vector<std::vector<bool>> pair_ok(static_cast<std::size_t>(nc), std::vector<bool>(static_cast<std::size_t>(nc), false));
    for (int i = 0; i < nc; ++i)
        for (int j = 0; j < nc; ++j) {
            const int a = cands[static_cast<std::size_t>(i)], b = cands[static_cast<std::size_t>(j)];
            if (a != b) {
                pair[static_cast<std::size_t>(i)][static_cast<std::size_t>(j)] = pathfinding::torus_dist(m, a, b);
                pair_ok[static_cast<std::size_t>(i)][static_cast<std::size_t>(j)] = true;
            }
        }
    PyDict<int, int> rank;                       // {c: i for i, c in enumerate(cands)}: the last index wins
    for (int i = 0; i < nc; ++i) rank.set(cands[static_cast<std::size_t>(i)], i);
    std::vector<Ranked> out;
    const int rmax = std::min(hp::ROUTE_MAX_PEARLS, nc);
    // itertools.permutations(cands, r): positions in lexicographic order
    std::vector<int> pos;
    std::vector<bool> used(static_cast<std::size_t>(nc), false);
    for (int r = 1; r <= rmax; ++r) {
        std::function<void()> rec = [&]() {
            if (static_cast<int>(pos.size()) == r) {
                std::vector<int> seq;
                seq.reserve(pos.size());
                for (const int p : pos) seq.push_back(cands[static_cast<std::size_t>(p)]);
                int steps = dist.get(seq[0]);    // dist[seq[0]]: KeyError if unreached
                for (int i = 1; i < r; ++i) {
                    const auto pi = static_cast<std::size_t>(pos[static_cast<std::size_t>(i - 1)]);
                    const auto pj = static_cast<std::size_t>(pos[static_cast<std::size_t>(i)]);
                    if (!pair_ok[pi][pj]) throw std::out_of_range("KeyError: pair");
                    steps += pair[pi][pj];
                }
                if (steps == 0) throw std::domain_error("ZeroDivisionError: division by zero");
                const double est = static_cast<double>(r) / static_cast<double>(steps);
                out.emplace_back(est, r, -rank.get(seq[0]), std::move(seq));
                return;
            }
            for (int p = 0; p < nc; ++p) {
                if (used[static_cast<std::size_t>(p)]) continue;
                used[static_cast<std::size_t>(p)] = true;
                pos.push_back(p);
                rec();
                pos.pop_back();
                used[static_cast<std::size_t>(p)] = false;
            }
        };
        rec();
    }
    // out.sort(reverse=True): (est, r, -rank, seq) descending, seq compared lexicographically
    std::stable_sort(out.begin(), out.end(), [](const Ranked& x, const Ranked& y) { return x > y; });
    return out;
}

std::optional<std::vector<int>> _leg(const mapping::Map& m, int a, int b, int now, Legs& legs,
                                     const std::vector<int>* body_tiles, bool portals)
{
    static const pathfinding::VirtualBody _NO_BODY{std::vector<int>{}};   // routes.py:38
    const std::tuple<int, int> key(a, b);
    std::optional<pathfinding::VirtualBody> own;
    const pathfinding::VirtualBody* vb = nullptr;
    if (body_tiles == nullptr) {
        if (legs.contains(key)) return legs.get(key);
        vb = &_NO_BODY;
    } else {
        own.emplace(*body_tiles);
        vb = &*own;
    }
    const int cap = hp::ROUTE_LEG_MAX_TILES;
    int reached = 0;
    const pathfinding::Goal goal = [&reached, b, cap](int idx, int) {
        reached += 1;
        return idx == b || reached >= cap;
    };
    const std::shared_ptr<pathfinding::Search> ls =
        pathfinding::bfs(m, a, now, goal, pathfinding::torus_dist(m, a, b) + hp::ROUTE_LEG_SLACK, 0, vb, false, {},
                         nullptr, portals);
    std::optional<std::vector<int>> path = ls->found == b ? ls->path_tiles(b) : std::nullopt;
    if (body_tiles == nullptr) legs.set(key, path);
    return path;
}

int _advance(const mapping::Map& m, std::vector<int>& body, std::set<int>& eaten, const std::vector<int>& path, int t,
             int now)
{
    for (const int idx : path) {
        if (std::find(body.begin(), body.end(), idx) != body.end()) return -1;   // idx in body (tail included)
        t += 1;
        body.push_back(idx);
        if (eaten.count(idx) == 0 && m.probable_pearl(idx, now + t - 1))
            eaten.insert(idx);
        else
            body.erase(body.begin());   // del body[0]
    }
    return t;
}

std::optional<Walk> walk(const mapping::Map& m, const pathfinding::Search& s, const std::vector<int>& seq,
                         const std::vector<int>& body_tiles, int now, Legs& legs, bool portals)
{
    std::vector<int> body(body_tiles);
    std::set<int> eaten;
    std::vector<int> walked;
    int t = 0;
    int cur = -1;
    for (std::size_t i = 0; i < seq.size(); ++i) {
        const int p = seq[i];
        if (eaten.count(p) != 0) return std::nullopt;
        std::vector<int> path;
        if (i == 0) {
            path = s.path_tiles(p).value();   // None would crash in Python's _advance (TypeError)
            t = _advance(m, body, eaten, path, t, now);
        } else {
            std::optional<std::vector<int>> leg = _leg(m, cur, p, now, legs, nullptr, portals);
            if (!leg) return std::nullopt;     // ignoring our body can only help: round it can't reach p either
            path = std::move(*leg);
            std::vector<int> b2(body);
            std::set<int> e2(eaten);
            int nt = _advance(m, b2, e2, path, t, now);
            if (nt < 0) {
                leg = _leg(m, cur, p, now, legs, &body, portals);
                if (!leg) return std::nullopt;
                path = std::move(*leg);
                b2 = body;
                e2 = eaten;
                nt = _advance(m, b2, e2, path, t, now);
            }
            body = std::move(b2);
            eaten = std::move(e2);
            t = nt;
        }
        if (t < 0) return std::nullopt;
        walked.insert(walked.end(), path.begin(), path.end());
        cur = p;
    }
    return Walk(static_cast<int>(eaten.size()), t, std::move(body), std::move(walked));
}

}  // namespace routes
