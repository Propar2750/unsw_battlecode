// The world codec, C++ side: see world.hpp and tools/cppport/world.py (its twin; same rules).
//
// Not world (compile-time constants, never written by the bot; same list as world.py, from a scan of
// every top-level assignment and `global` statement in bots/ourbot/*.py):
//   - mapping._DX, _DY, _DIR_BY_TEXT, _TEAM_BY_TEXT, and _DIR_MAP, _TEAM_MAP, _EDGE_MAP, _DIR_LIST
//     (lazily built lookup tables of the test-only helper-enum path)
//   - communication._DIRS, portalprobe._DIRS, selfbody._DIR_INDEX, movement.DIRS, movement.DIR_INT
//   - communication.TYPE_QUEEN_POS, TYPE_ENEMIES, TYPE_STATUS, TYPE_DISTRESS, TYPE_PEARL_CLAIM,
//     TYPE_QUEEN_CLAIM, TYPE_PORTAL_PROBE, MAX_LENGTH, MAX_REPORTED, MAX_DISTRESS
//   - pathfinding._SKIP, queen_turn._CODE_RANK, routes._NO_BODY, routes._NO_CLAIMS,
//     defense.TRAP_NAMES, fallback.SPLIT
//   - int codes: mapping.N/E/S/W, pathfinding.N/E/S/W, FOUND, UNREACHABLE, TOO_COSTLY,
//     safety.ROOM, UNKNOWN_NO_PATH, NO_WAY_BACK, BLOCKED, routes.ROOM, POCKET
//   - policy::NORMAL, policy::QUEEN (built from hp at start-up, never reassigned; written only as the
//     argument references &NORMAL / &QUEEN), and the aliases defense.POL, normal_turn.POL,
//     queen_turn.POL (each one of them)
//   - the module references normal_turn / queen_turn._load_rest binds as globals (attacking,
//     defendqueen, defense, explorer, fallback, patrol, pearls, routes, splitting): their state is
//     world through those modules; whether they are bound is normal_turn._rest / queen_turn._rest
//   - helper.py (engine I/O) and main.py's ct, game, m, body: argument objects
// config::DEBUG IS world.
#include "world.hpp"
#include <array>
#include <charconv>
#include <cmath>
#include <cstddef>
#include <stdexcept>
#include <tuple>
#include <utility>
#include <variant>
#include <vector>

