// World codec tests (Task 7a; spec §7.1, task-7-addendum.md). The fixtures come from
// tools/cppport/test_world.py (run the Python test first): one Python turn's world, its
// controller, Map and SelfBody, the defaults, and NORMAL / QUEEN inline.
#include "check.hh"
#include "world.hh"
#include <fstream>
#include <stdexcept>

namespace {
std::string fixture(const std::string& name, int line_no = 0)
{
    std::ifstream in("bots/ourbot/tests/fixtures/world/" + name);
    if (!in) throw std::runtime_error("missing bots/ourbot/tests/fixtures/world/" + name + ": run tools/cppport/test_world.py (pytest) to regenerate");
    std::string line;
    for (int i = 0; i <= line_no; ++i)
        if (!std::getline(in, line)) throw std::runtime_error("short fixture " + name);
    return line;
}
// text with the one occurrence of `from` replaced by `to` (throws unless exactly one)
std::string replace1(const std::string& text, const std::string& from, const std::string& to)
{
    auto at = text.find(from);
    if (at == std::string::npos || text.find(from, at + 1) != std::string::npos)
        throw std::runtime_error("replace1: not exactly one '" + from + "'");
    return text.substr(0, at) + to + text.substr(at + from.size());
}
// puts the world back as it was (tests share the globals)
struct WorldGuard {
    std::string saved = world::encode_world();
    ~WorldGuard() { world::load_world(Val::parse(saved)); }
};
bool load_throws(const std::string& text)
{
    try { world::load_world(Val::parse(text)); } catch (const std::runtime_error&) { return true; }
    return false;
}
}  // namespace

TEST(world_initial_state_matches_python_defaults)
{
    // hp defaults, config::DEBUG false, and every singleton's import-time value
    CHECK_EQ(world::encode_world(), fixture("world_default.txt"));
}

TEST(world1_load_then_encode_is_byte_equal)
{
    WorldGuard g;
    std::string w1 = fixture("world1.txt");
    world::load_world(Val::parse(w1));
    CHECK_EQ(world::encode_world(), w1);
}

TEST(world1_fields_are_wired)
{
    WorldGuard g;
    std::string w1 = fixture("world1.txt");
    world::load_world(Val::parse(w1));
    CHECK(config::DEBUG);
    CHECK(actions::_sent.has_value() && actions::_sent->kind == "split" && actions::_sent->k == 2);
    CHECK((communication::merge_target.best == std::tuple<int, int, int, int>(1, 7, 1023, 10)));
    CHECK((enemy_length::enemies.table.get(7) == std::tuple<int, bool, int>(10, false, 2)));
    CHECK((intel::board.queen == std::tuple<int, int, int>(1, 7, 10)));
    CHECK_EQ(intel::claimed.get(29), 11);
    CHECK_EQ(&pearls::claimed, &intel::claimed);
    CHECK_EQ(pearls::veto.get(3), 30);
    CHECK((portalprobe::probe.wall_dirs == std::set<int>{3}));
    CHECK_EQ(std::get<std::string>(portalprobe::probe.log.at(0).at(0)), std::string("PORTAL peer"));
    CHECK_EQ(std::get<int>(explorer::ally_log.at(0).at(1)), 10);
    // one hp and one singleton field changed: the re-encode differs exactly there
    hp::PEARL_RADIUS = 6;
    intel::board.claim = 40;
    std::string want = replace1(replace1(w1, "{\"PEARL_RADIUS\":5,", "{\"PEARL_RADIUS\":6,"),
                                "doomed=F,claim=-1,", "doomed=F,claim=40,");
    CHECK_EQ(world::encode_world(), want);
}

TEST(world_pearls_claimed_inline_breaks_aliasing)
{
    WorldGuard g;
    std::string w1 = fixture("world1.txt");
    std::string before = world::encode_world();
    CHECK(load_throws(replace1(w1, "claimed=&intel.claimed", "claimed={29:11}")));
    CHECK_EQ(world::encode_world(), before);         // a failed load changes nothing
}

