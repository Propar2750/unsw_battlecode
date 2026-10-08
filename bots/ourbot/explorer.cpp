// Port of explorer.py. Spec docs/specs/cpp-port/explorer.md.
#include "explorer.hpp"
#include "checks.hpp"
#include "config.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "movement.hpp"
#include "pathfinding.hpp"
#include "portalprobe.hpp"
#include "safety.hpp"
#include <algorithm>
#include <iostream>
#include <set>
#include <string>

namespace explorer {

namespace {
// Spec 2026-10-05-explore-target A.5: drops the keys whose window is over (until <= now). A key whose until is
// later than now (still blacklisted, or a test going back in time) stays.
void _prune(int now)
{
    for (auto it = blacklist.begin(); it != blacklist.end();) {
        if (it->second <= now)
            it = blacklist.erase(it);
        else
            ++it;
    }
}

// Spec 2026-10-05-explore-probe-blacklist.2: how many rounds a refusal of kind `why` blacklists for. STEP_DEAD_END:
// EXPLORE_BLACKLIST_ROUNDS; STEP_PROBE: EXPLORE_PROBE_BLACKLIST_ROUNDS; STEP_OK / STEP_REFUSED (enemy, ally, kelp,
// dragon, self ...): 0. A value <= 0 means that kind never blacklists (its switch is off).
int _black_rounds(int why)
{
    if (why == STEP_DEAD_END) return hp::EXPLORE_BLACKLIST_ROUNDS;
    if (why == STEP_PROBE) return hp::EXPLORE_PROBE_BLACKLIST_ROUNDS;
    return 0;
}

// Spec 2026-10-05-explore-target A.2 + explore-probe-blacklist.2: after a refusal of kind `why` of `key` (first step
// d), blacklists it and every candidate in this turn's list whose first step is d until round now + rounds (a key
// already there keeps the later until). Logs "EXPLORE black <round> <x,y> <cross> <n> <noway|probe>" under DEBUG:
// key's tile and crossing dir, n distinct keys, the kind. A kind with 0 rounds (not blacklisted, or its switch is
// off): nothing.
void _blacklist_dir(const mapping::Map& m, const std::vector<Cand>& cands, const Key& key, int d, int now, int why)
{
    const int rounds = _black_rounds(why);
    if (rounds <= 0) return;
    std::set<Key> keys{key};
    for (const Cand& c : cands)
        if (std::get<1>(c) == d) keys.insert(Key(std::get<2>(c), std::get<3>(c)));
    for (const Key& k : keys) _blacklist(k, now + rounds);
    if (config::DEBUG)
        ally_log.push_back(PyLogLine{PyLogItem(std::string("EXPLORE black")), PyLogItem(now),
                                     PyLogItem(m.xy_str(key.first)), PyLogItem(key.second),
                                     PyLogItem(static_cast<int>(keys.size())),
                                     PyLogItem(std::string(why == STEP_PROBE ? "probe" : "noway"))});
}
// The ally heads _sort penalises: none when pol.explore_ally_penalty is 0, else every ally head but our queen's
// (id 0/1).
std::vector<int> _allies(const mapping::Map& m, const policy::Policy& pol)
{
    std::vector<int> allies;
    if (pol.explore_ally_penalty != 0)
        for (int a : m.ally_heads)
            if ((m.occ.at(static_cast<std::size_t>(a)) >> 5) > 1) allies.push_back(a);   // not our queen (id 0/1)
    return allies;
}

// c's distance, + pen if an ally in allies is strictly nearer (Chebyshev) c's tile than our head. The crossing
// from the head tile is never penalised.
int _ranked(const mapping::Map& m, const Cand& c, int head, const std::vector<int>& allies, int pen)
{
    const int t = std::get<2>(c);
    if (t != head) {
        const int mine = intel::_cheb(m, head, t);
        for (int a : allies)
            if (intel::_cheb(m, a, t) < mine) return std::get<0>(c) + pen;
    }
    return std::get<0>(c);
}

// The path to candidate (idx, cross): s's path to idx (none for the head tile), then the crossing step if any.
std::vector<int> _path(const pathfinding::Search* s, int idx, int cross, int head)
{
    std::vector<int> path;
    if (idx != head) path = s->path(idx).value();
    if (cross >= 0) path.push_back(cross);
    return path;
}

// Records candidate (idx, cross) as the target of round now (spec B.4): only the candidate explore returns.
void _record(int idx, int cross, int now)
{
    target = Key(idx, cross);
    target_round = now;
}

// A candidate whose turn plan passed (_try): the path, its plan, and whether that plan ends in a shared last exit
// (spec 2026-10-08-friendly-shared-exit). keep: the kept target taken over a closer candidate (DEBUG "EXPLORE keep").
struct Pick {
    int idx = -1;
    int cross = -1;
    std::vector<int> path;
    movement::TurnPlan plan;
    bool shared = false;
    bool keep = false;    // DEBUG "EXPLORE keep <round> <x,y> keep_t keep_best" when it is returned
    int keep_t = 0;
    int keep_best = 0;
};

// Spec 2026-10-06-sprint-checks-41 §6.3: a candidate whose first step is STEP_OK goes out only if this turn's sprint
// along its path passes (fog_ok: the queen's R2); an empty plan skips it this turn (no blacklist, its first direction
// not rejected). DEBUG: "RERANK explore <round> <x,y> <cross> <failed checks>" (spec §11). A plan that passes comes
// back with its flag (movement::plan_shared_exit); nothing is recorded here: _give records only the candidate returned.
std::optional<Pick> _try(const mapping::Map& m, const std::vector<int>& body_tiles, const pathfinding::Search* s,
                         int idx, int cross, int head, int now, const policy::Policy& pol)
{
    Pick p{idx, cross, _path(s, idx, cross, head), {}, false, false};
    p.plan = movement::plan_turn(m, body_tiles, head, p.path, now, {}, checks::fog_ok(pol), pol);
    if (p.plan.steps.empty()) {
        if (config::DEBUG)
            ally_log.push_back(PyLogLine{PyLogItem(std::string("RERANK explore")), PyLogItem(now),
                                         PyLogItem(m.xy_str(idx)), PyLogItem(cross),
                                         PyLogItem(checks::fail_str(p.plan.failed))});
        return std::nullopt;
    }
    p.shared = movement::plan_shared_exit(m, body_tiles, head, p.plan, now, pol);
    return p;
}

// The candidate explore returns: recorded as the target of round now, its plan to *turn, "EXPLORE keep" if it is the
// kept target taken over a closer candidate (DEBUG).
std::vector<int> _give(const mapping::Map& m, Pick& p, int now, movement::TurnPlan* turn)
{
    if (config::DEBUG && p.keep)
        ally_log.push_back(PyLogLine{PyLogItem(std::string("EXPLORE keep")), PyLogItem(now),
                                     PyLogItem(m.xy_str(p.idx)), PyLogItem(p.keep_t), PyLogItem(p.keep_best)});
    _record(p.idx, p.cross, now);
    if (turn) *turn = std::move(p.plan);
    return std::move(p.path);
}

// Spec 2026-10-08-friendly-shared-exit, DEBUG: "SHARED explore <round> <x,y> skip|take" in ally_log, x,y = today's
// answer (the held flagged candidate): passed over for an unflagged one (skip) or taken (take).
void _shared_log(const mapping::Map& m, int idx, int now, bool take)
{
    if (config::DEBUG)
        ally_log.push_back(PyLogLine{PyLogItem(std::string("SHARED explore")), PyLogItem(now), PyLogItem(m.xy_str(idx)),
                                     PyLogItem(std::string(take ? "take" : "skip"))});
}
}  // namespace

void reset()
{
    blacklist.clear();
    target = Key(-1, -1);
    target_round = -1;
}

int _rank_dist(const mapping::Map& m, const Cand& c, int head, const policy::Policy& pol)
{
    return _ranked(m, c, head, _allies(m, pol), pol.explore_ally_penalty);
}

std::optional<Cand> _kept_target(const mapping::Map& m, std::shared_ptr<pathfinding::Search>& s, int head, int now,
                                 const policy::Policy& pol)
{
    if (hp::EXPLORE_STICKY_MARGIN <= 0 || target_round != now - 1) return std::nullopt;
    const auto [t, cross] = target;
    if (t < 0 || t >= m.n) return std::nullopt;
    if (cross >= 0) {
        if (!pol.cross_unknown_portals || m.nbr[static_cast<std::size_t>(t * 4 + cross)] != -2) return std::nullopt;
    } else if (t == head || m.last_seen[static_cast<std::size_t>(t)] != -1) {
        return std::nullopt;
    }
    if (_blacklisted(target, now)) return std::nullopt;
    if (t == head) return Cand(1, cross, head, cross);
    if (!s) s = pathfinding::bfs(m, head, now, {}, 0, 0, nullptr, false, {}, nullptr, pol.cross_portals);
    if (!s->reached(t)) s->run([t](int i, int) { return i == t; }, hp::EXPLORE_RADIUS);
    if (!s->reached(t)) return std::nullopt;
    const int dt = s->dist.get(t);
    if (dt > hp::EXPLORE_RADIUS) return std::nullopt;
    return Cand(cross >= 0 ? dt + 1 : dt, s->first.get(t), t, cross);
}

void flush_log()
{
    for (const PyLogLine& line : ally_log) {
        std::string out = "LOG";
        for (const PyLogItem& it : line) {
            out += ' ';
            out += std::holds_alternative<int>(it) ? std::to_string(std::get<int>(it)) : std::get<std::string>(it);
        }
        std::cout << out << '\n';
    }
    ally_log.clear();
}

bool _blacklisted(const Key& key, int now)
{
    const auto it = blacklist.find(key);
    return it != blacklist.end() && now < it->second;
}

void _blacklist(const Key& key, int until)
{
    const auto [it, added] = blacklist.emplace(key, until);
    if (!added) it->second = std::max(it->second, until);
}

int _refusal(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int d, int now,
             const policy::Policy& pol)
{
    // spec 2026-10-05-explore-probe-blacklist.1: the probe's wall_dirs first (why_not's first "portal"), so a step
    // the probe blocks is STEP_PROBE even though can_move is false for it
    if (portalprobe::probe.wall_dirs.count(d)) return STEP_PROBE;
    if (!movement::can_move(m, head, d, now, pol)) return STEP_REFUSED;
    if (safety::portal_check(d)) return STEP_PROBE;                  // the probe's avoid_dirs
    const int nxt = m.nbr[static_cast<std::size_t>(head * 4 + d)];
    if (nxt == -2) return STEP_OK;                                   // a crossing: no safety checks
    // spec 2026-10-06-sprint-checks-41 §6.3 (P6): one checks() on the body after the step (#45: a pearl on it keeps
    // the tail); every check runs, enemy / friendly decide first
    const checks::Result r = checks::checks(m, checks::fog_ok(pol), body_tiles, head, d, now, pol);
    if (r.failed & (checks::FAIL_ENEMY | checks::FAIL_FRIENDLY)) return STEP_REFUSED;
    if (r.failed & checks::FAIL_ROOM) return STEP_DEAD_END;          // R1: DEAD_END; the queen's R2: also fog < 25
    return STEP_OK;
}

std::optional<std::vector<int>> explore_dir(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                                            int now, int heading, const policy::Policy& pol, movement::TurnPlan* turn)
{
    if (head < 0 || body_tiles.empty()) return std::nullopt;
    _prune(now);
    const int tries = hp::EXPLORE_TRIES;
    const std::vector<int>& nbr = m.nbr;
    std::vector<Cand> cands;
    const int base = head * 4;
    const bool portals = pol.cross_unknown_portals;
    // spec A.4: a blacklisted key is never collected, so it doesn't use up `tries`
    for (int d = 0; d < 4; ++d)
        if (portals && nbr[static_cast<std::size_t>(base + d)] == -2 && !_blacklisted(Key(head, d), now))
            cands.emplace_back(1, d, head, d);
    std::shared_ptr<pathfinding::Search> s;
    if (static_cast<int>(cands.size()) < tries) {
        const std::vector<int>& last_seen = m.last_seen;
        s = pathfinding::bfs(m, head, now, {}, 0, 0, nullptr, false, {}, nullptr, pol.cross_portals);
        const PyDict<int, int>& first = s->first;
        auto collect = [&](int idx, int t) -> bool {
            if (last_seen[static_cast<std::size_t>(idx)] == -1 && !_blacklisted(Key(idx, -1), now))
                cands.emplace_back(t, first.get(idx), idx, -1);
            const int b = idx * 4;
            bool has = false;
            for (int k = 0; k < 4; ++k) has = has || nbr[static_cast<std::size_t>(b + k)] == -2;
            if (portals && has) {
                const int fd = first.get(idx);
                for (int d = 0; d < 4; ++d)
                    if (nbr[static_cast<std::size_t>(b + d)] == -2 && !_blacklisted(Key(idx, d), now))
                        cands.emplace_back(t + 1, fd, idx, d);
            }
            return static_cast<int>(cands.size()) >= tries;
        };
        s->run(collect, hp::EXPLORE_RADIUS);
    }
    _sort(m, cands, head, now, heading, pol);
    std::set<int> rejected;
    // spec 2026-10-08-friendly-shared-exit: the first candidate whose plan passes but ends in a shared last exit
    // (today's answer), held while the rest are tried for an unflagged one. While it is held no blacklist is set
    // (blacklists exactly as today); rejected is still updated (it only steers this turn's list).
    std::optional<Pick> held;
    // spec B: last round's target first, unless the best candidate is EXPLORE_STICKY_MARGIN steps closer
    if (const std::optional<Cand> kept = _kept_target(m, s, head, now, pol)) {
        const auto [kdist, kd, kidx, kcross] = *kept;
        (void)kdist;
        const int d_t = _rank_dist(m, *kept, head, pol);
        const std::optional<int> d_best =
            cands.empty() ? std::nullopt : std::optional<int>(_rank_dist(m, cands[0], head, pol));
        if (d_best && *d_best <= d_t - hp::EXPLORE_STICKY_MARGIN) {
            if (config::DEBUG)
                ally_log.push_back(PyLogLine{PyLogItem(std::string("EXPLORE switch")), PyLogItem(now),
                                             PyLogItem(m.xy_str(kidx)), PyLogItem(std::string("->")),
                                             PyLogItem(m.xy_str(std::get<2>(cands[0])))});
        } else {
            const int why = _refusal(m, body_tiles, head, kd, now, pol);
            if (why == STEP_OK) {
                if (auto p = _try(m, body_tiles, s.get(), kidx, kcross, head, now, pol)) {
                    if (d_best && *d_best < d_t) {   // kept over a closer candidate: "EXPLORE keep" if returned
                        p->keep = true;
                        p->keep_t = d_t;
                        p->keep_best = *d_best;
                    }
                    if (!p->shared) return _give(m, *p, now, turn);
                    held = std::move(p);   // flagged: today's answer, held while the list is tried
                }
                // spec 2026-10-06-sprint-checks-41 §6.3: an empty plan falls through to the list, kd not refused
                // (and no "EXPLORE keep" line: the kept target was skipped, not kept)
            } else {
                _blacklist_dir(m, cands, Key(kidx, kcross), kd, now, why);   // dead end or probe only
                rejected.insert(kd);   // B.3: T dropped, its first step counts as refused for the list
            }
        }
    }
    // cands[:tries]: a negative tries counts from the end (Python slice semantics).
    const int csz = static_cast<int>(cands.size());
    const std::size_t take =
        static_cast<std::size_t>(tries >= 0 ? std::min(csz, tries) : std::max(csz + tries, 0));
    for (std::size_t i = 0; i < take; ++i) {
        const auto [dist, d, idx, cross] = cands[i];
        (void)dist;
        if (rejected.count(d)) continue;
        const int why = _refusal(m, body_tiles, head, d, now, pol);
        if (why == STEP_OK) {
            if (auto p = _try(m, body_tiles, s.get(), idx, cross, head, now, pol)) {
                if (!p->shared) {
                    if (held) _shared_log(m, held->idx, now, false);
                    return _give(m, *p, now, turn);
                }
                if (!held) held = std::move(p);
            }
            continue;   // spec 2026-10-06-sprint-checks-41 §6.3: skipped this turn, d not refused
        }
        if (!held) _blacklist_dir(m, cands, Key(idx, cross), d, now, why);   // spec A.1-A.2: dead end or probe only
        rejected.insert(d);
    }
    if (held) {   // every candidate whose plan passes is flagged: today's answer
        _shared_log(m, held->idx, now, true);
        return _give(m, *held, now, turn);
    }
    return std::nullopt;
}

void _sort(const mapping::Map& m, std::vector<Cand>& cands, int head, int now, int heading,
           const policy::Policy& pol)
{
    const int pen = pol.explore_ally_penalty;
    const std::vector<int> allies = _allies(m, pol);
    using SortKey = std::tuple<int, bool>;
    if (allies.empty()) {
        std::stable_sort(cands.begin(), cands.end(), [&](const Cand& a, const Cand& b) {
            return SortKey(std::get<0>(a), std::get<1>(a) != heading) <
                   SortKey(std::get<0>(b), std::get<1>(b) != heading);
        });
        return;
    }
    std::optional<Cand> old;
    if (config::DEBUG && !cands.empty()) {   // min: the first of equals, as the stable sort
        old = cands[0];
        for (const Cand& c : cands)
            if (SortKey(std::get<0>(c), std::get<1>(c) != heading) <
                SortKey(std::get<0>(*old), std::get<1>(*old) != heading))
                old = c;
    }
    auto key = [&](const Cand& c) -> SortKey {
        return {_ranked(m, c, head, allies, pen), std::get<1>(c) != heading};
    };
    std::vector<std::pair<SortKey, Cand>> dec;
    for (const Cand& c : cands) dec.emplace_back(key(c), c);
    std::stable_sort(dec.begin(), dec.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
    for (std::size_t i = 0; i < dec.size(); ++i) cands[i] = dec[i].second;
    if (old && cands[0] != *old) {
        ally_log.push_back(PyLogLine{PyLogItem(std::string("EXPLORE ally")), PyLogItem(now),
                                     PyLogItem(m.xy_str(std::get<2>(*old))), PyLogItem(std::string("->")),
                                     PyLogItem(m.xy_str(std::get<2>(cands[0])))});
    }
}

}  // namespace explorer
