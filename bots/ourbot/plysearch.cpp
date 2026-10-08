// The queen's 3-ply move filter (spec docs/specs/2026-10-08-queen-safety-bundle.md P4).
#include "plysearch.hpp"
#include "actions.hpp"
#include "config.hpp"
#include "defense.hpp"
#include "hyperparameters.hpp"
#include "movement.hpp"
#include "pathfinding.hpp"
#include "safety.hpp"
#include <algorithm>
#include <cstdlib>
#include <optional>
#include <tuple>

namespace plysearch {

namespace {
constexpr int MAX_KILLERS = 4;   // ply-3 paths remembered per ply-1 path (tried first on the next reply)

// wrapped Chebyshev distance between tiles a and b (both >= 0)
int cheb(const mapping::Map& m, int a, int b)
{
    const int dx = std::abs(a % m.w - b % m.w), dy = std::abs(a / m.w - b / m.w);
    return std::max(std::min(dx, m.w - dx), std::min(dy, m.h - dy));
}
}  // namespace

std::string fail_name(Fail f)
{
    switch (f) {
        case Fail::OK: return "-";
        case Fail::RAM: return "RAM";
        case Fail::BLOCK: return "BLOCK";
        case Fail::ILLEGAL: return "ILLEGAL";
    }
    return "-";
}

std::string dirs_str(const std::vector<int>& dirs)
{
    if (dirs.empty()) return "-";
    std::string out;
    for (int d : dirs) out += "NESW"[d & 3];
    return out;
}

// The static board: obstacles are dragons seen this round (her own tiles never: Map::update leaves them 0). Enemy
// heads in enemy_view order without repeats, each with its chain walked tail-ward as enemy_length does (a seen segment
// of the same id whose facing points at the tile before it). The first 64 enemies get a terrain-only reach superset.
Search::Search(const mapping::Map& m, const std::vector<int>& tiles, int head, int now)
    : m_(m), now_(now), n_(m.n), start_(tiles), head_(head), cap_(hp::QUEEN_PLY3_MAX_NODES)
{
    const std::size_t n = static_cast<std::size_t>(n_);
    obst_.assign(n, 0);
    sup_.assign(n, 0);
    for (std::vector<int>* v : {&qstamp_, &qidx_, &pmark_, &gone_, &ostamp_, &oval_, &rsup_, &estamp_, &eidx_,
                                &bstamp_, &bval_, &fmark_, &vmark_})
        v->assign(n, 0);
    qgen_ = pgen_ = rgen_ = egen_ = bgen_ = fgen_ = vgen_ = 1;
    ogen_ = 1;
    for (std::size_t t = 0; t < n; ++t) obst_[t] = m.occ[t] != 0 && m.last_seen[t] == now ? 1 : 0;
    for (int t : tiles)
        if (t >= 0) obst_[static_cast<std::size_t>(t)] = 0;
    if (head < 0 || tiles.empty()) return;
    const std::vector<int>& occ = m.occ;
    for (int h : m.enemy_view) {
        const int v = occ[static_cast<std::size_t>(h)];
        if (!(v & 4) || m.last_seen[static_cast<std::size_t>(h)] != now || ((v >> 1) & 1) == m.my_team) continue;
        if (std::any_of(enemies_.begin(), enemies_.end(), [h](const Enemy& e) { return e.head == h; })) continue;
        Enemy e;
        e.head = h;
        e.len = safety::reach_length(m, h, checks::Enemy::E4).value_or(4 * hp::SPRINT_ATTACK_MAX_STEPS);
        std::vector<int> chain{h};
        for (int t = h;;) {
            int nxt = -1;
            for (int d = 0; d < 4 && nxt < 0; ++d) {
                const int p = m.nbr[static_cast<std::size_t>(t * 4 + d)];
                if (p < 0) continue;
                const int pv = occ[static_cast<std::size_t>(p)];
                if (pv == 0 || (pv & 4) || m.last_seen[static_cast<std::size_t>(p)] != now || (pv >> 5) != (v >> 5)
                    || std::find(chain.begin(), chain.end(), p) != chain.end())
                    continue;
                if (m.nbr[static_cast<std::size_t>(p * 4 + ((pv >> 3) & 3))] == t) nxt = p;
            }
            if (nxt < 0) break;
            chain.push_back(nxt);
            t = nxt;
        }
        e.body.assign(static_cast<std::size_t>(std::max(0, e.len - static_cast<int>(chain.size()))), -1);
        e.body.insert(e.body.end(), chain.rbegin(), chain.rend());
        enemies_.push_back(std::move(e));
    }
    for (std::size_t i = 0; i < enemies_.size() && i < 64; ++i)
        superset(enemies_[i].head, enemies_[i].len, rsup_, 0, uint64_t{1} << i);
}

bool Search::pearl_left(int t) const
{
    const std::size_t u = static_cast<std::size_t>(t);
    return m_.pearl[u] != 0 && gone_[u] != qgen_
           && std::find(reply_path_.begin(), reply_path_.end(), t) == reply_path_.end();
}

bool Search::tick()
{
    nodes_ += 1;
    if (nodes_ > cap_) capped_ = true;
    return capped_;
}

// reach()'s layers with nothing blocking but kelp and unknown portal exits: every tile some step could enter (a
// superset of reach() under any walls). bit != 0: sets that bit in sup_, else stamp[tile] = gen.
void Search::superset(int h, int len, std::vector<int>& stamp, int gen, uint64_t bit)
{
    const int free = pathfinding::free_steps(len);
    const int max_steps = hp::SPRINT_ATTACK_MAX_STEPS;
    ++bgen_;
    la_.clear();
    la_.emplace_back(h, len);
    for (int j = 1; j <= max_steps && !la_.empty(); ++j) {
        lb_.clear();
        const int cost = j > free ? 1 : 0;
        for (const auto& [t, ln] : la_) {
            if (cost != 0 && ln <= 2) continue;
            for (int d = 0; d < 4; ++d) {
                const int nb = m_.nbr[static_cast<std::size_t>(t * 4 + d)];
                if (nb < 0) continue;
                const std::size_t u = static_cast<std::size_t>(nb);
                if (bit != 0) sup_[u] |= bit;
                else stamp[u] = gen;
                if (j == max_steps) continue;
                const int nl = ln + (m_.pearl[u] != 0 ? 1 : 0) - cost;
                if (nl > (bstamp_[u] == bgen_ ? bval_[u] : -1)) {
                    bstamp_[u] = bgen_;
                    bval_[u] = nl;
                    lb_.emplace_back(nb, nl);
                }
            }
        }
        std::swap(la_, lb_);
    }
}

bool Search::maybe_reach(std::size_t e, int t) const
{
    return e >= 64 || ((sup_[static_cast<std::size_t>(t)] >> e) & 1) != 0;
}

// safety::reach_steps on the model: layered, a tile kept only with more length than before; the target is tested
// before the walls; the last step is never expanded.
int Search::reach(int h, int len, int target)
{
    if (h == target) return 0;
    const int free = pathfinding::free_steps(len);
    const int max_steps = hp::SPRINT_ATTACK_MAX_STEPS;
    ++bgen_;
    la_.clear();
    la_.emplace_back(h, len);
    for (int j = 1; j <= max_steps; ++j) {
        lb_.clear();
        const int cost = j > free ? 1 : 0;
        for (const auto& [t, ln] : la_) {
            if (cost != 0 && ln <= 2) continue;   // can't pay for step j
            for (int d = 0; d < 4; ++d) {
                const int nb = m_.nbr[static_cast<std::size_t>(t * 4 + d)];
                if (nb < 0) continue;
                if (nb == target) return j;
                if (j == max_steps || obstacle(nb) || her_at(nb)) continue;
                const std::size_t u = static_cast<std::size_t>(nb);
                const int nl = ln + (m_.pearl[u] != 0 ? 1 : 0) - cost;
                if (nl > (bstamp_[u] == bgen_ ? bval_[u] : -1)) {
                    bstamp_[u] = bgen_;
                    bval_[u] = nl;
                    lb_.emplace_back(nb, nl);
                }
            }
        }
        if (lb_.empty()) return 0;
        std::swap(la_, lb_);
    }
    return 0;
}

void Search::load_b1(const std::vector<int>& b1)
{
    b1_ = b1;
    ++qgen_;
    for (std::size_t i = 0; i < b1_.size(); ++i)
        if (b1_[i] >= 0) {
            qstamp_[static_cast<std::size_t>(b1_[i])] = qgen_;
            qidx_[static_cast<std::size_t>(b1_[i])] = static_cast<int>(i);
        }
}

void Search::her_b1()
{
    hdrops_ = 0;
    ++pgen_;
    ++ogen_;
    reply_path_.clear();
}

void Search::set_her(const std::vector<int>& tiles)
{
    load_b1(tiles);
    her_b1();
}

// A ply-3 end (her body set by the caller): no enemy head reaches it and it floods to len tiles.
bool Search::eval_end(int end, int len, const Reply* r)
{
    for (std::size_t e = 0; e < enemies_.size(); ++e) {
        if (r != nullptr && static_cast<int>(e) == r->enemy) continue;
        if (maybe_reach(e, end) && reach(enemies_[e].head, enemies_[e].len, end) > 0) return false;
    }
    if (r != nullptr && rsup_[static_cast<std::size_t>(end)] == rgen_ && reach(r->head, r->len, end) > 0) return false;
    return room_ok(end, len);
}

// Flood from start (not counted) through tiles that are neither obstacles nor her body, never across a portal edge:
// true once need tiles are reached. need <= 0: true.
bool Search::room_ok(int start, int need)
{
    if (need <= 0) return true;
    ++fgen_;
    fq_.clear();
    fq_.push_back(start);
    fmark_[static_cast<std::size_t>(start)] = fgen_;
    int count = 0;
    for (std::size_t i = 0; i < fq_.size(); ++i) {
        const int u = fq_[i];
        for (int d = 0; d < 4; ++d) {
            const std::size_t slot = static_cast<std::size_t>(u * 4 + d);
            if (m_.edge[slot] == 3) continue;
            const int v = m_.nbr[slot];
            if (v < 0 || fmark_[static_cast<std::size_t>(v)] == fgen_ || obstacle(v) || her_at(v)) continue;
            fmark_[static_cast<std::size_t>(v)] = fgen_;
            if (++count >= need) return true;
            fq_.push_back(v);
        }
    }
    return false;
}

// A remembered ply-3 path, re-walked on this reply's board (her body B1, the overlay as set).
bool Search::try_killer(const std::vector<int>& dirs, const Reply* r)
{
    ++pgen_;
    int cur = b1_.back(), eaten = 0;
    for (std::size_t k = 0; k < dirs.size(); ++k) {
        hdrops_ = static_cast<int>(k) - eaten;
        const std::size_t slot = static_cast<std::size_t>(cur * 4 + dirs[k]);
        const int nb = m_.nbr[slot];
        if (m_.edge[slot] == 3 || nb < 0 || her_at(nb) || obstacle(nb)) return false;
        if (pearl_left(nb)) eaten += 1;
        pmark_[static_cast<std::size_t>(nb)] = pgen_;
        cur = nb;
    }
    if (tick()) return false;
    hdrops_ = static_cast<int>(dirs.size()) - eaten;
    return eval_end(cur, static_cast<int>(b1_.size()) + eaten, r);
}

// Ply 3: BFS from her B1 head over free steps, first path per end tile. Her body at node u is B1[depth - eaten:] +
// path(u) (a free step drops the tail unless it eats). Each new end is evaluated as it is made; the first good one
// is remembered as a killer path.
bool Search::exists_ply3(const Reply* r)
{
    for (const std::vector<int>& k : killers_) {
        if (try_killer(k, r)) return true;
        if (capped_) return false;
    }
    const int L1 = static_cast<int>(b1_.size());
    const int F = pathfinding::free_steps(L1);
    const int h1 = b1_.back();
    ++vgen_;
    vmark_[static_cast<std::size_t>(h1)] = vgen_;
    nodes3_.clear();
    nodes3_.push_back(Node{h1, -1, 0, 0, -1});
    for (std::size_t i = 0; i < nodes3_.size(); ++i) {
        const Node u = nodes3_[i];
        if (u.depth >= F) continue;
        ++pgen_;
        for (int k = static_cast<int>(i); nodes3_[static_cast<std::size_t>(k)].parent >= 0;
             k = nodes3_[static_cast<std::size_t>(k)].parent)
            pmark_[static_cast<std::size_t>(nodes3_[static_cast<std::size_t>(k)].tile)] = pgen_;
        for (int d = 0; d < 4; ++d) {
            hdrops_ = u.depth - u.eaten;                       // her body as it stands before this step
            const std::size_t slot = static_cast<std::size_t>(u.tile * 4 + d);
            const int nb = m_.nbr[slot];
            if (m_.edge[slot] == 3 || nb < 0 || vmark_[static_cast<std::size_t>(nb)] == vgen_ || her_at(nb)
                || obstacle(nb))
                continue;
            vmark_[static_cast<std::size_t>(nb)] = vgen_;
            const Node v{nb, static_cast<int>(i), u.depth + 1, u.eaten + (pearl_left(nb) ? 1 : 0), d};
            if (tick()) return false;
            hdrops_ = v.depth - v.eaten;
            pmark_[static_cast<std::size_t>(nb)] = pgen_;
            const bool good = eval_end(nb, L1 + v.eaten, r);
            pmark_[static_cast<std::size_t>(nb)] = 0;
            if (good) {
                std::vector<int> dirs{d};
                for (int k = static_cast<int>(i); nodes3_[static_cast<std::size_t>(k)].parent >= 0;
                     k = nodes3_[static_cast<std::size_t>(k)].parent)
                    dirs.push_back(nodes3_[static_cast<std::size_t>(k)].dir);
                std::reverse(dirs.begin(), dirs.end());
                if (static_cast<int>(killers_.size()) < MAX_KILLERS) killers_.push_back(std::move(dirs));
                return true;
            }
            nodes3_.push_back(v);
        }
    }
    return false;
}

// Every reply of enemy ei (DFS over simple paths); true if one leaves her no good ply-3 move (BLOCK).
bool Search::replies_block(std::size_t ei)
{
    const Enemy& e = enemies_[ei];
    ++egen_;
    for (std::size_t i = 0; i < e.body.size(); ++i)
        if (e.body[i] >= 0) {
            estamp_[static_cast<std::size_t>(e.body[i])] = egen_;
            eidx_[static_cast<std::size_t>(e.body[i])] = static_cast<int>(i);
        }
    const int free_e = pathfinding::free_steps(e.len);
    const int k_max = std::min(REPLY_MAX_STEPS, free_e + std::max(0, e.len - 2));
    her_b1();
    return reply_dfs(ei, e.head, 0, static_cast<int>(e.body.size()), 0, free_e, k_max);
}

// Step j + 1 of enemy ei's reply from cur; its body is body[drops:] + reply_path_[:j] (size segments). A step must not
// enter its body as it stands, a tile already on the reply, her B1 body, or a dragon seen this round (its own vacated
// tiles are free); one of our heads may be rammed as the reply's last step. Each reply is applied as an overlay (the
// tiles its tail left freed, its new tiles occupied) and ply 3 must find a good move against it.
bool Search::reply_dfs(std::size_t ei, int cur, int j, int size, int drops, int free_e, int k_max)
{
    if (j >= k_max) return false;
    const bool paid = j + 1 > free_e;
    if (paid && size <= 2) return false;                     // it can't pay for this step
    const Enemy& e = enemies_[ei];
    const int B = static_cast<int>(e.body.size());
    for (int d = 0; d < 4; ++d) {
        reply_path_.resize(static_cast<std::size_t>(j));
        hdrops_ = 0;                                           // her_at reads B1
        ++pgen_;
        ++ogen_;
        const int nb = m_.nbr[static_cast<std::size_t>(cur * 4 + d)];
        if (nb < 0) continue;
        const std::size_t u = static_cast<std::size_t>(nb);
        if (estamp_[u] == egen_ && eidx_[u] >= drops) continue;   // its body as it stands, tail included
        if (std::find(reply_path_.begin(), reply_path_.end(), nb) != reply_path_.end()) continue;
        if (her_at(nb)) continue;
        const int v = m_.occ[u];
        const bool ally_head = v != 0 && (v & 4) && ((v >> 1) & 1) == m_.my_team && m_.last_seen[u] == now_;
        if (obst_[u] && estamp_[u] != egen_ && !ally_head) continue;
        const bool eat = m_.pearl[u] != 0 && gone_[u] != qgen_;
        int nsize = size + 1, ndrops = drops;
        if (!eat) {                                            // the tail advances
            nsize -= 1;
            ndrops += 1;
        }
        if (paid && nsize > 1) {                               // a paid step costs one more segment
            nsize -= 1;
            ndrops += 1;
        }
        reply_path_.push_back(nb);
        if (tick()) return false;
        // the overlay: tiles of body + reply before ndrops are left, the reply's tiles after it are held
        for (int k = 0; k < ndrops; ++k) {
            const int t = k < B ? e.body[static_cast<std::size_t>(k)] : reply_path_[static_cast<std::size_t>(k - B)];
            if (t < 0) continue;
            ostamp_[static_cast<std::size_t>(t)] = ogen_;
            oval_[static_cast<std::size_t>(t)] = 0;
        }
        for (int k = std::max(ndrops, B); k <= B + j; ++k) {
            const int t = reply_path_[static_cast<std::size_t>(k - B)];
            ostamp_[static_cast<std::size_t>(t)] = ogen_;
            oval_[static_cast<std::size_t>(t)] = 1;
        }
        const Reply r{static_cast<int>(ei), nb, nsize};
        ++rgen_;
        superset(nb, nsize, rsup_, rgen_, 0);
        const bool ok = exists_ply3(&r);
        if (capped_) return false;
        if (!ok) return true;
        if (!ally_head && reply_dfs(ei, nb, j + 1, nsize, ndrops, free_e, k_max)) return true;
        if (capped_) return false;
    }
    reply_path_.resize(static_cast<std::size_t>(j));
    return false;
}

Fail Search::check(const std::vector<int>& dirs)
{
    if (head_ < 0 || start_.empty() || dirs.empty() || capped_) return capped_ ? Fail::OK : Fail::ILLEGAL;
    // ply 1: her move on the known board, step by step (her body as it stands blocks, tail included)
    const int free = pathfinding::free_steps(static_cast<int>(start_.size()));
    std::vector<int> body = start_, path;
    int cur = head_;
    for (std::size_t s = 0; s < dirs.size(); ++s) {
        const int nb = m_.nbr[static_cast<std::size_t>(cur * 4 + dirs[s])];
        if (nb < 0) return Fail::ILLEGAL;
        if (static_cast<int>(s) + 1 > free && body.size() <= 2) return Fail::ILLEGAL;
        if (std::find(body.begin(), body.end(), nb) != body.end() || obst_[static_cast<std::size_t>(nb)])
            return Fail::ILLEGAL;
        path.push_back(nb);
        body = safety::sprint_body(m_, start_, path);
        cur = nb;
    }
    load_b1(body);
    for (std::size_t s = 0; s < path.size(); ++s)          // the pearls she ate are gone for ply 3
        if (m_.pearl[static_cast<std::size_t>(path[s])] != 0) gone_[static_cast<std::size_t>(path[s])] = qgen_;
    killers_.clear();
    const int h1 = b1_.back();
    // ply 2 RAM
    her_b1();
    for (std::size_t e = 0; e < enemies_.size(); ++e)
        if (maybe_reach(e, h1) && reach(enemies_[e].head, enemies_[e].len, h1) > 0) return Fail::RAM;
    // ply 2 BLOCK: nobody moves, then each near enemy's replies
    if (!exists_ply3(nullptr)) return capped_ ? Fail::OK : Fail::BLOCK;
    for (std::size_t e = 0; e < enemies_.size(); ++e) {
        if (cheb(m_, enemies_[e].head, h1) > BLOCK_RADIUS) continue;
        if (replies_block(e)) return Fail::BLOCK;
        if (capped_) return Fail::OK;
    }
    return Fail::OK;
}

std::string filter(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head, int now)
{
    const std::optional<actions::Action>& sent = actions::_sent;
    if (!sent.has_value() || sent->kind != "move" || sent->dirs.empty() || head < 0 || tiles.empty()) return "";
    std::vector<int> orig;
    int cur = head;
    for (const unswbc::Direction& dir : sent->dirs) {
        orig.push_back(movement::DIR_INT[dir]);
        cur = m.nbr[static_cast<std::size_t>(cur * 4 + orig.back())];
        if (cur < 0) return "";                              // the model can't follow an unknown portal exit or kelp
    }
    Search s(m, tiles, head, now);
    if (s.enemy_count() == 0) return "";
    auto log = [&](const std::string& what, const std::vector<int>& now_dirs, Fail f) {
        if (config::DEBUG)
            ct.output_log("PLY3", now, what, "orig=" + dirs_str(orig), "new=" + dirs_str(now_dirs),
                          "fail=" + fail_name(f), "nodes=" + std::to_string(s.nodes()));
        return what;
    };
    const Fail f = s.check(orig);
    if (s.capped()) return log("cap", {}, Fail::OK);
    if (f == Fail::OK) return log("keep", {}, Fail::OK);
    const int length = static_cast<int>(tiles.size());
    const int free = pathfinding::free_steps(length);
    const defense::Ends cands = defense::sprint_ends(m, tiles, head, now, length, 2);
    const std::vector<char> dead = safety::certain_death(m, now);
    using Key = std::tuple<int, int, int, int, int>;   // (paid steps, code, code == ROOM ? 0 : -reached, steps, order)
    std::optional<Key> best_key;
    std::vector<int> best;
    for (const bool paid_pass : {false, true}) {
        int order = 0;
        for (const auto& [t, end] : cands) {
            const std::vector<int>& path = std::get<0>(end);
            order += 1;
            const bool paid = static_cast<int>(path.size()) > free;
            if (paid != paid_pass || dead[static_cast<std::size_t>(t)] || path == orig) continue;
            const Fail cf = s.check(path);
            if (s.capped()) return log("cap", {}, f);
            if (cf != Fail::OK) continue;
            const auto [code, reached] = safety::trap_class(m, std::get<2>(end), now, checks::Room::R3, policy::QUEEN);
            const Key key{std::max(0, static_cast<int>(path.size()) - free), code, code == safety::ROOM ? 0 : -reached,
                          static_cast<int>(path.size()), order};
            if (!best_key.has_value() || key < *best_key) {
                best_key = key;
                best = path;
            }
        }
        if (best_key.has_value()) break;                    // paid candidates only when no free one passes
    }
    if (!best_key.has_value()) return log("none", {}, f);
    if (best.size() == 1) {
        actions::move(ct, py_at(movement::DIRS, best[0]));
    } else {
        std::vector<unswbc::Direction> ds;
        for (int d : best) ds.push_back(py_at(movement::DIRS, d));
        actions::moves(ct, ds);
    }
    return log("swap", best, f);
}

}  // namespace plysearch
