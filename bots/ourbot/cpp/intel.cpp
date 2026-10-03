// Port of intel.py: sonar memory (receive) and this turn's word (send). Spec docs/specs/cpp-port/intel.md.
#include "intel.hpp"
#include "hyperparameters.hpp"
#include <algorithm>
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
    distress.clear();
    doomed = false;
    claim = -1;
    last_claim = -1;
}

void Intel::_hear_claim(int x, int y, int w, int h, int now)
{
    if (x >= w || y >= h) return;
    const int t = y * w + x;
    if (t == last_claim) return;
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

}  // namespace intel