TEST(world_rejects_unknown_or_reordered_fields)
{
    WorldGuard g;
    std::string w1 = fixture("world1.txt");
    CHECK(load_throws(replace1(w1, "doomed=F", "doomedx=F")));
    CHECK(load_throws(replace1(w1, "\"PEARL_RADIUS\":5,", "\"PEARL_RADIUSX\":5,")));
    CHECK(load_throws(replace1(w1, "\"IDLE_SPLIT\":T", "\"IDLE_SPLIT\":1")));      // bool hp given an int
    CHECK(load_throws(replace1(w1, "wall_dirs=s{3}", "wall_dirs=[3]")));           // a set must stay a set
    CHECK(load_throws(replace1(w1, "sent=(),", "sent=[],")));                      // a tuple must stay a tuple
    CHECK(load_throws(replace1(w1, "_sent=(\"split\",2)", "_sent=(\"jump\",2)")));
    CHECK(load_throws(w1.substr(0, w1.size() - 1) + ",extra=1}"));
}

TEST(map1_round_trip_and_mutation)
{
    std::string text = fixture("map1.txt");
    mapping::Map m;
    world::decode(Val::parse(text), m);
    CHECK_EQ(world::encode(m).str(), text);
    CHECK_EQ(m.w, 12); CHECK_EQ(m.h, 14);
    CHECK_EQ(m._portals.get(9).size(), static_cast<std::size_t>(2));
    m.my_length = 9;
    CHECK_EQ(world::encode(m).str(), replace1(text, ",my_length=4,", ",my_length=9,"));
}

// A recorded lazy map (v22 before issue #9) can't be loaded: C++ keeps no lazy rows.
TEST(map_lazy_is_rejected)
{
    const std::string text = fixture("map1.txt");
    for (const std::string& lazy : {replace1(text, ",complete=T,", ",complete=F,"), replace1(text, ",_todo=0}", ",_todo=5}"),
                                    replace1(text, "_built=[1,1,1,1,1,1,1,1,1,1,1,1,1,1]", "_built=[1,1,1,1,1,1,1,1,1,0,0,0,0,0]")}) {
        mapping::Map m;
        bool threw = false;
        try { world::decode(Val::parse(lazy), m); } catch (const std::exception&) { threw = true; }
        CHECK(threw);
    }
}

TEST(map_default_is_python_map_0x0)
{
    // Python: encode_value(Map(0, 0))
    CHECK_EQ(world::encode(mapping::Map{}).str(),
             "@Map{w=0,h=0,n=0,edge=[],portal_id=[],nbr=[],spawns=[],last_seen=[],pearl=[],next_spawn=[],occ=[],"
             "pearl_tiles=s{},enemy_view=[],ally_heads=[],reserved=s{},my_id=-1,my_team=-1,self_seq=[],head_seq=0,"
             "my_length=0,self_view={},complete=T,_portals={},_built=[],_todo=0}");
}

TEST(body1_round_trip)
{
    std::string text = fixture("body1.txt");
    selfbody::SelfBody b;
    world::decode(Val::parse(text), b);
    CHECK_EQ(world::encode(b).str(), text);
    CHECK(b.predicted.has_value());
    CHECK(b.last_action.has_value() && b.last_action->kind == "move" && b.last_action->dirs.size() == 2);
    // None and [] stay different
    b.predicted.reset();
    CHECK_EQ(world::encode(b).str().find("predicted=N,") != std::string::npos, true);
    b.predicted = std::vector<int>{};
    CHECK_EQ(world::encode(b).str().find("predicted=[],") != std::string::npos, true);
    CHECK_EQ(world::encode(selfbody::SelfBody{}).str(),
             "@SelfBody{tiles=[],length=0,head_seq=0,predicted=N,predicted_seq=0,last_action=N,eaten=[],_added=0,_dropped=[]}");
}

TEST(policy_singletons_match_python)
{
    CHECK_EQ(world::encode(policy::NORMAL).str(), fixture("policy1.txt", 0));
    CHECK_EQ(world::encode(policy::QUEEN).str(), fixture("policy1.txt", 1));
}

TEST(policy_arg_identity)
{
    std::optional<policy::Policy> local;
    CHECK_EQ(&world::decode_policy_arg(Val::parse("&QUEEN"), local), &policy::QUEEN);
    CHECK_EQ(&world::decode_policy_arg(Val::parse("&NORMAL"), local), &policy::NORMAL);
    CHECK(!local.has_value());
    CHECK_EQ(world::encode_policy_arg(policy::QUEEN).str(), std::string("&QUEEN"));
    CHECK_EQ(world::encode_policy_arg(policy::NORMAL).str(), std::string("&NORMAL"));
    // an inline Policy (a _replace copy) is a different object, even with QUEEN's values
    std::string q = fixture("policy1.txt", 1);
    const policy::Policy& p = world::decode_policy_arg(Val::parse(q), local);
    CHECK(local.has_value());
    CHECK_EQ(&p, &*local);
    CHECK(&p != &policy::QUEEN);
    CHECK_EQ(world::encode_policy_arg(p).str(), q);
    bool threw = false;
    try { world::decode_policy_arg(Val::parse("&KING"), local); } catch (const std::runtime_error&) { threw = true; }
    CHECK(threw);
}

