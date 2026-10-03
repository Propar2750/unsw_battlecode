// Port of routes.py. Spec docs/specs/cpp-port/routes.md.
#include "routes.hpp"
#include "hyperparameters.hpp"
#include <algorithm>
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

}  // namespace routes
