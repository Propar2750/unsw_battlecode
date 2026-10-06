// Port of defendqueen.py. Spec docs/specs/cpp-port/defendqueen.md.
#include "defendqueen.hpp"
#include "attacking.hpp"
#include "checks.hpp"
#include "config.hpp"
#include "intel.hpp"
#include "policy.hpp"
#include "safety.hpp"
#include <algorithm>
#include <cstdlib>
#include <set>
#include <string>
#include <tuple>

namespace defendqueen {

std::vector<int> threats(const mapping::Map& m, int qt, int now)
{
    const int w = m.w, bh = m.h;
    const int qy = py_floordiv(qt, w), qx = py_mod(qt, w);
    const std::vector<int>& occ = m.occ;
    const std::vector<int>& last_seen = m.last_seen;
    const int r = unswbc::Constants::VISION_RADIUS;
    std::vector<std::tuple<int, int, int>> out;
    std::set<int> done;
    for (int h : m.enemy_view) {
        if (!(occ.at(static_cast<std::size_t>(h)) & 4) || done.count(h)       // bit 2: is_head
            || last_seen.at(static_cast<std::size_t>(h)) != now)
            continue;
        done.insert(h);
        const int hy = py_floordiv(h, w), hx = py_mod(h, w);
        int dx = std::abs(hx - qx);
        dx = std::min(dx, w - dx);
        int dy = std::abs(hy - qy);
        dy = std::min(dy, bh - dy);
        if (dx > r || dy > r) continue;   // it can't see her
        const std::optional<int> length = safety::reach_length(m, h, checks::Enemy::E2);
        if (safety::_can_reach(m, h, qt, length.value(), {}, now)) out.emplace_back(std::max(dx, dy), dx + dy, h);
    }
    std::sort(out.begin(), out.end());
    std::vector<int> result;
    for (const auto& e : out) result.push_back(std::get<2>(e));
    return result;
}

bool defend(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now)
{
    const auto q = intel::board.queen_xy(now);
    if (!q.has_value()) return false;
    const unswbc::Position pos = ct.get_position();
    const int head = m.idx(pos.x, pos.y);
    const std::vector<int>& tiles = body.tiles;
    if (head < 0 || tiles.empty()) return false;
    const int qx = std::get<0>(*q), qy = std::get<1>(*q);
    const int qt = m.idx(qx, qy);
    for (int h : threats(m, qt, now)) {
        const auto dirs = attacking::sprint_attack_viable(m, tiles, head, h, now);
        if (dirs.has_value() && !dirs->empty()) {
            if (config::DEBUG)
                ct.output_log("DEFENDQ", now, h, std::to_string(qx) + "," + std::to_string(qy),
                              now - std::get<2>(*intel::board.queen), dirs->size());
            attacking::attack(ct, *dirs);
            return true;
        }
    }
    return false;
}

}  // namespace defendqueen
