// Port of v22 tests/test_mapping_raw.py (2 tests; 1 ported, 1 not ported: see NOT_PORTED).
#include "check.hh"
#include "mapping.hpp"
#include "pt_fake.hh"

using namespace pt;

// test_raw_path_matches_object_path: not ported (C++ Map::update is the one path, spec section 5).

PT_TEST(mapping_raw__test_object_without_raw_lines_takes_the_object_path)
{
    // C++ has one update path; this still pins that update works on a FakeCt's Tile objects.
    mapping::Map m(9, 9);
    FakeCt ct(9, 9, {4, 4});
    m.update(ct, 1);
    CHECK_EQ(m.last_seen[static_cast<std::size_t>(4 * 9 + 4)], 1);
}
