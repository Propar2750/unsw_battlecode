// Hand tests for spec docs/specs/2026-10-05-eat-pearl-45.md (issue #45): every check that simulates our body after
// a move keeps the tail for every pearl the move eats. safety::body_after grows the body once per probable pearl on
// the path (arrival round now - 1 + step).
#include "check.hh"
#include "mapping.hpp"
#include "pt_fake.hh"
#include "pt_trapboard.hh"
#include "safety.hpp"

using namespace pt;

namespace {
using V = std::vector<int>;
}  // namespace

// --- safety::body_after ---

PT_TEST(eat_pearl__body_after_no_pearls_keeps_length)
{
    mapping::Map m = blank();
    const V body = tiles(m, {{1, 5}, {2, 5}, {3, 5}});
    const V path = tiles(m, {{4, 5}, {5, 5}});
    CHECK_EQ(safety::body_after(m, body, path, 1), tiles(m, {{3, 5}, {4, 5}, {5, 5}}));   // the tail moves
}

PT_TEST(eat_pearl__body_after_one_pearl_mid_path_grows_by_one)
{
    mapping::Map m = blank();
    put_pearl(m, 4, 5);
    const V body = tiles(m, {{1, 5}, {2, 5}, {3, 5}});
    const V path = tiles(m, {{4, 5}, {5, 5}, {6, 5}});
    CHECK_EQ(safety::body_after(m, body, path, 1), tiles(m, {{3, 5}, {4, 5}, {5, 5}, {6, 5}}));
}

PT_TEST(eat_pearl__body_after_two_pearls_grow_by_two)
{
    mapping::Map m = blank();
    put_pearl(m, 4, 5);
    put_pearl(m, 6, 5);
    const V body = tiles(m, {{1, 5}, {2, 5}, {3, 5}});
    const V path = tiles(m, {{4, 5}, {5, 5}, {6, 5}});
    CHECK_EQ(safety::body_after(m, body, path, 1), tiles(m, {{2, 5}, {3, 5}, {4, 5}, {5, 5}, {6, 5}}));
}

PT_TEST(eat_pearl__body_after_timer_pearl_counts_only_if_probable_at_arrival)
{
    // step 3 arrives on (6, 5) in round now - 1 + 3 = 7 (last_seen 5, before either spawn round)
    for (const auto& [spawn, grows] : std::vector<std::pair<int, bool>>{{7, true}, {6, true}, {8, false}}) {
        mapping::Map m = blank(12, 12, 5);
        put_spawn(m, 6, 5, spawn);
        const V body = tiles(m, {{1, 5}, {2, 5}, {3, 5}});
        const V path = tiles(m, {{4, 5}, {5, 5}, {6, 5}});
        const V want = grows ? tiles(m, {{3, 5}, {4, 5}, {5, 5}, {6, 5}}) : tiles(m, {{4, 5}, {5, 5}, {6, 5}});
        CHECK_EQ(safety::body_after(m, body, path, 5), want);
    }
}

PT_TEST(eat_pearl__body_after_empty_path_is_the_body)
{
    mapping::Map m = blank();
    put_pearl(m, 3, 5);   // the head's own tile: no step, nothing eaten
    const V body = tiles(m, {{1, 5}, {2, 5}, {3, 5}});
    CHECK_EQ(safety::body_after(m, body, {}, 1), body);
}

PT_TEST(eat_pearl__body_after_empty_body_keeps_one_tile_per_pearl)
{
    // no body: the result is the last (pearls eaten) path tiles
    mapping::Map m = blank();
    put_pearl(m, 5, 5);
    CHECK_EQ(safety::body_after(m, {}, tiles(m, {{4, 5}, {5, 5}, {6, 5}}), 1), tiles(m, {{6, 5}}));
    CHECK_EQ(safety::body_after(m, {}, {}, 1), V{});
}
