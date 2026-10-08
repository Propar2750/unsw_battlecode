// Hand tests for intel (Task 17) where the golden cases can't reach: Intel.__init__ (import only) and the
// `pol is policy.QUEEN` identity (Review Focus 4: a _replace copy of QUEEN plays as a normal dragon).
#include "check.hh"
#include "communication.hpp"
#include "helper.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include <set>
#include <tuple>
#include <vector>

namespace {
unswbc::Controller inbox_ct(int id, int hx, int hy, std::vector<std::uint64_t> words)
{
    unswbc::Controller ct(id, unswbc::Team('A'), unswbc::Direction('N'), unswbc::Vision(), 10, std::move(words));
    ct.head.position = unswbc::Position(hx, hy);
    return ct;
}
}  // namespace

// intel.py:109: __init__ is reset(). A fresh Intel equals a used one after reset(), field by field.
TEST(intel_init_equals_reset) {
    intel::Intel used;
    used.merge_msgs = {{1, 2, 3}};
    used.probes = {{1, 2, 3, 0, 1}};
    used.queen = std::make_tuple(4, 5, 6);
    used.reported = {7, 8};
    used.reported_len = {{3, true}, {4, false}};   // spec 2026-10-09-enoptl §8
    used.distress = intel::DistressCall{2, 1, 3, 4};
    used.distress_order = intel::DistressOrder{3, 4, 1};
    used.claims = {9, 11};
    used.last_claims = {10};
    used.reset();
    const intel::Intel fresh;
    CHECK(used.merge_msgs == fresh.merge_msgs);
    CHECK(used.probes == fresh.probes);
    CHECK(used.queen == fresh.queen);
    CHECK(used.reported == fresh.reported);
    CHECK(used.reported_len == fresh.reported_len);
    CHECK(used.distress == fresh.distress);
    CHECK(used.distress_order == fresh.distress_order);
    CHECK(used.claims == fresh.claims);
    CHECK(used.last_claims == fresh.last_claims);
}

// intel.py:176: `pol is policy.QUEEN`. The queen drops a heard QUEEN_POS and never rings; an equal copy of
// QUEEN (a different object) hears it like any normal dragon: queen stored, merge msg, ring in m.reserved.
TEST(intel_update_queen_copy_is_not_the_queen) {
    const int now = 10;
    const std::uint64_t word = communication::encode_queen(3, 4, now);
    const policy::Policy copy = policy::QUEEN._replace({});
    CHECK(copy == policy::QUEEN);

    mapping::Map mq(10, 10);
    mq.reserved = {99};
    auto ctq = inbox_ct(0, 6, 6, {word});
    intel::Intel q;
    q.update(ctq, mq, now, policy::QUEEN);
    CHECK(!q.queen.has_value());
    CHECK(q.merge_msgs.empty());
    CHECK(mq.reserved.empty());

    mapping::Map mc(10, 10);
    auto ctc = inbox_ct(0, 6, 6, {word});
    intel::Intel c;
    c.update(ctc, mc, now, copy);
    CHECK(c.queen.has_value() && *c.queen == std::make_tuple(3, 4, now));
    CHECK(c.merge_msgs.size() == 1 && c.merge_msgs[0] == std::make_tuple(3, 4, communication::MAX_LENGTH));
    CHECK(mc.reserved == c.ring(mc, now));
    CHECK(!mc.reserved.empty());
}
