// Port of selfbody.py (spec docs/specs/cpp-port/selfbody.md). Same arithmetic, same order, same logs.
#include "selfbody.hpp"
#include "config.hpp"
#include "helper.hpp"
#include "pyfmt.hpp"
#include "pyutil.hpp"
#include <algorithm>
#include <cstddef>

namespace selfbody {

namespace {

// selfbody.py:44 _DIR_INDEX
int dir_index(unswbc::Direction d)
{
    switch (d.value) {
        case unswbc::Direction::NORTH: return 0;
        case unswbc::Direction::EAST: return 1;
        case unswbc::Direction::SOUTH: return 2;
        default: return 3;
    }
}

// Python repr of actions.take()'s value: None, ('move', [<Direction..>]) or ('split', k)
std::string action_repr(const std::optional<actions::Action>& a)
{
    if (!a) return "None";
    if (a->kind == "move") return "('move', " + py_dirs_repr(a->dirs) + ")";
    return "('split', " + std::to_string(a->k) + ")";
}

// Python's `del tiles[:k]` for any int k (negative k counts from the end), returning the removed slice.
std::vector<int> pop_front_slice(std::vector<int>& tiles, int k)
{
    const int n = static_cast<int>(tiles.size());
    int end = k < 0 ? n + k : k;
    end = std::max(0, std::min(end, n));
    std::vector<int> removed(tiles.begin(), tiles.begin() + end);
    tiles.erase(tiles.begin(), tiles.begin() + end);
    return removed;
}

}  // namespace

int SelfBody::head() const { return py_at(tiles, -1); }
int SelfBody::tail() const { return py_at(tiles, 0); }

int SelfBody::known() const
{
    int c = 0;
    for (int t : tiles) if (t >= 0) ++c;
    return c;
}

void SelfBody::predict(unswbc::Controller&, mapping::Map& m)
{
    std::optional<actions::Action> act = actions::take();
    last_action = act;
    if (tiles.empty()) {
        // No update() yet this process: nothing to replay a move onto.
        predicted.reset();
        return;
    }
    std::vector<int> tiles_ = tiles;                // list(self.tiles)
    int seq = head_seq;
    std::vector<int> eaten_;
    std::vector<int> dropped;
    int added = 0;

    auto drop = [&](int k) {
        k = std::min(k, static_cast<int>(tiles_.size()) - 1);   // always keep a head tile
        std::vector<int> removed = pop_front_slice(tiles_, k);
        dropped.insert(dropped.end(), removed.begin(), removed.end());
    };

    if (act) {
        if (act->kind == "move") {
            const std::vector<int>& nbr = m.nbr;
            const std::vector<int>& pearl = m.pearl;
            int head_ = !tiles_.empty() ? tiles_.back() : -1;
            const int free_ = py_floordiv(length + 3, 4);       // ceil(L/4) free steps, L fixed at the start
            int i = 0;
            for (unswbc::Direction d : act->dirs) {
                int t = head_ >= 0 ? py_at(nbr, head_ * 4 + dir_index(d)) : -1;
                if (t < 0) t = -1;                  // kelp / unknown exit: unknown from here on
                tiles_.push_back(t);
                added += 1;
                seq += 1;
                int k = i < free_ ? 0 : 1;          // sprint cost
                if (t >= 0 && py_at(pearl, t)) {
                    eaten_.push_back(t);
                } else {
                    k += 1;                         // tail advances
                }
                if (k) drop(k);
                head_ = t;
                ++i;
            }
        } else {                                    // ("split", k)
            drop(act->k);
        }
    }

    predicted = tiles_;
    predicted_seq = seq;
    eaten = eaten_;
    _added = added;
    _dropped = dropped;
}

void SelfBody::update(unswbc::Controller& ct, mapping::Map& m)
{
    const unswbc::Position pos = ct.get_position();
    const int head_ = m.idx(pos.x, pos.y);
    const int length_ = ct.get_length();
    const int now = py_at(m.last_seen, head_);      // m.update has just run
    const bool debug = config::DEBUG;

    // 1. take the prediction, or start fresh (first turn of this process)
    std::vector<int> tiles_;
    int seq;
    int added;
    std::vector<int> dropped;
    if (!predicted) {
        if (debug) ct.output_log("BODY start", now, length_);
        tiles_.assign(static_cast<std::size_t>(std::max(0, length_ - 1)), -1);   // [-1] * (length - 1)
        tiles_.push_back(head_);
        seq = tiles.empty() ? length_ - 1 : head_seq + length_;
        added = 0;
    } else {
        tiles_ = *predicted;
        seq = predicted_seq;
        added = _added;
        dropped = _dropped;
        predicted.reset();
    }

    // 2. the engine's length wins
    if (static_cast<int>(tiles_.size()) != length_) {
        if (debug)
            ct.output_log("BODY len", now, action_repr(last_action), "predicted", tiles_.size(),
                          "got", length_, "eaten", py_str(eaten));
        if (static_cast<int>(tiles_.size()) > length_) {
            pop_front_slice(tiles_, static_cast<int>(tiles_.size()) - length_);
        } else {
            const int need = length_ - static_cast<int>(tiles_.size());
            std::vector<int> back;
            if (need <= static_cast<int>(dropped.size())) back.assign(dropped.end() - need, dropped.end());
            else back = dropped;
            std::vector<int> ins(static_cast<std::size_t>(need - static_cast<int>(back.size())), -1);
            ins.insert(ins.end(), back.begin(), back.end());
            tiles_.insert(tiles_.begin(), ins.begin(), ins.end());
        }
    }

    // 3. the engine's head wins; if the walk was wrong its tiles are unknown
    if (py_at(tiles_, -1) != head_) {
        if (debug) ct.output_log("BODY head", now, action_repr(last_action), "predicted", tiles_.back(), "got", head_);
        const int sz = static_cast<int>(tiles_.size());
        for (int j = std::max(0, sz - added); j < sz; ++j) tiles_[static_cast<std::size_t>(j)] = -1;
        tiles_.back() = head_;
    }

    // 4. the window wins: chain own-id parts back from the head
    const PyDict<int, int>& view = m.self_view;
    const std::vector<int>& nbr = m.nbr;
    std::vector<int>& self_seq = m.self_seq;
    const int n = static_cast<int>(tiles_.size());
    int t = head_;
    int i = n - 1;
    while (i > 0) {
        int nxt = -1;
        for (int d = 0; d < 4; ++d) {
            const int p = py_at(nbr, t * 4 + d);
            // p != head: the head faces its heading, not its predecessor (see selfbody.py:186-188).
            if (p >= 0 && p != head_ && view.contains(p) && py_at(nbr, p * 4 + view.get(p)) == t) {
                nxt = p;
                break;
            }
        }
        if (nxt < 0) break;
        i -= 1;
        int& slot = tiles_[static_cast<std::size_t>(i)];
        if (slot >= 0 && slot != nxt) {
            if (debug)
                ct.output_log("BODY window", now, "segment", n - 1 - i, "history", slot, "seen", nxt);
            if (py_at(self_seq, slot) == seq - (n - 1 - i)) self_seq[static_cast<std::size_t>(slot)] = -1;
        }
        slot = nxt;
        t = nxt;
    }

    // 4b. the neck is the tile directly behind the head's facing (the engine's rule, a split child's first turn
    // included). Vision doesn't see through portals, so a neck across one is missed by step 4. If the neck is
    // still unknown: a known back edge (open, or a linked portal) names it, unless that tile is in view this
    // round without our part on it; an unlinked portal can't name it, so the back step is a wall this turn.
    int wall = -1;
    if (n >= 2 && tiles_[static_cast<std::size_t>(n - 2)] < 0) {
        const int slot = head_ * 4 + ((dir_index(ct.get_dir()) + 2) & 3);
        const int back = py_at(nbr, slot);
        if (back >= 0 && py_at(m.edge, slot) != 0 && (py_at(m.last_seen, back) != now || view.contains(back))) {
            if (debug) ct.output_log("BODY neck", now, back);
            tiles_[static_cast<std::size_t>(n - 2)] = back;
        } else if (back == -2) {
            if (debug) ct.output_log("BODY neck", now, "wall", slot & 3);
            wall = slot;
        }
    }
    m.self_wall = wall;

    // 5. write the self layer. NOTE: this loop variable is the same Python name `i` as step 4's, so it
    // overwrites it (selfbody.py:212 vs :226). Python's enumerate leaves i == n - 1 after the last
    // iteration (n > 0 here: n == 0 already threw at step 3), so step 6's guard is len(view) > 1.
    for (i = 0; i < n; ++i) {
        t = tiles_[static_cast<std::size_t>(i)];
        if (t >= 0) {
            const int s = seq - (n - 1 - i);
            if (py_at(self_seq, t) != s) self_seq[static_cast<std::size_t>(t)] = s;
            py_at(m.pearl, t) = 0;
        }
    }
    i = n - 1;                              // where Python's loop variable ends up
    m.head_seq = seq;
    m.my_length = length_;

    // 6. own parts in view that step 5 didn't stamp go in occ.
    if (static_cast<int>(view.size()) > n - i) {
        std::vector<int>& occ = m.occ;
        const int team = m.my_team, my_id = m.my_id;
        for (const auto& kv : view) {
            const int p = kv.first, d = kv.second;
            const int s = py_at(self_seq, p);
            if (s < 0 || seq - s >= length_)        // not m.is_self(p)
                py_at(occ, p) = static_cast<int>(mapping::pack_occ(team, 0, d, my_id));
        }
    }

    tiles = tiles_;
    length = length_;
    head_seq = seq;
}

}  // namespace selfbody
