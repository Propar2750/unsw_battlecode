// Port of intel.py: sonar memory (receive) and this turn's word (send). Spec docs/specs/cpp-port/intel.md.
#include "intel.hpp"
#include "communication.hpp"
#include "config.hpp"
#include "enemy_length.hpp"
#include "hyperparameters.hpp"
#include "merge.hpp"
#include "pseudoqueen.hpp"
#include <algorithm>
#include <cstdint>
#include <cstdlib>

namespace intel {

namespace {
// Python's v[a:b] bounds for a list of size n: a negative bound counts from the end, both clamped to [0, n].
std::pair<int, int> py_slice_bounds(int n, int a, int b)
{
    auto norm = [n](int i) {
        if (i < 0) { i += n; if (i < 0) i = 0; }
        else if (i > n) i = n;
        return i;
    };
    return {norm(a), norm(b)};
}
}  // namespace

int _cheb(const mapping::Map& m, int a, int b)
{
    const int w = m.w, h = m.h;
    const int ay = py_floordiv(a, w), ax = py_mod(a, w);
    const int by = py_floordiv(b, w), bx = py_mod(b, w);
    const int dx = std::abs(ax - bx);
    const int dy = std::abs(ay - by);
    return std::max(std::min(dx, w - dx), std::min(dy, h - dy));
}

int _manh(const mapping::Map& m, int a, int b)
{
    const int w = m.w, h = m.h;
    const int ay = py_floordiv(a, w), ax = py_mod(a, w);
    const int by = py_floordiv(b, w), bx = py_mod(b, w);
    const int dx = std::abs(ax - bx);
    const int dy = std::abs(ay - by);
    return std::min(dx, w - dx) + std::min(dy, h - dy);
}

void Intel::reset()
{
    merge_msgs.clear();
    probes.clear();
    queen.reset();
    reported.clear();
    reported_len.clear();
    distress.reset();
    distress_order.reset();
    claims.clear();
    last_claims.clear();
}

void Intel::update(unswbc::Controller& ct, mapping::Map& m, int now, const policy::Policy& pol)
{
    distress.reset();
    distress_order.reset();
    last_claims = claims;                                // a new turn: no claim yet (normal_turn sets it)
    claims.clear();
    const bool is_queen = &pol == &policy::QUEEN;        // identity: a _replace copy of QUEEN is not her
    const unswbc::Position pos = ct.get_position();
    const int w = m.w, h = m.h;
    std::vector<std::tuple<int, int, int>>& msgs = merge_msgs;
    msgs.clear();
    probes.clear();
    const bool probe_on = hp::PORTAL_PROBE && !is_queen;
    // Python's `reported` dict: insertion order; the value is the tile's raw (length, sure) as heard (spec
    // 2026-10-09-enoptl §8: heard twice, the larger length, sure only if every report of it was sure)
    PyDict<int, std::pair<int, bool>> rep;
    const int q_max = hp::QUEEN_POS_MAX_AGE;
    const int e_max = hp::ENEMY_REPORT_MAX_AGE;
    const bool claims_on = hp::PEARL_CLAIMS;
    for (std::uint64_t word : ct.get_sonar_messages()) {
        const std::optional<communication::Decoded> dec = communication::decode(word);
        if (!dec.has_value()) continue;
        const communication::Decoded& msg = *dec;
        int typ = static_cast<int>(msg.index()) + 1;
        // a QUEEN_POS word's (x, y, r4): set by a QUEEN_POS word, or by a QUEEN_CLAIM's queen part
        int qp_x = 0, qp_y = 0, qp_r4 = 0;
        if (typ == communication::TYPE_TASK) continue;   // spec 2026-10-06-child-task §1: childtask reads it, not intel
        if (typ == communication::TYPE_PORTAL_PROBE) {   // portalprobe.read uses it; never a claim (typ >= 5 below)
            if (probe_on) {
                const auto& p = std::get<communication::PortalProbeMsg>(msg);
                probes.emplace_back(p.x, p.y, p.length, p.stuck, p.intent);
            }
            continue;
        }
        if (typ >= communication::TYPE_PEARL_CLAIM) {    // PEARL_CLAIM (5) or QUEEN_CLAIM (6)
            if (!claims_on) continue;                    // switched off: dropped as before the types existed
            if (typ == communication::TYPE_PEARL_CLAIM) {
                const auto& c = std::get<communication::PearlClaimMsg>(msg);
                if (!is_queen)
                    for (const auto& [x, y] : c.xys) _hear_claim(x, y, w, h, now);   // issue #43: every tile
                continue;
            }
            const auto& c = std::get<communication::QueenClaimMsg>(msg);
            if (!is_queen)
                for (const auto& [x, y] : c.xys) _hear_claim(x, y, w, h, now);       // issue #43: every tile
            typ = communication::TYPE_QUEEN_POS;         // QUEEN_CLAIM's queen part: a QUEEN_POS word
            qp_x = c.qx; qp_y = c.qy; qp_r4 = c.qr4;
        } else if (typ == communication::TYPE_QUEEN_POS) {
            const auto& q = std::get<communication::QueenPosMsg>(msg);
            qp_x = q.x; qp_y = q.y; qp_r4 = q.r4;
        }
        if (typ == communication::TYPE_DISTRESS) {
            // spec 2026-10-07-queen-room-tiers-distress A3: only the named ally keeps the order; off-map garbage dropped
            const auto& dm = std::get<communication::DistressMsg>(msg);
            if (is_queen || dm.id != ct.get_id() || dm.qx >= w || dm.qy >= h) continue;
            if (!dm.pseudo) {
                // spec 2026-10-09-pseudo-queen §3: a real queen's order beats any pseudo order; the first one kept wins
                if (!distress_order.has_value() || distress_order->pseudo)
                    distress_order = DistressOrder{dm.qx, dm.qy, dm.side};
                continue;
            }
            if (pseudoqueen::active) {   // a pseudo queen yields only to a higher-priority caller
                const int mine = std::min(ct.get_length(), communication::MAX_DISTRESS_LENGTH);
                if (!(mine < dm.length || (mine == dm.length && ct.get_id() > dm.sender))) {
                    if (config::DEBUG) ct.output_log("DISTRESS ignore", now, dm.sender, dm.length, mine);
                    continue;
                }
            }
            if (!distress_order.has_value())   // the first pseudo order kept; never over a queen's
                distress_order = DistressOrder{dm.qx, dm.qy, dm.side, true, dm.length, dm.sender};
            continue;
        }
        if (typ == communication::TYPE_STATUS) {
            const auto& s = std::get<communication::StatusMsg>(msg);
            if (!(s.x == pos.x && s.y == pos.y)) msgs.emplace_back(s.x, s.y, s.length);
            continue;
        }
        if (typ == communication::TYPE_QUEEN_POS) {
            const int x = qp_x, y = qp_y;
            const int age = py_mod(now - qp_r4, 4);
            if (is_queen || x >= w || y >= h || age > now) continue;   // age > now: a round before 0, garbage
            if (age == 0) msgs.emplace_back(x, y, communication::MAX_LENGTH);
            if (age <= q_max) _offer(x, y, now - age);
        } else if (is_queen) {                            // ENEMIES: the enemy slots
            const auto& e = std::get<communication::EnemiesMsg>(msg);
            const int age = py_mod(now - e.r4, 4);
            if (age <= e_max && age <= now) {
                for (std::size_t i = 0; i < e.xys.size(); ++i) {
                    const auto [x, y] = e.xys[i];
                    if (x >= w || y >= h) continue;
                    const std::pair<int, bool> ln = e.lens[i];   // decode fills one per slot
                    const int t = y * w + x;
                    if (!rep.contains(t)) {
                        rep.set(t, ln);
                    } else {                              // first-heard order kept
                        const std::pair<int, bool> old = rep.get(t);
                        rep.set(t, {std::max(old.first, ln.first), old.second && ln.second});
                    }
                }
            }
        } else {                                          // ENEMIES: the queen part, not a merge msg
            const auto& e = std::get<communication::EnemiesMsg>(msg);
            const int x = e.qx, y = e.qy;
            const int age = py_mod(now - e.qr4, 4);
            if (x < w && y < h && age <= now && age <= q_max) _offer(x, y, now - age);
        }
    }
    if (is_queen) {
        const int head = m.idx(pos.x, pos.y);
        const int r = unswbc::Constants::VISION_RADIUS;
        std::vector<int> kept;
        std::vector<std::pair<int, bool>> kept_len;
        for (const auto& kv : rep)
            if (_cheb(m, kv.first, head) > r) {
                kept.push_back(kv.first);
                kept_len.push_back(kv.second);
            }
        reported = std::move(kept);
        reported_len = std::move(kept_len);
        m.reserved = std::set<int>();                     // never a ring in her own process
    } else {
        _look(m, now);
        m.reserved = ring(m, now);
    }
}

void Intel::_hear_claim(int x, int y, int w, int h, int now)
{
    if (x >= w || y >= h) return;
    const int t = y * w + x;
    if (std::find(last_claims.begin(), last_claims.end(), t) != last_claims.end()) return;   // our own, per tile
    const int until = now + hp::PEARL_CLAIM_ROUNDS - 1;
    if ((claimed.contains(t) ? claimed.get(t) : -1) < until) claimed.set(t, until);
}

std::set<int> Intel::ring(const mapping::Map& m, int now) const
{
    if (!queen.has_value() || std::get<2>(*queen) != now) return {};
    const int b = m.idx(std::get<0>(*queen), std::get<1>(*queen)) * 4;
    const auto [s, e] = py_slice_bounds(static_cast<int>(m.nbr.size()), b, b + 4);
    std::set<int> out;
    for (int i = s; i < e; ++i) {
        const int t = m.nbr[static_cast<std::size_t>(i)];
        if (t >= 0) out.insert(t);
    }
    return out;
}

void Intel::_offer(int x, int y, int rnd)
{
    if (!queen.has_value() || rnd >= std::get<2>(*queen)) queen = std::make_tuple(x, y, rnd);
}

void Intel::_look(const mapping::Map& m, int now)
{
    const int w = m.w;
    for (int t : m.ally_heads) {
        if ((m.occ[static_cast<std::size_t>(t)] >> 5) <= 1) {
            _offer(py_mod(t, w), py_floordiv(t, w), now);
            return;
        }
    }
}

void Intel::call_distress(unswbc::Controller& ct, const mapping::Map& m, int head, int now, int side)
{
    distress.reset();
    if (head < 0) return;
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& occ = m.occ;
    const std::vector<int>& last_seen = m.last_seen;
    const int team = m.my_team, me = ct.get_id();
    std::vector<std::pair<int, int>> cands;   // (dragon id, side), N E S W
    for (int d = 0; d < 4; ++d) {
        const int t = nbr[static_cast<std::size_t>(head * 4 + d)];
        if (t < 0) continue;
        const int v = occ[static_cast<std::size_t>(t)];
        // Python: (v >> 1) & 1 == team is ((v >> 1) & 1) == team (& binds tighter there, not in C++)
        if (v != 0 && last_seen[static_cast<std::size_t>(t)] == now && ((v >> 1) & 1) == team && (v >> 5) != me)
            cands.emplace_back(v >> 5, d);
    }
    if (side >= 0)   // the stay's call (spec 2026-10-09-queen-stay §S1): the candidate on that side, if any
        std::erase_if(cands, [side](const std::pair<int, int>& c) { return c.second != side; });
    if (cands.empty()) return;
    const auto& [id, at] = cands[static_cast<std::size_t>(py_mod(now, static_cast<int>(cands.size())))];
    const auto [qx, qy] = m.xy(head);
    distress = DistressCall{id, at, qx, qy};
    if (pseudoqueen::active) {   // spec 2026-10-09-pseudo-queen §3: tagged; the real queen's call keeps the defaults
        distress->pseudo = true;
        distress->length = ct.get_length();
        distress->sender = me;
    }
}

std::optional<std::tuple<int, int>> Intel::queen_xy(int now)
{
    if (!queen.has_value()) return std::nullopt;
    if (now - std::get<2>(*queen) > hp::QUEEN_POS_MAX_AGE) {
        queen.reset();
        return std::nullopt;
    }
    return std::make_tuple(std::get<0>(*queen), std::get<1>(*queen));
}

std::vector<std::pair<int, int>> Intel::enemies_near_queen(const mapping::Map& m, const std::tuple<int, int>& q,
                                                           int now) const
{
    const int qt = m.idx(std::get<0>(q), std::get<1>(q));
    const std::vector<int>& occ = m.occ;
    const std::vector<int>& last_seen = m.last_seen;
    const int rad = hp::ENEMY_REPORT_RADIUS;
    std::vector<std::tuple<int, int, int>> cands;
    std::set<int> done;
    for (int t : m.enemy_view) {
        if (!(occ[static_cast<std::size_t>(t)] & 4) || done.count(t) || last_seen[static_cast<std::size_t>(t)] != now)
            continue;                                    // bit 2: is_head
        done.insert(t);
        const int c = _cheb(m, t, qt);
        if (c <= rad) cands.emplace_back(c, _manh(m, t, qt), t);
    }
    std::sort(cands.begin(), cands.end());               // t is unique: no ties, any sort is Python's
    std::vector<std::pair<int, int>> out;
    const std::size_t k = std::min(cands.size(), static_cast<std::size_t>(communication::MAX_REPORTED));
    for (std::size_t i = 0; i < k; ++i) {
        const auto [x, y] = m.xy(std::get<2>(cands[i]));
        out.emplace_back(x, y);
    }
    return out;
}

std::pair<int, bool> Intel::_report_length(const mapping::Map& m, int x, int y)
{
    const auto& table = enemy_length::enemies.table;
    const int id = m.occ[static_cast<std::size_t>(m.idx(x, y))] >> 5;
    if (!table.contains(id)) return {4 * hp::SPRINT_ATTACK_MAX_STEPS, true};
    const auto& rec = table.get(id);                     // (last_seen, sure, est_length_min)
    return {std::get<2>(rec), std::get<1>(rec)};
}

void Intel::send(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now,
                 const policy::Policy& pol)
{
    const bool known = body.predicted.has_value() && !body.predicted->empty();     // `if tiles`: None and [] alike
    const int head = known ? body.predicted->back() : -1;
    if (&pol == &policy::QUEEN) {
        if (distress.has_value()) {
            communication::send_all(ct, communication::encode_distress(distress->id, distress->qx, distress->qy,
                                                                       distress->side));
        } else if (head >= 0) {
            const auto [x, y] = m.xy(head);
            communication::send_all(ct, communication::encode_queen(x, y, now));
        }
        return;
    }
    if (distress.has_value()) {
        // spec 2026-10-09-pseudo-queen §3: a pseudo queen's call, tagged with its length (the predicted body's when
        // known) and id; it replaces the normal word this turn
        const int len = known ? static_cast<int>(body.predicted->size()) : ct.get_length();
        communication::send_all(ct, communication::encode_distress(distress->id, distress->qx, distress->qy,
                                                                   distress->side, true, len, ct.get_id()));
        return;
    }
    if (head >= 0 && merge::merging(now)) {
        const auto [x, y] = m.xy(head);
        communication::send_all(ct, communication::encode_status(x, y, static_cast<int>(body.predicted->size())));
        return;
    }
    const std::optional<std::tuple<int, int>> q = queen_xy(now);
    std::vector<std::pair<int, int>> cxys;               // issue #43: the claimed tiles as (x, y)
    for (int t : claims) {
        const auto [cx, cy] = m.xy(t);
        cxys.emplace_back(cx, cy);
    }
    if (!q.has_value()) {
        if (!cxys.empty()) communication::send_all(ct, communication::encode_claim(cxys));
        return;
    }
    const auto [qx, qy] = *q;
    const std::vector<std::pair<int, int>> xys = enemies_near_queen(m, *q, now);
    if (!xys.empty()) {
        std::vector<std::pair<int, bool>> lens;          // spec 2026-10-09-enoptl §8
        for (const auto& [x, y] : xys) lens.push_back(_report_length(m, x, y));
        communication::send_all(ct, communication::encode_enemies(xys, now, qx, qy, std::get<2>(*queen), lens));
        return;
    }
    if (!cxys.empty()) {
        communication::send_all(ct, communication::encode_queen_claim(qx, qy, std::get<2>(*queen), cxys));
        return;
    }
    communication::send_all(ct, communication::encode_queen(qx, qy, std::get<2>(*queen)));
}

}  // namespace intel
