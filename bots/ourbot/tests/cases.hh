// The golden-case runner (spec §7.1; Task 12, task-12-addendum.md). Test-only.
//
// A case (tools/cppport/README.md, tracer section) is one recorded Python call: the world BEFORE, the
// ARGS 3-tuple ((positional...),{kw: v},[implicit maps...]), the RESULT (or `!raise <Name>`), the world
// and ARGS AFTER, and the protocol lines printed (STDOUT). For every case of a registered qualname the
// runner resets the world, decodes the Map arguments, loads BEFORE, captures std::cout, calls the adapter,
// and requires RESULT, the AFTER world, the AFTER args and STDOUT to be byte-equal (the world's v22-only
// fields excepted: world.hh).
//
// An adapter is `Val (CaseCtx&)`, registered with REGISTER("module.function", lambda) in
// tests/adapters_<module>.cpp. It asks the CaseCtx for each argument by the C++ type it needs, calls
// the port, and returns the result encoded (ctx.enc(x), or a Val builder). Arguments are decoded lazily
// by that type and kept, so they are re-encoded with the same codec after the call; an argument never
// requested is re-emitted from its recorded text.
//
// Outcomes per case:
//   - match: all four equal. If Python raised, the adapter must throw (any C++ exception) and the AFTER
//     world, args and STDOUT must still be equal (the state at the throw);
//   - mismatch: anything differs, or C++ threw where Python returned (its what() is printed), or an
//     AdapterError (an adapter misusing CaseCtx);
//   - dropped: the C++ codecs can't represent the case (BEFORE, ARGS, or, on a mismatch, AFTER doesn't
//     decode, or a value doesn't round-trip). Never silent: counted and reasoned per function, totalled,
//     and a failure with --strict; a function with cases of which none matched fails the run anyway.
//   - error: a blob is missing, unreadable or corrupt (gzip or pyval): a misconfigured gate. The
//     function stops there and the run fails.
//   - retired: listed in retired.txt (Options::retired), which names the qualname and which of its cases
//     (`all`, those whose BEFORE world has a field equal to a value, or those whose ARGS text contains a
//     string; qualname `*` is the rule of every function without its own line) and why: the case recorded v22
//     behaviour the bot no longer has on purpose. A retired case is not run (an `all` rule reads no blob),
//     is counted per function and in the total, and is neither a drop (--strict) nor a mismatch; a
//     function whose cases are all retired doesn't fail as "no case matched". Never silent.
#pragma once
#include "pyval.hh"
#include "world.hh"
#include "world_codec.hh"
#include <deque>
#include <functional>
#include <iosfwd>
#include <map>
#include <memory>
#include <optional>
#include <stdexcept>
#include <string>
#include <type_traits>
#include <typeindex>
#include <typeinfo>
#include <utility>
#include <vector>

