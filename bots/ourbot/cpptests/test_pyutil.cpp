#include "check.hpp"
#include "pyutil.hpp"
#include <fstream>
#include <tuple>
#include <algorithm>

TEST(py_mod_floors_toward_negative_infinity) {
    CHECK_EQ(py_mod(-1, 7), 6); CHECK_EQ(py_mod(-7, 7), 0); CHECK_EQ(py_mod(-8, 7), 6); CHECK_EQ(py_mod(5, 7), 5);
    CHECK_EQ(py_mod(-3, 4), 1);
}
TEST(py_floordiv_floors_toward_negative_infinity) {
    CHECK_EQ(py_floordiv(-1, 4), -1); CHECK_EQ(py_floordiv(-4, 4), -1); CHECK_EQ(py_floordiv(-5, 4), -2);
    CHECK_EQ(py_floordiv(7, 4), 1);
}
TEST(py_at_wraps_negative_and_throws_out_of_range) {
    std::vector<int> v{10, 20, 30};
    CHECK_EQ(py_at(v, -1), 30); CHECK_EQ(py_at(v, 0), 10);
    bool threw = false; try { py_at(v, 3); } catch (const std::out_of_range&) { threw = true; } CHECK(threw);
    threw = false; try { py_at(v, -4); } catch (const std::out_of_range&) { threw = true; } CHECK(threw);
}
TEST(py_min_by_returns_first_of_equals) {
    std::vector<std::pair<int,int>> v{{1, 5}, {2, 3}, {3, 3}};
    auto it = py_min_by(v.begin(), v.end(), [](auto& p) { return p.second; });
    CHECK_EQ(it->first, 2);
    auto jt = py_max_by(v.begin(), v.end(), [](auto& p) { return p.second; });
    CHECK_EQ(jt->first, 1);
}
TEST(reverse_sort_keeps_tie_order) {
    // Python: sorted([(1,'a'),(2,'b'),(1,'c')], key=lambda t: t[0], reverse=True) == [(2,'b'),(1,'a'),(1,'c')]
    std::vector<std::pair<int,char>> v{{1,'a'},{2,'b'},{1,'c'}};
    std::stable_sort(v.begin(), v.end(), [](auto& x, auto& y) { return x.first > y.first; });
    CHECK_EQ(v[0].second, 'b'); CHECK_EQ(v[1].second, 'a'); CHECK_EQ(v[2].second, 'c');
}
TEST(pydict_iterates_in_insertion_order_and_keeps_slot_on_overwrite) {
    PyDict<int,int> d; d.set(5, 1); d.set(2, 2); d.set(5, 3); d.set(9, 4);
    std::vector<int> keys; for (auto& [k, v] : d) keys.push_back(k);
    CHECK((keys == std::vector<int>{5, 2, 9}));
    CHECK_EQ(d.get(5), 3);
    d.erase(2); d.set(2, 7);   // Python: re-inserted key goes to the end
    keys.clear(); for (auto& [k, v] : d) keys.push_back(k);
    CHECK((keys == std::vector<int>{5, 9, 2}));
}
TEST(pydict_const_iteration_skips_erased) {
    PyDict<int,int> d; d.set(4, 1); d.set(8, 2); d.set(6, 3); d.erase(8);
    const PyDict<int,int>& c = d;
    std::vector<int> keys; for (const auto& [k, v] : c) keys.push_back(k * 10 + v);
    CHECK((keys == std::vector<int>{41, 63}));
    CHECK(c.begin() != c.end());
    const PyDict<int,int> empty;
    CHECK(empty.begin() == empty.end());
}
TEST(pylogline_holds_ints_and_strings) {
    PyLogLine line{std::string("PORTAL"), 10, 3};
    CHECK_EQ(std::get<std::string>(line[0]), std::string("PORTAL"));
    CHECK_EQ(std::get<int>(line[2]), 3);
}
// Exact line count of gen_setorder.py: 16 masks * (sum of widths 1..64 = 2080) * (sum of heights 1+2+3+8+64 = 78).
constexpr long SETORDER_LINES = 16L * 2080 * 78;   // 2,595,840
TEST(pysmallintset_matches_cpython_on_every_neighbour_quadruple) {
    // lab/cppport/setorder.txt: "<v0> <v1> <v2> <v3> | <expected order...>", from tools/cppport/gen_setorder.py
    std::ifstream f("lab/cppport/setorder.txt");
    if (!f.good()) {
        ++check::failures;
        std::fprintf(stderr, "missing lab/cppport/setorder.txt: run cpptests/build.sh (it generates it) or tools/cppport/gen_setorder.py\n");
        return;
    }
    int a, b, c, d; std::string bar; long lines = 0;
    while (f >> a >> b >> c >> d >> bar) {
        std::string rest; std::getline(f, rest); std::istringstream rs(rest);
        std::vector<int> want; for (int x; rs >> x;) want.push_back(x);
        PySmallIntSet s; s.add(a); s.add(b); s.add(c); s.add(d);
        CHECK((s.difference({-1, -2}).values() == want));
        ++lines;
    }
    CHECK_EQ(lines, SETORDER_LINES);
}
