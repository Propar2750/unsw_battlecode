// Port of portalprobe.py. Spec docs/specs/cpp-port/portalprobe.md.
#include "portalprobe.hpp"
#include "communication.hpp"
#include "config.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include <algorithm>
#include <optional>
#include <string>

namespace portalprobe {

namespace {
const unswbc::Direction _DIRS[4] = {unswbc::Direction(unswbc::Direction::NORTH), unswbc::Direction(unswbc::Direction::EAST),
                                    unswbc::Direction(unswbc::Direction::SOUTH), unswbc::Direction(unswbc::Direction::WEST)};
}  // namespace

void Probe::reset()
{
    sent.clear();            // directions probed last turn
    sent_from = -1;          // the head they were sent from
    self_expected = 0;       // how many of them should echo off our own body
    wall_dirs.clear();
    avoid_dirs.clear();
    peers.clear();
    next_dir = -1;
    log.clear();             // DEBUG lines for main.py
}

void Probe::read(unswbc::Controller& ct, mapping::Map& m, int now, const policy::Policy& pol)
{
    next_dir = -1;
    wall_dirs.clear();
    avoid_dirs.clear();
    peers.clear();
    const std::vector<int> was_sent = sent;
    const std::vector<std::tuple<int, int, int, int, int>>& heard = intel::board.probes;
    if ((was_sent.empty() && heard.empty()) || !hp::PORTAL_PROBE || &pol == &policy::QUEEN) {
        sent.clear();
        return;
    }
    sent.clear();
    const int expected = self_expected;
    self_expected = 0;
    const unswbc::Position pos = ct.get_position();
    const int head = m.idx(pos.x, pos.y);
    const int base = head * 4;
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& edge = m.edge;
    auto nb = [&](int d) { return nbr[static_cast<std::size_t>(base + d)]; };
    std::vector<int> portal;
    for (int d = 0; d < 4; ++d)
        if (edge[static_cast<std::size_t>(base + d)] == 3) portal.push_back(d);
    std::set<int> walls;
    std::vector<std::tuple<int, int, int, int>> new_peers;
    std::vector<int> unknown;
    for (int d : portal)
        if (nb(d) == -2) unknown.push_back(d);
    for (const auto& [x, y, length, stuck, intent] : heard) {
        if (x >= m.w || y >= m.h) continue;
        const int t = m.idx(x, y);
        if (t == head) continue;                     // our own probe, delivered to us (it may hit the sender)
        int d = -1;
        for (int pd : portal)
            if (nb(pd) == t) { d = pd; break; }
        if (d >= 0) {
            walls.insert(d);
            new_peers.emplace_back(d, length, stuck, intent);
        } else if (unknown.size() == 1) {
            walls.insert(unknown[0]);                // wall only: can't tell it came from that exit
        }
        if (config::DEBUG)
            log.push_back({std::string("PORTAL peer"), now, d, std::to_string(x) + "," + std::to_string(y),
                           "len=" + std::to_string(length), "stuck=" + std::to_string(stuck),
                           "intent=" + std::to_string(intent)});
    }
    const std::optional<std::tuple<int, int>> q = intel::board.queen_xy(now);
    if (q.has_value() && std::get<0>(*q) < m.w && std::get<1>(*q) < m.h) {
        const int qt = m.idx(std::get<0>(*q), std::get<1>(*q));
        for (int d : portal)
            if (nb(d) == qt) walls.insert(d);
    }
    if (!was_sent.empty() && sent_from == head) {
        const unswbc::SonarEchoes e = ct.get_sonar_echoes();
        const int dragons = e.ally + e.ally_head + e.enemy + e.enemy_head - expected;
        const bool level1 = dragons > 0;
        if (level1 && ct.get_length() > hp::PORTAL_SMALL_LENGTH) {
            std::set<int> av;                        // set(sent) - walls
            for (int d : was_sent)
                if (!walls.count(d)) av.insert(d);
            avoid_dirs = std::move(av);
        }
        if (config::DEBUG) {
            for (int d : was_sent) {
                const int lvl = walls.count(d) ? 2 : (level1 ? 1 : 0);
                log.push_back({std::string("PORTAL"), now, d, "L" + std::to_string(lvl),
                               "echo=" + std::to_string(e.kelp) + "," + std::to_string(e.ally) + "," +
                                   std::to_string(e.ally_head) + "," + std::to_string(e.enemy) + "," +
                                   std::to_string(e.enemy_head),
                               "self=" + std::to_string(expected)});
            }
        }
    }
    if (!walls.empty()) {
        wall_dirs = walls;
        std::set<int> tiles;
        for (int d : walls)
            if (nb(d) >= 0) tiles.insert(nb(d));
        if (!tiles.empty()) {
            std::set<int> u = m.reserved;            // a new set: intel rebuilds m.reserved every turn
            u.insert(tiles.begin(), tiles.end());
            m.reserved = std::move(u);
        }
    }
    peers = std::move(new_peers);
}

bool Probe::send(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now,
                 const policy::Policy& pol)
{
    if (!hp::PORTAL_PROBE || &pol == &policy::QUEEN) return false;
    if (!body.predicted.has_value() || body.predicted->empty() || body.predicted->back() < 0) return false;
    const std::vector<int>& tiles = *body.predicted;
    const int head = tiles.back();
    const int base = head * 4;
    const int neck = tiles.size() >= 2 ? tiles[tiles.size() - 2] : -3;
    const std::vector<int>& edge = m.edge;
    const std::vector<int>& nbr = m.nbr;
    std::vector<int> dirs;
    for (int d = 0; d < 4; ++d)
        if (edge[static_cast<std::size_t>(base + d)] == 3 && nbr[static_cast<std::size_t>(base + d)] != neck)
            dirs.push_back(d);
    if (dirs.empty()) return false;
    const int stuck = _stuck(m, tiles, head, now) ? 1 : 0;
    const auto [x, y] = m.xy(head);
    const int length = static_cast<int>(tiles.size()), nd = next_dir;
    for (int d : dirs)
        ct.send_sonar(_DIRS[d], communication::encode_probe(x, y, length, stuck, d == nd ? 1 : 0));
    sent = dirs;
    sent_from = head;
    int total = 0;
    for (int d : dirs) total += _hits_self(m, tiles, head, d, now);
    self_expected = total;
    return true;
}

bool _stuck(const mapping::Map& m, const std::vector<int>& tiles, int head, int now)
{
    const int base = head * 4;
    const std::vector<int>& edge = m.edge;
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& occ = m.occ;
    const std::vector<int>& seen = m.last_seen;
    const std::set<int>& reserved = m.reserved;
    const std::set<int> body(tiles.size() > 1 ? tiles.begin() + 1 : tiles.end(), tiles.end());   // tiles[1:]
    for (int d = 0; d < 4; ++d) {
        if (edge[static_cast<std::size_t>(base + d)] == 3) continue;
        const int t = nbr[static_cast<std::size_t>(base + d)];
        if (t < 0 || body.count(t) || reserved.count(t) ||
            (occ[static_cast<std::size_t>(t)] != 0 && now - seen[static_cast<std::size_t>(t)] <= 0))
            continue;
        return false;
    }
    return true;
}

int _hits_self(const mapping::Map& m, const std::vector<int>& tiles, int head, int d, int now)
{
    const std::set<int> body(tiles.begin(), tiles.end());
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& seen = m.last_seen;
    const std::vector<int>& occ = m.occ;
    int t = head;
    for (int i = 0; i < m.w + m.h; ++i) {
        t = nbr[static_cast<std::size_t>(t * 4 + d)];
        if (t < 0) return 0;
        if (body.count(t)) return 1;
        if (seen[static_cast<std::size_t>(t)] != now || occ[static_cast<std::size_t>(t)] != 0) return 0;
    }
    return 0;
}

}  // namespace portalprobe
