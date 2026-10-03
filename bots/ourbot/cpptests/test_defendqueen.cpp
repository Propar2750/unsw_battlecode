// Hand tests for defendqueen.threats: the is_head bit test `not occ[h] & 4` is `not (occ[h] & 4)`, the vision
// box, staleness, de-duplication and the (Chebyshev, Manhattan, tile) order, with both team bits.
#include "check.hpp"
#include "defendqueen.hpp"
#include "mapping.hpp"

using mapping::Map;
using mapping::pack_occ;

TEST(defendqueen_threats_filters_and_orders) {
    for (int team : {0, 1}) {
        Map m(10, 10);
        m.last_seen.assign(static_cast<std::size_t>(m.n), 5);
        const int q = m.idx(5, 3);
        auto put = [&](int x, int y, int is_head, int ls) {
            const int i = m.idx(x, y);
            m.occ[static_cast<std::size_t>(i)] = static_cast<int>(pack_occ(team, is_head, 0, 7));
            m.last_seen[static_cast<std::size_t>(i)] = ls;
            return i;
        };
        const int b = put(7, 3, 1, 5);      // head, Chebyshev 2
        const int a = put(5, 4, 1, 5);      // head, Chebyshev 1
        const int body = put(5, 2, 0, 5);   // a body segment: never a threat
        const int stale = put(4, 3, 1, 4);  // seen earlier: skipped
        const int far = put(1, 1, 1, 5);    // dx = 4 > VISION_RADIUS
        m.enemy_view = {b, a, body, a, stale, far};
        CHECK(defendqueen::threats(m, q, 5) == (std::vector<int>{a, b}));
    }
}
