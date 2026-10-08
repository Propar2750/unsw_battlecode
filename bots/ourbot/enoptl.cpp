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
#include <optional>
#include <set>
#include <type_traits>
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
// closed_heads gets the head tile of every ally closed in (T5 leaves them out, spec 2026-10-09-enoptl-fallback §2b).
double friend_term(const mapping::Map& m, const std::set<int>& post, int now, std::set<int>& closed_heads)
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
        closed_heads.insert(h);
        const int len = parts_in_view(m, id_of(m.occ[static_cast<std::size_t>(h)]), now);
        sum += friend_loss(std::max(len, MIN_SIZE));
    }
    return sum;
}

// T5 (spec §6): this turn's view, ally heads vs enemy heads; ally heads in `boxed` (closed in by this end state,
// from T4: about to die, they eat nothing) are left out (spec 2026-10-09-enoptl-fallback §2b).
double crowd_term(const mapping::Map& m, int L, int now, const std::set<int>& boxed)
{
    std::set<int> allies, enemies;
    for (int h : m.ally_heads) {
        const int v = m.occ[static_cast<std::size_t>(h)];
        if (head_bit(v) && ((v >> 1) & 1) == m.my_team && m.last_seen[static_cast<std::size_t>(h)] == now &&
            boxed.count(h) == 0)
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

namespace {

// terms() on two boards: `board` for what other dragons' bodies block (T1's timed reach, T2's enemy reach, T3's room
// search), `m` for the rest (T4's ally boxes, T5's view counts, T6's portal sides). terms() passes m twice;
// split_value passes a copy of m with the other half labelled as an ally body as `board` (spec
// 2026-10-09-enoptl-fallback §3: the friend term is not extended, so T4 stays on m).
Terms terms_on(const mapping::Map& board, const mapping::Map& m, const std::vector<int>& end_body,
               bool crossed_portal, int now, const policy::Policy& pol)
{
    Terms out;
    if (end_body.empty()) return out;
    const int L = static_cast<int>(end_body.size());
    const int head = end_body.back();
    if (head == KELP) {                                       // the move kills us: no ally box (T4 0)
        out.crowd = crowd_term(m, L, now, {});
        out.trap = L;
        return out;
    }
    if (crossed_portal) out.portal = hp::ENOPTL_ALPHA_CROSS * L;
    else if (safety::portal_side(m, head, now)) out.portal = hp::ENOPTL_ALPHA_ADJ * L;
    std::set<int> post;
    for (int t : end_body)
        if (t >= 0) post.insert(t);
    std::set<int> boxed;                                      // ally heads T4 counts: out of T5's count
    out.friends = friend_term(m, post, now, boxed);
    out.crowd = crowd_term(m, L, now, boxed);
    if (head < 0) {                                           // -2: a portal with an unknown exit
        out.room = room_term(board, end_body, L, now, pol);   // negative head: (DEAD_END, 0) -> L/3
        return out;
    }
    if (certaintrap::timed(board, end_body, now)) out.trap = L;
    else out.room = room_term(board, end_body, L, now, pol);
    out.enemy = enemy_term(board, head, post, L, now, &pol == &policy::QUEEN);
    return out;
}

// Every per-turn cache keyed on a Map's address that the scoring can touch (safety's room / escape, enemy and
// friendly caches; pathfinding's bfs cache), moved aside for the life of the stash: they start empty (keyed on no
// Map), and on destruction whatever was filled meanwhile (the copy's results) is dropped and the real Map's caches
// come back exactly as they were. Only safety's room cache is filled today (T3's safety::_raw); the others are
// stashed so that a scoring change can't leak a copy's result. pearls' ally_closer cache (pearls.cpp, file-local)
// is not reachable from here and nothing in the scoring calls it.
class CacheStash {
public:
    CacheStash() { swap_all(); }
    ~CacheStash() { swap_all(); }
    CacheStash(const CacheStash&) = delete;
    CacheStash& operator=(const CacheStash&) = delete;

private:
    void swap_all()
    {
        std::swap(safety_cache_, safety::_safety_cache);
        std::swap(safety_m_, safety::_safety_m);
        std::swap(safety_now_, safety::_safety_now);
        std::swap(enemy_cache_, safety::_enemy_cache);
        std::swap(enemy_m_, safety::_enemy_m);
        std::swap(enemy_now_, safety::_enemy_now);
        std::swap(friendly_cache_, safety::_friendly_cache);
        std::swap(friendly_heads_, safety::_friendly_heads);
        std::swap(friendly_m_, safety::_friendly_m);
        std::swap(friendly_now_, safety::_friendly_now);
        std::swap(bfs_cache_, pathfinding::_cache);
        std::swap(bfs_m_, pathfinding::_cache_m);
        std::swap(bfs_now_, pathfinding::_cache_now);
    }
    std::remove_reference_t<decltype(safety::_safety_cache)> safety_cache_;
    const mapping::Map* safety_m_ = nullptr;
    std::optional<int> safety_now_;
    std::remove_reference_t<decltype(safety::_enemy_cache)> enemy_cache_;
    const mapping::Map* enemy_m_ = nullptr;
    std::optional<int> enemy_now_;
    std::remove_reference_t<decltype(safety::_friendly_cache)> friendly_cache_;
    std::remove_reference_t<decltype(safety::_friendly_heads)> friendly_heads_;
    const mapping::Map* friendly_m_ = nullptr;
    std::optional<int> friendly_now_;
    std::remove_reference_t<decltype(pathfinding::_cache)> bfs_cache_;
    const mapping::Map* bfs_m_ = nullptr;
    std::optional<int> bfs_now_;
};

// Labels `body` (tail first) on board as one ally dragon seen this round (spec 2026-10-09-enoptl-fallback §3): occ
// with our team and id, the head bit on body.back(), last_seen now, and segment j from the tail vacate now + j + 1
// (bodytrack's rule for a confirmed tail) with vacate_id our id. -1 entries are skipped (they keep their place in
// the count). Not added to board.ally_heads: T4 / T5 read the real Map.
void label(mapping::Map& board, const std::vector<int>& body, int now)
{
    const std::size_t n = body.size();
    for (std::size_t j = 0; j < n; ++j) {
        const int t = body[j];
        if (t < 0) continue;
        const std::size_t ti = static_cast<std::size_t>(t);
        board.occ[ti] = static_cast<int>(mapping::pack_occ(board.my_team, j + 1 == n ? 1 : 0, 0, board.my_id));
        board.last_seen[ti] = now;
        board.vacate[ti] = now + static_cast<int>(j) + 1;
        board.vacate_id[ti] = board.my_id;
    }
}

// Undoes label(): body's tiles get m's occ / last_seen / vacate / vacate_id back.
void unlabel(mapping::Map& board, const mapping::Map& m, const std::vector<int>& body)
{
    for (int t : body) {
        if (t < 0) continue;
        const std::size_t ti = static_cast<std::size_t>(t);
        board.occ[ti] = m.occ[ti];
        board.last_seen[ti] = m.last_seen[ti];
        board.vacate[ti] = m.vacate[ti];
        board.vacate_id[ti] = m.vacate_id[ti];
    }
}

}  // namespace

Terms terms(const mapping::Map& m, const std::vector<int>& end_body, bool crossed_portal, int now,
            const policy::Policy& pol)
{
    return terms_on(m, m, end_body, crossed_portal, now, pol);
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
    // spec 2026-10-09-enoptl-fallback §3: each half is scored on a copy of m where the other half is an ally body
    mapping::Map board = m;
    const CacheStash stash;                                   // declared after board: restored before board dies
    auto part = [&](const std::vector<int>& body) -> double {
        if (body.back() < 0) return 0;                        // unknown head: nothing to score
        Terms t = terms_on(board, m, body, false, now, pol);
        t.portal = 0;                                         // neither part moves
        return std::max(0.0, t.total());
    };
    label(board, parent, now);
    const double c = part(child);
    unlabel(board, m, parent);
    label(board, child, now);
    const double p = part(parent);
    return c + p;
}

double friend_loss(int length)
{
    if (length < MIN_SIZE) return 0;
    return static_cast<double>(length) - hp::ENOPTL_RECOVERY * static_cast<double>(dropped(length));
}

}  // namespace enoptl
