// SMOKE ADAPTER, test-only (Task 12): an inline port of mapping.pack_occ (mapping.py:87-89), the first
// end-to-end check of the golden-case runner on the real recorded cases. Task 13 owns the real
// mapping.pack_occ port and its adapter (adapters_mapping.cpp) and deletes this file.
#include "cases.hpp"
#include <cstdint>

REGISTER("mapping.pack_occ", [](cases::CaseCtx& c) -> Val {
    // Python ints don't overflow: compute in int64 (dragon ids are small; the result fits)
    const int64_t team = c.int_arg(0), is_head = c.int_arg(1), d = c.int_arg(2), dragon_id = c.int_arg(3);
    return Val::integer(1 | (team << 1) | (is_head << 2) | (d << 3) | (dragon_id << 5));
});
