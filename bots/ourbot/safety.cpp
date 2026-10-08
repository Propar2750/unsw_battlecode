// Port of safety.py (module spec docs/specs/cpp-port/safety.md). Functions in the Python file's order; every
// line mirrors its Python counterpart (file:line in the comments).
#include "safety.hpp"
#include "config.hpp"
#include "enemy_length.hpp"
#include "helper.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "portalprobe.hpp"
#include <algorithm>
#include <cstdlib>
#include <string>
#include <unordered_map>

namespace safety {

// safety.py:31-39. tiles[-keep:] takes the whole list when keep > len(tiles) (an empty path, eating).
std::vector<int> final_body(const std::vector<int>& body_tiles, const std::vector<int>& path_tiles, bool eat)
{
    const std::size_t keep = body_tiles.size() + (eat ? 1 : 0);
    std::vector<int> tiles(body_tiles);
    tiles.insert(tiles.end(), path_tiles.begin(), path_tiles.end());
    if (keep == 0) return {};
    const std::size_t from = keep >= tiles.size() ? 0 : tiles.size() - keep;
    return std::vector<int>(tiles.begin() + static_cast<std::ptrdiff_t>(from), tiles.end());
}

// Issue #45. Appending a tile and dropping the tail leaves the last L + (pearls eaten) tiles of body + path.
std::vector<int> body_after(const mapping::Map& m, const std::vector<int>& body_tiles,
                            const std::vector<int>& path_tiles, int now)
{
    std::size_t keep = body_tiles.size();
    for (std::size_t s = 1; s <= path_tiles.size(); ++s)
        if (m.probable_pearl(path_tiles[s - 1], now - 1 + static_cast<int>(s))) ++keep;
    std::vector<int> tiles(body_tiles);
    tiles.insert(tiles.end(), path_tiles.begin(), path_tiles.end());
    return std::vector<int>(tiles.end() - static_cast<std::ptrdiff_t>(keep), tiles.end());
}

// Spec 2026-10-08-queen-safety-bundle P2: the engine's sprint (documentation/official/movement.md): per step the head
// moves on, a pearl stops the tail advancing, and each step past the first ceil(L/4) costs one more tail segment.
// out[lo:] is the body; popping the tail is lo += 1, never past the head.
std::vector<int> sprint_body(const mapping::Map& m, const std::vector<int>& body_tiles,
                             const std::vector<int>& path_tiles)
{
    const int free = pathfinding::free_steps(static_cast<int>(body_tiles.size()));
    std::vector<int> out(body_tiles);
    out.reserve(body_tiles.size() + path_tiles.size());
    std::size_t lo = 0;
    auto drop_tail = [&]() {
        if (out.size() - lo > 1) lo += 1;
    };
    for (std::size_t s = 1; s <= path_tiles.size(); ++s) {
        const int t = path_tiles[s - 1];
        // a pearl is eaten the first time its tile is entered in this path
        const bool eat = t >= 0 && m.pearl[static_cast<std::size_t>(t)] != 0
                         && std::find(path_tiles.begin(), path_tiles.begin() + static_cast<std::ptrdiff_t>(s - 1), t)
                                == path_tiles.begin() + static_cast<std::ptrdiff_t>(s - 1);
        out.push_back(t);
        if (!eat) drop_tail();
        if (static_cast<int>(s) > free) drop_tail();   // a paid step
    }
    return std::vector<int>(out.begin() + static_cast<std::ptrdiff_t>(lo), out.end());
}

// safety.py:72-88. friendly_log is not touched.
void clear_cache()
{
    _safety_cache.clear();
    _safety_m = nullptr;
    _safety_now = std::nullopt;
    _enemy_cache.clear();
    _enemy_m = nullptr;
    _enemy_now = std::nullopt;
    _friendly_cache.clear();
    _friendly_heads.clear();
    _friendly_m = nullptr;
    _friendly_now = std::nullopt;
}

// safety.py:91-98
PyDict<SafetyKey, SafetyVal, SafetyKey::Hash>& _turn_cache(const mapping::Map& m, int now)
{
    if (_safety_m != &m || _safety_now != now) {
        _safety_cache.clear();
        _safety_m = &m;
        _safety_now = now;
    }
    return _safety_cache;
}

// safety.py:101-136. trail counts every goal call (count += 1 first); the count is returned (it stops at need).
std::tuple<int, int> _room_search(const mapping::Map& m, const pathfinding::VirtualBody& vb, int head, int now,
                                  int max_age, int room, bool portals, bool allies_open)
{
    const int gap = hp::TRAIL_GAP;
    const int length = vb.length;
    const PyDict<int, int>& seg = vb.seg;
    const int known = vb.known_prefix;
    // room-40 (spec docs/specs/2026-10-05-room-40.md): the goal is max(room, length + ROOM_LENGTH_MARGIN)
    // tiles, length = the checked body's (the final body, or the child for escape_check / split_trapped)
    const int need = std::max(room, length + hp::ROOM_LENGTH_MARGIN);
    int count = 0;

    auto trail = [&](int idx, int t) -> bool {
        // a trail tile our body has already left, with spare steps: follow the trail back round
        // or need tiles reached: room to keep moving
        count += 1;
        if (seg.contains(idx)) {
            const int k = seg.get(idx);
            if (1 <= k && k <= known && (t - 1) - (length - k) >= gap) return true;
        }
        return count >= need;
    };

    pathfinding::Search search(m, head, now, max_age, &vb, true, nullptr, portals, allies_open);
    search.run(trail);
    int code;
    if (search.found >= 0)
        code = ROOM;
    else if (search.unseen_skipped)
        code = UNCERTAIN_DEAD_END;
    else
        code = DEAD_END;
    return {code, count};
}

// safety.py:139-155. Raw codes: nothing rewrites fog any more. The fog rewrite the queen's policy used to force is the
// level R2's pass rule now; a site that reads codes applies its level's pass rule itself, through checks::level_code
// (R2: fog is ROOM from QUEEN_FOG_TILES tiles, else DEAD_END) or checks::room_ok.
std::tuple<int, int> _safety(const mapping::Map& m, const std::vector<int>& body_tiles,
                             const std::vector<int>& path_tiles, int now, bool eat, checks::Room level,
                             const policy::Policy& pol, int tier)
{
    if (body_tiles.empty()) return {DEAD_END, 0};
    // raw: the level's pass rule is the caller's
    return _raw(m, final_body(body_tiles, path_tiles, eat), now, level, pol, tier);
}

// safety.py:158-176. The early returns come before _turn_cache (no reset). The tile goal is the level's.
// The queen (&pol == &policy::QUEEN) searches with allies_open from tier 2 (a tier >= 3 is tier 2: no tier 3, spec
// revision 4), keyed apart (SafetyKey::allies_open); her tier 0 / 1 key equals any other pol's.
std::tuple<int, int> _raw(const mapping::Map& m, const std::vector<int>& final, int now, checks::Room level,
                          const policy::Policy& pol, int tier)
{
    if (final.empty()) return {DEAD_END, 0};
    const int head = final.back();
    if (head < 0) return {DEAD_END, 0};
    const int room = checks::room_tiles(level);
    auto& cache = _turn_cache(m, now);
    SafetyKey key;
    key.body = final;
    key.room_tiles = room;
    key.cross_portals = pol.cross_portals;
    const bool queen = &pol == &policy::QUEEN;
    const bool allies_open = queen && tier >= 2;
    key.allies_open = allies_open;
    if (cache.contains(key)) return std::get<std::tuple<int, int>>(cache.get(key));
    const pathfinding::VirtualBody vb(final);
    const std::tuple<int, int> res =
        _room_search(m, vb, head, now, 0, room, pol.cross_portals, allies_open);
    cache.set(key, SafetyVal(res));
    return res;
}

// safety.py:179-194
std::tuple<int, int> trap_class(const mapping::Map& m, const std::vector<int>& body_tiles, int now,
                                checks::Room level, const policy::Policy& pol, int tier)
{
    return _raw(m, body_tiles, now, level, pol, tier);
}

// safety.py:197-226. The raw code.
int safe_check(const mapping::Map& m, const std::vector<int>& body_tiles, const std::vector<int>& path_tiles,
               int now, bool eat, checks::Room level, const policy::Policy& pol, int tier)
{
    return std::get<0>(_safety(m, body_tiles, path_tiles, now, eat, level, pol, tier));
}

// safety.py:234-304. Direction order heading, +1, +3, +2. A fog end with ESCAPE_FOG_TILES+ tiles is a way out at R1
// (a normal dragon's rule; R0 counts as R1, as for the tile goal) only; R2 and R3 need ROOM (the queen's).
bool escape_check(const mapping::Map& m, const std::vector<int>& final_tiles, int now, checks::Room level,
                  const policy::Policy& pol)
{
    const int L = static_cast<int>(final_tiles.size());
    if (L < 4 || final_tiles[0] < 0) return false;
    const int room = checks::room_tiles(level);
    const bool fog_counts = level <= checks::Room::R1;
    auto& cache = _turn_cache(m, now);
    SafetyKey key;
    key.escape = true;
    key.body = final_tiles;
    key.room_tiles = room;
    key.unseen_counts_as_room = fog_counts;
    key.cross_portals = pol.cross_portals;
    if (cache.contains(key)) return std::get<bool>(cache.get(key));
    const int ch = final_tiles[0];
    std::vector<int> child;                                  // final_tiles[L-3::-1]: tail first; its head is our old tail
    for (int i = L - 3; i >= 0; --i) child.push_back(final_tiles[static_cast<std::size_t>(i)]);
    const std::set<int> child_set(child.begin(), child.end());
    std::set<int> parent;                                    // final_tiles[L-2:], t >= 0
    for (int i = L - 2; i < L; ++i)
        if (final_tiles[static_cast<std::size_t>(i)] >= 0) parent.insert(final_tiles[static_cast<std::size_t>(i)]);
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& pearl = m.pearl;
    const int neck = final_tiles[1];
    int heading = 0;
    if (neck >= 0) {
        for (int d = 0; d < 4; ++d) {
            if (nbr[static_cast<std::size_t>(neck * 4 + d)] == ch) {
                heading = d;
                break;
            }
        }
    }
    bool res = false;
    const int base = ch * 4;
    const int dirs[4] = {heading, (heading + 1) & 3, (heading + 3) & 3, (heading + 2) & 3};
    for (int d : dirs) {
        const int nxt = nbr[static_cast<std::size_t>(base + d)];
        if (nxt == -1) continue;                             // kelp
        if (nxt == -2) break;                                // the child's first step is an unlinked portal: can't follow
        if (child_set.count(nxt) != 0 || parent.count(nxt) != 0) continue;
        const std::vector<int> after = final_body(child, {nxt}, pearl[static_cast<std::size_t>(nxt)] != 0);
        pathfinding::VirtualBody vb(after);
        for (int p : parent) vb.seg.set(p, BLOCKED);
        const auto [code, count] = _room_search(m, vb, nxt, now, -1, room, pol.cross_portals);
        res = code == ROOM || (fog_counts && code == UNCERTAIN_DEAD_END && count >= hp::ESCAPE_FOG_TILES);
        break;
    }
    cache.set(key, SafetyVal(res));
    return res;
}

// issue #28 (spec docs/specs/2026-10-04-split-trap.md). escape_check's child/parent build for a child of k
// segments, but every first step is tried and any way out (room or fog) is enough. Not cached. The level gives the
// tile goal only.
bool split_trapped(const mapping::Map& m, const std::vector<int>& tiles, int k, int now, checks::Room level,
                   const policy::Policy& pol)
{
    if (tiles.empty() || tiles[0] < 0) return false;
    const int n = static_cast<int>(tiles.size());
    const int cut = std::clamp(k, 0, n);                     // Python slice bounds for tiles[:k] / tiles[k:]
    const int ch = tiles[0];
    std::vector<int> child;                                  // tiles[k-1], ..., tiles[0]: tail first, head = our tail
    for (int i = cut - 1; i >= 0; --i) child.push_back(tiles[static_cast<std::size_t>(i)]);
    const std::set<int> child_set(child.begin(), child.end());
    std::set<int> parent;                                    // tiles[k:], t >= 0
    for (int i = cut; i < n; ++i)
        if (tiles[static_cast<std::size_t>(i)] >= 0) parent.insert(tiles[static_cast<std::size_t>(i)]);
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& pearl = m.pearl;
    const int base = ch * 4;
    for (int d = 0; d < 4; ++d) {
        const int nxt = nbr[static_cast<std::size_t>(base + d)];
        if (nxt == -1) continue;                             // kelp / wall
        if (nxt == -2) return false;                         // a portal with an unknown exit: not a sure trap
        if (child_set.count(nxt) != 0 || parent.count(nxt) != 0) continue;
        if (m.occ[static_cast<std::size_t>(nxt)] != 0 && m.last_seen[static_cast<std::size_t>(nxt)] == now)
            continue;                                        // a dragon seen this round blocks the first step
        const std::vector<int> after = final_body(child, {nxt}, pearl[static_cast<std::size_t>(nxt)] != 0);
        pathfinding::VirtualBody vb(after);
        for (int p : parent) vb.seg.set(p, BLOCKED);
        const int code = std::get<0>(_room_search(m, vb, nxt, now, -1, checks::room_tiles(level), pol.cross_portals));
        if (code != DEAD_END) return false;               // ROOM, or fog (UNCERTAIN_DEAD_END): a way out
    }
    return true;
}

// safety.py:335-393 (_can_reach's search), returning the step that enters idx (spec 2026-10-06-defense-r05 §3).
// The layers are insertion-ordered like Python's dicts. n == idx is tested before the last-step and blocked tests.
int reach_steps(const mapping::Map& m, int h, int idx, int length, const std::set<int>& post_set, int now)
{
    if (h == idx) return 0;
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& occ = m.occ;
    const std::vector<int>& last_seen = m.last_seen;
    const std::vector<int>& pearl = m.pearl;
    const int max_steps = hp::SPRINT_ATTACK_MAX_STEPS;
    const int free = std::max(1, py_floordiv(length + 3, 4));   // ceil(length/4) free steps; a single step is always free
    PyDict<int, int> layer;
    layer.set(h, length);
    std::unordered_map<int, int> best;                           // tile -> best length on entering it
    for (int j = 1; j <= max_steps; ++j) {
        PyDict<int, int> nxt;
        const int cost = j > free ? 1 : 0;
        for (const auto& [t, ln] : layer) {
            if (cost != 0 && ln <= 2) continue;                 // can't pay for step j
            const int b = t * 4;
            for (int d = 0; d < 4; ++d) {
                const int n = nbr[static_cast<std::size_t>(b + d)];
                if (n < 0) continue;                             // kelp or unlinked portal
                if (n == idx) return j;
                const std::size_t ni = static_cast<std::size_t>(n);
                if (j == max_steps || post_set.count(n) != 0 || (occ[ni] != 0 && last_seen[ni] == now)) continue;
                const int nl = ln + (pearl[ni] != 0 ? 1 : 0) - cost;
                const auto f = best.find(n);
                if (nl > (f == best.end() ? -1 : f->second)) {
                    best[n] = nl;
                    nxt.set(n, nl);
                }
            }
        }
        if (nxt.size() == 0) return 0;
        layer = std::move(nxt);
    }
    return 0;
}

// safety.py:335-393: reach_steps' search, any step
bool _can_reach(const mapping::Map& m, int h, int idx, int length, const std::set<int>& post_set, int now)
{
    return reach_steps(m, h, idx, length, post_set, now) > 0;
}

// safety.py:396-438. Every tile a step could enter goes in out before the blocked test; h is dropped at the end.
std::set<int> reach_set(const mapping::Map& m, int h, int length, const std::set<int>& blocked, int now)
{
    const std::vector<int>& nbr = m.nbr;
    const std::vector<int>& occ = m.occ;
    const std::vector<int>& last_seen = m.last_seen;
    const std::vector<int>& pearl = m.pearl;
    const int max_steps = hp::SPRINT_ATTACK_MAX_STEPS;
    const int free = std::max(1, py_floordiv(length + 3, 4));
    PyDict<int, int> layer;
    layer.set(h, length);
    std::unordered_map<int, int> best;
    std::set<int> out;
    for (int j = 1; j <= max_steps; ++j) {
        PyDict<int, int> nxt;
        const int cost = j > free ? 1 : 0;
        for (const auto& [t, ln] : layer) {
            if (cost != 0 && ln <= 2) continue;
            const int b = t * 4;
            for (int d = 0; d < 4; ++d) {
                const int n = nbr[static_cast<std::size_t>(b + d)];
                if (n < 0) continue;
                out.insert(n);
                const std::size_t ni = static_cast<std::size_t>(n);
                if (j == max_steps || blocked.count(n) != 0 || (occ[ni] != 0 && last_seen[ni] == now)) continue;
                const int nl = ln + (pearl[ni] != 0 ? 1 : 0) - cost;
                const auto f = best.find(n);
                if (nl > (f == best.end() ? -1 : f->second)) {
                    best[n] = nl;
                    nxt.set(n, nl);
                }
            }
        }
        if (nxt.size() == 0) break;
        layer = std::move(nxt);
    }
    out.erase(h);
    return out;
}

// safety.py:441-455. occ >> 5: dragon id. None: std::nullopt. E2+ fears every head: a head with no record gets the full
// reach and an unsure length gets QUEEN_UNSURE_EXTRA (spec 2026-10-06-sprint-checks-41 §9).
std::optional<int> reach_length(const mapping::Map& m, int h, checks::Enemy level)
{
    const auto& table = enemy_length::enemies.table;
    const int id = m.occ[static_cast<std::size_t>(h)] >> 5;
    const bool fear_all = level >= checks::Enemy::E2;
    if (!table.contains(id)) {
        if (fear_all) return 4 * hp::SPRINT_ATTACK_MAX_STEPS;
        return std::nullopt;
    }
    const auto& rec = table.get(id);                             // (last_seen, sure, est_length_min)
    int length = std::get<2>(rec);
    if (!std::get<1>(rec) && fear_all) length += hp::QUEEN_UNSURE_EXTRA;
    return length;
}

// reported_danger's "could see" test (safety.py:458-486): t within wrapped Chebyshev VISION_RADIUS of idx. dx is
// a plain abs difference (no modulo), wrapped by the w - dx test. Public since defense-r05 (defense's flags).
bool in_view_box(const mapping::Map& m, int idx, int t)
{
    const int w = m.w, h = m.h;
    const int r = unswbc::Constants::VISION_RADIUS;
    const int dx = std::abs(py_mod(t, w) - py_mod(idx, w));
    if (dx > r && w - dx > r) return false;
    const int dy = std::abs(py_floordiv(t, w) - py_floordiv(idx, w));
    return !(dy > r && h - dy > r);
}

// some sonar-reported enemy tile is within the 7x7 box of idx: the cheap first test, so a caller builds
// reported_danger's post_set only when a report is near
bool _report_near(const mapping::Map& m, int idx)
{
    if (idx < 0) return false;
    for (int t : intel::board.reported)
        if (in_view_box(m, idx, t)) return true;
    return false;
}

// safety.py:458-486, plus #34 (spec docs/specs/2026-10-04-queen-death-34.md §2): a reported tile r flags idx
// only if the enemy there could see idx (the 7x7 box, tested first) and could reach it: idx == r, or
// _can_reach from r with the length fear-all assumes for an unknown enemy (4 * SPRINT_ATTACK_MAX_STEPS).
bool reported_danger(const mapping::Map& m, int idx, const std::set<int>& post_set, int now)
{
    const std::vector<int>& rep = intel::board.reported;
    if (idx < 0 || rep.empty()) return false;
    for (int t : rep) {
        if (!in_view_box(m, idx, t)) continue;
        if (t == idx || _can_reach(m, t, idx, 4 * hp::SPRINT_ATTACK_MAX_STEPS, post_set, now)) return true;
    }
    return false;
}

// safety.py:489-505
bool portal_side(const mapping::Map& m, int idx)
{
    if (idx < 0) return false;
    const std::vector<int>& edge = m.edge;
    const std::size_t b = static_cast<std::size_t>(idx) * 4;
    return edge[b] == 3 || edge[b + 1] == 3 || edge[b + 2] == 3 || edge[b + 3] == 3;
}

// Spec 2026-10-06-defense-r05 §2 (R0.5). open[t] counts t's open sides; a tile with <= 1 is marked dead when pushed,
// so each tile is pushed at most once, and popping it takes one side from every live non-enemy tile across an open
// edge (one per slot: two slots into the same tile take two).
std::vector<char> certain_death(const mapping::Map& m, int now)
{
    const std::vector<int>& edge = m.edge;
    const std::vector<int>& nbr = m.nbr;
    const std::size_t n = static_cast<std::size_t>(m.n);
    std::vector<char> dead(n, 0);
    std::vector<char> enemy(n, 0);                               // enemy tiles seen this round: walls
    for (std::size_t t = 0; t < n; ++t) enemy[t] = m.is_enemy(static_cast<int>(t), now, 0) ? 1 : 0;
    std::vector<int> open(n, 0);
    std::vector<int> queue;
    for (std::size_t t = 0; t < n; ++t) {
        if (enemy[t]) continue;
        int c = 0;
        for (std::size_t s = t * 4; s < t * 4 + 4; ++s) {
            const int e = edge[s];
            if (e == 0 || e == 3) c += 1;                        // fog or portal: open for good
            else if (e == 1 && nbr[s] >= 0 && !enemy[static_cast<std::size_t>(nbr[s])]) c += 1;
        }
        open[t] = c;
        if (c <= 1) {
            dead[t] = 1;
            queue.push_back(static_cast<int>(t));
        }
    }
    for (std::size_t i = 0; i < queue.size(); ++i) {
        const std::size_t t = static_cast<std::size_t>(queue[i]);
        for (std::size_t s = t * 4; s < t * 4 + 4; ++s) {
            if (edge[s] != 1 || nbr[s] < 0) continue;
            const std::size_t nb = static_cast<std::size_t>(nbr[s]);
            if (enemy[nb] || dead[nb]) continue;
            open[nb] -= 1;
            if (open[nb] <= 1) {
                dead[nb] = 1;
                queue.push_back(static_cast<int>(nb));
            }
        }
    }
    return dead;
}

namespace {
// post_set of enemy_check / enemy_check_pre (safety.py:581-585, 669-673): our body after the move, -1 left out.
// post_body (spec 2026-10-08-queen-safety-bundle P2): that body as given, else one step onto idx from body_tiles.
std::set<int> post_set_of(const mapping::Map& m, int idx, const std::vector<int>& body_tiles,
                          const std::vector<int>* post_body)
{
    std::set<int> post_set;
    if (post_body != nullptr) {
        for (int t : *post_body)
            if (t >= 0) post_set.insert(t);
        if (post_body->empty()) post_set.insert(idx);
    } else if (!body_tiles.empty()) {
        const std::vector<int> post = final_body(body_tiles, {idx}, m.pearl[static_cast<std::size_t>(idx)] != 0);
        for (int t : post)
            if (t >= 0) post_set.insert(t);
    } else {
        post_set.insert(idx);
    }
    return post_set;
}
// _enemy_m is not m or _enemy_now != now: a new turn (safety.py:573-576, 658-661)
void enemy_turn(const mapping::Map& m, int now)
{
    if (_enemy_m != &m || _enemy_now != now) {
        _enemy_cache.clear();
        _enemy_m = &m;
        _enemy_now = now;
    }
}
bool contains(const std::vector<int>& xs, int x) { return std::find(xs.begin(), xs.end(), x) != xs.end(); }
}  // namespace

// safety.py:508-604. A head this round flags idx if our turn-start length m.my_length (no pearl eaten on this
// step counted) is greater than its length and it can reach idx past our body after the step (#26); E2+ (fear_all)
// skips the length test. The extra dangers (E3 sonar reports, E4 portal sides) come before the no-enemy exit and the
// cache; the key holds the level and tuple(sorted(ignore_heads)) (a sorted copy, duplicates kept). E0 flags nothing.
// Early break on the first reaching head.
bool enemy_check(const mapping::Map& m, int idx, int now, const std::vector<int>& body_tiles,
                 checks::Enemy level, const std::vector<int>& ignore_heads, const std::vector<int>* post_body)
{
    if (idx < 0 || level == checks::Enemy::E0) return false;
    if (level >= checks::Enemy::E3 && _report_near(m, idx)
        && reported_danger(m, idx, post_set_of(m, idx, body_tiles, post_body), now))
        return true;
    if (level >= checks::Enemy::E4 && portal_side(m, idx)) return true;
    const std::vector<int>& enemy_view = m.enemy_view;
    if (enemy_view.empty()) return false;
    enemy_turn(m, now);
    std::vector<int> ignore_sorted(ignore_heads);
    std::sort(ignore_sorted.begin(), ignore_sorted.end());
    const EnemyKey key{idx, post_body != nullptr ? *post_body : body_tiles, static_cast<int>(level), ignore_sorted,
                       post_body != nullptr};
    if (_enemy_cache.contains(key)) return _enemy_cache.get(key);
    const std::set<int> post_set = post_set_of(m, idx, body_tiles, post_body);
    const std::vector<int>& occ = m.occ;
    const std::vector<int>& last_seen = m.last_seen;
    const bool fear_all = level >= checks::Enemy::E2;
    std::set<int> done;
    bool res = false;
    for (int h : enemy_view) {
        const int v = occ[static_cast<std::size_t>(h)];
        if (!(v & 4) || done.count(h) != 0 || h == idx || last_seen[static_cast<std::size_t>(h)] != now
            || contains(ignore_heads, h))                        // bit 2: is_head
            continue;
        done.insert(h);
        const std::optional<int> length = reach_length(m, h, level);
        if (!length) continue;
        if (!fear_all && m.my_length <= *length) continue;  // a tie or a longer enemy is no threat
        if (_can_reach(m, h, idx, *length, post_set, now)) {
            res = true;
            break;
        }
    }
    _enemy_cache.set(key, res);
    return res;
}

// safety.py:607-626
std::vector<Reach> enemy_reaches(const mapping::Map& m, int now, const std::set<int>& blocked,
                                 checks::Enemy level, const std::vector<int>& ignore_heads)
{
    const std::vector<int>& occ = m.occ;
    const std::vector<int>& last_seen = m.last_seen;
    std::vector<Reach> out;
    std::set<int> done;
    for (int h : m.enemy_view) {
        if (!(occ[static_cast<std::size_t>(h)] & 4) || done.count(h) != 0
            || last_seen[static_cast<std::size_t>(h)] != now || contains(ignore_heads, h))   // bit 2: is_head
            continue;
        done.insert(h);
        const std::optional<int> length = reach_length(m, h, level);
        if (!length) continue;
        out.emplace_back(h, *length, reach_set(m, h, *length, blocked, now));
    }
    return out;
}

// safety.py:629-682. enemy_check's rule (turn-start length, #26) on the heads whose reach holds idx. Same cache
// as enemy_check, key with ignore ().
bool enemy_check_pre(const mapping::Map& m, int idx, int now, const std::vector<int>& body_tiles,
                     const std::vector<Reach>& reaches, checks::Enemy level, bool reported,
                     const std::vector<int>* post_body)
{
    if (idx < 0 || level == checks::Enemy::E0) return false;
    if (reported && ((level >= checks::Enemy::E3 && _report_near(m, idx)
                      && reported_danger(m, idx, post_set_of(m, idx, body_tiles, post_body), now))
                     || (level >= checks::Enemy::E4 && portal_side(m, idx))))
        return true;
    if (m.enemy_view.empty()) return false;
    enemy_turn(m, now);
    const EnemyKey key{idx, post_body != nullptr ? *post_body : body_tiles, static_cast<int>(level), {},
                       post_body != nullptr};
    if (_enemy_cache.contains(key)) return _enemy_cache.get(key);
    std::vector<std::tuple<int, int>> cands;
    for (const auto& [h, length, reach] : reaches)
        if (reach.count(idx) != 0) cands.emplace_back(h, length);
    bool res = false;
    if (!cands.empty()) {
        const std::set<int> post_set = post_set_of(m, idx, body_tiles, post_body);
        const bool fear_all = level >= checks::Enemy::E2;
        for (const auto& [h, length] : cands) {
            if (!fear_all && m.my_length <= length) continue;
            if (_can_reach(m, h, idx, length, post_set, now)) {
                res = true;
                break;
            }
        }
    }
    _enemy_cache.set(key, res);
    return res;
}

// safety.py:685-720. Python's `(v >> 1) & 1 != team` is `((v >> 1) & 1) != team` (& binds tighter than != in
// Python, looser in C++). ring = reserved only for an ally that isn't our queen (id 0/1); open keeps nbr's
// N, E, S, W order.
std::vector<std::tuple<int, std::vector<int>>> _ally_heads(const mapping::Map& m, int now)
{
    const std::vector<int>& occ = m.occ;
    const std::vector<int>& last_seen = m.last_seen;
    const std::vector<int>& nbr = m.nbr;
    const std::set<int>& reserved = m.reserved;
    const int team = m.my_team;
    std::vector<std::tuple<int, std::vector<int>>> out;
    std::set<int> done;
    for (int h : m.ally_heads) {
        const int v = occ[static_cast<std::size_t>(h)];
        if (done.count(h) != 0 || !(v & 4) || ((v >> 1) & 1) != team
            || last_seen[static_cast<std::size_t>(h)] != now)    // bit 2: is_head; bit 1: team
            continue;
        done.insert(h);
        const bool ring = (v >> 5) > 1;                          // our queen (id 0/1) may use her ring
        const int b = h * 4;
        std::vector<int> open_;
        for (int k = b; k < b + 4; ++k) {
            const int n = nbr[static_cast<std::size_t>(k)];
            if (n != -1
                && !(n >= 0 && occ[static_cast<std::size_t>(n)] != 0 && last_seen[static_cast<std::size_t>(n)] == now)
                && !(ring && reserved.count(n) != 0))
                open_.push_back(n);
        }
        bool any = false;
        for (int n : open_) {
            if (n < 0 || !m.is_self(n)) {
                any = true;
                break;
            }
        }
        if (any) out.emplace_back(h, open_);
    }
    return out;
}

// safety.py:723-732
bool portal_check(int d)
{
    const std::set<int>& avoid = portalprobe::probe.avoid_dirs;
    return !avoid.empty() && avoid.count(d) != 0;
}

// safety.py:735-806. _friendly_heads is snapshot on the turn's first call; friendly_log gets a line only on a
// cache miss with a True result (DEBUG), before the result is cached. F0 flags nothing (the queen's level).
bool friendly_check(const mapping::Map& m, int idx, int now, const std::vector<int>& body_tiles,
                    checks::Friendly level)
{
    if (level == checks::Friendly::F0 || !hp::FRIENDLY_CHECK || idx < 0 || m.ally_heads.empty()) return false;
    if (_friendly_m != &m || _friendly_now != now) {
        _friendly_cache.clear();
        _friendly_heads = _ally_heads(m, now);
        _friendly_m = &m;
        _friendly_now = now;
    }
    const auto& heads = _friendly_heads;
    if (heads.empty()) return false;
    const FriendlyKey key{idx, body_tiles};
    if (_friendly_cache.contains(key)) return _friendly_cache.get(key);
    std::set<int> post;
    if (!body_tiles.empty()) {
        const std::vector<int> fb = final_body(body_tiles, {idx}, m.pearl[static_cast<std::size_t>(idx)] != 0);
        post.insert(fb.begin(), fb.end());
    } else {
        post.insert(idx);
    }
    bool res = false;
    for (const auto& [h, open_] : heads) {
        bool superset = true;                                    // post.issuperset(open_)
        for (int n : open_) {
            if (post.count(n) == 0) {
                superset = false;
                break;
            }
        }
        if (superset) {
            res = true;
            if (config::DEBUG)
                friendly_log.push_back(PyLogLine{std::string("FRIENDLY"), now, idx, m.xy_str(h)});
            break;
        }
    }
    _friendly_cache.set(key, res);
    return res;
}

}  // namespace safety