namespace cases {

// Thrown while decoding: the C++ codecs can't represent this case, so it is dropped (not failed).
// Neither type derives from std::exception, so a port's catch (const std::exception&) never takes it.
struct CaseDrop { std::string reason; };
// An adapter misused CaseCtx (index out of range, one argument requested as two types, ...): a mismatch,
// even where Python raised.
struct AdapterError { std::string msg; };

class CaseCtx;

// ArgCodec<T>: how an argument of C++ type T is decoded from and encoded to pyval. The default is the
// world codec's Codec<T> (int, bool, str, double, vector = list, tuple, optional, set<int>, PyDict, ...);
// the object types use world.hh's encode / decode. A later task may specialise it for a new type.
template <class T> struct ArgCodec {
    static T dec(const Val& v, CaseCtx&) { return world::codec::Codec<T>::dec(v); }
    static Val enc(const T& x, const world::Args&) { return world::codec::Codec<T>::enc(x); }
};
#define CASES_OBJECT_CODEC(T)                                                                  \
    template <> struct ArgCodec<T> {                                                           \
        static T dec(const Val& v, CaseCtx&) { T o{}; world::decode(v, o); return o; }         \
        static Val enc(const T& x, const world::Args&) { return world::encode(x); }            \
    };
CASES_OBJECT_CODEC(mapping::Map)
CASES_OBJECT_CODEC(selfbody::SelfBody)
CASES_OBJECT_CODEC(policy::Policy)          // inline only: &QUEEN / &NORMAL go through pol_arg
CASES_OBJECT_CODEC(enemy_length::EnemyLengths)
CASES_OBJECT_CODEC(communication::MergeTarget)
CASES_OBJECT_CODEC(intel::Intel)
CASES_OBJECT_CODEC(portalprobe::Probe)
CASES_OBJECT_CODEC(pathfinding::VirtualBody)
CASES_OBJECT_CODEC(routes::Route)
#undef CASES_OBJECT_CODEC
template <> struct ArgCodec<pathfinding::Search> {          // m through the identity list, body owned by ctx
    static pathfinding::Search dec(const Val& v, CaseCtx& ctx);
    static Val enc(const pathfinding::Search& s, const world::Args& ids) { return world::encode(s, ids); }
};
template <> struct ArgCodec<unswbc::Controller> {
    static unswbc::Controller dec(const Val& v, CaseCtx&) { return world::decode_controller(v); }
    static Val enc(const unswbc::Controller& c, const world::Args&) { return world::encode_controller(c); }
};

// What an adapter receives: the recorded call's arguments, decoded on request.
//   - arg<T>(i) / kw<T>(name): positional i (0 = self for a method) / keyword `name`, as T, by reference.
//     A world singleton reference (&intel.board, &portalprobe.probe, &enemy_length.enemies,
//     &communication.merge_target, ...) is the C++ global itself, after the BEFORE world is loaded. A Map
//     held inside an argument (Search.m) resolves through the identity list. Asking for one argument
//     as two different types, or for an index or keyword that isn't there, is an AdapterError: check
//     n_args() / has_kw() for a Python default.
//   - int_arg / bool_arg: a scalar by value (strict: a Python bool is no int).
//   - pol_arg / pol_kw: a Policy: policy::QUEEN / NORMAL themselves for &QUEEN / &NORMAL, else an inline
//     copy owned by the ctx.
//   - init_self(obj): a constructor (`*.__init__`) case: positional 0 was recorded as `@Type{}`; the
//     adapter builds the object from the other arguments and installs it here, to be compared with the
//     AFTER self. A Map installed here becomes identity slot 0.
//   - enc(x): encode a result with this call's identity (a Map inside it is &arg<i> / N); a result the
//     codec refuses is an AdapterError.
class CaseCtx {
public:
    // qualname: decides the constructor-self rule. Throws CaseDrop if args is no ARGS 3-tuple or a Map
    // argument (positional or implicit) doesn't decode; Maps are decoded here, before the world loads.
    CaseCtx(const std::string& qualname, Val args);
    CaseCtx(const CaseCtx&) = delete;
    CaseCtx& operator=(const CaseCtx&) = delete;

    template <class T> T& arg(int i) { return typed<T>(pos_slot(i)); }
    template <class T> T& kw(const std::string& name) { return typed<T>(kw_slot(name)); }
    bool has_kw(const std::string& name) const;
    std::vector<std::string> kw_names() const;     // the recorded keywords, in call order (for **changes)
    int n_args() const { return static_cast<int>(pos_.size()); }
    int int_arg(int i);
    bool bool_arg(int i);
    const policy::Policy& pol_arg(int i) { return policy_of(pos_slot(i)); }
    const policy::Policy& pol_kw(const std::string& name) { return policy_of(kw_slot(name)); }
    template <class T> T& init_self(T obj);
    template <class T> Val enc(const T& x) const
    {
        try {
            return ArgCodec<T>::enc(x, ids_);
        } catch (const std::exception& e) {      // an AdapterError: a plain throw here could match a Python raise
            throw AdapterError{std::string("the result does not encode: ") + e.what()};
        }
    }

