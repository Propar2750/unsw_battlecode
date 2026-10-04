// Port of v22 tests/test_mapping_pearls.py (3 tests; 3 ported, 0 not ported: see NOT_PORTED).
#include "check.hh"
#include "mapping.hpp"
#include "pt_fake.hh"

using namespace pt;

PT_TEST(mapping_pearls__test_seen_pearl_is_in_the_set)
{
    FakeCt ct(20, 20, {5, 5});
    ct.pearl_time = -1;
    ct.pearls = {{6, 4}};
    mapping::Map m(20, 20);
    m.update(ct, 1);
    CHECK((m.pearl_tiles == std::set<int>{m.idx(6, 4)}));          // no spawn tiles in view, one pearl
}

PT_TEST(mapping_pearls__test_spawn_tile_stays_while_out_of_view)
{
    FakeCt ct(20, 20, {5, 5});
    ct.pearl_time = 5;
    mapping::Map m(20, 20);
    m.update(ct, 1);
    CHECK(m.pearl_tiles.count(m.idx(2, 2)) == 1);                 // every visible tile spawns
    CHECK_EQ(m.pearl_tiles.size(), 49u);
    ct.head_xy = {15, 15};                                        // (2, 2) now well out of view
    ct.pearl_time = -1;
    m.update(ct, 2);
    CHECK(m.pearl_tiles.count(m.idx(2, 2)) == 1);
    CHECK(m.pearl_tiles.count(m.idx(15, 15)) == 0);               // seen, never spawns, no pearl
}

PT_TEST(mapping_pearls__test_dropped_pearl_leaves_once_seen_gone)
{
    FakeCt ct(20, 20, {5, 5});
    ct.pearl_time = -1;
    ct.pearls = {{7, 5}};                                         // e.g. a dragon died here
    mapping::Map m(20, 20);
    m.update(ct, 1);
    CHECK(m.pearl_tiles.count(m.idx(7, 5)) == 1);
    ct.pearls = {};
    m.update(ct, 2);
    CHECK(m.pearl_tiles.count(m.idx(7, 5)) == 0);
    CHECK(m.pearl_tiles.empty());
}