namespace world {
namespace {

using Kind = Val::Kind;

[[noreturn]] void fail(const std::string& msg) { throw std::runtime_error("world: " + msg); }

const std::vector<Val>& items_of(const Val& v, Kind k, const char* what)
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
char enum_letter(const Val& v, const char* type, const char* letters)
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
Val enc_int_tuple(const std::vector<int>& xs)
{
    std::vector<Val> out;
    for (int x : xs) out.push_back(Val::integer(x));
    return Val::tuple(std::move(out));
}
std::vector<int> dec_int_tuple(const Val& v)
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

// a _safety_cache value: (code, tiles reached) under a room key, a bool under an escape key
Val enc_safety_val(const safety::SafetyVal& x)
{
    if (const bool* b = std::get_if<bool>(&x)) return Codec<bool>::enc(*b);
    return Codec<std::tuple<int, int>>::enc(std::get<std::tuple<int, int>>(x));
}
safety::SafetyVal dec_safety_val(const Val& v, bool escape)
{
    if (escape) return safety::SafetyVal(Codec<bool>::dec(v));      // throws on a tuple: shape follows the key
    return safety::SafetyVal(Codec<std::tuple<int, int>>::dec(v));
}

// The fields of an @Type{...} object, checked name by name in order.
class Reader {
    const Val::Fields* fs_;
    std::string type_;
    std::size_t i_ = 0;
public:
    Reader(const Val& v, const std::string& type) : type_(type)
    {
        if (v.kind() != Kind::Obj || v.obj_type() != type) fail("expected @" + type);
        fs_ = &v.fields();
    }
    const Val& val(const char* name)
    {
        if (i_ >= fs_->size() || (*fs_)[i_].first != name) fail(type_ + ": expected field " + name);
        return (*fs_)[i_++].second;
    }
    template <class T> void next(const char* name, T& out) { out = Codec<T>::dec(val(name)); }
    void done()
    {
        if (i_ != fs_->size()) fail(type_ + ": unexpected field " + (*fs_)[i_].first);
    }
};

}  // namespace

// The field lists below are each type's Python attribute order (see the headers for the sources).
#define ENC_FIELD(name) fs.emplace_back(#name, E(o.name));
#define DEC_FIELD(name) r.next(#name, o.name);
#define CODEC(NS_TYPE, PYNAME, FIELDS)                                                    \
    Val encode(const NS_TYPE& o) { Val::Fields fs; FIELDS(ENC_FIELD) return Val::obj(PYNAME, std::move(fs)); } \
    void decode(const Val& v, NS_TYPE& out) { NS_TYPE o{}; Reader r(v, PYNAME); FIELDS(DEC_FIELD) r.done(); out = std::move(o); }

#define MAP_FIELDS(F) F(w) F(h) F(n) F(edge) F(portal_id) F(nbr) F(spawns) F(last_seen) F(pearl) F(next_spawn) \
    F(occ) F(pearl_tiles) F(enemy_view) F(ally_heads) F(reserved) F(my_id) F(my_team) F(self_seq) F(head_seq)    \
    F(my_length) F(self_view) F(complete) F(_portals) F(_built) F(_todo)
#define SELFBODY_FIELDS(F) F(tiles) F(length) F(head_seq) F(predicted) F(predicted_seq) F(last_action) F(eaten) \
    F(_added) F(_dropped)
#define POLICY_FIELDS(F) F(name) F(may_split) F(may_trade) F(room_tiles) F(unseen_counts_as_room)              \
    F(allow_unknown_no_path) F(fog_room_tiles) F(cross_unknown_portals) F(fear_all_enemy_heads)                \
    F(unsure_enemy_extra) F(avoid_reported_enemies) F(sprint_radius) F(cross_portals) F(avoid_portal_tiles)    \
    F(avoid_boxing_allies) F(explore_ally_penalty)
#define ENEMYLENGTHS_FIELDS(F) F(table)
#define MERGETARGET_FIELDS(F) F(best)
#define INTEL_FIELDS(F) F(merge_msgs) F(probes) F(queen) F(reported) F(distress) F(doomed) F(claim) F(last_claim)
#define VIRTUALBODY_FIELDS(F) F(tiles) F(length) F(seg) F(known_prefix)

CODEC(mapping::Map, "Map", MAP_FIELDS)
CODEC(selfbody::SelfBody, "SelfBody", SELFBODY_FIELDS)
CODEC(policy::Policy, "Policy", POLICY_FIELDS)
CODEC(enemy_length::EnemyLengths, "EnemyLengths", ENEMYLENGTHS_FIELDS)
CODEC(communication::MergeTarget, "MergeTarget", MERGETARGET_FIELDS)
CODEC(intel::Intel, "Intel", INTEL_FIELDS)
CODEC(pathfinding::VirtualBody, "VirtualBody", VIRTUALBODY_FIELDS)

// Probe by hand: `sent` is a Python tuple of ints (a std::vector<int>, which is a list elsewhere).
Val encode(const portalprobe::Probe& o)
{
    return Val::obj("Probe", {{"sent", enc_int_tuple(o.sent)}, {"sent_from", E(o.sent_from)},
                              {"self_expected", E(o.self_expected)}, {"wall_dirs", E(o.wall_dirs)},
                              {"avoid_dirs", E(o.avoid_dirs)}, {"peers", E(o.peers)}, {"next_dir", E(o.next_dir)},
                              {"log", E(o.log)}});
}
void decode(const Val& v, portalprobe::Probe& out)
{
    portalprobe::Probe o;
    Reader r(v, "Probe");
    o.sent = dec_int_tuple(r.val("sent"));
    r.next("sent_from", o.sent_from);
    r.next("self_expected", o.self_expected);
    r.next("wall_dirs", o.wall_dirs);
    r.next("avoid_dirs", o.avoid_dirs);
    r.next("peers", o.peers);
    r.next("next_dir", o.next_dir);
    r.next("log", o.log);
    r.done();
    out = std::move(o);
}

namespace {
// A Map reference held in state (Search.m, the caches' *_m): &arg<i> for the first argument it is, else N.
Val enc_map_ref(const mapping::Map* p, const Args& args)
{
    if (p != nullptr)
        for (std::size_t i = 0; i < args.size(); ++i)
            if (args[i] == p) return Val::ref("arg" + std::to_string(i));
    return Val::none();
}
const mapping::Map* dec_map_ref(const Val& v, const Args& args)
{
    if (v.is_none()) return nullptr;
    if (v.kind() != Kind::Ref) fail("a Map reference must be &arg<i> or N");
    const std::string& name = v.ref_name();
    const std::string num = name.substr(0, 3) == "arg" ? name.substr(3) : "";
    const bool canonical = !num.empty() && num.size() < 6 && num.find_first_not_of("0123456789") == std::string::npos
                           && (num.size() == 1 || num[0] != '0');
    if (!canonical) fail("bad Map reference &" + name);
    const std::size_t i = static_cast<std::size_t>(std::stoi(num));
    if (i >= args.size() || args[i] == nullptr) fail("&" + name + ": argument " + num + " is not a Map of this call");
    return args[i];
}
}  // namespace

// Search by hand: m is a Map reference, body a VirtualBody reference, queue a deque.
Val encode(const pathfinding::Search& o, const Args& args)
{
    return Val::obj("Search", {
        {"m", enc_map_ref(o.m, args)}, {"start", E(o.start)}, {"now", E(o.now)}, {"max_age", E(o.max_age)},
        {"body", o.body ? encode(*o.body) : Val::none()}, {"known_only", E(o.known_only)},
        {"portals", E(o.portals)}, {"dist", E(o.dist)}, {"parent", E(o.parent)}, {"first", E(o.first)},
        {"order", E(o.order)}, {"queue", E(o.queue)}, {"found", E(o.found)},
        {"unseen_skipped", E(o.unseen_skipped)}});
}
void decode(const Val& v, pathfinding::Search& out, const Args& args,
            std::optional<pathfinding::VirtualBody>* body_store)
{
    pathfinding::Search o;
    Reader r(v, "Search");
    o.m = dec_map_ref(r.val("m"), args);
    r.next("start", o.start);
    r.next("now", o.now);
    r.next("max_age", o.max_age);
    const Val& bv = r.val("body");
    std::optional<pathfinding::VirtualBody> body;
    if (!bv.is_none()) {
        if (body_store == nullptr) fail("a Search with a body needs a body store (a cached Search never has one)");
        body.emplace();
        decode(bv, *body);
    }
    r.next("known_only", o.known_only);
    r.next("portals", o.portals);
    r.next("dist", o.dist);
    r.next("parent", o.parent);
    r.next("first", o.first);
    r.next("order", o.order);
    r.next("queue", o.queue);
    r.next("found", o.found);
    r.next("unseen_skipped", o.unseen_skipped);
    r.done();
    if (body) {
        *body_store = std::move(body);
        o.body = &**body_store;
    }
    out = std::move(o);
}

// Route by hand: targets is a tuple, score a float.
Val encode(const routes::Route& o)
{
    return Val::obj("Route", {
        {"first_dir", E(o.first_dir)}, {"path", E(o.path)}, {"targets", enc_int_tuple(o.targets)},
        {"kind", E(o.kind)}, {"pearls", E(o.pearls)}, {"steps", E(o.steps)}, {"final", E(o.final)},
        {"score", E(o.score)}});
}
void decode(const Val& v, routes::Route& out)
{
    routes::Route o;
    Reader r(v, "Route");
    r.next("first_dir", o.first_dir);
    r.next("path", o.path);
    o.targets = dec_int_tuple(r.val("targets"));
    r.next("kind", o.kind);
    r.next("pearls", o.pearls);
    r.next("steps", o.steps);
    r.next("final", o.final);
    r.next("score", o.score);
    r.done();
    out = std::move(o);
}

std::string py_float_repr(double x)
{
    if (std::isnan(x)) return "nan";
    if (std::isinf(x)) return x < 0 ? "-inf" : "inf";
    char buf[64];
    // shortest round-trip digits, as d[.ddd]e±XX (the same digits as Python's repr)
    const auto res = std::to_chars(buf, buf + sizeof buf, x, std::chars_format::scientific);
    if (res.ec != std::errc()) fail("to_chars failed");
    std::string s(buf, res.ptr);
    const bool neg = s[0] == '-';
    if (neg) s.erase(0, 1);
    const std::size_t e = s.find('e');
    const int exp = std::stoi(s.substr(e + 1));
    std::string digits;
    for (std::size_t i = 0; i < e; ++i) if (s[i] != '.') digits += s[i];
    const int decpt = exp + 1;                     // digits d1 d2 ... with the point after decpt of them
    const int nd = static_cast<int>(digits.size());
    std::string out;
    if (decpt <= -4 || decpt > 16) {               // CPython format_float_short, repr mode
        out = digits.substr(0, 1);
        if (nd > 1) out += "." + digits.substr(1);
        out += exp < 0 ? "e-" : "e+";
        const int a = exp < 0 ? -exp : exp;
        if (a < 10) out += '0';
        out += std::to_string(a);
    } else if (decpt <= 0) {
        out = "0." + std::string(static_cast<std::size_t>(-decpt), '0') + digits;
    } else if (decpt >= nd) {
        out = digits + std::string(static_cast<std::size_t>(decpt - nd), '0') + ".0";
    } else {
        out = digits.substr(0, static_cast<std::size_t>(decpt)) + "." + digits.substr(static_cast<std::size_t>(decpt));
    }
    return neg ? "-" + out : out;
}

Val encode_policy_arg(const policy::Policy& p)
{
    if (&p == &policy::QUEEN) return Val::ref("QUEEN");
    if (&p == &policy::NORMAL) return Val::ref("NORMAL");
    return encode(p);
}

const policy::Policy& decode_policy_arg(const Val& v, std::optional<policy::Policy>& local)
{
    if (v.kind() == Kind::Ref) {
        if (v.ref_name() == "QUEEN") return policy::QUEEN;
        if (v.ref_name() == "NORMAL") return policy::NORMAL;
        fail("unknown Policy reference &" + v.ref_name());
    }
    policy::Policy p{};
    decode(v, p);
    local = std::move(p);
    return *local;
}

// ---- the world ----
namespace {

// Every hp:: value, in hyperparameters.py order: exactly one of i / b is set.
struct HpRef { const char* name; int* i; bool* b; };
const HpRef HP_TABLE[] = {
    {"PEARL_RADIUS", &hp::PEARL_RADIUS, nullptr},
    {"MEMORY_PEARL_RADIUS", &hp::MEMORY_PEARL_RADIUS, nullptr},
    {"MEMORY_PEARL_BUDGET", &hp::MEMORY_PEARL_BUDGET, nullptr},
    {"PEARL_VETO_ROUNDS", &hp::PEARL_VETO_ROUNDS, nullptr},
    {"ROOM_TILES", &hp::ROOM_TILES, nullptr},
    {"QUEEN_ROOM_TILES", &hp::QUEEN_ROOM_TILES, nullptr},
    {"QUEEN_UNSURE_EXTRA", &hp::QUEEN_UNSURE_EXTRA, nullptr},
    {"QUEEN_FOG_TILES", &hp::QUEEN_FOG_TILES, nullptr},
    {"QUEEN_SPRINT_RADIUS", &hp::QUEEN_SPRINT_RADIUS, nullptr},
    {"QUEEN_FALLBACK_SPLIT", &hp::QUEEN_FALLBACK_SPLIT, nullptr},
    {"QUEEN_SPLIT_UNTIL_ROUND", &hp::QUEEN_SPLIT_UNTIL_ROUND, nullptr},
    {"DEFENSE_MAX_STEPS", &hp::DEFENSE_MAX_STEPS, nullptr},
    {"DEFENSE_DIST_CAP", &hp::DEFENSE_DIST_CAP, nullptr},
    {"DEFENSE_ROOM_CHECKS", &hp::DEFENSE_ROOM_CHECKS, nullptr},
    {"PATROL_RADIUS", &hp::PATROL_RADIUS, nullptr},
    {"SPLIT_UNTIL_ROUND", &hp::SPLIT_UNTIL_ROUND, nullptr},
    {"SPLIT_MIN_LEN", &hp::SPLIT_MIN_LEN, nullptr},
    {"SPLIT_CHILD_LEN", &hp::SPLIT_CHILD_LEN, nullptr},
    {"EAT_FIRST_MARGIN", &hp::EAT_FIRST_MARGIN, nullptr},
    {"PAST_FEW_ROUNDS", &hp::PAST_FEW_ROUNDS, nullptr},
    {"EAT_FIRST_MAX_STEPS", &hp::EAT_FIRST_MAX_STEPS, nullptr},
    {"TRAIL_GAP", &hp::TRAIL_GAP, nullptr},
    {"IDLE_SPLIT", nullptr, &hp::IDLE_SPLIT},
    {"SPLIT_BEFORE_ROUND", &hp::SPLIT_BEFORE_ROUND, nullptr},
    {"SPLIT_MIN_LENGTH", &hp::SPLIT_MIN_LENGTH, nullptr},
    {"SPRINT_ATTACK_MAX_STEPS", &hp::SPRINT_ATTACK_MAX_STEPS, nullptr},
    {"CHASE_RADIUS", &hp::CHASE_RADIUS, nullptr},
    {"FRIENDLY_CHECK", nullptr, &hp::FRIENDLY_CHECK},
    {"SPRINT_MAX_CHECKS", &hp::SPRINT_MAX_CHECKS, nullptr},
    {"EXPLORE", nullptr, &hp::EXPLORE},
    {"EXPLORE_RADIUS", &hp::EXPLORE_RADIUS, nullptr},
    {"EXPLORE_TRIES", &hp::EXPLORE_TRIES, nullptr},
    {"EXPLORE_ALLY_PENALTY", &hp::EXPLORE_ALLY_PENALTY, nullptr},
    {"MERGE_ROUNDS", &hp::MERGE_ROUNDS, nullptr},
    {"MERGE_TARGET_MAX_AGE", &hp::MERGE_TARGET_MAX_AGE, nullptr},
    {"MERGE_WALK_MAX_NODES", &hp::MERGE_WALK_MAX_NODES, nullptr},
    {"QUEEN_POS_MAX_AGE", &hp::QUEEN_POS_MAX_AGE, nullptr},
    {"ENEMY_REPORT_MAX_AGE", &hp::ENEMY_REPORT_MAX_AGE, nullptr},
    {"ENEMY_REPORT_RADIUS", &hp::ENEMY_REPORT_RADIUS, nullptr},
    {"PEARL_CLAIMS", nullptr, &hp::PEARL_CLAIMS},
    {"PEARL_CLAIM_ROUNDS", &hp::PEARL_CLAIM_ROUNDS, nullptr},
    {"PORTAL_PROBE", nullptr, &hp::PORTAL_PROBE},
    {"PORTAL_SMALL_LENGTH", &hp::PORTAL_SMALL_LENGTH, nullptr},
    {"ROUTES", nullptr, &hp::ROUTES},
    {"ROUTE_MAX_PEARLS", &hp::ROUTE_MAX_PEARLS, nullptr},
    {"ROUTE_CANDIDATES", &hp::ROUTE_CANDIDATES, nullptr},
    {"ROUTE_CHECKS", &hp::ROUTE_CHECKS, nullptr},
    {"ROUTE_WALKS", &hp::ROUTE_WALKS, nullptr},
    {"ROUTE_LEG_SLACK", &hp::ROUTE_LEG_SLACK, nullptr},
    {"ROUTE_LEG_MAX_TILES", &hp::ROUTE_LEG_MAX_TILES, nullptr},
    {"POCKET_ROUTES", nullptr, &hp::POCKET_ROUTES},
    {"POCKET_MIN_PEARLS", &hp::POCKET_MIN_PEARLS, nullptr},
    {"ESCAPE_FOG_TILES", &hp::ESCAPE_FOG_TILES, nullptr},
    {"FIRST_TURN_ROWS", &hp::FIRST_TURN_ROWS, nullptr},
};

}  // namespace

std::string encode_world(const Args& args)
{
    Val::DictItems hpd;
    for (const auto& h : HP_TABLE) hpd.emplace_back(Val::str_(h.name), h.b ? Val::boolean(*h.b) : Val::integer(*h.i));
    Val::Fields w;
    w.emplace_back("hp", Val::dict(std::move(hpd)));
    w.emplace_back("config", Val::obj("config", {{"DEBUG", E(config::DEBUG)}}));
    w.emplace_back("actions", Val::obj("actions", {{"_sent", E(actions::_sent)}}));
    w.emplace_back("communication", Val::obj("communication", {{"merge_target", encode(communication::merge_target)}}));
    w.emplace_back("enemy_length", Val::obj("enemy_length", {{"enemies", encode(enemy_length::enemies)}}));
    w.emplace_back("intel", Val::obj("intel", {{"claimed", E(intel::claimed)}, {"board", encode(intel::board)}}));
    // pearls::claimed is a reference to intel::claimed: always the alias
    w.emplace_back("pearls", Val::obj("pearls", {{"veto", E(pearls::veto)}, {"claimed", Val::ref("intel.claimed")}}));
    w.emplace_back("portalprobe", Val::obj("portalprobe", {{"probe", encode(portalprobe::probe)}}));
    w.emplace_back("explorer", Val::obj("explorer", {{"ally_log", E(explorer::ally_log)}}));
    Val::DictItems cache;
    for (const auto& kv : pathfinding::_cache) cache.emplace_back(E(kv.first), encode(kv.second, args));
    w.emplace_back("pathfinding", Val::obj("pathfinding", {{"_cache", Val::dict(std::move(cache))},
                                                           {"_cache_m", enc_map_ref(pathfinding::_cache_m, args)},
                                                           {"_cache_now", E(pathfinding::_cache_now)}}));
    w.emplace_back("routes", Val::obj("routes", {{"checks", E(routes::checks)}, {"escape_fails", E(routes::escape_fails)},
                                                 {"no_pearl", E(routes::no_pearl)}}));
    Val::DictItems sc;
    for (const auto& kv : safety::_safety_cache) sc.emplace_back(E(kv.first), enc_safety_val(kv.second));
    w.emplace_back("safety", Val::obj("safety", {
        {"_safety_cache", Val::dict(std::move(sc))}, {"_safety_m", enc_map_ref(safety::_safety_m, args)},
        {"_safety_now", E(safety::_safety_now)}, {"_enemy_cache", E(safety::_enemy_cache)},
        {"_enemy_m", enc_map_ref(safety::_enemy_m, args)}, {"_enemy_now", E(safety::_enemy_now)},
        {"_friendly_cache", E(safety::_friendly_cache)}, {"_friendly_heads", E(safety::_friendly_heads)},
        {"_friendly_m", enc_map_ref(safety::_friendly_m, args)}, {"_friendly_now", E(safety::_friendly_now)},
        {"friendly_log", E(safety::friendly_log)}}));
    w.emplace_back("normal_turn", Val::obj("normal_turn", {{"_first", E(normal_turn::_first)}, {"_rest", E(normal_turn::_rest)},
                                                           {"pocket_left", E(normal_turn::pocket_left)},
                                                           {"unit_limit", E(normal_turn::unit_limit)}}));
    w.emplace_back("queen_turn", Val::obj("queen_turn", {{"_first", E(queen_turn::_first)}, {"_rest", E(queen_turn::_rest)}}));
    return Val::obj("World", std::move(w)).str();
}

void load_world(const Val& v, const Args& args)
{
    // decode everything first, assign only once nothing can throw
    Reader r(v, "World");
    const Val& hpv = r.val("hp");
    if (hpv.kind() != Kind::Dict) fail("hp: expected a dict");
    const auto& hpi = hpv.dict_items();
    constexpr std::size_t n_hp = sizeof(HP_TABLE) / sizeof(HP_TABLE[0]);
    if (hpi.size() != n_hp) fail("hp: wrong number of names");
    std::vector<int> hp_vals(n_hp);
    for (std::size_t i = 0; i < n_hp; ++i) {
        if (Codec<std::string>::dec(hpi[i].first) != HP_TABLE[i].name)
            fail(std::string("hp: expected ") + HP_TABLE[i].name);
        hp_vals[i] = HP_TABLE[i].b ? Codec<bool>::dec(hpi[i].second) : Codec<int>::dec(hpi[i].second);
    }
    bool debug;
    { Reader m(r.val("config"), "config"); m.next("DEBUG", debug); m.done(); }
    std::optional<actions::Action> sent;
    { Reader m(r.val("actions"), "actions"); m.next("_sent", sent); m.done(); }
    communication::MergeTarget merge_target;
    { Reader m(r.val("communication"), "communication"); decode(m.val("merge_target"), merge_target); m.done(); }
    enemy_length::EnemyLengths enemies;
    { Reader m(r.val("enemy_length"), "enemy_length"); decode(m.val("enemies"), enemies); m.done(); }
    PyDict<int, int> claimed;
    intel::Intel board;
    { Reader m(r.val("intel"), "intel"); m.next("claimed", claimed); decode(m.val("board"), board); m.done(); }
    PyDict<int, int> veto;
    {
        Reader m(r.val("pearls"), "pearls");
        m.next("veto", veto);
        const Val& c = m.val("claimed");
        if (c.kind() != Kind::Ref || c.ref_name() != "intel.claimed")
            fail("pearls.claimed is not &intel.claimed: aliasing broken (C++ always aliases it)");
        m.done();
    }
    portalprobe::Probe probe;
    { Reader m(r.val("portalprobe"), "portalprobe"); decode(m.val("probe"), probe); m.done(); }
    std::vector<PyLogLine> ally_log;
    { Reader m(r.val("explorer"), "explorer"); m.next("ally_log", ally_log); m.done(); }
    PyDict<pathfinding::CacheKey, pathfinding::Search, PyHash> cache;
    const mapping::Map* cache_m;
    std::optional<int> cache_now;
    {
        Reader m(r.val("pathfinding"), "pathfinding");
        const Val& cv = m.val("_cache");
        if (cv.kind() != Kind::Dict) fail("pathfinding._cache: expected a dict");
        for (const auto& kv : cv.dict_items()) {
            const pathfinding::CacheKey k = Codec<pathfinding::CacheKey>::dec(kv.first);
            if (cache.contains(k)) fail("duplicate dict key");
            pathfinding::Search s;
            decode(kv.second, s, args);                 // no body store: a cached Search has no body
            cache.set(k, std::move(s));
        }
        cache_m = dec_map_ref(m.val("_cache_m"), args);
        m.next("_cache_now", cache_now);
        m.done();
    }
    int checks, escape_fails;
    bool no_pearl;
    {
        Reader m(r.val("routes"), "routes");
        m.next("checks", checks);
        m.next("escape_fails", escape_fails);
        m.next("no_pearl", no_pearl);
        m.done();
    }
    PyDict<safety::SafetyKey, safety::SafetyVal, safety::SafetyKey::Hash> safety_cache;
    const mapping::Map *safety_m, *enemy_m, *friendly_m;
    std::optional<int> safety_now, enemy_now, friendly_now;
    PyDict<safety::EnemyKey, bool, safety::EnemyKey::Hash> enemy_cache;
    PyDict<safety::FriendlyKey, bool, safety::FriendlyKey::Hash> friendly_cache;
    std::vector<std::tuple<int, std::vector<int>>> friendly_heads;
    std::vector<PyLogLine> friendly_log;
    {
        Reader m(r.val("safety"), "safety");
        const Val& cv = m.val("_safety_cache");
        if (cv.kind() != Kind::Dict) fail("safety._safety_cache: expected a dict");
        for (const auto& kv : cv.dict_items()) {
            const safety::SafetyKey k = Codec<safety::SafetyKey>::dec(kv.first);
            if (safety_cache.contains(k)) fail("duplicate dict key");
            safety_cache.set(k, dec_safety_val(kv.second, k.escape));
        }
        safety_m = dec_map_ref(m.val("_safety_m"), args);
        m.next("_safety_now", safety_now);
        m.next("_enemy_cache", enemy_cache);
        enemy_m = dec_map_ref(m.val("_enemy_m"), args);
        m.next("_enemy_now", enemy_now);
        m.next("_friendly_cache", friendly_cache);
        m.next("_friendly_heads", friendly_heads);
        friendly_m = dec_map_ref(m.val("_friendly_m"), args);
        m.next("_friendly_now", friendly_now);
        m.next("friendly_log", friendly_log);
        m.done();
    }
    bool nt_first, nt_rest, qt_first, qt_rest;
    int pocket_left, unit_limit;
    {
        Reader m(r.val("normal_turn"), "normal_turn");
        m.next("_first", nt_first);
        m.next("_rest", nt_rest);
        m.next("pocket_left", pocket_left);
        m.next("unit_limit", unit_limit);
        m.done();
    }
    { Reader m(r.val("queen_turn"), "queen_turn"); m.next("_first", qt_first); m.next("_rest", qt_rest); m.done(); }
    r.done();

    for (std::size_t i = 0; i < n_hp; ++i) {
        if (HP_TABLE[i].b) *HP_TABLE[i].b = hp_vals[i] != 0;
        else *HP_TABLE[i].i = hp_vals[i];
    }
    config::DEBUG = debug;
    actions::_sent = std::move(sent);
    communication::merge_target = std::move(merge_target);
    enemy_length::enemies = std::move(enemies);
    intel::claimed = std::move(claimed);
    intel::board = std::move(board);
    pearls::veto = std::move(veto);
    portalprobe::probe = std::move(probe);
    explorer::ally_log = std::move(ally_log);
    pathfinding::_cache = std::move(cache);
    pathfinding::_cache_m = cache_m;
    pathfinding::_cache_now = cache_now;
    routes::checks = checks;
    routes::escape_fails = escape_fails;
    routes::no_pearl = no_pearl;
    safety::_safety_cache = std::move(safety_cache);
    safety::_safety_m = safety_m;
    safety::_safety_now = safety_now;
    safety::_enemy_cache = std::move(enemy_cache);
    safety::_enemy_m = enemy_m;
    safety::_enemy_now = enemy_now;
    safety::_friendly_cache = std::move(friendly_cache);
    safety::_friendly_heads = std::move(friendly_heads);
    safety::_friendly_m = friendly_m;
    safety::_friendly_now = friendly_now;
    safety::friendly_log = std::move(friendly_log);
    normal_turn::_first = nt_first;
    normal_turn::_rest = nt_rest;
    normal_turn::pocket_left = pocket_left;
    normal_turn::unit_limit = unit_limit;
    queen_turn::_first = qt_first;
    queen_turn::_rest = qt_rest;
}

// ---- the controller ----
Val encode_controller(const unswbc::Controller& ct)
{
    static const char dirs[4] = {'N', 'E', 'S', 'W'};
    std::vector<Val> tiles;
    for (const auto& t : ct.get_tiles()) {
        const unswbc::Position p = t.get_position();
        const unswbc::DragonPart* part = t.get_dragon();
        Val pv = part ? Val::tuple({E(part->get_id()), E(part->get_team()), E(part->get_dir()), E(part->is_head())})
                      : Val::none();
        std::vector<Val> edges;
        for (char d : dirs) {
            const unswbc::Edge& e = t.get_edge(unswbc::Direction(d));
            edges.push_back(Val::tuple({E(e.get_edge_type()), E(e.get_portal_id())}));
        }
        tiles.push_back(Val::tuple({E(p.x), E(p.y), E(t.has_pearl()), E(t.get_pearl_time()), std::move(pv),
                                    Val::tuple(std::move(edges))}));
    }
    std::vector<Val> sonar;
    for (std::uint64_t w : ct.get_sonar_messages()) sonar.push_back(Val::integer_u64(w));
    const unswbc::SonarEchoes e = ct.get_sonar_echoes();
    const unswbc::Position pos = ct.get_position();
    return Val::obj("Controller", {
        {"id", E(ct.get_id())}, {"team", E(ct.get_team())}, {"length", E(ct.get_length())},
        {"unit_count", E(ct.get_unit_count())}, {"position", Val::tuple({E(pos.x), E(pos.y)})},
        {"dir", E(ct.get_dir())}, {"tiles", Val::list(std::move(tiles))}, {"sonar", Val::list(std::move(sonar))},
        {"echoes", Val::tuple({E(e.kelp), E(e.ally), E(e.ally_head), E(e.enemy), E(e.enemy_head)})},
        {"unit_limit", E(ct.unit_limit)}});
}

unswbc::Controller decode_controller(const Val& v)
{
    Reader r(v, "Controller");
    int id, length, unit_count;
    r.next("id", id);
    const unswbc::Team team = Codec<unswbc::Team>::dec(r.val("team"));
    r.next("length", length);
    r.next("unit_count", unit_count);
    std::tuple<int, int> pos;
    r.next("position", pos);
    const unswbc::Direction dir = Codec<unswbc::Direction>::dec(r.val("dir"));
    std::vector<unswbc::Tile> tiles;
    for (const auto& tv : items_of(r.val("tiles"), Kind::List, "list")) {
        const auto& f = items_of(tv, Kind::Tuple, "tuple");
        if (f.size() != 6) fail("tile tuple of the wrong size");
        std::optional<unswbc::DragonPart> part;
        const unswbc::Position p(Codec<int>::dec(f[0]), Codec<int>::dec(f[1]));
        if (!f[4].is_none()) {
            const auto& pf = items_of(f[4], Kind::Tuple, "tuple");
            if (pf.size() != 4) fail("part tuple of the wrong size");
            part.emplace(p, Codec<int>::dec(pf[0]), Codec<unswbc::Team>::dec(pf[1]),
                         Codec<unswbc::Direction>::dec(pf[2]), Codec<bool>::dec(pf[3]));
        }
        const auto& ev = items_of(f[5], Kind::Tuple, "tuple");
        if (ev.size() != 4) fail("a tile needs 4 edges");
        std::array<unswbc::Edge, 4> edges{};
        for (int d = 0; d < 4; ++d) {
            const auto [type, pid] = Codec<std::tuple<unswbc::EdgeType, int>>::dec(ev[static_cast<std::size_t>(d)]);
            const bool horizontal = d == 0 || d == 2;          // N / S edges, as both helpers set it
            if (type == unswbc::EdgeType::PORTAL) edges[static_cast<std::size_t>(d)] = unswbc::Edge(horizontal, type, pid);
            else if (pid != -1) fail("a non-portal edge with a portal id");
            else edges[static_cast<std::size_t>(d)] = unswbc::Edge(horizontal, type);
        }
        tiles.emplace_back(p, std::move(part), Codec<int>::dec(f[3]), Codec<bool>::dec(f[2]), edges);
    }
    std::vector<std::uint64_t> sonar;
    for (const auto& w : items_of(r.val("sonar"), Kind::List, "list")) {
        if (w.kind() != Kind::Int) fail("sonar word is not an int");
        sonar.push_back(w.as_u64());
    }
    std::tuple<int, int, int, int, int> echoes;
    r.next("echoes", echoes);
    const Val& ul = r.val("unit_limit");
    if (ul.is_none()) fail("unit_limit is N: a C++ Controller needs one");
    const int unit_limit = Codec<int>::dec(ul);
    r.done();

    unswbc::Controller ct(id, team, dir, unswbc::Vision(std::move(tiles)), unit_limit, std::move(sonar));
    ct.length = length;
    ct.unit_count = unit_count;
    ct.head.position = unswbc::Position(std::get<0>(pos), std::get<1>(pos));
    ct.sonar_echoes = {std::get<0>(echoes), std::get<1>(echoes), std::get<2>(echoes), std::get<3>(echoes),
                       std::get<4>(echoes)};
    return ct;
}

}  // namespace world