    // ---- cached_twin both-interpretations rule (tools/cppport/README.md) ----
    // An adapter that finds a cached twin for a Search argument calls note_twin(); it runs the cached object
    // when fresh_twin() is false, and the argument itself (a separate fresh copy) when it is true. The runner
    // runs a case with a twin both ways, each from a clean reload of BEFORE, in a new CaseCtx.
    bool fresh_twin() const { return fresh_twin_; }
    void note_twin() { twin_seen_ = true; }
    bool twin_seen() const { return twin_seen_; }
    void set_fresh_twin(bool b) { fresh_twin_ = b; }

    // ---- runner side ----
    const world::Args& identity() const { return ids_; }       // positional args then implicit maps
    std::optional<pathfinding::VirtualBody>* body_store();       // a stable home for a Search's body
    Val encode_args() const;                                     // the AFTER args 3-tuple
    // Decodes the AFTER args with the codec each requested argument used; "" or why it can't.
    std::string after_args_problem(const Val& after_args);

private:
    struct Slot {
        std::string what;                        // "arg 0", "kw pol", "implicit 0"
        const Val* orig = nullptr;               // the recorded value (inside args_)
        void* ptr = nullptr;                     // the requested object: owned, or a world global
        const policy::Policy* pol = nullptr;     // set instead of ptr by pol_arg / pol_kw
        std::type_index type{typeid(void)};
        std::shared_ptr<void> own;
        std::function<Val()> enc;                // the value after the call
        std::function<void(const Val&)> check;   // decodes an AFTER value the same way (throws CaseDrop)
    };
    bool fresh_twin_ = false, twin_seen_ = false;
    Val args_;
    std::string qualname_;
    std::vector<Slot> pos_, implicit_;
    std::vector<std::pair<std::string, Slot>> kw_;
    world::Args ids_;
    std::deque<std::optional<pathfinding::VirtualBody>> bodies_;

    Slot& pos_slot(int i);
    Slot& kw_slot(const std::string& name);
    const policy::Policy& policy_of(Slot& s);
    // the world global named by &<module>.<name>, if its C++ type is `type` (CaseDrop if unknown,
    // AdapterError if another type)
    static void* world_global(const std::string& name, std::type_index type, const std::string& what);

