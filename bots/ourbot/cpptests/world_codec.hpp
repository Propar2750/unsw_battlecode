// The world codec's per-type pyval forms (spec §7.1), shared by world.cpp and the golden-case runner
// (cases.hpp). Test-only. Codec<T>::enc(x) -> Val and Codec<T>::dec(v) -> T for the plain state types:
// int, bool, str, double (repr), the helper enums, std::vector (a list), std::tuple (a tuple), std::optional
// (None or a value), std::set<int> (a set, canonical order only), PyDict (insertion order), std::deque (a
// list), the DEBUG log lines, actions' Action and the safety cache keys. Decoders throw std::runtime_error
// ("world: ...") on any wrong kind, size or order. Object types (Map, Search, ...) are world.hpp's
// encode / decode.
#pragma once
#include "world.hpp"
#include <cstddef>
#include <deque>
#include <set>
#include <stdexcept>
#include <string>
#include <tuple>
#include <utility>
#include <variant>
#include <vector>

namespace world::codec {

using Kind = Val::Kind;

[[noreturn]] inline void fail(const std::string& msg) { throw std::runtime_error("world: " + msg); }

inline const std::vector<Val>& items_of(const Val& v, Kind k, const char* what)
{
    if (v.kind() != k) fail(std::string("expected a ") + what);
    return v.items();
}

// ---- Codec<T>: one pyval form per C++ state type ----
template <class T> struct Codec;

template <> struct Codec<int> {
    static Val enc(int x) { return Val::integer(x); }
    static int dec(const Val& v) { if (v.kind() != Kind::Int) fail("expected an int"); return v.as_int(); }
};
template <> struct Codec<bool> {
    static Val enc(bool b) { return Val::boolean(b); }
    static bool dec(const Val& v) { if (v.kind() != Kind::Bool) fail("expected a bool"); return v.as_bool(); }
};
template <> struct Codec<std::string> {
    static Val enc(const std::string& s) { return Val::str_(s); }
    static std::string dec(const Val& v) { if (v.kind() != Kind::Str) fail("expected a str"); return v.as_str(); }
};
// helper enums: @Direction{value="N"}, @Team{value="A"} (Python Enum members), @EdgeType{value=0}
inline char enum_letter(const Val& v, const char* type, const char* letters)
{
    if (v.kind() != Kind::Obj || v.obj_type() != type || v.fields().size() != 1 || v.fields()[0].first != "value")
        fail(std::string("expected @") + type + "{value=...}");
    const std::string s = Codec<std::string>::dec(v.fields()[0].second);
    if (s.size() != 1 || std::string(letters).find(s[0]) == std::string::npos) fail(std::string("bad ") + type + " " + s);
    return s[0];
}
template <> struct Codec<unswbc::Direction> {
    static Val enc(unswbc::Direction d) { return Val::obj("Direction", {{"value", Val::str_(std::string(1, static_cast<char>(d.value)))}}); }
    static unswbc::Direction dec(const Val& v) { return unswbc::Direction(enum_letter(v, "Direction", "NESW")); }
};
template <> struct Codec<unswbc::Team> {
    static Val enc(unswbc::Team t) { return Val::obj("Team", {{"value", Val::str_(std::string(1, static_cast<char>(t.value)))}}); }
    static unswbc::Team dec(const Val& v) { return unswbc::Team(enum_letter(v, "Team", "AB")); }
};
template <> struct Codec<unswbc::EdgeType> {   // Python EdgeType: EMPTY 0, KELP 1, PORTAL 2
    static Val enc(unswbc::EdgeType t) { return Val::obj("EdgeType", {{"value", Val::integer(static_cast<int>(t))}}); }
    static unswbc::EdgeType dec(const Val& v)
    {
        if (v.kind() != Kind::Obj || v.obj_type() != "EdgeType" || v.fields().size() != 1 || v.fields()[0].first != "value")
            fail("expected @EdgeType{value=...}");
        int x = Codec<int>::dec(v.fields()[0].second);
        if (x < 0 || x > 2) fail("bad EdgeType");
        return static_cast<unswbc::EdgeType>(x);
    }
};
// a Python list
template <class T> struct Codec<std::vector<T>> {
    static Val enc(const std::vector<T>& xs)
    {
        std::vector<Val> out;
        out.reserve(xs.size());
        for (const auto& x : xs) out.push_back(Codec<T>::enc(x));
        return Val::list(std::move(out));
    }
    static std::vector<T> dec(const Val& v)
    {
        std::vector<T> out;
        for (const auto& x : items_of(v, Kind::List, "list")) out.push_back(Codec<T>::dec(x));
        return out;
    }
};
// a Python tuple of fixed arity
template <class... Ts> struct Codec<std::tuple<Ts...>> {
    static Val enc(const std::tuple<Ts...>& t)
    {
        return std::apply([](const Ts&... xs) { return Val::tuple({Codec<Ts>::enc(xs)...}); }, t);
    }
    static std::tuple<Ts...> dec(const Val& v)
    {
        const auto& it = items_of(v, Kind::Tuple, "tuple");
        if (it.size() != sizeof...(Ts)) fail("tuple of the wrong size");
        return dec_at(it, std::index_sequence_for<Ts...>{});
    }
    template <std::size_t... I> static std::tuple<Ts...> dec_at(const std::vector<Val>& it, std::index_sequence<I...>)
    {
        return std::tuple<Ts...>{Codec<Ts>::dec(it[I])...};
    }
};
// None or a value
template <class T> struct Codec<std::optional<T>> {
    static Val enc(const std::optional<T>& x) { return x ? Codec<T>::enc(*x) : Val::none(); }
    static std::optional<T> dec(const Val& v)
    {
        if (v.is_none()) return std::nullopt;
        return Codec<T>::dec(v);
    }
};
// a Python set of ints, written ascending; decode accepts only the canonical (strictly ascending) form
template <> struct Codec<std::set<int>> {
    static Val enc(const std::set<int>& s)
    {
        std::vector<Val> out;
        for (int x : s) out.push_back(Val::integer(x));
        return Val::set(std::move(out));
    }
    static std::set<int> dec(const Val& v)
    {
        std::set<int> out;
        bool first = true;
        int prev = 0;
        for (const auto& x : items_of(v, Kind::Set, "set")) {
            int i = Codec<int>::dec(x);
            if (!first && i <= prev) fail("set not in canonical order");
            out.insert(i);
            prev = i;
            first = false;
        }
        return out;
    }
};
// a Python dict, insertion order
template <class K, class V, class H> struct Codec<PyDict<K, V, H>> {
    static Val enc(const PyDict<K, V, H>& d)
    {
        Val::DictItems out;
        for (const auto& kv : d) out.emplace_back(Codec<K>::enc(kv.first), Codec<V>::enc(kv.second));
        return Val::dict(std::move(out));
    }
    static PyDict<K, V, H> dec(const Val& v)
    {
        if (v.kind() != Kind::Dict) fail("expected a dict");
        PyDict<K, V, H> out;
        for (const auto& kv : v.dict_items()) {
            K k = Codec<K>::dec(kv.first);
            if (out.contains(k)) fail("duplicate dict key");
            out.set(k, Codec<V>::dec(kv.second));
        }
        return out;
    }
};
// a collections.deque: written as a list (world.py's hook)
template <class T> struct Codec<std::deque<T>> {
    static Val enc(const std::deque<T>& xs)
    {
        std::vector<Val> out;
        for (const auto& x : xs) out.push_back(Codec<T>::enc(x));
        return Val::list(std::move(out));
    }
    static std::deque<T> dec(const Val& v)
    {
        std::deque<T> out;
        for (const auto& x : items_of(v, Kind::List, "list")) out.push_back(Codec<T>::dec(x));
        return out;
    }
};
// a Python float, written as its repr
template <> struct Codec<double> {
    static Val enc(double x) { return Val::flt(py_float_repr(x)); }
    static double dec(const Val& v) { if (v.kind() != Kind::Float) fail("expected a float"); return v.as_double(); }
};
// a Python tuple of ints of any length, held as a std::vector<int> (which is a list elsewhere)
inline Val enc_int_tuple(const std::vector<int>& xs)
{
    std::vector<Val> out;
    for (int x : xs) out.push_back(Val::integer(x));
    return Val::tuple(std::move(out));
}
inline std::vector<int> dec_int_tuple(const Val& v)
{
    std::vector<int> out;
    for (const auto& x : items_of(v, Kind::Tuple, "tuple")) out.push_back(Codec<int>::dec(x));
    return out;
}
// one element of a DEBUG log tuple: an int or a str
template <> struct Codec<PyLogItem> {
    static Val enc(const PyLogItem& x)
    {
        if (const int* i = std::get_if<int>(&x)) return Val::integer(*i);
        return Val::str_(std::get<std::string>(x));
    }
    static PyLogItem dec(const Val& v)
    {
        if (v.kind() == Kind::Int) return PyLogItem(v.as_int());
        if (v.kind() == Kind::Str) return PyLogItem(v.as_str());
        fail("log item is neither int nor str");
    }
};
// a DEBUG log line is a Python tuple of any length (PyLogLine is only ever a log line)
template <> struct Codec<PyLogLine> {
    static Val enc(const PyLogLine& line)
    {
        std::vector<Val> out;
        for (const auto& x : line) out.push_back(Codec<PyLogItem>::enc(x));
        return Val::tuple(std::move(out));
    }
    static PyLogLine dec(const Val& v)
    {
        PyLogLine out;
        for (const auto& x : items_of(v, Kind::Tuple, "tuple")) out.push_back(Codec<PyLogItem>::dec(x));
        return out;
    }
};
// actions' ("move", [Direction, ...]) or ("split", k)
template <> struct Codec<actions::Action> {
    static Val enc(const actions::Action& a)
    {
        if (a.kind == "move") return Val::tuple({Val::str_("move"), Codec<std::vector<unswbc::Direction>>::enc(a.dirs)});
        if (a.kind == "split") return Val::tuple({Val::str_("split"), Val::integer(a.k)});
        fail("action kind " + a.kind);
    }
    static actions::Action dec(const Val& v)
    {
        const auto& it = items_of(v, Kind::Tuple, "tuple");
        if (it.size() != 2) fail("action tuple of the wrong size");
        actions::Action a;
        a.kind = Codec<std::string>::dec(it[0]);
        if (a.kind == "move") a.dirs = Codec<std::vector<unswbc::Direction>>::dec(it[1]);
        else if (a.kind == "split") a.k = Codec<int>::dec(it[1]);
        else fail("action kind " + a.kind);
        return a;
    }
};

// safety._safety_cache's tagged key: (tuple(final), room_tiles, cross_portals) or
// ("escape", tuple(final_tiles), room_tiles, unseen_counts_as_room, cross_portals)
template <> struct Codec<safety::SafetyKey> {
    static Val enc(const safety::SafetyKey& k)
    {
        if (k.escape)
            return Val::tuple({Val::str_("escape"), enc_int_tuple(k.body), Codec<int>::enc(k.room_tiles),
                               Codec<bool>::enc(k.unseen_counts_as_room), Codec<bool>::enc(k.cross_portals)});
        if (k.unseen_counts_as_room) fail("a room key has no unseen_counts_as_room");
        return Val::tuple({enc_int_tuple(k.body), Codec<int>::enc(k.room_tiles), Codec<bool>::enc(k.cross_portals)});
    }
    static safety::SafetyKey dec(const Val& v)
    {
        const auto& it = items_of(v, Kind::Tuple, "tuple");
        safety::SafetyKey k;
        if (it.size() == 5) {
            if (Codec<std::string>::dec(it[0]) != "escape") fail("a 5-tuple safety key must start with \"escape\"");
            k.escape = true;
            k.body = dec_int_tuple(it[1]);
            k.room_tiles = Codec<int>::dec(it[2]);
            k.unseen_counts_as_room = Codec<bool>::dec(it[3]);
            k.cross_portals = Codec<bool>::dec(it[4]);
        } else if (it.size() == 3) {
            k.body = dec_int_tuple(it[0]);
            k.room_tiles = Codec<int>::dec(it[1]);
            k.cross_portals = Codec<bool>::dec(it[2]);
        } else {
            fail("a safety key is a 3-tuple or an \"escape\" 5-tuple");
        }
        return k;
    }
};
// (idx, tuple(body_tiles), pol.name, tuple(sorted(ignore_heads)))
template <> struct Codec<safety::EnemyKey> {
    static Val enc(const safety::EnemyKey& k)
    {
        return Val::tuple({Codec<int>::enc(k.idx), enc_int_tuple(k.body), Codec<std::string>::enc(k.name),
                           enc_int_tuple(k.ignore)});
    }
    static safety::EnemyKey dec(const Val& v)
    {
        const auto& it = items_of(v, Kind::Tuple, "tuple");
        if (it.size() != 4) fail("an enemy_check key is a 4-tuple");
        safety::EnemyKey k;
        k.idx = Codec<int>::dec(it[0]);
        k.body = dec_int_tuple(it[1]);
        k.name = Codec<std::string>::dec(it[2]);
        k.ignore = dec_int_tuple(it[3]);
        return k;
    }
};
// (idx, tuple(body_tiles))
template <> struct Codec<safety::FriendlyKey> {
    static Val enc(const safety::FriendlyKey& k) { return Val::tuple({Codec<int>::enc(k.idx), enc_int_tuple(k.body)}); }
    static safety::FriendlyKey dec(const Val& v)
    {
        const auto& it = items_of(v, Kind::Tuple, "tuple");
        if (it.size() != 2) fail("a friendly_check key is a 2-tuple");
        safety::FriendlyKey k;
        k.idx = Codec<int>::dec(it[0]);
        k.body = dec_int_tuple(it[1]);
        return k;
    }
};

template <class T> Val E(const T& x) { return Codec<T>::enc(x); }

}  // namespace world::codec
