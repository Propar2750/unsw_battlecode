// The world codec, C++ side (spec §7.1; Task 7a, task-7-addendum.md). Test-only.
// Mirror of tools/cppport/world.py: the same pyval text, byte for byte, for
//   - the world: every hp:: value and the module globals (encode_world / load_world);
//   - argument objects: Map, SelfBody, Policy (encode / decode, encode_policy_arg / decode_policy_arg);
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
#include "pearls.hpp"
#include "policy.hpp"
#include "portalprobe.hpp"
#include "pyval.hpp"
#include "selfbody.hpp"
#include <optional>
#include <string>

namespace world {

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

// A Policy argument: &QUEEN / &NORMAL when it is that object, else inline.
Val encode_policy_arg(const policy::Policy& p);
// &QUEEN / &NORMAL give the singletons; an inline Policy is decoded into `local` and returned from there.
const policy::Policy& decode_policy_arg(const Val& v, std::optional<policy::Policy>& local);

// ---- the world ----
std::string encode_world();
void load_world(const Val& v);

// ---- the controller ----
Val encode_controller(const unswbc::Controller& ct);
unswbc::Controller decode_controller(const Val& v);

}  // namespace world