    template <class T> T decode_as(const Val& v, const std::string& what)
    {
        try {
            return ArgCodec<T>::dec(v, *this);
        } catch (const std::exception& e) {
            throw CaseDrop{what + ": " + e.what()};
        }
    }
    template <class T> T& typed(Slot& s)
    {
        if (s.ptr != nullptr || s.pol != nullptr) {
            if (s.pol != nullptr || s.type != std::type_index(typeid(T)))
                throw AdapterError{s.what + " is already requested as another type"};
            return *static_cast<T*>(s.ptr);
        }
        const Val& v = *s.orig;
        if (v.kind() == Val::Kind::Ref) {
            const std::string name = v.ref_name();
            if (name == "QUEEN" || name == "NORMAL") throw AdapterError{s.what + " is &" + name + ": use pol_arg / pol_kw"};
            if (name.rfind("arg", 0) == 0) throw CaseDrop{s.what + ": a top-level &" + name};
            s.ptr = world_global(name, typeid(T), s.what);
            s.type = typeid(T);
            s.enc = [name] { return Val::ref(name); };
            s.check = [name, what = s.what](const Val& a) {
                if (a.kind() != Val::Kind::Ref || a.ref_name() != name) throw CaseDrop{what + ": AFTER is not &" + name};
            };
            return *static_cast<T*>(s.ptr);
        }
        auto own = std::make_shared<T>(decode_as<T>(v, s.what));
        bool same = false;
        try {                                    // an encoder throw here must never pass as "C++ threw"
            same = ArgCodec<T>::enc(*own, ids_).str() == v.str();
        } catch (const std::exception& e) {
            throw CaseDrop{s.what + ": the C++ codec can't re-encode it: " + e.what()};
        }
        if (!same) throw CaseDrop{s.what + ": the C++ codec does not round-trip it"};
        T* p = own.get();
        s.own = std::move(own);
        s.ptr = p;
        s.type = typeid(T);
        s.enc = [this, p] { return ArgCodec<T>::enc(*p, ids_); };
        s.check = [this, what = s.what](const Val& a) { (void)decode_as<T>(a, what); };
        return *p;
    }
};

template <class T> T& CaseCtx::init_self(T obj)
{
    Slot& s = pos_slot(0);
    const bool empty_self = s.orig->kind() == Val::Kind::Obj && s.orig->fields().empty();
    if (!empty_self || s.ptr != nullptr || s.pol != nullptr)
        throw AdapterError{"init_self: arg 0 is not a constructor's @Type{}"};
    auto own = std::make_shared<T>(std::move(obj));
    T* p = own.get();
    s.own = std::move(own);
    s.ptr = p;
    s.type = typeid(T);
    s.enc = [this, p] { return ArgCodec<T>::enc(*p, ids_); };
    s.check = [this, what = s.what](const Val& a) { (void)decode_as<T>(a, what); };
    if constexpr (std::is_same_v<T, mapping::Map>) ids_[0] = p;
    return *p;
}

inline pathfinding::Search ArgCodec<pathfinding::Search>::dec(const Val& v, CaseCtx& ctx)
{
    pathfinding::Search s;
    world::decode(v, s, ctx.identity(), ctx.body_store());
    return s;
}

// ---- registry ----
using Adapter = std::function<Val(CaseCtx&)>;
using Registry = std::map<std::string, Adapter>;
Registry& registry();                    // REGISTER's; a duplicate qualname aborts at start-up
struct Reg { Reg(const char* qualname, Adapter fn); };
#define CASES_CAT2(a, b) a##b
#define CASES_CAT(a, b) CASES_CAT2(a, b)
#define REGISTER(qualname, ...) static cases::Reg CASES_CAT(cases_reg_, __LINE__)(qualname, __VA_ARGS__)

// ---- runner ----
struct Options {
    std::string prefix;                  // qualname prefix ("" = all), or the exact qualname if `exact`
    bool exact = false;                  // --case <qualname>: only that function
    std::vector<std::string> roots{"lab/cppport/cases", "lab/cppport/cases_game"};   // a missing one is noted
    std::vector<std::string> blobs{"lab/cppport/blobs"};                             // searched in order
    std::string no_cases = "bots/ourbot/tests/no_cases.txt";
    std::string retired = "bots/ourbot/tests/retired.txt";       // "" = nothing retired
    bool strict = false;                 // a drop, or a selected case file without an adapter, fails
};
// Default paths are relative to the repo root: run from there (from a worktree, pass absolute
// --cases-root / --blobs).
// Runs every case of every selected function; one line per function, the first mismatch in full, the
// first drop's reason, a total line. Returns 1 on: any mismatch; a selected function with cases not
// retired and none matched; a missing, unreadable or corrupt blob, or an unreadable case file, no_cases.txt or retired.txt
// (hard errors); a registered function with no cases that isn't in no_cases.txt; an empty selection; and with
// strict, any drop or a selected case file without an adapter. Else 0. The world is put back as it was.
int run(const Options& o, const Registry& reg, std::ostream& out);
// `<qualname>\t<cases>` for each selected registered qualname (+ `\tno_cases: <reason>`).
int list(const Options& o, const Registry& reg, std::ostream& out);
// tests --cases <prefix> | --case <qualname> | --list [--cases-root DIR]... [--blobs DIR]... [--strict]
int cli(int argc, char** argv);
// Printed text as the tracer's tee keeps it: complete lines, then a final partial line if any.
std::vector<std::string> stdout_lines(const std::string& text);

}  // namespace cases
