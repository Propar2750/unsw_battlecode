// Port of normal_turn.py. Spec docs/specs/cpp-port/normal_turn.md.
#include "normal_turn.hpp"
#include "actions.hpp"
#include "attacking.hpp"
#include "config.hpp"
#include "defendqueen.hpp"
#include "explorer.hpp"
#include "fallback.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "merge.hpp"
#include "movement.hpp"
#include "pearls.hpp"
#include "portalprobe.hpp"
#include "pyfmt.hpp"
#include "safety.hpp"
#include "splitting.hpp"
#include <algorithm>
#include <iostream>
#include <set>
#include <tuple>
#include <variant>

namespace normal_turn {

void _load_rest()
{
    if (_rest) return;
    _rest = true;   // the gc calls and lazy imports have no C++ effect
}

void _claim(int idx)
{
    if (hp::PEARL_CLAIMS) intel::board.claim = idx;
}

bool _below_limit(unswbc::Controller& ct) { return ct.get_unit_count() < unit_limit; }

namespace {
// normal_turn.py:147 and :297: heading, right, left, back.
std::vector<int> _order(int heading)
{
    return {heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3};
}
// str() of portalprobe peers: a list of (d, length, stuck, intent) tuples.
std::string _peers_str(const std::vector<std::tuple<int, int, int, int>>& peers)
{
    std::string s = "[";
    for (std::size_t i = 0; i < peers.size(); ++i) {
        if (i) s += ", ";
        const auto& [d, length, stuck, intent] = peers[i];
        s += py_tuple(d, length, stuck, intent);
    }
    return s + "]";
}
}  // namespace

std::string _portal_yield(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head,
                          int now, int heading)
{
    const int small = hp::PORTAL_SMALL_LENGTH;
    std::vector<std::tuple<int, int, int, int>> crossing;
    for (const auto& p : portalprobe::probe.peers)
        if (std::get<2>(p) != 0 || (std::get<1>(p) <= small && std::get<3>(p) != 0)) crossing.push_back(p);
    std::vector<int> legal;
    for (int d : _order(heading))
        if (movement::can_move(m, head, d, now, POL)) legal.push_back(d);
    if (!crossing.empty()) {
        bool suicide = legal.empty();
        if (!suicide) {
            int longest = std::get<1>(crossing[0]);
            for (const auto& p : crossing) longest = std::max(longest, std::get<1>(p));
            suicide = ct.get_length() < longest;
        }
        if (suicide) {
            if (config::DEBUG) ct.output_log("PORTAL suicide", now, ct.get_length(), py_str(legal), _peers_str(crossing));
            return "portal-suicide";
        }
    }
    if (legal.empty()) return "";
    const int base = head * 4;
    int pick = legal[0];
    for (int d : legal) {
        const int n = m.nbr.at(static_cast<std::size_t>(base + d));
        if (!safety::portal_check(d) && !safety::enemy_check(m, n, now, tiles, POL)
            && !safety::friendly_check(m, n, now, tiles, POL)) {
            pick = d;
            break;
        }
    }
    actions::move(ct, movement::DIRS.at(static_cast<std::size_t>(pick)));
    if (config::DEBUG) ct.output_log("PORTAL aside", now, ct.get_length(), pick, _peers_str(crossing));
    return "portal-aside";
}

std::string first_turn(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head,
                       int now, int heading)
{
    if (head < 0) return "none";
    const int base = head * 4;
    std::vector<int> legal;
    for (int d : _order(heading))
        if (movement::can_move(m, head, d, now, POL)) legal.push_back(d);
    std::vector<int> clear;
    for (int d : legal)
        if (!safety::enemy_check(m, m.nbr.at(static_cast<std::size_t>(base + d)), now, tiles, POL)) clear.push_back(d);
    if (!clear.empty()) {
        std::vector<int> unboxed;
        for (int d : clear)
            if (!safety::portal_check(d)
                && !safety::friendly_check(m, m.nbr.at(static_cast<std::size_t>(base + d)), now, tiles, POL))
                unboxed.push_back(d);
        if (!unboxed.empty()) clear = unboxed;   // else every clear step boxes an ally in: take one anyway
        const std::vector<int>& pearl = m.pearl;
        int d = clear[0];
        for (int c : clear) {
            const int n = m.nbr.at(static_cast<std::size_t>(base + c));
            if (n >= 0 && pearl.at(static_cast<std::size_t>(n))) {
                d = c;
                break;
            }
        }
        movement::step(ct, m, head, d, now, POL);
        return "first";
    }
    if (!legal.empty()) {
        const int child = ct.get_length() - 2;
        if (ct.can_split(child)) {
            if (config::DEBUG) ct.output_log("FIRST split", now, child);
            actions::split(ct, child);
            return "split";
        }
        movement::step(ct, m, head, movement::first_safe(m, head, heading, now, POL), now, POL);
        return "first";
    }
    return _trapped(ct, m, head, now);
}

std::string _in_pocket(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head,
                       int now)
{
    if (head < 0 || tiles.empty()) {
        pocket_left = 0;
        return "";
    }
    const std::optional<routes::Route> r = routes::plan(m, head, now, tiles, true, _below_limit(ct), POL);
    if (_send_route(ct, m, tiles, head, now, r, false)) return "route";
    pocket_left = 0;
    if (safety::safe_check(m, tiles, {}, now, false, POL) == safety::ROOM)
        return "";   // not trapped: still on the way in, or the pearls went
    if (config::DEBUG && routes::escape_fails != 0) ct.output_log("ESCAPE fail pocket", now, routes::escape_fails);
    const int child = ct.get_length() - 2;
    if (ct.can_split(child)) {
        if (config::DEBUG) ct.output_log("POCKET split", now, child);
        actions::split(ct, child);   // the old tail walks out; 2 segments stay in the pocket
        return "split";
    }
    if (config::DEBUG) ct.output_log("POCKET split blocked", now, child);
    return "";
}

bool _send_route(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head, int now,
                 const std::optional<routes::Route>& r, bool friendly)
{
    if (!r.has_value()) return false;
    const std::set<int> targets(r->targets.begin(), r->targets.end());
    if (movement::sprint(ct, m, tiles, head, r->path, now, targets, false, POL, {}, friendly).empty()) return false;
    _claim(r->targets.at(0));
    if (r->kind == routes::POCKET) {
        pocket_left = r->steps + 1;
        if (config::DEBUG)
            ct.output_log("ROUTE pocket", now, r->pearls, r->steps, py_fixed3(r->score), routes::checks);
    } else {
        pocket_left = 0;
    }
    return true;
}

std::string _fallback(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head,
                      int now, int heading)
{
    int d = fallback::fallback_dir(m, tiles, head, now, heading, true, POL);
    if (d == fallback::SPLIT) {
        const int child = ct.get_length() - 2;
        if (ct.can_split(child)) {
            if (config::DEBUG) ct.output_log("HEAD split", now, child);
            actions::split(ct, child);
            return "split";
        }
        d = fallback::fallback_dir(m, tiles, head, now, heading, false, POL);
    }
    if (d >= 0) {
        movement::step(ct, m, head, d, now, POL);
        return "fallback";
    }
    return _trapped(ct, m, head, now);
}

std::string _trapped(unswbc::Controller& ct, const mapping::Map& m, int head, int now)
{
    const std::string what = movement::trapped(ct, m, head, now, POL);
    if (config::DEBUG) ct.output_log("TRAPPED", now, what, ct.get_length());
    return what;
}

}  // namespace normal_turn
