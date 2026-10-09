// Port of normal_turn.py. Spec docs/specs/cpp-port/normal_turn.md.
#include "normal_turn.hpp"
#include "actions.hpp"
#include "attacking.hpp"
#include "checks.hpp"
#include "childtask.hpp"
#include "config.hpp"
#include "defendqueen.hpp"
#include "distress.hpp"
#include "explorer.hpp"
#include "fallback.hpp"
#include "heurexplore.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "merge.hpp"
#include "movement.hpp"
#include "pearls.hpp"
#include "portalprobe.hpp"
#include "probable.hpp"
#include "pyfmt.hpp"
#include "safety.hpp"
#include "splitting.hpp"
#include <algorithm>
#include <iostream>
#include <set>
#include <tuple>
#include <variant>

namespace normal_turn {

void _claim(int idx)
{
    if (hp::PEARL_CLAIMS) intel::board.claims = {idx};
}

void _claim_route(const routes::Route& r)
{
    if (!hp::PEARL_CLAIMS) return;
    if (r.kind == routes::POCKET && hp::POCKET_CLAIM_ALL)
        intel::board.claims = r.targets;   // allies leave the whole pocket to us
    else
        intel::board.claims = {r.targets.at(0)};
}

bool _below_limit(unswbc::Controller& ct) { return ct.get_unit_count() < unit_limit - 1; }

namespace {
// normal_turn.py:147: heading, right, left, back.
std::vector<int> _order(int heading)
{
    return {heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3};
}
// print("LOG", *line): Python str() of each int / str item.
void _print_log(const PyLogLine& line)
{
    std::string s = "LOG";
    for (const PyLogItem& it : line) {
        s += ' ';
        s += std::holds_alternative<int>(it) ? std::to_string(std::get<int>(it)) : std::get<std::string>(it);
    }
    std::cout << s << '\n';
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
    // N5 (spec 2026-10-06-sprint-checks-41 §8): the first legal step (heading, right, left, back) that is not an
    // avoided portal, no enemy head reaches (E1) and does not close an ally in (F1); none passes: the first legal one.
    const checks::Spec aside = checks::with_portal(checks::no_room(POL));
    int pick = legal[0];
    for (int d : legal) {
        if (checks::checks(m, aside, tiles, head, d, now, POL).ok()) {
            pick = d;
            break;
        }
    }
    actions::move(ct, movement::DIRS.at(static_cast<std::size_t>(pick)));
    if (config::DEBUG) ct.output_log("PORTAL aside", now, ct.get_length(), pick, _peers_str(crossing));
    return "portal-aside";
}

std::string execute_turn(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now)
{
    if (intel::board.distress_order.has_value()) {   // spec 2026-10-07-queen-room-tiers-distress A3
        const std::string did = distress::obey(ct, m, body.tiles, *intel::board.distress_order, now);
        if (!did.empty()) return did;   // "distress-clear" or "distress-die"; "": not our square, a normal turn
    }
    if (merge::merging(now) && merge::suicide_now(ct, m, now)) return "merge-suicide";
    const unswbc::Position pos = ct.get_position();
    const int head = m.idx(pos.x, pos.y);
    const std::vector<int>& tiles = body.tiles;
    const int heading = movement::DIR_INT[ct.get_dir()];
    if (!portalprobe::probe.peers.empty() && head >= 0) {
        std::string did = _portal_yield(ct, m, tiles, head, now, heading);
        if (!did.empty()) return did;
    }
    const bool tagged = pocket_left > 0;
    if (tagged) pocket_left -= 1;   // before attack etc.: a tag nobody refreshes runs out
    {
        const auto dirs = attacking::kill_queen(m, tiles, head, now);
        if (dirs.has_value() && !dirs->empty()) {
            if (config::DEBUG) ct.output_log("ATTACK queen", now, py_str(*dirs));
            attacking::attack(ct, *dirs);
            return "attack-queen";
        }
    }
    if (childtask::heard_order.round == now) {   // spec 2026-10-07-tail-attack §5: a tail-attack child obeys, no gates
        const int e = attacking::enemy_head(m, childtask::heard_order.id, now);
        const auto dirs = e >= 0 ? attacking::sprint_attack_viable(m, tiles, head, e, now) : std::nullopt;
        if (dirs.has_value() && !dirs->empty()) {
            if (config::DEBUG) ct.output_log("TAIL order", now, childtask::heard_order.id, "hit-try");
            attacking::attack(ct, *dirs);
            return "attack-tail-order";
        }
        if (config::DEBUG) ct.output_log("TAIL order", now, childtask::heard_order.id, e < 0 ? "lost" : "unreachable");
    }
    {
        const auto t = attacking::find_tail(ct, m, tiles, now);   // spec 2026-10-07-tail-attack §3
        if (t.has_value()) {
            if (config::DEBUG) {   // what the split pre-empts, for the game check (not computed otherwise)
                const auto fa = attacking::find_attack(m, tiles, head, now, ct.get_length());
                const auto ft = attacking::find_trade(m, tiles, head, now, ct.get_length());
                ct.output_log("TAIL preempt", now, fa.has_value() && !fa->empty() ? 1 : 0,
                              ft.has_value() && !ft->empty() ? 1 : 0, t->enemy_id > ct.get_id() ? 1 : 0);
            }
            if (config::DEBUG)
                ct.output_log("ATTACK tail", now, t->k, t->enemy_id, m.xy_str(t->target), t->route_mask, t->sure ? 1 : 0);
            childtask::outgoing = childtask::Order{now, t->target, t->enemy_id};
            actions::split(ct, t->k);
            return "attack-tail";
        }
    }
    {
        const auto dirs = attacking::find_attack(m, tiles, head, now, ct.get_length());
        if (dirs.has_value() && !dirs->empty()) {
            if (config::DEBUG) ct.output_log("ATTACK", now, py_str(*dirs));
            attacking::attack(ct, *dirs);
            return "attack";
        }
        if (config::DEBUG && attacking::drop_vetoes > 0)   // spec 2026-10-09-attack-enemy-drops §3
            ct.output_log("ATTACK dropveto", now, attacking::drop_vetoes);
    }
    {
        const auto dirs = attacking::find_trade(m, tiles, head, now, ct.get_length());
        if (dirs.has_value() && !dirs->empty()) {
            if (config::DEBUG) ct.output_log("ATTACK trade", now, py_str(*dirs));
            attacking::attack(ct, *dirs);
            return "attack-trade";
        }
    }
    const int q = attacking::enemy_queen_head(m, now);
    if (q >= 0 && !tiles.empty()) {
        const auto path = attacking::chase_path(m, head, now, q);
        if (path.has_value() && !path->empty()) {
            // S4 (spec 2026-10-06-sprint-checks-41 §6.5): no end checks, so only stage A (legality, free steps) limits
            // the chase: it may end next to another enemy head or in a dead end
            const movement::TurnPlan plan = movement::plan_turn(m, tiles, head, *path, now, {}, checks::none(), POL);
            if (!plan.steps.empty()) {
                if (config::DEBUG) ct.output_log("CHASE queen", now, q, path->size());
                movement::sprint(ct, plan, now);
                return "chase";
            }
        }
    }
    if (defendqueen::defend(ct, m, body, now)) return "defendqueen";
    if (tagged) {
        std::string what = _in_pocket(ct, m, tiles, head, now);
        if (!what.empty()) return what;
    }
    // Not tagged from here on: _in_pocket sent an action or cleared the tag.
    if (merge::merging(now) && head >= 0 && merge::walk(ct, m, tiles, head, now)) return "merge-walk";
    const int k = splitting::decide(ct, m, body, now, POL);
    if (k != 0) {
        actions::split(ct, k);
        return "split";
    }
    if (head >= 0 && !tiles.empty()) {
        if (hp::ROUTES) {
            // spec 2026-10-07-pocket-unit-cap: no new pocket route above POCKET_MAX_UNITS dragons
            const bool can_split_later =
                hp::POCKET_ROUTES && _below_limit(ct) && ct.get_unit_count() <= hp::POCKET_MAX_UNITS;
            const std::optional<routes::Route> r = routes::plan(m, head, now, tiles, false, can_split_later, POL);
            if (config::DEBUG) checks::flush_log();   // RERANK route ... (spec 2026-10-06-sprint-checks-41 §11)
            if (_send_route(ct, now, r)) return "route";
        }
        // routes::no_pearl: the plan just run found no candidate, so find_nearest_pearl would return None
        movement::TurnPlan plan;   // the pearl's (E1 F1 R1, S7) or explore's (E1 F1 R1, S8) turn plan: set only with a
                                   // result, never empty then
        pearls::PearlResult t;
        if (!(hp::ROUTES && routes::no_pearl)) t = pearls::find_nearest_pearl(m, head, now, tiles, POL, &plan);
        if (!t.has_value()) t = pearls::find_remembered_pearl(m, head, now, tiles, POL, &plan);
        if (config::DEBUG) checks::flush_log();   // RERANK pearl / remembered (spec 2026-10-06-sprint-checks-41 §11)
        if (t.has_value()) {
            movement::sprint(ct, plan, now);
            _claim(std::get<0>(*t));
            return "pearl";
        }
        // spec 2026-10-06-child-task §5: a split child walks to its parent's unexplored target first
        if (childtask::act(ct, m, tiles, head, now)) return "task";
        if (hp::EXPLORE && hp::HEXPLORE) {
            // spec 2026-10-09-heuristic-explore: every reachable tile of the view scored as an end state; the plan
            // explore returns walks free steps only (stage A legality, checks::none())
            if (const auto c = heurexplore::explore(m, tiles, head, now, heading, POL)) {
                if (config::DEBUG)
                    ct.output_log("HEXPLORE", now, c->cand.end >= 0 ? m.xy_str(c->cand.end) : std::string("-2"),
                                  c->cand.fresh, c->cand.stale, c->cand.progress, c->cand.spawn,
                                  py_fixed3(c->cand.enoptl), py_fixed3(c->cand.score()), c->n_cands, c->n_scored);
                movement::sprint(ct, c->plan, now);
                return "explore";
            }
        } else if (hp::EXPLORE) {
            const auto p = explorer::explore_dir(m, tiles, head, now, heading, POL, &plan);
            if (config::DEBUG) {
                for (const PyLogLine& line : explorer::ally_log) _print_log(line);   // EXPLORE ...
                explorer::ally_log.clear();
            }
            if (p.has_value()) {
                movement::sprint(ct, plan, now);   // spec 2026-10-06-sprint-checks-41 §7: the plan explore verified
                return "explore";
            }
        }
        // spec 2026-10-04-probable-pearl: nothing to explore, walk to a far pearl tile that should hold one
        if (hp::PROBABLE_PEARL && probable::act(ct, m, tiles, head, now)) return "probable";
    }
    return _fallback(ct, m, tiles, head, now, heading);
}

std::string _in_pocket(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head,
                       int now, const policy::Policy& pol, bool allow_pocket)
{
    if (head < 0 || tiles.empty()) {
        pocket_left = 0;
        return "";
    }
    const std::optional<routes::Route> r =
        routes::plan(m, head, now, tiles, true, _below_limit(ct), pol, allow_pocket);
    if (config::DEBUG) checks::flush_log();   // RERANK route ...
    if (r.has_value() && _pocket_early_split(ct, m, tiles, now, *r, pol)) return "split";
    if (_send_route(ct, now, r)) return "route";
    pocket_left = 0;
    if (safety::safe_check(m, tiles, {}, now, false, checks::Room::R1, pol) == safety::ROOM)
        return "";   // not trapped: still on the way in, or the pearls went
    if (config::DEBUG && routes::escape_fails != 0) ct.output_log("ESCAPE fail pocket", now, routes::escape_fails);
    const int child = ct.get_length() - 2;
    if (actions::may_split(ct, child, false)) {
        if (config::DEBUG) ct.output_log("POCKET split", now, child);
        actions::split(ct, child);   // the old tail walks out; 2 segments stay in the pocket
        return "split";
    }
    if (config::DEBUG) ct.output_log("POCKET split blocked", now, child);
    return "";
}

// Issue #36. Fires when L >= 4, r has 2+ pearls ahead (so the parent grows back to 4+ for the final POCKET split),
// the queen's last-slot reserve allows the split and the child is not sure to be trapped (#28). The child is
// L - 2, so the parent always drops to 2. Any round; also fires on the way in and for a ROOM / FOG route (the tag
// then goes to 0, as _send_route would). False: nothing is sent and the tag is untouched.
bool _pocket_early_split(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int now,
                         const routes::Route& r, const policy::Policy& pol)
{
    const int L = ct.get_length();
    const int child = L - 2;
    if (L < 4 || r.pearls < 2) return false;
    if (!actions::may_split(ct, child, false) ||
        safety::split_trapped(m, tiles, child, now, checks::fog_ok(pol).room, pol))
        return false;
    actions::split(ct, child);   // the old tail walks off; 2 segments stay on the route
    pocket_left = r.kind == routes::POCKET ? r.steps + 1 : 0;
    _claim_route(r);   // the parent stays on r: claim it as _send_route would
    if (config::DEBUG) ct.output_log("POCKET early", now, child, r.pearls);
    return true;
}

bool _send_route(unswbc::Controller& ct, int now, const std::optional<routes::Route>& r)
{
    // an empty plan is never sent, claimed or tagged: plan() never returns one, but a claim without a move is worse
    if (!r.has_value() || r->turn.steps.empty()) return false;
    // spec 2026-10-06-sprint-checks-41 §6.1: plan() only returns a route whose turn plan passed; send it as it is
    movement::sprint(ct, r->turn, now);
    _claim_route(*r);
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
        if (actions::may_split(ct, child, false)) {
            if (config::DEBUG) ct.output_log("HEAD split", now, child);
            actions::split(ct, child);
            return "split";
        }
        // spec 2026-10-09-enoptl-fallback §2.5: no split allowed, so the best step (avoid_heads false never splits)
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
