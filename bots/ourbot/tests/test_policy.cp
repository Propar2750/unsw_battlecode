// Hand tests for the policy functions with no golden cases (Policy.__hash__, Policy.__repr__), plus identity.
// Expected repr text produced by CPython (v22's bots/ourbot/policy.py, repr(policy.NORMAL) etc.).
#include "check.hh"
#include "policy.hpp"

TEST(policy_repr_matches_python) {
    CHECK_EQ(policy::NORMAL.repr(),
             std::string("Policy(name='NORMAL', may_split=True, may_trade=True, room_tiles=50, unseen_counts_as_room=True, "
                         "allow_unknown_no_path=True, fog_room_tiles=0, cross_unknown_portals=True, fear_all_enemy_heads=False, "
                         "unsure_enemy_extra=0, avoid_reported_enemies=False, sprint_radius=3, cross_portals=True, "
                         "avoid_portal_tiles=False, avoid_boxing_allies=True, explore_ally_penalty=3)"));
    CHECK_EQ(policy::QUEEN.repr(),
             std::string("Policy(name='QUEEN', may_split=True, may_trade=False, room_tiles=75, unseen_counts_as_room=False, "
                         "allow_unknown_no_path=False, fog_room_tiles=25, cross_unknown_portals=False, fear_all_enemy_heads=True, "
                         "unsure_enemy_extra=4, avoid_reported_enemies=True, sprint_radius=1, cross_portals=False, "
                         "avoid_portal_tiles=True, avoid_boxing_allies=False, explore_ally_penalty=0)"));
    // a quote in the name switches Python's repr to double quotes; negative ints print with their sign
    policy::Policy p = policy::NORMAL._replace({{"name", std::string("it's")}, {"room_tiles", -3}});
    CHECK_EQ(p.repr(),
             std::string("Policy(name=\"it's\", may_split=True, may_trade=True, room_tiles=-3, unseen_counts_as_room=True, "
                         "allow_unknown_no_path=True, fog_room_tiles=0, cross_unknown_portals=True, fear_all_enemy_heads=False, "
                         "unsure_enemy_extra=0, avoid_reported_enemies=False, sprint_radius=3, cross_portals=True, "
                         "avoid_portal_tiles=False, avoid_boxing_allies=True, explore_ally_penalty=3)"));
}

TEST(policy_equal_policies_hash_equal) {
    policy::Policy copy = policy::NORMAL._replace({});
    CHECK(copy == policy::NORMAL);
    CHECK_EQ(copy.hash(), policy::NORMAL.hash());
    policy::Policy other = policy::NORMAL._replace({{"room_tiles", 9}});
    CHECK(!(other == policy::NORMAL));
    CHECK(!(policy::QUEEN == policy::NORMAL));
    CHECK_EQ(policy::init(policy::QUEEN._values()).hash(), policy::QUEEN.hash());
}

TEST(policy_replace_is_a_new_object_and_identity_is_by_address) {
    policy::Policy copy = policy::QUEEN._replace({});
    CHECK(copy == policy::QUEEN);
    CHECK(&copy != &policy::QUEEN);                 // pol is policy.QUEEN is false for a copy
    CHECK(&policy::for_id(0) == &policy::QUEEN);
    CHECK(&policy::for_id(1) == &policy::QUEEN);
    CHECK(&policy::for_id(2) == &policy::NORMAL);
}

TEST(policy_replace_unknown_field_and_init_count_throw) {
    bool threw = false;
    try { policy::NORMAL._replace({{"no_such_field", 1}}); } catch (const std::invalid_argument&) { threw = true; }
    CHECK(threw);
    threw = false;
    try { policy::init({std::string("X"), true}); } catch (const std::invalid_argument&) { threw = true; }
    CHECK(threw);
}
