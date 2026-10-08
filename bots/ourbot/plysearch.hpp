// The queen's 3-ply move filter (spec docs/specs/2026-10-08-queen-safety-bundle.md P4): a last check on the move her
// chain sent, in queen_turn::execute_turn before the early distress call. One concern: the search.
//
// Model (her own knowledge this turn): the map as it is (kelp and portal edges known, fog tiles and unseen edges open
// floor); enemy heads seen this round in m.enemy_view, each with safety::reach_length(E4); every tile occupied by a
// dragon seen this round is an obstacle (allies and enemy bodies stand still, except the one enemy replying); her
// body moves by safety::sprint_body's rule.
//
// check(path): 1. ply 1: her body after the path (illegal / fatal on the known board: ILLEGAL); 2. RAM: some enemy
// head reaches her new head (reach_steps' rule, her post body as walls); 3. BLOCK: the null reply (nobody moves), then
// for each enemy head within wrapped Chebyshev BLOCK_RADIUS of her new head, one at a time, every simple path of
// 1..min(4, its free + payable steps) steps it survives (applied with the engine's tail rule; its unknown tail tiles
// stay -1, so its seen tiles stay until they are paid for); after each reply ply 3 needs a good move; 4. ply 3: a path
// of 1..free_steps(L') free steps she survives (first path per end tile, BFS order, no portal edges), whose end no
// enemy head reaches (the replying one from its new head with its new length, the rest from where they are) and
// whose end floods (no portal edges, through non-obstacle tiles outside her body) to >= her length tiles.
// Nodes (ply-3 end evaluations + replies enumerated) are counted across the whole filter; past
// hp::QUEEN_PLY3_MAX_NODES the search stops (capped).
#pragma once
#include "helper.hpp"
#include "mapping.hpp"
#include <cstdint>
#include <string>
#include <vector>

namespace plysearch {

inline constexpr int BLOCK_RADIUS = 6;      // P4 step 3: only an enemy head this close (wrapped Chebyshev) replies
inline constexpr int REPLY_MAX_STEPS = 4;   // P4 step 3: a reply has at most this many steps

// check()'s verdict. OK: the path survives 3 plies. ILLEGAL (implementation note, not in the spec's log format): her
// path itself is illegal or fatal on the known board (kelp, an unknown portal exit, her body, a dragon, a step she
// can't pay for).
enum class Fail { OK, RAM, BLOCK, ILLEGAL };
// "-" for OK, else "RAM", "BLOCK", "ILLEGAL".
std::string fail_name(Fail f);
// "NESW" letters of a path of direction ints, "-" for an empty one.
std::string dirs_str(const std::vector<int>& dirs);

// One turn's search state: the static board, the enemies and reusable buffers (stamp arrays, no clearing, no per-node
// allocation). m must outlive it. tiles: her body, tail first, head last (-1 unknown tail tiles allowed); head her
// head tile. head < 0 or empty tiles: no enemies are read and every check is ILLEGAL.
class Search {
public:
    Search(const mapping::Map& m, const std::vector<int>& tiles, int head, int now);

    // The 3-ply check of one path of direction ints from her head (any length, paid steps allowed when she can pay).
    // Returns OK when capped() turns true mid-check: read capped() first.
    Fail check(const std::vector<int>& dirs);
    bool capped() const { return capped_; }
    int nodes() const { return nodes_; }
    int enemy_count() const { return static_cast<int>(enemies_.size()); }

    // One enemy as the model sees it: its head, its reach length, its body tail first (unknown tail tiles -1, as many
    // as reach length - seen chain, at least 0), walked from the head as enemy_length does.
    struct Enemy {
        int head = -1;
        int len = 0;
        std::vector<int> body;
    };
    const std::vector<Enemy>& enemies() const { return enemies_; }
    // reach_steps' rule on this model (test seam): the step at which a head h of length len first enters target, 0 if
    // it can't, walls = obstacles (with the reply overlay) + her body as currently set. h == target: 0.
    int reach(int h, int len, int target);
    // Test seam: her body for reach() = tiles (tail first), no reply overlay.
    void set_her(const std::vector<int>& tiles);

private:
    struct Node {
        int tile, parent, depth, eaten, dir;
    };
    struct Reply {
        int enemy = -1;   // index in enemies_
        int head = -1;
        int len = 0;
    };