TEST(ct1_round_trip_builds_a_real_controller)
{
    std::string text = fixture("ct1.txt");
    unswbc::Controller ct = world::decode_controller(Val::parse(text));
    CHECK_EQ(world::encode_controller(ct).str(), text);
    CHECK_EQ(ct.get_id(), 5);
    CHECK(ct.get_team() == unswbc::Team('A'));
    CHECK_EQ(ct.get_length(), 4);
    CHECK_EQ(ct.get_unit_count(), 4);
    CHECK_EQ(ct.unit_limit, 10);
    CHECK(ct.get_position() == unswbc::Position(4, 4));
    CHECK_EQ(ct.get_tiles().size(), static_cast<std::size_t>(49));
    CHECK_EQ(ct.get_sonar_messages().size(), static_cast<std::size_t>(4));
    CHECK_EQ(ct.get_sonar_echoes().ally_head, 2);
    const unswbc::Tile* head = ct.get_tile(unswbc::Position(4, 4));
    CHECK(head != nullptr && head->get_edge(unswbc::Direction('W')).get_portal_id() == 9);
    CHECK(head != nullptr && head->get_dragon() != nullptr && head->get_dragon()->is_head());
    const unswbc::Tile* kelp = ct.get_tile(unswbc::Position(5, 4));
    CHECK(kelp != nullptr && kelp->get_edge(unswbc::Direction('E')).get_edge_type() == unswbc::EdgeType::KELP);
    CHECK(ct.can_split(2));                          // length 4, 4 of 10 units
    CHECK(!ct.can_split(3));
}

TEST(ct_without_unit_limit_is_rejected)
{
    std::string text = replace1(fixture("ct1.txt"), ",unit_limit=10}", ",unit_limit=N}");
    bool threw = false;
    try { world::decode_controller(Val::parse(text)); } catch (const std::runtime_error&) { threw = true; }
    CHECK(threw);
}

// ---- 7b: planning state (fixtures from test_world.py::test_world2_fixture) ----

namespace {
// world2 holds &arg0 (the Map of map2.txt, argument 0 of the recorded call): decode the Map, then load
// with it as argument 0. Returns the world2 text.
std::string load_world2(mapping::Map& map)
{
    world::decode(Val::parse(fixture("map2.txt")), map);
    std::string w2 = fixture("world2.txt");
    world::load_world(Val::parse(w2), {&map});
    return w2;
}
// text with every occurrence of `from` replaced by `to`
std::string replace_all(std::string text, const std::string& from, const std::string& to)
{
    for (std::size_t at = text.find(from); at != std::string::npos; at = text.find(from, at + to.size()))
        text.replace(at, from.size(), to);
    return text;
}
}  // namespace

TEST(world2_load_then_encode_is_byte_equal)
{
    WorldGuard g;
    mapping::Map map;
    std::string w2 = load_world2(map);
    CHECK_EQ(world::encode_world({&map}), w2);
}

TEST(world2_map_references_resolve_to_the_argument)
{
    WorldGuard g;
    mapping::Map map;
    std::string w2 = load_world2(map);
    CHECK(w2.find("&arg0") != std::string::npos);
    CHECK_EQ(pathfinding::_cache_m, &map);
    for (const auto& kv : pathfinding::_cache) CHECK_EQ(kv.second->m, &map);
    CHECK_EQ(safety::_safety_m, &map);
    CHECK_EQ(safety::_enemy_m, &map);
    CHECK_EQ(safety::_friendly_m, &map);
    // the same world seen from a call whose arguments don't include this Map: every reference is N
    CHECK_EQ(world::encode_world(), replace_all(w2, "&arg0", "N"));
    mapping::Map other;
    CHECK_EQ(world::encode_world({&other}), replace_all(w2, "&arg0", "N"));
    // the position counts, and the first match wins
    CHECK_EQ(world::encode_world({nullptr, &map, &map}), replace_all(w2, "&arg0", "&arg1"));
    // N decodes to nullptr
    world::load_world(Val::parse(replace_all(w2, "&arg0", "N")), {&map});
    CHECK(pathfinding::_cache_m == nullptr && safety::_safety_m == nullptr);
}

