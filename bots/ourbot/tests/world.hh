// The world codec, C++ side (spec §7.1; Task 7a, task-7-addendum.md). Test-only.
// Mirror of tools/cppport/world.py: the same pyval text, byte for byte, for
//   - the world: every hp:: value and the module globals (encode_world / load_world);
//   - argument objects: Map, SelfBody, Policy, VirtualBody, Search, Route (encode / decode,
//     encode_policy_arg / decode_policy_arg);
//   - the controller, through its public API (encode_controller / decode_controller).
// Decoders are strict: wrong type name, field names or order, container kind (list vs tuple vs
// set), or scalar kind throws std::runtime_error. load_world decodes everything before it assigns
// anything, so a failed load leaves the world unchanged. Sets are written ascending (canonical).
#pragma once
#include "actions.hpp"
#include "communication.hpp"
#include "config.hpp"
#include "enemy_length.hpp"
#include "explorer.hpp"
#include "helper.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "normal_turn.hpp"
#include "pathfinding.hpp"
#include "pearls.hpp"
#include "policy.hpp"
#include "portalprobe.hpp"
#include "pyval.hh"
#include "queen_turn.hpp"
#include "routes.hpp"
#include "safety.hpp"
#include "selfbody.hpp"
#include <optional>
#include <string>
#include <vector>

namespace world {

// The positional arguments of the call being recorded, as far as Map identity goes: args[i] is the i-th
// argument if it is a Map, else nullptr. A Map reference held in state (Search.m, pathfinding._cache_m,
// safety._safety_m / _enemy_m / _friendly_m) is written &arg<i> for the first i with args[i] == it, and N
// otherwise (None, or a Map that is no argument: its cache then fails the `is` check, so N is
// behaviour-equivalent). Decoding gives args[i] for &arg<i> and nullptr for N, and throws if args[i] is
// missing or nullptr, so `_cache_m == &m` in C++ answers what `_cache_m is m` did in Python.
using Args = std::vector<const mapping::Map*>;

// ---- argument and singleton types ----
Val encode(const mapping::Map& m);
void decode(const Val& v, mapping::Map& m);
Val encode(const selfbody::SelfBody& b);
void decode(const Val& v, selfbody::SelfBody& b);
Val encode(const policy::Policy& p);                 // always inline: @Policy{...16 fields}
void decode(const Val& v, policy::Policy& p);
Val encode(const enemy_length::EnemyLengths& e);
void decode(const Val& v, enemy_length::EnemyLengths& e);
Val encode(const communication::MergeTarget& t);
void decode(const Val& v, communication::MergeTarget& t);
Val encode(const intel::Intel& b);
void decode(const Val& v, intel::Intel& b);
Val encode(const portalprobe::Probe& p);
void decode(const Val& v, portalprobe::Probe& p);
Val encode(const pathfinding::VirtualBody& vb);
void decode(const Val& v, pathfinding::VirtualBody& vb);
// Search.m is a Map reference (&arg<i> / N, see Args). Search.body is a reference too: N, or the
// VirtualBody inline. decode puts an inline body into *body_store and points s.body at it; without a
// store it throws (the world never holds one: Python's bfs caches only Searches without a body).
Val encode(const pathfinding::Search& s, const Args& args = {});
void decode(const Val& v, pathfinding::Search& s, const Args& args = {},
            std::optional<pathfinding::VirtualBody>* body_store = nullptr);
Val encode(const routes::Route& r);
void decode(const Val& v, routes::Route& r);

// Python's repr(float): shortest round-trip digits, exponent form when decpt <= -4 or > 16 ('1e-05',
// '1e+16'), '.0' on integral values, 'inf' / '-inf' / 'nan', '-0.0'.
std::string py_float_repr(double x);

// A Policy argument: &QUEEN / &NORMAL when it is that object, else inline.
Val encode_policy_arg(const policy::Policy& p);
// &QUEEN / &NORMAL give the singletons; an inline Policy is decoded into `local` and returned from there.
const policy::Policy& decode_policy_arg(const Val& v, std::optional<policy::Policy>& local);

// ---- the world ----
std::string encode_world(const Args& args = {});
void load_world(const Val& v, const Args& args = {});

// ---- fields only v22 has ----
// The recorded worlds hold fields the bot dropped in issue #9 (the first turn runs the normal planner):
// hp FIRST_TURN_ROWS, normal_turn._first / _rest and queen_turn._first / _rest. load_world reads them into
// v22_only and encode_world writes them back from it, so recorded worlds still decode and round-trip byte
// for byte; no bot code reads or writes them. The case runner doesn't compare them in an AFTER world (it
// takes AFTER's own, see cases.cp): Python's first-turn bookkeeping changed them, the bot no longer can.
struct V22Only {
    int first_turn_rows = 5;
    bool nt_first = true, nt_rest = false;   // normal_turn._first / _rest
    bool qt_first = true, qt_rest = false;   // queen_turn._first / _rest
};
inline V22Only v22_only;
// The v22-only fields of an encoded world, looked up by name (std::runtime_error if one is missing).
V22Only v22_only_of(const Val& world);

// ---- the controller ----
Val encode_controller(const unswbc::Controller& ct);
unswbc::Controller decode_controller(const Val& v);

}  // namespace world
