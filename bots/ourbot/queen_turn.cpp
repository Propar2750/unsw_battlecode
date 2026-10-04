// Port of queen_turn.py. Spec docs/specs/cpp-port/queen_turn.md.
#include "queen_turn.hpp"
#include "actions.hpp"
#include "config.hpp"
#include "defense.hpp"
#include "explorer.hpp"
#include "fallback.hpp"
#include "hyperparameters.hpp"
#include "movement.hpp"
#include "patrol.hpp"
#include "pearls.hpp"
#include "policy.hpp"
#include "pyutil.hpp"
#include "routes.hpp"
#include "safety.hpp"
#include "splitting.hpp"
#include <algorithm>
#include <optional>
#include <set>
#include <stdexcept>
#include <tuple>

namespace queen_turn {

namespace {
const policy::Policy& POL = policy::QUEEN;

// _CODE_RANK (queen_turn.py:80): a dict lookup; any other code is a KeyError.
int _code_rank(int code)
{
    if (code == safety::ROOM) return 0;
    if (code == safety::UNKNOWN_NO_PATH) return 1;
    if (code == safety::NO_WAY_BACK) return 2;
    throw std::out_of_range("_CODE_RANK");
}
}  // namespace

void _load_rest()
{
    if (_rest) return;
    _rest = true;   // the lazy imports and gc calls have no C++ counterpart
}

std::string execute_turn(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now)
{
    const bool fresh = _first;
    _first = false;
    if (!fresh) _load_rest();   // every turn but the first: planning modules
    const unswbc::Position pos = ct.get_position();
    const int head = m.idx(pos.x, pos.y);
    const std::vector<int>& tiles = body.tiles;
    const int heading = movement::DIR_INT[ct.get_dir()];
    if (fresh) return first_turn(ct, m, tiles, head, now, heading);
    if (defense::defend(ct, m, body, now)) return "defense";
    if (head >= 0 && !tiles.empty()) {
        if (now < hp::QUEEN_SPLIT_UNTIL_ROUND) {
            const int k = splitting::decide(ct, m, body, now, POL);
            if (k != 0 && _split_safe(m, tiles, head, k, now)) {
                if (config::DEBUG) ct.output_log("QUEEN split", now, k, ct.get_length());
                actions::split(ct, k);
                return "split";
            }
        }
        if (hp::ROUTES) {
            const std::optional<routes::Route> r = routes::plan(m, head, now, tiles, false, false, POL);
            if (r.has_value() &&
                !movement::sprint(ct, m, tiles, head, r->path, now,
                                  std::set<int>(r->targets.begin(), r->targets.end()), false, POL)
                     .empty())
                return "route";
        }
        // routes.no_pearl: no candidate in the plan just run, so find_nearest_pearl would find
        // none either: skip it (spec docs/specs/2026-10-03-cpu-cuts.md §D2)
        pearls::PearlResult t;
        if (!(hp::ROUTES && routes::no_pearl)) t = pearls::find_nearest_pearl(m, head, now, tiles, POL);
        if (!t.has_value()) t = pearls::find_remembered_pearl(m, head, now, tiles, POL);
        if (t.has_value() &&
            !movement::sprint(ct, m, tiles, head, std::get<2>(*t), now, std::set<int>{std::get<0>(*t)}, false, POL)
                 .empty())
            return "pearl";
        if (hp::EXPLORE) {
            const std::optional<std::vector<int>> p = explorer::explore_dir(m, tiles, head, now, heading, POL);
            if (p.has_value() && !p->empty() &&
                !movement::sprint(ct, m, tiles, head, *p, now, std::set<int>{}, true, POL).empty())
                return "explore";
        }
        if (_patrol(ct, m, tiles, head, now)) return "patrol";
        if (_idle(ct, m, tiles, head, now, heading)) return "idle";
    }
    return _fallback(ct, m, tiles, head, now, heading);
}

bool _split_safe(const mapping::Map& m, const std::vector<int>& tiles, int head, int k, int now)
{
    if (head < 0 || tiles.empty()) return false;
    // [-1] + tiles[k:-1] with Python slice bounds (tiles is non-empty here)
    const int n = static_cast<int>(tiles.size());
    int lo = k < 0 ? std::max(k + n, 0) : std::min(k, n);
    const int hi = n - 1;
    std::vector<int> body{-1};
    for (int i = lo; i < hi; ++i) body.push_back(tiles[static_cast<std::size_t>(i)]);
    return !safety::enemy_check(m, head, now, body, POL);
}

bool _patrol(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head, int now)
{
    const auto pt = patrol::target(m, tiles, head, now, ct.get_length(), POL);
    if (!pt.has_value()) return false;
    const int t = std::get<0>(*pt);
    const std::vector<int>& path = std::get<1>(*pt).value();   // never None (a reached tile); None: TypeError
    const std::vector<int> k = movement::sprint_steps(m, tiles, head, path, now, std::set<int>{t}, true, POL);
    if (k.empty()) return false;
    if (config::DEBUG)
        ct.output_log("PATROL", now, t, "eat=" + std::to_string(std::max(now, py_at(m.next_spawn, t))),
                      "d=" + std::to_string(path.size()));
    if (k.size() == 1) {
        movement::step(ct, m, head, k[0], now, POL);
    } else {
        std::vector<unswbc::Direction> dirs;
        for (int d : k) dirs.push_back(py_at(movement::DIRS, d));
        actions::moves(ct, dirs);
    }
    return true;
}

bool _idle(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head, int now,
           int heading)
{
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& pearl = m.pearl;
    const std::set<int>& pearl_tiles = m.pearl_tiles;
    int spare = -1;
    for (int d : {heading, (heading + 1) & 3, (heading + 3) & 3}) {
        if (!movement::can_move(m, head, d, now, POL)) continue;
        const int n = py_at(nbr, head * 4 + d);
        if (safety::enemy_check(m, n, now, tiles, POL)) continue;
        if (safety::safe_check(m, tiles, {n}, now, py_at(pearl, n) != 0, POL) != safety::ROOM) continue;
        if (pearl_tiles.count(n) != 0 && py_at(pearl, n) == 0) {
            if (spare < 0) spare = d;
            continue;
        }
        spare = d;
        break;
    }
    if (spare < 0) return false;
    if (config::DEBUG) ct.output_log("IDLE", now, spare);
    movement::step(ct, m, head, spare, now, POL);
    return true;
}

std::string first_turn(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head,
                       int now, int heading)
{
    if (head < 0) return "none";
    const int base = head * 4;
    const int order[4] = {heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3};
    std::vector<int> legal;
    for (int d : order)
        if (movement::can_move(m, head, d, now, POL)) legal.push_back(d);
    if (!legal.empty()) {
        std::vector<int> clear;
        for (int d : legal)
            if (!safety::enemy_check(m, py_at(m.nbr, base + d), now, tiles, POL)) clear.push_back(d);
        const std::vector<int>& pick = clear.empty() ? legal : clear;
        const std::vector<int>& pearl = m.pearl;
        int d = pick[0];   // next(..., pick[0]): the first pick onto a pearl, else pick[0]
        for (int c : pick) {
            const int n = py_at(m.nbr, base + c);
            if (n >= 0 && py_at(pearl, n) != 0) {
                d = c;
                break;
            }
        }
        movement::step(ct, m, head, d, now, POL);
        return "first";
    }
    return movement::trapped(ct, m, head, now, POL);
}

std::string _fallback(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head,
                      int now, int heading)
{
    int d = (head >= 0 && !tiles.empty()) ? fallback::fallback_dir(m, tiles, head, now, heading, true, POL) : -1;
    if (d >= 0) {
        movement::step(ct, m, head, d, now, POL);
        return "fallback";
    }
    if (d == fallback::SPLIT) {
        d = _least_risky(m, tiles, head, now);   // every step in an enemy's reach: run
        if (d >= 0) {
            if (config::DEBUG) ct.output_log("QUEEN fallback", now, "risky", d, ct.get_length());
            movement::step(ct, m, head, d, now, POL);
            return "risky";
        }
    }
    const std::string what = movement::trapped(ct, m, head, now, POL);   // 4.3-4.5
    if (what == "split" && config::DEBUG)
        ct.output_log("QUEEN fallback", now, "split", hp::QUEEN_FALLBACK_SPLIT, ct.get_length());
    return what;
}

int _least_risky(const mapping::Map& m, const std::vector<int>& tiles, int head, int now)
{
    if (head < 0) return -1;
    std::vector<int> legal;
    for (int d = 0; d < 4; ++d)
        if (movement::why_not(m, head, d, now, POL).empty()) legal.push_back(d);
    if (legal.empty() || tiles.empty()) return legal.empty() ? -1 : legal[0];
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& pearl = m.pearl;
    int best = -1;
    std::optional<std::tuple<bool, int, int>> best_key;
    for (int d : legal) {
        const int nxt = py_at(nbr, head * 4 + d);
        const auto [code, count] = safety::_safety(m, tiles, {nxt}, now, py_at(pearl, nxt) != 0, policy::NORMAL);
        const std::tuple<bool, int, int> key{safety::enemy_check(m, nxt, now, tiles, POL), _code_rank(code), -count};
        if (!best_key.has_value() || key < *best_key) {
            best = d;
            best_key = key;
        }
    }
    return best;
}

}  // namespace queen_turn