TEST(world2_map_references_must_resolve)
{
    WorldGuard g;
    mapping::Map map;
    std::string w2 = load_world2(map);
    const std::string before = world::encode_world({&map});
    auto throws = [](const std::string& text, const world::Args& args) {
        try { world::load_world(Val::parse(text), args); } catch (const std::runtime_error&) { return true; }
        return false;
    };
    CHECK(throws(w2, {}));                                           // no argument 0
    CHECK(throws(w2, {nullptr}));                                    // argument 0 is not a Map
    CHECK(throws(replace_all(w2, "&arg0", "&arg1"), {&map}));        // out of range
    CHECK(throws(replace_all(w2, "&arg0", "&arg00"), {&map}));       // not Python's form
    CHECK(throws(replace_all(w2, "&arg0", "&map0"), {&map}));
    CHECK_EQ(world::encode_world({&map}), before);                   // a failed load changes nothing
}

TEST(world2_planning_fields_are_wired)
{
    WorldGuard g;
    mapping::Map map;
    std::string w2 = load_world2(map);
    CHECK(pathfinding::_cache.size() >= 2);
    CHECK(pathfinding::_cache_now == std::optional<int>(10));
    bool queued = false, done = false;
    for (const auto& kv : pathfinding::_cache) {
        const pathfinding::Search& s = *kv.second;
        CHECK(s.body == nullptr);
        CHECK_EQ(s.order.size(), s.dist.size());
        CHECK_EQ(s.dist.get(s.start), 0);
        (s.queue.empty() ? done : queued) = true;
    }
    CHECK(queued && done);
    CHECK(routes::checks > 0);
    CHECK(!routes::no_pearl);
    // one global and one Search field changed: the re-encode differs exactly there
    const int old_found = pathfinding::_cache.begin()->second->found;
    routes::escape_fails = 5;
    pathfinding::_cache.begin()->second->found = 77;
    const std::string checks = ",routes=@routes{checks=" + std::to_string(routes::checks);
    std::string want = replace1(w2, checks + ",escape_fails=0,", checks + ",escape_fails=5,");
    const std::size_t at = want.find(",found=" + std::to_string(old_found) + ",",
                                     want.find(",pathfinding=@pathfinding{_cache={"));     // the first cached Search
    want.replace(at, std::string(",found=" + std::to_string(old_found) + ",").size(), ",found=77,");
    CHECK_EQ(world::encode_world({&map}), want);
}

TEST(world_cached_search_with_a_body_is_rejected)
{
    WorldGuard g;
    mapping::Map map;
    load_world2(map);
    pathfinding::VirtualBody vb;
    world::decode(Val::parse(fixture("vb1.txt")), vb);
    pathfinding::_cache.begin()->second->body = &vb;
    std::string bad = world::encode_world({&map});      // Python's bfs never caches a Search with a body
    CHECK(bad.find(",body=@VirtualBody{") != std::string::npos);
    pathfinding::_cache.begin()->second->body = nullptr;
    bool threw = false;
    try { world::load_world(Val::parse(bad), {&map}); } catch (const std::runtime_error&) { threw = true; }
    CHECK(threw);
}

TEST(vb1_and_search1_round_trip)
{
    std::string vtext = fixture("vb1.txt");
    pathfinding::VirtualBody vb;
    world::decode(Val::parse(vtext), vb);
    CHECK_EQ(world::encode(vb).str(), vtext);
    CHECK_EQ(vb.length, 5);
    CHECK_EQ(vb.known_prefix, 4);
    CHECK_EQ(vb.seg.get(30), 1);                          // the head-side index of a repeated tile
    std::string stext = fixture("search1.txt");
    pathfinding::Search s;
    std::optional<pathfinding::VirtualBody> store;
    world::decode(Val::parse(stext), s, {}, &store);
    CHECK(store.has_value() && s.body == &*store);
    CHECK(s.known_only);
    CHECK_EQ(world::encode(s).str(), stext);
    bool threw = false;                                   // a body needs somewhere to live
    try { pathfinding::Search t; world::decode(Val::parse(stext), t); } catch (const std::runtime_error&) { threw = true; }
    CHECK(threw);
}

