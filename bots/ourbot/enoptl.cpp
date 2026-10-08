// ENOPTL, the expected number of pearls to lose. Spec docs/specs/2026-10-09-enoptl.md; rules in the header.
#include "enoptl.hpp"
#include "certaintrap.hpp"
#include "checks.hpp"
#include "enemy_length.hpp"
#include "helper.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "safety.hpp"
#include <algorithm>
#include <cstddef>
#include <set>
#include <utility>

namespace enoptl {

namespace {

constexpr int KELP = -1;
constexpr int MIN_SIZE = unswbc::Constants::MIN_SIZE;

// ceil(length / 2): the pearls a dead dragon of this length drops (length >= 0)
int dropped(int length) { return (length + 1) / 2; }

bool head_bit(int v) { return (v & 4) != 0; }
int id_of(int v) { return v >> 5; }

// Tiles in view (last_seen == now) holding a part of dragon `id`: the lower bound enemy_length also counts.
int parts_in_view(const mapping::Map& m, int id, int now)
{
    int c = 0;
    for (std::size_t t = 0; t < static_cast<std::size_t>(m.n); ++t)
        if (m.last_seen[t] == now && m.occ[t] != 0 && id_of(m.occ[t]) == id) ++c;
    return c;
}

// The smallest enemy length l >= MIN_SIZE whose sprint from h reaches idx past post, or 0 if none does. The loop
// ends at the first l with max(1, ceil(l/4)) + (l - 2) >= SPRINT_ATTACK_MAX_STEPS: every step up to the cap is then
// affordable, so a longer enemy reaches nothing more (l = 5 at the cap 5).
int required_length(const mapping::Map& m, int h, int idx, const std::set<int>& post, int now)
{
    for (int l = MIN_SIZE;; ++l) {
        if (safety::reach_steps(m, h, idx, l, post, now) > 0) return l;
        const int steps = std::max(1, (l + 3) / 4) + std::max(0, l - 2);
        if (steps >= hp::SPRINT_ATTACK_MAX_STEPS) return 0;
    }
}

// One head's T2 value (spec §3): seen / sure are its known length and whether that is exact.
double enemy_value(const mapping::Map& m, int h, int seen, bool sure, int head, const std::set<int>& post, int L,
                   int now)
{
    const int req = required_length(m, h, head, post, now);
    if (req == 0) return 0;                                   // can't reach us at any length
    if (sure && req > seen) return 0;                         // known to be too short
    const int add = std::max(0, req - seen);
    const int est = std::max(seen, req);
    const double weight = 1.0 - static_cast<double>(std::min(add, 3)) / 3.0;
    return static_cast<double>(std::max(0, L - est)) * weight;
}

// T2 (spec §3): the worst head in view, plus sonar reports for the queen.
double enemy_term(const mapping::Map& m, int head, const std::set<int>& post, int L, int now, bool queen)
{
    const auto& table = enemy_length::enemies.table;
    double worst = 0;
    std::set<int> done;                                       // in-view heads scored
    for (int h : m.enemy_view) {
        const int v = m.occ[static_cast<std::size_t>(h)];
        if (!head_bit(v) || m.last_seen[static_cast<std::size_t>(h)] != now || done.count(h) != 0) continue;
        done.insert(h);
        int seen;
        bool sure;
        if (table.contains(id_of(v))) {
            const auto& rec = table.get(id_of(v));            // (last_seen, sure, est_length_min)
            seen = std::get<2>(rec);
            sure = std::get<1>(rec);
        } else {
            seen = parts_in_view(m, id_of(v), now);
            sure = false;
        }
        worst = std::max(worst, enemy_value(m, h, seen, sure, head, post, L, now));
    }
    if (!queen) return worst;
    const std::vector<int>& rep = intel::board.reported;
    const std::vector<std::pair<int, bool>>& lens = intel::board.reported_len;
    for (std::size_t i = 0; i < rep.size(); ++i) {
        const int r = rep[i];
        if (r < 0 || done.count(r) != 0) continue;            // our own record wins for a head in view
        const std::pair<int, bool> ls = i < lens.size() ? lens[i] : std::pair<int, bool>{0, false};
        worst = std::max(worst, enemy_value(m, r, ls.first, ls.second, head, post, L, now));
    }
    return worst;
}

// T3 (spec §4), T1 not fired and head >= 0 or -2.
double room_term(const mapping::Map& m, const std::vector<int>& end_body, int L, int now, const policy::Policy& pol)
{
    const checks::Room level = checks::full(pol).room;
    const int T = checks::room_tiles(level);
    if (T <= 0) return 0;
    const int room = std::get<1>(safety::_raw(m, end_body, now, level, pol));
    return (static_cast<double>(L) / 3.0) * (1.0 - static_cast<double>(std::min(room, T)) / static_cast<double>(T));
}

// T4 (spec §5): every ally head whose open neighbours all lie in post.
double friend_term(const mapping::Map& m, const std::set<int>& post, int now)
{
    double sum = 0;
    for (const auto& [h, open_] : safety::_ally_heads(m, now)) {
        bool closed = true;
        for (int n : open_) {
            if (post.count(n) == 0) {
                closed = false;
                break;
            }
        }
        if (!closed) continue;
        const int len = parts_in_view(m, id_of(m.occ[static_cast<std::size_t>(h)]), now);
        sum += friend_loss(std::max(len, MIN_SIZE));
    }
    return sum;
}

// T5 (spec §6): this turn's view, ally heads vs enemy heads.
double crowd_term(const mapping::Map& m, int L, int now)
{
    std::set<int> allies, enemies;
    for (int h : m.ally_heads) {
        const int v = m.occ[static_cast<std::size_t>(h)];
        if (head_bit(v) && ((v >> 1) & 1) == m.my_team && m.last_seen[static_cast<std::size_t>(h)] == now)
            allies.insert(h);
    }
    for (int h : m.enemy_view) {
        const int v = m.occ[static_cast<std::size_t>(h)];
        if (head_bit(v) && m.last_seen[static_cast<std::size_t>(h)] == now) enemies.insert(h);
    }
    if (allies.size() <= enemies.size()) return 0;
    return -hp::ENOPTL_RECOVERY * static_cast<double>(dropped(L));
}

}  // namespace

double Terms::total() const { return trap + enemy + room + friends + crowd + portal; }

Terms terms(const mapping::Map& m, const std::vector<int>& end_body, bool crossed_portal, int now,
            const policy::Policy& pol)
{
    Terms out;
    if (end_body.empty()) return out;
    const int L = static_cast<int>(end_body.size());
    const int head = end_body.back();
    out.crowd = crowd_term(m, L, now);
    if (head == KELP) {                                       // the move kills us
        out.trap = L;
        return out;
    }
    if (crossed_portal) out.portal = hp::ENOPTL_ALPHA_CROSS * L;
    else if (safety::portal_side(m, head)) out.portal = hp::ENOPTL_ALPHA_ADJ * L;
    std::set<int> post;
    for (int t : end_body)
        if (t >= 0) post.insert(t);
    out.friends = friend_term(m, post, now);
    if (head < 0) {                                           // -2: a portal with an unknown exit
        out.room = room_term(m, end_body, L, now, pol);       // negative head: (DEAD_END, 0) -> L/3
        return out;
    }
    if (certaintrap::timed(m, end_body, now)) out.trap = L;
    else out.room = room_term(m, end_body, L, now, pol);
    out.enemy = enemy_term(m, head, post, L, now, &pol == &policy::QUEEN);
    return out;
}

double value(const mapping::Map& m, const std::vector<int>& end_body, bool crossed_portal, int now,
             const policy::Policy& pol)
{
    return std::max(0.0, terms(m, end_body, crossed_portal, now, pol).total());
}

double step_value(const mapping::Map& m, const std::vector<int>& body, int head, int d, int now,
                  const policy::Policy& pol)
{
    if (body.empty() || head < 0 || d < 0 || d > 3) return 0;
    const std::size_t slot = static_cast<std::size_t>(head) * 4 + static_cast<std::size_t>(d);
    const int end = m.nbr[slot];
    const bool crossed = m.edge[slot] == 3;
    const std::vector<int> after =
        end >= 0 ? safety::body_after(m, body, {end}, now) : safety::final_body(body, {end}, false);
    return value(m, after, crossed, now, pol);
}

double split_value(const mapping::Map& m, const std::vector<int>& tiles, int k, int now, const policy::Policy& pol)
{
    const int L = static_cast<int>(tiles.size());
    if (k < MIN_SIZE || k > L - MIN_SIZE) return 0;
    const std::size_t ku = static_cast<std::size_t>(k);
    const std::vector<int> child(tiles.rbegin() + static_cast<std::ptrdiff_t>(L - k), tiles.rend());
    const std::vector<int> parent(tiles.begin() + static_cast<std::ptrdiff_t>(ku), tiles.end());
    auto part = [&](const std::vector<int>& body) -> double {
        if (body.back() < 0) return 0;                        // unknown head: nothing to score
        Terms t = terms(m, body, false, now, pol);
        t.portal = 0;                                         // neither part moves
        return std::max(0.0, t.total());
    };
    return part(child) + part(parent);
}

double friend_loss(int length)
{
    if (length < MIN_SIZE) return 0;
    return static_cast<double>(length) - hp::ENOPTL_RECOVERY * static_cast<double>(dropped(length));
}

}  // namespace enoptl
