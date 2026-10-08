// Port of routes.py. Spec docs/specs/cpp-port/routes.md.
#include "routes.hpp"
#include "checks.hpp"
#include "config.hpp"
#include "hyperparameters.hpp"
#include "movement.hpp"
#include "pearls.hpp"
#include "policy.hpp"
#include "safety.hpp"
#include <algorithm>
#include <functional>
#include <set>
#include <stdexcept>
#include <string>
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
    bool portal, bool claims)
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
    // P1 (spec 2026-10-06-sprint-checks-41 §6.1): enemy + friendly always; portal_check only outside a pocket
    ::checks::Spec first = ::checks::no_room(pol);
    first.portal = portal;
    for (int k = lo; k < hi; ++k) {
        const int d = k - lo;   // enumerate's index within the slice
        const int n = m.nbr[static_cast<std::size_t>(k)];
        if (!::checks::checks(m, first, body_tiles, head, d, now, pol).ok()) avoid.insert(n);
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

std::optional<Route> plan(const mapping::Map& m, int head, int now, const std::vector<int>& body_tiles, bool in_pocket,
                          bool can_split_later, const policy::Policy& pol)
{
    checks = escape_fails = 0;
    no_pearl = true;
    if (head < 0 || body_tiles.empty() || m.pearl_tiles.empty()) return std::nullopt;
    // s is held by shared_ptr: it may be the cached Search, which a later bfs on its key resumes in place
    const auto [s, cands] = candidates(m, head, now, body_tiles, pol, !in_pocket, !in_pocket);
    if (cands.empty()) return std::nullopt;
    no_pearl = false;
    const int need = in_pocket ? 1 : hp::POCKET_MIN_PEARLS;
    const int max_checks = hp::ROUTE_CHECKS, max_walks = hp::ROUTE_WALKS;
    Legs legs;
    std::set<std::vector<int>> seen;
    PyDict<int, std::set<int>> on_way;   // tiles passed on the way to each candidate: set(path_tiles(c)[:-1])
    for (const int c : cands) {
        std::vector<int> tiles = s->path_tiles(c).value();
        if (!tiles.empty()) tiles.pop_back();
        on_way.set(c, std::set<int>(tiles.begin(), tiles.end()));
    }
    int walks = 0;
    std::optional<Route> best;
    // spec 2026-10-08-friendly-shared-exit: today's answer, the best by today's key (kind != FOG, score, pearls) of the
    // routes today's loop would have looked at (today_done: today's early stop has fired). Returned when every route
    // that passes is flagged, and named by the DEBUG SHARED line.
    std::optional<Route> today;
    bool today_done = false;
    const ::checks::Spec full = ::checks::full(pol);   // the queen: E4 F0 R3; a normal dragon: E1 F1 R1
    for (const auto& [est, r_, nrank_, seq] : ranked(m, *s, cands)) {
        if (walks >= max_walks || checks >= max_checks) break;
        if (today && today->kind != FOG && est < today->score) today_done = true;   // today's loop would stop here
        // a FOG best doesn't stop the search early: keep looking for a route with room until the budget runs out;
        // nor does a flagged best (spec 2026-10-08-friendly-shared-exit): keep looking for an unflagged one
        if (best && !best->shared && best->kind != FOG && est < best->score) break;
        if (seq.size() > 1) {
            const std::set<int>& ow = on_way.get(seq[0]);
            bool disjoint = true;
            for (std::size_t i = 1; i < seq.size(); ++i)
                if (ow.count(seq[i]) != 0) disjoint = false;
            if (!disjoint) continue;   // a later pearl is eaten on the way to the first: walk() says None
        }
        walks += 1;
        std::optional<Walk> w = walk(m, *s, seq, body_tiles, now, legs, pol.cross_portals);
        if (!w) continue;
        auto& [k, steps, final, walked] = *w;
        const bool isnew = seen.count(final) == 0;   // key = tuple(final)
        if (isnew) {
            seen.insert(final);
            checks += 1;
        }
        // the route's directions: tiles_to_dirs(...) or [s.first[seq[0]]], falling back on None and on []
        auto route_dirs = [&]() {
            std::optional<std::vector<int>> dirs = pathfinding::tiles_to_dirs(m, head, walked);
            return (dirs && !dirs->empty()) ? std::move(*dirs) : std::vector<int>{s->first.get(seq[0])};
        };
        int kind = ROOM;
        double score = 0.0;
        // P2: the raw code at full(pol).room (the queen's R3 takes ROOM only; spec 2026-10-06-sprint-checks-41 §6.1)
        const int code = safety::safe_check(m, final, {}, now, false, full.room, pol);
        if (code == safety::ROOM) {
            if (steps == 0) throw std::domain_error("ZeroDivisionError: division by zero");
            score = static_cast<double>(k) / static_cast<double>(steps);
        } else if (full.room == ::checks::Room::R3) {
            if (config::DEBUG)   // RERANK route <now> <first target x,y> r3 <raw room code> (spec §11)
                ::checks::log.push_back(PyLogLine{std::string("RERANK route"), now, m.xy_str(seq[0]),
                                                  std::string("r3"), code});
            continue;   // the queen: no POCKET or FOG route (P2)
        } else {
            bool pocket = false;
            if (k >= need && can_split_later) {
                pocket = safety::escape_check(m, final, now, full.room, pol);
                // escape_fails += new (an int plus a bool): counted as before FOG routes, also when a fogged
                // end state rejected here goes on to become a FOG route below
                if (!pocket) escape_fails += isnew ? 1 : 0;
            }
            if (pocket) {
                kind = POCKET;
                score = static_cast<double>(k - 2) / static_cast<double>(steps + 1);
            } else if (code == safety::UNCERTAIN_DEAD_END) {
                if (steps == 0) throw std::domain_error("ZeroDivisionError: division by zero");
                kind = FOG;   // spec 2026-10-04-routes-absorb-nearest §2: a fogged end state
                score = static_cast<double>(k) / static_cast<double>(steps);
            } else {
                continue;   // DEAD_END, and not a pocket
            }
        }
        // (kind != FOG, score, pearls), highest wins: any ROOM or POCKET route beats any FOG route. Spec
        // 2026-10-08-friendly-shared-exit: the full key is (not flagged, kind != FOG, score, pearls), the flag being
        // this turn's plan's; while best is flagged, a route that loses on today's key still gets its turn plan
        const auto key = std::make_tuple(kind != FOG, score, k);
        if (best && !best->shared && !(key > std::make_tuple(best->kind != FOG, best->score, best->pearls)))
            continue;   // not better: no turn plan needed
        // This turn's sprint must pass its checks (spec 2026-10-06-sprint-checks-41 §6.1's table). Its end gets the
        // room check (full: R1, the queen's R3) on the queen's ROOM routes (S1) and on FOG routes (S10, the old FOG
        // gate). It gets none (enemy + friendly + pacing only) on a POCKET route, on a ROOM route inside a pocket (S6)
        // and, as before #41, on a normal dragon's ROOM route (S5). S5's room check was reverted on 2026-10-07 at the
        // user's request ("Change the Room routes check to the pre change era."): a partial sprint along a ROOM route
        // can end where the room search finds no way back, though the route leaves that spot next turn.
        const bool no_room = kind == POCKET || (kind == ROOM && (in_pocket || &pol != &policy::QUEEN));
        std::vector<int> path = route_dirs();
        movement::TurnPlan turn = movement::plan_turn(m, body_tiles, head, path, now,
                                                      std::set<int>(seq.begin(), seq.end()),
                                                      no_room ? ::checks::no_room(pol) : full, pol);
        if (turn.steps.empty()) {
            if (config::DEBUG) {   // RERANK route <now> <first target x,y> <kind> <failed checks> (spec §11)
                const char* name = kind == ROOM ? "ROOM" : kind == POCKET ? "POCKET" : "FOG";
                ::checks::log.push_back(PyLogLine{std::string("RERANK route"), now, m.xy_str(seq[0]),
                                                  std::string(name), ::checks::fail_str(turn.failed)});
            }
            continue;   // skipped this turn: a poorer route may win
        }
        const bool shared = movement::plan_shared_exit(m, body_tiles, head, turn, now, pol);
        Route route(std::move(path), seq, kind, k, steps, final, score);
        route.turn = std::move(turn);
        route.shared = shared;
        if (!today_done && (!today || key > std::make_tuple(today->kind != FOG, today->score, today->pearls)))
            today = route;   // today's loop takes it
        if (best && !(std::make_tuple(!shared, kind != FOG, score, k) >
                      std::make_tuple(!best->shared, best->kind != FOG, best->score, best->pearls)))
            continue;
        best = std::move(route);
    }
    if (best && !best->shared) {
        if (config::DEBUG && today->shared)   // SHARED route <now> <first target x,y> skip (spec 2026-10-08)
            ::checks::log.push_back(PyLogLine{std::string("SHARED route"), now, m.xy_str(today->targets.at(0)),
                                              std::string("skip")});
        return best;
    }
    // every route that passes is flagged (or none passes): today's answer
    if (config::DEBUG && today)   // SHARED route <now> <first target x,y> take
        ::checks::log.push_back(PyLogLine{std::string("SHARED route"), now, m.xy_str(today->targets.at(0)),
                                          std::string("take")});
    return today;
}

}  // namespace routes
