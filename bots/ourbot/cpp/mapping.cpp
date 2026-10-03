// Port of mapping.py (tag v22): one dragon's map memory. Module spec: docs/specs/cpp-port/mapping.md.
// Functions are in mapping.py's order; each cites the Python lines it ports.
#include "mapping.hpp"
#include "helper.hpp"
#include <stdexcept>

namespace mapping {

// mapping.py:87-89
int64_t pack_occ(int64_t team, int64_t is_head, int64_t d, int64_t dragon_id)
{
    return 1 | (team << 1) | (is_head << 2) | (d << 3) | (dragon_id << 5);
}

// mapping.py:92-94. >> on a negative val floors (C++20 arithmetic shift), as in Python.
std::tuple<int64_t, int64_t, int64_t, int64_t> unpack_occ(int64_t val)
{
    return {(val >> 1) & 1, (val >> 2) & 1, (val >> 3) & 3, val >> 5};
}

}  // namespace mapping
