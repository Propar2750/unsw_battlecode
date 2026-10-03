// Port of pearls.py (state only so far).
#pragma once
#include "intel.hpp"
#include "pyutil.hpp"

namespace pearls {

inline PyDict<int, int> veto;                     // pearls.py:17: tile idx -> last round find_remembered_pearl skips it
inline PyDict<int, int>& claimed = intel::claimed;   // pearls.py:18: the same dict as intel.claimed (always aliased)

}  // namespace pearls