TEST(route1_round_trip)
{
    std::string text = fixture("route1.txt");
    routes::Route r;
    world::decode(Val::parse(text), r);
    CHECK_EQ(world::encode(r).str(), text);
    CHECK(r.score > 0.0);
    CHECK_EQ(r.first_dir, r.path.at(0));
    CHECK(!r.targets.empty());
}

TEST(float_repr_matches_python)
{
    const Val v = Val::parse(fixture("floats.txt"));
    CHECK(v.items().size() > 400);
    for (const Val& x : v.items()) CHECK_EQ("f" + world::py_float_repr(x.as_double()), x.str());
}

TEST(world2_safety_and_planner_fields_are_wired)
{
    WorldGuard g;
    mapping::Map map;
    std::string w2 = load_world2(map);
    // one PyDict, both key shapes interleaved in insertion order; the value shape follows the tag
    std::vector<bool> tags;
    for (const auto& kv : safety::_safety_cache) {
        tags.push_back(kv.first.escape);
        CHECK_EQ(std::holds_alternative<bool>(kv.second), kv.first.escape);
        if (!kv.first.escape) CHECK(!kv.first.unseen_counts_as_room);
    }
    CHECK(tags.size() >= 3 && !tags[0] && tags[1] && !tags[2]);
    CHECK(safety::_safety_now == std::optional<int>(10));
    bool ignored = false;
    for (const auto& kv : safety::_enemy_cache) {
        CHECK_EQ(kv.first.name, std::string("NORMAL"));
        ignored = ignored || !kv.first.ignore.empty();
    }
    CHECK(ignored);
    CHECK(safety::_friendly_cache.size() > 0);
    CHECK(!safety::_friendly_heads.empty());
    CHECK_EQ(std::get<std::string>(safety::friendly_log.at(0).at(0)), std::string("FRIENDLY"));
    CHECK(!world::v22_only.nt_first && !world::v22_only.nt_rest);   // v22-only fields (world.hh)
    CHECK_EQ(normal_turn::pocket_left, 3);
    CHECK_EQ(normal_turn::unit_limit, 10);
    CHECK(!world::v22_only.qt_first);
    {
        const world::V22Only o = world::v22_only_of(Val::parse(w2));   // the same, looked up by name
        CHECK(!o.nt_first && !o.nt_rest && !o.qt_first && !o.qt_rest);
        CHECK_EQ(o.first_turn_rows, 5);
    }
    // a key lookup by value finds the entry the text holds
    safety::FriendlyKey fk = safety::_friendly_cache.begin()->first;
    CHECK(safety::_friendly_cache.contains(fk));
    fk.body.push_back(-7);
    CHECK(!safety::_friendly_cache.contains(fk));
    // two planner globals changed: the re-encode differs exactly there
    normal_turn::pocket_left = 4;
    world::v22_only.qt_rest = true;
    std::string want = replace1(w2, ",pocket_left=3,unit_limit=10},", ",pocket_left=4,unit_limit=10},");
    want = replace1(want, "queen_turn=@queen_turn{_first=F,_rest=F}}", "queen_turn=@queen_turn{_first=F,_rest=T}}");
    CHECK_EQ(world::encode_world({&map}), want);
}

TEST(world_safety_value_shape_must_match_its_key)
{
    WorldGuard g;
    mapping::Map map;
    load_world2(map);
    safety::SafetyKey k;
    k.escape = true;
    k.body = {1, 2, 3, 4};
    k.room_tiles = 50;
    safety::_safety_cache.set(k, safety::SafetyVal(std::tuple<int, int>(0, 9)));   // an escape key holds a bool
    std::string bad = world::encode_world();             // no args: every Map reference N
    CHECK(bad.find("(\"escape\",(1,2,3,4),50,F,F):(0,9)") != std::string::npos);
    CHECK(load_throws(bad));
    safety::_safety_cache.erase(k);
    k.escape = false;
    k.cross_portals = true;
    safety::_safety_cache.set(k, safety::SafetyVal(true));                         // a room key holds (code, count)
    bad = world::encode_world();
    CHECK(bad.find("((1,2,3,4),50,T):T") != std::string::npos);
    CHECK(load_throws(bad));
}