    bool obstacle(int t) const { return ostamp_[t] == ogen_ ? oval_[t] != 0 : obst_[t] != 0; }
    bool her_at(int t) const
    {
        return t >= 0 && ((qstamp_[t] == qgen_ && qidx_[t] >= hdrops_) || pmark_[t] == pgen_);
    }
    bool pearl_left(int t) const;
    bool tick();                                       // nodes_ += 1; true (and capped_) past the cap
    void superset(int h, int len, std::vector<int>& stamp, int gen, uint64_t bit);
    bool maybe_reach(std::size_t e, int t) const;
    void load_b1(const std::vector<int>& b1);
    void her_b1();                                     // her body = B1 (no drops, no path), no overlay
    bool eval_end(int end, int len, const Reply* r);
    bool room_ok(int start, int need);
    bool exists_ply3(const Reply* r);
    bool try_killer(const std::vector<int>& dirs, const Reply* r);
    bool replies_block(std::size_t ei);
    bool reply_dfs(std::size_t ei, int cur, int j, int size, int drops, int free_e, int k_max);

    const mapping::Map& m_;
    int now_;
    int n_;
    std::vector<int> start_;                           // her body at turn start
    int head_;
    std::vector<Enemy> enemies_;
    std::vector<char> obst_;                           // a dragon seen this round (not hers)
    std::vector<uint64_t> sup_;                        // bit e: enemy e's terrain-only reach may enter the tile
    // her body after ply 1 (B1) as stamps: qidx = index tail first; her_at = B1[hdrops_:] + tiles marked pgen_
    std::vector<int> b1_;
    std::vector<int> qstamp_, qidx_, pmark_;
    int qgen_ = 0, pgen_ = 0, hdrops_ = 0;
    std::vector<int> gone_;                            // pearls her ply-1 path ate (== qgen_)
    // the replying enemy's overlay: ostamp == ogen: oval decides (0 freed, 1 occupied)
    std::vector<int> ostamp_, oval_;
    int ogen_ = 1;
    std::vector<int> reply_path_;                      // the reply's tiles; their pearls are eaten
    std::vector<int> rsup_;                            // the replying enemy's terrain reach (== rgen_)
    int rgen_ = 0;
    // enemy reply DFS: its body tiles (== egen_) with their index tail first
    std::vector<int> estamp_, eidx_;
    int egen_ = 0;
    // reach and flood buffers
    std::vector<int> bstamp_, bval_, fmark_, vmark_;
    int bgen_ = 0, fgen_ = 0, vgen_ = 0;
    std::vector<std::pair<int, int>> la_, lb_;
    std::vector<int> fq_;
    std::vector<Node> nodes3_;
    std::vector<std::vector<int>> killers_;            // ply-3 paths that were good for this ply-1 path
    int nodes_ = 0;
    int cap_;
    bool capped_ = false;
};

// P4's filter, run by queen_turn::execute_turn after her chain. Gate (nothing done, nothing printed, ""): the action
// sent this turn (actions::_sent) is not a move; head < 0 or no tiles; no enemy head seen this round in m.enemy_view;
// a step of the sent move has no known tile (nbr < 0: the model can't follow it). Else check(sent): OK -> "keep".
// Otherwise candidates: defense::sprint_ends(tiles, head, now, length, 2) (end_tiles' rules: seen tiles, no portal,
// unknown edge on the first step only, first path per end tile, BFS order; her four neighbours are always seen, so
// the spec's "fog on the first step" never differs), safety::certain_death ends and the sent path skipped; the free
// ones are checked first, the paid ones (1-2 paid steps) only if none of those passes. Among passing candidates the
// smallest (paid steps, trap code, code == ROOM ? 0 : -reached, steps, BFS order) (safety::trap_class R3 on its
// after-body, as defense) is sent with actions::move / actions::moves (it overwrites actions::_sent) -> "swap". None
// passes -> "none"; the node cap hit anywhere -> "cap"; both keep her move. DEBUG (not on a gated turn):
// PLY3 <now> <keep|swap|none|cap> orig=<NESW dirs> new=<NESW dirs or -> fail=<RAM|BLOCK|ILLEGAL|-> nodes=<n>
// (fail: the sent move's failure, - when it passed or the cap came first).
std::string filter(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head, int now);

}  // namespace plysearch
