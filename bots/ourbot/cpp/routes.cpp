// Port of routes.py. Spec docs/specs/cpp-port/routes.md.
#include "routes.hpp"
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
