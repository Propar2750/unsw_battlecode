// Python semantics the port needs where C++ differs (spec §5). Every use is a deliberate match to a Python line.
#pragma once
#include <cstddef>
#include <cstdint>
#include <functional>
#include <initializer_list>
#include <stdexcept>
#include <string>
#include <tuple>
#include <unordered_map>
#include <utility>
#include <variant>
#include <vector>

// a % b with Python's sign rule (result has b's sign). b > 0 at every call site.
inline int py_mod(int a, int b) { int r = a % b; return r < 0 ? r + b : r; }
// a // b, floor toward -infinity. b > 0 at every call site.
inline int py_floordiv(int a, int b) { int q = a / b; return (a % b != 0 && a < 0) ? q - 1 : q; }

// v[i] with Python's negative wrap; out of range throws like IndexError (a Python crash stays a crash).
template <class V> auto& py_at(V& v, int i)
{
    int n = static_cast<int>(v.size());
    if (i < 0) i += n;
    if (i < 0 || i >= n) throw std::out_of_range("py_at");
    return v[static_cast<std::size_t>(i)];
}

// min(xs, key=k): the FIRST element with the smallest key. Returns e if empty.
template <class It, class Key> It py_min_by(It b, It e, Key k)
{
    It best = b;
    for (It it = b; it != e; ++it) if (k(*it) < k(*best)) best = it;
    return best;
}
// max(xs, key=k): the FIRST element with the largest key.
template <class It, class Key> It py_max_by(It b, It e, Key k)
{
    It best = b;
    for (It it = b; it != e; ++it) if (k(*best) < k(*it)) best = it;
    return best;
}

// Hash for PyDict keys std::hash lacks: std::tuple and std::vector (Python tuple keys), element-wise.
// It only places keys in PyDict's index; iteration is insertion order, so it never reaches any output.
struct PyHash {
    static std::size_t mix(std::size_t h, std::size_t x)
    {
        return h ^ (x + static_cast<std::size_t>(0x9e3779b9u) + (h << 6) + (h >> 2));
    }
    template <class T> std::size_t operator()(const T& x) const { return std::hash<T>{}(x); }
    template <class T> std::size_t operator()(const std::vector<T>& v) const
    {
        std::size_t h = v.size();
        for (const auto& x : v) h = mix(h, (*this)(x));
        return h;
    }
    template <class... Ts> std::size_t operator()(const std::tuple<Ts...>& t) const
    {
        std::size_t h = sizeof...(Ts);
        std::apply([&](const auto&... xs) { ((h = mix(h, (*this)(xs))), ...); }, t);
        return h;
    }
};

// dict with Python's insertion order. Overwriting keeps the slot; erase + set moves the key to the end.
template <class K, class V, class H = std::hash<K>> class PyDict {
    std::vector<std::pair<K, V>> items_;
    std::vector<bool> live_;
    std::unordered_map<K, std::size_t, H> index_;
    std::size_t size_ = 0;
public:
    struct iterator {
        PyDict* d; std::size_t i;
        void skip() { while (i < d->items_.size() && !d->live_[i]) ++i; }
        std::pair<K, V>& operator*() const { return d->items_[i]; }
        std::pair<K, V>* operator->() const { return &d->items_[i]; }
        iterator& operator++() { ++i; skip(); return *this; }
        bool operator!=(const iterator& o) const { return i != o.i; }
        bool operator==(const iterator& o) const { return i == o.i; }
    };
    struct const_iterator {
        const PyDict* d; std::size_t i;
        void skip() { while (i < d->items_.size() && !d->live_[i]) ++i; }
        const std::pair<K, V>& operator*() const { return d->items_[i]; }
        const std::pair<K, V>* operator->() const { return &d->items_[i]; }
        const_iterator& operator++() { ++i; skip(); return *this; }
        bool operator!=(const const_iterator& o) const { return i != o.i; }
        bool operator==(const const_iterator& o) const { return i == o.i; }
    };
    iterator begin() { iterator it{this, 0}; it.skip(); return it; }
    iterator end() { return iterator{this, items_.size()}; }
    const_iterator begin() const { const_iterator it{this, 0}; it.skip(); return it; }
    const_iterator end() const { return const_iterator{this, items_.size()}; }
    bool contains(const K& k) const { return index_.count(k) != 0; }
    V& get(const K& k) { return items_[index_.at(k)].second; }
    const V& get(const K& k) const { return items_[index_.at(k)].second; }
    void set(const K& k, V v)
    {
        auto f = index_.find(k);
        if (f != index_.end()) { items_[f->second].second = std::move(v); return; }
        index_[k] = items_.size(); items_.emplace_back(k, std::move(v)); live_.push_back(true); ++size_;
    }
    void erase(const K& k)
    {
        auto f = index_.find(k);
        if (f == index_.end()) return;
        live_[f->second] = false; index_.erase(f); --size_;
    }
    std::size_t size() const { return size_; }
    void clear() { items_.clear(); live_.clear(); index_.clear(); size_ = 0; }
};

// CPython 3.13 set of small ints, at most 4 elements (8-slot table, never resized, no linear probes at mask 7).
// Only for attacking.chase_path (spec §6.1). hash(-1) == -2 in CPython; the probe uses (size_t)hash.
class PySmallIntSet {
    int slot_[8]; bool used_[8] = {};
    int count_ = 0;
public:
    bool contains(int v) const { for (int i = 0; i < 8; ++i) if (used_[i] && slot_[i] == v) return true; return false; }
    void add(int v)
    {
        if (contains(v)) return;
        if (count_ >= 4) throw std::logic_error("PySmallIntSet holds at most 4");
        std::uint64_t h = static_cast<std::uint64_t>(static_cast<std::int64_t>(v == -1 ? -2 : v));
        std::uint64_t perturb = h;
        std::uint64_t i = h & 7;
        while (used_[i]) { perturb >>= 5; i = (i * 5 + 1 + perturb) & 7; }
        slot_[i] = v; used_[i] = true; ++count_;
    }
    std::vector<int> values() const { std::vector<int> r; for (int i = 0; i < 8; ++i) if (used_[i]) r.push_back(slot_[i]); return r; }
    // self - others: CPython iterates self's table and adds the survivors to a new set.
    PySmallIntSet difference(std::initializer_list<int> others) const
    {
        PySmallIntSet r;
        for (int v : values()) { bool drop = false; for (int o : others) drop |= (o == v); if (!drop) r.add(v); }
        return r;
    }
    bool empty() const { return count_ == 0; }
};

// One DEBUG log line kept as state until it is printed (portalprobe.Probe.log, explorer.ally_log):
// a Python tuple of ints and strs, e.g. ("PORTAL peer", now, d, "x,y", ...).
using PyLogItem = std::variant<int, std::string>;
using PyLogLine = std::vector<PyLogItem>;
