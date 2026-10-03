// Minimal test macros for the C++ port (no dependencies). TEST registers a function; run.sh runs all.
#pragma once
#include <cstdio>
#include <functional>
#include <sstream>
#include <string>
#include <vector>

namespace check {
struct Test { const char* name; std::function<void()> fn; };
inline std::vector<Test>& registry() { static std::vector<Test> r; return r; }
inline int failures = 0;
struct Reg { Reg(const char* n, std::function<void()> f) { registry().push_back({n, std::move(f)}); } };
}  // namespace check

#define TEST(name) static void name(); static check::Reg reg_##name(#name, name); static void name()
#define CHECK(cond) do { if (!(cond)) { ++check::failures; \
    std::fprintf(stderr, "%s:%d: CHECK(%s) failed\n", __FILE__, __LINE__, #cond); } } while (0)
#define CHECK_EQ(a, b) do { auto _a = (a); auto _b = (b); if (!(_a == _b)) { ++check::failures; \
    std::ostringstream _s; _s << _a << " != " << _b; \
    std::fprintf(stderr, "%s:%d: CHECK_EQ(%s, %s) failed: %s\n", __FILE__, __LINE__, #a, #b, _s.str().c_str()); } } while (0)
