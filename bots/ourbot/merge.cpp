// Port of merge.py. Spec docs/specs/cpp-port/merge.md.
#include "merge.hpp"
#include "checks.hpp"
#include "communication.hpp"
#include "config.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "movement.hpp"
#include "pathfinding.hpp"
#include "policy.hpp"
#include "pyutil.hpp"
#include "safety.hpp"
#include <algorithm>
#include <cstdlib>
#include <set>

namespace merge {

bool merging(int now)
{
    return now >= unswbc::Constants::MAX_ROUNDS - hp::MERGE_ROUNDS;
}

bool suicide_now(unswbc::Controller& ct, const mapping::Map& m, int now)
{
    const auto& msgs = intel::board.merge_msgs;
    const int length = ct.get_length();
    communication::merge_target.hear(msgs, now, length);
    const unswbc::Position pos = ct.get_position();
    if (communication::should_suicide(msgs, pos.x, pos.y, length, m.w, m.h)) {
        if (config::DEBUG) ct.output_log("MERGE suicide", now, length);
        return true;
    }
    return false;
}

bool walk(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head, int now)
{
    const auto t = communication::merge_target.get(now, ct.get_length());
    if (!t.has_value()) return false;   // a returned (x, y) is never empty: `not t` is only None
    const int d = walk_dir(m, tiles, head, now, t->first, t->second);
    if (d < 0) return false;
    if (config::DEBUG) ct.output_log("MERGE walk", now, t->first, t->second, d);
    movement::step(ct, m, head, d, now, policy::NORMAL);
    return true;
}

int walk_dir(const mapping::Map& m, const std::vector<int>& body_tiles, int head, int now, int tx, int ty)
{
    if (head < 0 || body_tiles.empty()) return -1;
    const policy::Policy& pol = policy::NORMAL;
    const int w = m.w, h = m.h;

    // idx >= 0 at every call (head, A* tiles); py_mod / py_floordiv anyway, the same on non-negatives
    auto cheb = [&](int idx) {
        const int dx = std::abs(py_mod(idx, w) - tx);
        const int dy = std::abs(py_floordiv(idx, w) - ty);
        return std::max(std::min(dx, w - dx), std::min(dy, h - dy));
    };

    const int near = cheb(head);
    const int r = unswbc::Constants::VISION_RADIUS;
    if (near <= 1) return -1;
    const int reach = near > r ? r : 1;
    const int hb = head * 4;
    // N4 (spec 2026-10-06-sprint-checks-41 §8): a first step is avoided when checks(no_room(pol)) fails it: E1 (an
    // enemy head that can reach it) or F1 (it closes an ally head's last open side). The chosen step gets its R1 check
    // below, as before.
    const checks::Spec first = checks::no_room(pol);
    std::set<int> avoid;   // every neighbour slot, a negative one too, checked N, E, S, W
    for (int i = hb; i < hb + 4; ++i) {
        const int n = py_at(m.nbr, i);
        if (!checks::checks(m, first, body_tiles, head, i - hb, now, pol).ok()) avoid.insert(n);
    }
    const int d = pathfinding::astar_toward(m, head, m.idx(tx, ty), now,
                                            [&](int idx) { return cheb(idx) <= reach; }, hp::MERGE_WALK_MAX_NODES,
                                            &avoid);
    if (d < 0) return -1;
    const int step = py_at(m.nbr, hb + d);
    if (safety::safe_check(m, body_tiles, {step}, now, py_at(m.pearl, step) != 0, checks::Room::R1, pol)
        == safety::DEAD_END)
        return -1;
    return d;
}

}  // namespace merge
