// Port of queen_turn.py. Spec docs/specs/cpp-port/queen_turn.md.
#include "queen_turn.hpp"
#include "actions.hpp"
#include "certaintrap.hpp"
#include "checks.hpp"
#include "config.hpp"
#include "defense.hpp"
#include "explorer.hpp"
#include "fallback.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "merge.hpp"
#include "movement.hpp"
#include "normal_turn.hpp"
#include "pearls.hpp"
#include "policy.hpp"
#include "pseudoqueen.hpp"
#include "pyfmt.hpp"
#include "pyutil.hpp"
#include "routes.hpp"
#include "safety.hpp"
#include "splitting.hpp"
#include "stay.hpp"
#include <algorithm>
#include <optional>
#include <set>
#include <stdexcept>
#include <tuple>
#include <utility>

namespace queen_turn {

namespace {
const policy::Policy& POL = policy::QUEEN;

// _CODE_RANK (queen_turn.py:80): a dict lookup; any other code is a KeyError.
int _code_rank(int code)
{
    if (code == safety::ROOM) return 0;
    if (code == safety::UNCERTAIN_DEAD_END) return 1;
    if (code == safety::DEAD_END) return 2;
    throw std::out_of_range("_CODE_RANK");
}
}  // namespace

// The whole chain: defense, step 1b split, route, pearl, explore, idle, fallback. execute_turn adds the early
// distress call after it. pseudo (spec 2026-10-09-pseudo-queen §2.3): the pocket continuation and merge walk after
// defense, the route with allow_pocket sent by normal_turn::_send_route, and the pearl's claim.
std::string _chain(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now, bool pseudo)
{
    const unswbc::Position pos = ct.get_position();
    const int head = m.idx(pos.x, pos.y);
    const std::vector<int>& tiles = body.tiles;
    const int heading = movement::DIR_INT[ct.get_dir()];
    if (defense::defend(ct, m, body, now)) return "defense";
    if (pseudo) {
        // §2.3.2: a pocket tag (shared with normal_turn) runs out as there, then finishes under the queen policy
        if (normal_turn::pocket_left > 0) {
            normal_turn::pocket_left -= 1;
            const std::string what = normal_turn::_in_pocket(ct, m, tiles, head, now, POL, true);
            if (!what.empty()) return what;
        }
        // §2.3.3: walk to the longer ally heard lately (merge::suicide_now ran first in pseudoqueen::execute_turn)
        if (merge::merging(now) && head >= 0 && merge::walk(ct, m, tiles, head, now)) return "merge-walk";
    }
    if (head >= 0 && !tiles.empty()) {
        if (now < hp::QUEEN_SPLIT_UNTIL_ROUND) {
            const int k = splitting::decide(ct, m, body, now, POL);
            if (k != 0 && _split_safe(m, tiles, head, k, now)) {
                if (config::DEBUG) ct.output_log("QUEEN split", now, k, ct.get_length());
                actions::split(ct, k);
                // boxed in (no legal step): the distress call movement::trapped would make; she returns
                // here, so trapped isn't reached and it is made once (spec 2026-10-04-queen-ally-distress.md)
                if (movement::first_safe(m, head, heading, now, POL) < 0)
                    intel::board.call_distress(ct, m, head, now);
                return "split";
            }
        }
        if (hp::ROUTES && pseudo) {
            // §2.3.5: new POCKET routes allowed (normal_turn's split-later rule), sent with their claims and tag
            const bool can_split_later = hp::POCKET_ROUTES && normal_turn::_below_limit(ct) &&
                                         ct.get_unit_count() <= hp::POCKET_MAX_UNITS;
            const std::optional<routes::Route> r =
                routes::plan(m, head, now, tiles, false, can_split_later, POL, true);
            if (config::DEBUG) checks::flush_log();   // RERANK route ...
            if (normal_turn::_send_route(ct, now, r)) return "route";
        } else if (hp::ROUTES) {
            const std::optional<routes::Route> r = routes::plan(m, head, now, tiles, false, false, POL);
            if (config::DEBUG) checks::flush_log();   // RERANK route ... (spec 2026-10-06-sprint-checks-41 §11)
            if (r.has_value()) {
                // a ROOM route only: R3 end, turn plan E4 F0 R3 (spec 2026-10-06-sprint-checks-41 §6.1), never empty
                movement::sprint(ct, r->turn, now);
                return "route";
            }
        }
        // routes.no_pearl: no candidate in the plan just run, so find_nearest_pearl would find
        // none either: skip it (spec docs/specs/2026-10-03-cpu-cuts.md §D2)
        movement::TurnPlan plan;   // the pearl's (E4 F0 R3, S2) or explore's (E4 F0 R2, S3) turn plan: set only with a
                                   // result, never empty then
        pearls::PearlResult t;
        if (!(hp::ROUTES && routes::no_pearl)) t = pearls::find_nearest_pearl(m, head, now, tiles, POL, &plan);
        if (!t.has_value()) t = pearls::find_remembered_pearl(m, head, now, tiles, POL, &plan);
        if (config::DEBUG) checks::flush_log();   // RERANK pearl / remembered (spec 2026-10-06-sprint-checks-41 §11)
        if (t.has_value()) {
            movement::sprint(ct, plan, now);
            if (pseudo) normal_turn::_claim(std::get<0>(*t));   // §2.3.6: a pseudo queen's claims are normal sonar
            return "pearl";
        }
        if (hp::EXPLORE) {
            const std::optional<std::vector<int>> p = explorer::explore_dir(m, tiles, head, now, heading, POL, &plan);
            if (config::DEBUG) explorer::flush_log();   // EXPLORE black ... (spec 2026-10-05-explore-target)
            if (p.has_value()) {
                movement::sprint(ct, plan, now);   // spec 2026-10-06-sprint-checks-41 §7: the plan explore verified
                return "explore";
            }
        }
        if (_idle(ct, m, tiles, head, now, heading)) return "idle";
    }
    return _fallback(ct, m, tiles, head, now, heading);
}

std::string execute_turn(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now)
{
    const unswbc::Position pos = ct.get_position();
    const int head = m.idx(pos.x, pos.y);
    const std::string did = _chain(ct, m, body, now);
    _early_distress(ct, m, body.tiles, head, now);   // spec 2026-10-05-queen-early-distress.md
    return did;
}

// Spec 2026-10-05-queen-early-distress.md. Reads actions::_sent without clearing it (SelfBody.predict takes it).
void _early_distress(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head, int now)
{
    const std::optional<actions::Action>& sent = actions::_sent;
    if (head < 0 || tiles.empty() || !sent.has_value() || sent->kind != "move" || sent->dirs.empty())
        return;                                       // a split turn or no action: unchanged
    std::vector<int> post = tiles;
    int cur = head;
    for (const unswbc::Direction& dir : sent->dirs) {
        const int nxt = py_at(m.nbr, cur * 4 + movement::DIR_INT[dir]);
        if (nxt < 0)
            return;                                   // an unknown portal exit (or kelp): her new head is unknown
        // each step eats if its tile has a pearl: the tail stays (final_body's eat keeps one more tile)
        post = safety::final_body(post, {nxt}, py_at(m.pearl, nxt) != 0);
        cur = nxt;
    }
    if (!movement::boxed_after(m, post, now))
        return;
    intel::board.call_distress(ct, m, cur, now);      // one ally next to her new head; none: nothing is sent
    if (config::DEBUG) {
        const auto& call = intel::board.distress;
        if (call.has_value()) ct.output_log("QUEEN early distress", now, call->id, call->side);
        else ct.output_log("QUEEN early distress", now, "none");
    }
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
    return !safety::enemy_check(m, head, now, body, checks::Enemy::E4);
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
        if (safety::enemy_check(m, n, now, tiles, checks::Enemy::E4)) continue;
        const auto [code, cnt] = safety::_safety(m, tiles, {n}, now, py_at(pearl, n) != 0, checks::Room::R2, POL);
        if (!checks::room_ok(checks::Room::R2, code, cnt)) continue;   // R2: fog is room from QUEEN_FOG_TILES tiles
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

std::string _fallback(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head,
                      int now, int heading)
{
    // spec 2026-10-09-queen-stay §S3: the stay's candidates, when she may split 2 and her tile is safe after it
    const std::vector<std::pair<int, int>> stay_allies =
        stay::can(ct, tiles) && _split_safe(m, tiles, head, stay::K, now) ? stay::allies_next_to(ct, m, head, now)
                                                                          : std::vector<std::pair<int, int>>{};
    int stay_side = -1;
    int d = (head >= 0 && !tiles.empty())
                ? fallback::fallback_dir(m, tiles, head, now, heading, true, POL, &stay_allies, &stay_side)
                : -1;
    if (d == fallback::STAY) {
        stay::act(ct, m, head, now, "fallback", stay_side);   // SPLIT 2 + distress on the ally assumed gone
        return "stay";
    }
    if (d >= 0) {
        // spec 2026-10-08-queen-fallback-escape-split: a step onto a certain-death tile (R0.5 mask) takes the
        // escape split instead, with _trapped's distress call; no escape k (or no slot): she steps as before
        const int t = py_at(m.nbr, head * 4 + d);
        if (t >= 0 && certaintrap::tiles(m, now)[static_cast<std::size_t>(t)]) {
            const int length = ct.get_length();   // L at turn start, for the log
            const int k = movement::escape_split(m, head, now, length);
            // the last slot is the real queen's only (spec 2026-10-09-pseudo-queen §4)
            if (k > 0 && actions::may_split(ct, k, !pseudoqueen::active)) {
                actions::split(ct, k);
                intel::board.call_distress(ct, m, head, now);
                if (config::DEBUG) ct.output_log("QUEEN fallback", now, "escape", k, length);
                return "split";
            }
        }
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
    const int k = movement::trapped_split(ct, m, head, now, POL);   // #34: the k trapped splits, for the log
    const std::string what = movement::trapped(ct, m, head, now, POL);   // 4.3-4.5
    if (what == "split" && config::DEBUG)
        ct.output_log("QUEEN fallback", now, "split", k, ct.get_length());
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
    // #34 (spec docs/specs/2026-10-04-queen-death-34.md §1a): a sure dead end (DEAD_END) ranks below any
    // enemy flag; room and raw fog still rank below the flag. Then clear first, then ROOM < fog, then most room.
    std::optional<std::tuple<bool, bool, int, int>> best_key;
    for (int d : legal) {
        const int nxt = py_at(nbr, head * 4 + d);
        // #34: NORMAL's room rule and portal crossing, on purpose
        const auto [code, count] =
            safety::_safety(m, tiles, {nxt}, now, py_at(pearl, nxt) != 0, checks::Room::R1, policy::NORMAL);
        const std::tuple<bool, bool, int, int> key{code == safety::DEAD_END,
                                                   safety::enemy_check(m, nxt, now, tiles, checks::Enemy::E4),
                                                   _code_rank(code),
                                                   -count};
        if (!best_key.has_value() || key < *best_key) {
            best = d;
            best_key = key;
        }
    }
    return best;
}

}  // namespace queen_turn
