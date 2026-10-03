#include "check.hpp"
#include "pyval.hpp"
#include <cmath>
#include <fstream>

static bool throws_parse(const std::string& s)
{
    try { Val::parse(s); } catch (const std::runtime_error&) { return true; }
    return false;
}

TEST(pyval_fixture_round_trip)
{
    std::ifstream in("tools/cppport/fixtures/pyval_samples.txt");
    CHECK(in.good());
    std::string line; int n = 0;
    while (std::getline(in, line)) {
        if (line.empty()) continue;
        CHECK_EQ(Val::parse(line).str(), line);
        ++n;
    }
    CHECK(n >= 30);
}

TEST(pyval_scalars)
{
    CHECK(Val::parse("N").is_none());
    CHECK(Val::parse("T").as_bool()); CHECK(!Val::parse("F").as_bool());
    CHECK_EQ(Val::parse("-7").as_int(), -7);
    CHECK_EQ(Val::parse("18446744073709551615").as_u64(), 18446744073709551615ULL);
    CHECK_EQ(Val::parse("-9223372036854775808").as_int64(), INT64_MIN);
    CHECK(Val::parse("f0.5").as_double() == 0.5);
    CHECK(std::isinf(Val::parse("finf").as_double())); CHECK(std::isnan(Val::parse("fnan").as_double()));
    CHECK_EQ(Val::parse("\"a\\\"b\\\\c\\nd\"").as_str(), std::string("a\"b\\c\nd"));
    CHECK(Val::parse("&QUEEN").kind() == Val::Kind::Ref);
    CHECK_EQ(Val::parse("&QUEEN").ref_name(), std::string("QUEEN"));
}

TEST(pyval_checked_integer_accessors_throw)
{
    auto thr = [](auto f) { try { f(); } catch (const std::runtime_error&) { return true; } return false; };
    CHECK(thr([] { Val::parse("18446744073709551615").as_int64(); }));
    CHECK(thr([] { Val::parse("-1").as_u64(); }));
    CHECK(thr([] { Val::parse("4294967296").as_int(); }));
    CHECK(thr([] { Val::parse("N").as_int(); }));
    CHECK(thr([] { Val::parse("1").as_bool(); }));
}

TEST(pyval_containers)
{
    Val t = Val::parse("(1,)");
    CHECK(t.kind() == Val::Kind::Tuple); CHECK_EQ(t.items().size(), size_t(1));
    CHECK_EQ(Val::parse("()").str(), std::string("()"));
    Val s = Val::parse("s{(0,1),(0,2)}");
    CHECK(s.kind() == Val::Kind::Set); CHECK_EQ(s.items()[1].items()[1].as_int(), 2);
    Val d = Val::parse("{(0,1):\"x\",5:[T]}");
    CHECK_EQ(d.dict_items().size(), size_t(2));
    CHECK_EQ(d.dict_items()[0].first.str(), std::string("(0,1)"));
    CHECK_EQ(d.dict_items()[1].second.items()[0].as_bool(), true);
}

TEST(pyval_objects)
{
    Val o = Val::parse("@Outer{a=@Inner{b=[1,2]},c=N}");
    CHECK_EQ(o.obj_type(), std::string("Outer"));
    CHECK_EQ(o.fields().size(), size_t(2));
    CHECK_EQ(o.fields()[1].first, std::string("c"));
    CHECK_EQ(o.field("a").field("b").items()[1].as_int(), 2);
    CHECK(o.field("c").is_none());
    bool threw = false; try { o.field("zz"); } catch (const std::runtime_error&) { threw = true; }
    CHECK(threw);
}

TEST(pyval_builders_match_parse)
{
    Val v = Val::obj("P", {{"x", Val::integer(-3)}, {"y", Val::integer_u64(18446744073709551615ULL)},
                           {"z", Val::list({Val::none(), Val::boolean(true), Val::str_("q\"")})},
                           {"t", Val::tuple({Val::integer(1)})}, {"r", Val::ref("A")},
                           {"d", Val::dict({{Val::integer(1), Val::set({Val::integer(2)})}})}});
    std::string txt = "@P{x=-3,y=18446744073709551615,z=[N,T,\"q\\\"\"],t=(1,),r=&A,d={1:s{2}}}";
    CHECK_EQ(v.str(), txt);
    CHECK_EQ(Val::parse(txt).str(), txt);
}

TEST(pyval_parse_rejects_malformed)
{
    for (const char* bad : {"", "[1,2", "1,2)", "(1,2", "{1:2", "s{1", "[1]x", "1 2", "N N", "[1,]", "(1,2,)",
                            "{1}", "{1:}", "\"abc", "\"a\\x\"", "@T", "@T{x}", "@T{x=1", "&", "f", "007", "-0",
                            "-", "s", "[,]", "{1:2,}"})
        CHECK(throws_parse(bad));
    try { Val::parse("[1]x"); } catch (const std::runtime_error& e) {
        CHECK(std::string(e.what()).find("offset 3") != std::string::npos);
    }
}
