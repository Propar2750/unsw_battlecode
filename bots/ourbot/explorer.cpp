// Port of explorer.py. Spec docs/specs/cpp-port/explorer.md.
#include "explorer.hpp"
#include "config.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "movement.hpp"
#include "pathfinding.hpp"
#include "safety.hpp"
#include <algorithm>
#include <iostream>
#include <set>
#include <string>

namespace explorer {

namespace {
// "x,y" of tile idx, for the DEBUG lines.
std::string _xy(const mapping::Map& m, int idx)
{
    return std::to_string(idx % m.w) + "," + std::to_string(idx / m.w);
}

// Spec 2026-10-05-explore-target A.5: drops the keys whose window is over (now - since >= EXPLORE_BLACKLIST_ROUNDS;
// all of them when the blacklist is off). A key added at a later round than now (a test going back) stays.
void _prune(int now)
{
    for (auto it = blacklist.begin(); it != blacklist.end();) {
        if (now - it->second >= hp::EXPLORE_BLACKLIST_ROUNDS && it->second <= now)
            it = blacklist.erase(it);
        else
            ++it;
    }
}

// Spec A.2: after a dead-end refusal of `key` (first step d), blacklists it and every candidate in this turn's
// list whose first step is d, at round now (a key already there gets the new round). Logs
// "EXPLORE black <round> <x,y> <cross> <n>" under DEBUG: key's tile and crossing dir, n distinct keys. Off
// (EXPLORE_BLACKLIST_ROUNDS <= 0): nothing.
void _blacklist_dir(const mapping::Map& m, const std::vector<Cand>& cands, const Key& key, int d, int now)
{
    if (hp::EXPLORE_BLACKLIST_ROUNDS <= 0) return;
    std::set<Key> keys{key};
    for (const Cand& c : cands)
        if (std::get<1>(c) == d) keys.insert(Key(std::get<2>(c), std::get<3>(c)));
    for (const Key& k : keys) blacklist[k] = now;
    if (config::DEBUG)
        ally_log.push_back(PyLogLine{PyLogItem(std::string("EXPLORE black")), PyLogItem(now),
                                     PyLogItem(_xy(m, key.first)), PyLogItem(key.second),
                                     PyLogItem(static_cast<int>(keys.size()))});
}
}  // namespace

void reset()
{
    blacklist.clear();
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
    if (hp::EXPLORE_BLACKLIST_ROUNDS <= 0) return false;
    const auto it = blacklist.find(key);
    return it != blacklist.end() && now - it->second < hp::EXPLORE_BLACKLIST_ROUNDS;
}

int _refusal(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int d, int now,
             const policy::Policy& pol)
{
    if (!movement::can_move(m, head, d, now, pol) || safety::portal_check(d)) return STEP_REFUSED;
    const int nxt = m.nbr[static_cast<std::size_t>(head * 4 + d)];
    if (nxt == -2) return STEP_OK;                                   // a crossing: no safety checks
    if (safety::enemy_check(m, nxt, now, body_tiles, pol)            // cheaper than safe_check, so first
        || safety::friendly_check(m, nxt, now, body_tiles, pol))
        return STEP_REFUSED;
    if (safety::safe_check(m, body_tiles, {nxt}, now, false, pol) == safety::NO_WAY_BACK) return STEP_DEAD_END;
    return STEP_OK;
}

std::optional<std::vector<int>> explore_dir(const mapping::Map& m, const std::vector<int>& body_tiles, int head,
                                            int now, int heading, const policy::Policy& pol)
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
            std::vector<int> path;
            if (idx != head) path = s->path(idx).value();
            if (cross >= 0) path.push_back(cross);
            return path;
        }
        if (why == STEP_DEAD_END) _blacklist_dir(m, cands, Key(idx, cross), d, now);   // spec A.1-A.2
        rejected.insert(d);
    }
    return std::nullopt;
}

void _sort(const mapping::Map& m, std::vector<Cand>& cands, int head, int now, int heading,
           const policy::Policy& pol)
{
    const int pen = pol.explore_ally_penalty;
    const std::vector<int>& occ = m.occ;
    std::vector<int> allies;
    if (pen != 0)
        for (int a : m.ally_heads)
            if ((occ.at(static_cast<std::size_t>(a)) >> 5) > 1) allies.push_back(a);   // not our queen (id 0/1)
    using Key = std::tuple<int, bool>;
    if (allies.empty()) {
        std::stable_sort(cands.begin(), cands.end(), [&](const Cand& a, const Cand& b) {
            return Key(std::get<0>(a), std::get<1>(a) != heading) < Key(std::get<0>(b), std::get<1>(b) != heading);
        });
        return;
    }
    std::optional<Cand> old;
    if (config::DEBUG && !cands.empty()) {   // min: the first of equals, as the stable sort
        old = cands[0];
        for (const Cand& c : cands)
            if (Key(std::get<0>(c), std::get<1>(c) != heading) <
                Key(std::get<0>(*old), std::get<1>(*old) != heading))
                old = c;
    }
    auto key = [&](const Cand& c) -> Key {
        const int t = std::get<2>(c);
        if (t != head) {                         // the crossing from the head tile: never penalised
            const int mine = intel::_cheb(m, head, t);
            for (int a : allies)
                if (intel::_cheb(m, a, t) < mine) return {std::get<0>(c) + pen, std::get<1>(c) != heading};
        }
        return {std::get<0>(c), std::get<1>(c) != heading};
    };
    std::vector<std::pair<Key, Cand>> dec;
    for (const Cand& c : cands) dec.emplace_back(key(c), c);
    std::stable_sort(dec.begin(), dec.end(), [](const auto& a, const auto& b) { return a.first < b.first; });
    for (std::size_t i = 0; i < dec.size(); ++i) cands[i] = dec[i].second;
    if (old && cands[0] != *old) {
        const int w = m.w;
        const int o = std::get<2>(*old), n = std::get<2>(cands[0]);
        ally_log.push_back(PyLogLine{PyLogItem(std::string("EXPLORE ally")), PyLogItem(now),
                                     PyLogItem(std::to_string(o % w) + "," + std::to_string(o / w)),
                                     PyLogItem(std::string("->")),
                                     PyLogItem(std::to_string(n % w) + "," + std::to_string(n / w))});
    }
}

}  // namespace explorer
