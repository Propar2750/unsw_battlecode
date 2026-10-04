# C++ Port Implementation Plan

> "switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++" (user, 2026-10-03, verbatim)
>
> "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)" (user, 2026-10-03, verbatim)

2026-10-04: the golden-case harness was deleted; tests are bots/ourbot/tests/pt_*.cp + test_*.cp. The plan is history: its golden-case, replay and `--cases` steps can no longer be run from HEAD.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a C++ bot in `bots/ourbot/cpp/` whose stdout matches Python tag `v22` byte for byte, every turn, built one function at a time and gated by golden cases, open-loop replay and lockstep games.

**Architecture:** First build the infrastructure (Tasks 1-12):
- Python-semantics helpers (`pyutil.hpp`, `pyfmt.hpp`);
- the C++ state types for every module;
- a shared state encoding (pyval);
- a Python tracer that records golden function cases from pytest and from games;
- a C++ case runner;
- game recorders and comparers.

Then port module by module, leaves first (Tasks 13-27). Each function passes 100% of its golden cases and a line-by-line review before the next one starts. Finally the whole-bot gates (Task 28) and the cutover (Task 29).

**Tech Stack:**
- C++20: g++ 11.4 for native runs and tests, clang 20 wasm32 for the judge and `--sandbox`.
- Python 3.13 (`.venv`, `PYTHONPATH` unset), pytest.
- The unswbc engine.

**Spec:** `bots/ourbot/docs/specs/2026-10-03-cpp-port.md`. Read it first. Section numbers below (§N) refer to it.

## Global Constraints

- Branch `feat/cpp-port`. One merge, at the cutover (Task 29), and only after the user approves. Atomic commits; message style `cpp port: <module>.<function> (spec §N)`, ending with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **No logic changes.** Port the Python exactly as written, oddities included (§1). If a reviewer or implementer finds a Python bug, they write it in `docs/specs/cpp-port/FOUND.md` and port it **unchanged**.
- Do not edit `bots/ourbot/*.py` (frozen reference = tag `v22`). Do not change any comment starting with "Human: ".
- C++ names = Python names (module → namespace + file, functions, classes, fields, hp names).
- `int` / `int64_t` / `uint64_t` only; never `long`. `py_mod` / `py_floordiv` wherever an operand can be negative (§5).
- `bots/ourbot/cpp/helper.hpp` is the unswbc template copied unchanged.
- Python: `env -u PYTHONPATH .venv/bin/python`. Tests: `bots/ourbot/run_tests.sh` (Python) and `bots/ourbot/cpptests/build.sh && bots/ourbot/cpptests/run.sh` (C++).
- RAM: at most 3 games at once, one recording run at a time, kill by PID (never `pkill -f`, which kills the calling shell).
- `unswbc` called directly needs `env -u FORCE_COLOR`.
- Every doc created starts with the user's request verbatim (CLAUDE.md).

## Review Focus

1. **Equal-key ties sorted with `reverse=True`:** Python keeps the original order of equal elements. A `stable_sort` followed by `std::reverse` flips them. Pinned by the `routes.ranked` and `attacking.find_attack` golden cases plus a pyutil test (Task 2, `reverse_sort_keeps_tie_order`).
2. **Negative modulo at a wrapped map edge** (head at x=0 or y=0): pinned by the pyutil tests (Task 2) and by `mapping.Map.geo` / `Map.update` cases recorded on edge heads (Task 13 adds a pytest-independent case set from heads at (0,0) and (w-1,h-1)).
3. **A process's first turn with lazy rows** (a split child born far from row 0): pinned by the open-loop corpus check that at least 50 split-child first turns are present (Task 10 asserts the count).
4. **`pol is QUEEN` vs a `_replace` copy of QUEEN:** pinned by `test_queen_policy`-sourced cases plus a C++ test that a copy acts as non-QUEEN in `intel.Intel.update` (Task 17).
5. **wasm32 vs x86-64 differences** (`size_t` width, uninitialised memory): pinned by the native-vs-sandbox lockstep (Task 28) and by building `cpptests` with `-fsanitize=address,undefined` (Task 1).

---

## Part A — Infrastructure (level L0)

### Task 1: Scaffold the C++ bot and the test build

**Files:**
- Create: `bots/ourbot/cpp/bot.toml`, `bots/ourbot/cpp/helper.hpp` (copy of the unswbc template), `bots/ourbot/cpp/main.cpp`, `bots/ourbot/cpp/.gitignore`
- Create: `bots/ourbot/cpptests/check.hpp`, `bots/ourbot/cpptests/build.sh`, `bots/ourbot/cpptests/run.sh`, `bots/ourbot/cpptests/test_smoke.cpp`

**Interfaces:**
- Produces: `CHECK(cond)`, `CHECK_EQ(a, b)`, `TEST(name)` macros; `build.sh` compiles every `bots/ourbot/cpptests/test_*.cpp` together with every `bots/ourbot/cpp/*.cpp` except `main.cpp` into `lab/cppport/bin/tests`.

- [ ] **Step 1: Create the bot folder from the unswbc template**

```bash
cd /data/College/Competitions/unsw_battlecode
unswbc init cpp lab/cppport/starter
mkdir -p bots/ourbot/cpp bots/ourbot/cpptests
cp lab/cppport/starter/helper.hpp lab/cppport/starter/.gitignore bots/ourbot/cpp/
```

`bots/ourbot/cpp/bot.toml`:

```toml
# C++ port of ourbot (spec docs/specs/2026-10-03-cpp-port.md). Sources only: tests live in ../cpptests.
[project]
language = "c++"
include = [ "*.cpp", "*.hpp" ]
```

`bots/ourbot/cpp/main.cpp` (a stub until Task 27 replaces it):

```cpp
#include "helper.hpp"

int main()
{
    auto [ct, game] = unswbc::init();
    while (unswbc::update(ct, game))
    {
        ct.make_move(unswbc::Direction::NORTH);
        unswbc::end_turn();
    }
}
```

- [ ] **Step 2: Write the test framework header**

`bots/ourbot/cpptests/check.hpp`:

```cpp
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
```

`bots/ourbot/cpptests/test_main.cpp`:

```cpp
#include "check.hpp"
#include <cstring>

int main(int argc, char** argv)
{
    int run = 0;
    for (auto& t : check::registry()) {
        if (argc > 1 && std::strstr(t.name, argv[1]) == nullptr) continue;
        t.fn();
        ++run;
    }
    std::fprintf(stderr, "%d tests, %d failed checks\n", run, check::failures);
    return check::failures == 0 ? 0 : 1;
}
```

`bots/ourbot/cpptests/test_smoke.cpp`:

```cpp
#include "check.hpp"
TEST(smoke_arithmetic) { CHECK_EQ(1 + 1, 2); }
```

- [ ] **Step 3: Write build.sh and run.sh**

`bots/ourbot/cpptests/build.sh`:

```bash
#!/usr/bin/env bash
# Builds the C++ port's tests (sanitizers on) into lab/cppport/bin/tests. Usage: build.sh
set -euo pipefail
root=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
cd "$root"
mkdir -p lab/cppport/bin
srcs=$(ls bots/ourbot/cpp/*.cpp | grep -v '/main.cpp$' || true)
g++ -std=c++20 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=undefined \
    -Ibots/ourbot/cpp -Ibots/ourbot/cpptests $srcs bots/ourbot/cpptests/*.cpp -o lab/cppport/bin/tests
```

`bots/ourbot/cpptests/run.sh`:

```bash
#!/usr/bin/env bash
# Runs the C++ port's tests; optional arg = substring filter on test names.
set -euo pipefail
root=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
cd "$root"                                  # tests read lab/cppport/... relative to the repo root
exec "$root/lab/cppport/bin/tests" "$@"
```

- [ ] **Step 4: Build and run**

Run: `chmod +x bots/ourbot/cpptests/*.sh && bots/ourbot/cpptests/build.sh && bots/ourbot/cpptests/run.sh`
Expected: `1 tests, 0 failed checks`, exit 0.

- [ ] **Step 5: Check that the stub bot builds natively and in the sandbox, and that tests are not shipped**

Run:
```bash
env -u FORCE_COLOR unswbc run maps/arena.map bots/ourbot/cpp bots/ourbot/cpp --no-replay | tail -2
env -u FORCE_COLOR unswbc run maps/arena.map bots/ourbot/cpp bots/ourbot/cpp --no-replay --sandbox | tail -2
```
Expected: both print a result line; no compile error. Then check that the Python bot's build is unchanged: `env -u FORCE_COLOR unswbc run maps/arena.map bots/ourbot bots/ourbot --no-replay | tail -1` gives a result line.

- [ ] **Step 6: Commit**

```bash
git add bots/ourbot/cpp bots/ourbot/cpptests
git commit -m "cpp port: scaffold bots/ourbot/cpp (unswbc C++ template) and cpptests harness (spec §4)"
```

### Task 2: `pyutil.hpp`, Python semantics helpers

**Files:**
- Create: `bots/ourbot/cpp/pyutil.hpp`
- Test: `bots/ourbot/cpptests/test_pyutil.cpp`, `tools/cppport/gen_setorder.py`

**Interfaces:**
- Produces:
  - `int py_mod(int a, int b)`
  - `int py_floordiv(int a, int b)`
  - `template<class V> auto& py_at(V& v, int i)`
  - `template<class It, class Key> It py_min_by(It b, It e, Key k)`
  - `template<class It, class Key> It py_max_by(It b, It e, Key k)`
  - `template<class K, class V> class PyDict` with `get`, `set`, `contains`, `erase`, ordered `begin`/`end`, `size`, `clear`
  - `class PySmallIntSet` with `add(int)`, `values()` (CPython iteration order), `difference(std::initializer_list<int>)`

- [ ] **Step 1: Write the failing tests**

`bots/ourbot/cpptests/test_pyutil.cpp`:

```cpp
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
TEST(pysmallintset_matches_cpython_on_every_neighbour_quadruple) {
    // lab/cppport/setorder.txt: "<v0> <v1> <v2> <v3> | <expected order...>", from tools/cppport/gen_setorder.py
    std::ifstream f("lab/cppport/setorder.txt");
    CHECK(f.good());
    int a, b, c, d; std::string bar; long lines = 0;
    while (f >> a >> b >> c >> d >> bar) {
        std::string rest; std::getline(f, rest); std::istringstream rs(rest);
        std::vector<int> want; for (int x; rs >> x;) want.push_back(x);
        PySmallIntSet s; s.add(a); s.add(b); s.add(c); s.add(d);
        CHECK((s.difference({-1, -2}).values() == want));
        ++lines;
    }
    CHECK(lines > 2000000);
}
```

`tools/cppport/gen_setorder.py`:

```python
"""Writes lab/cppport/setorder.txt: for every tile of maps w in 1..64, h in (1,2,3,8,64), and every way of
replacing its 4 neighbours by -1/-2, the CPython iteration order of {n0,n1,n2,n3} - {-1,-2}
(attacking.chase_path's expression; spec §6.1). The oracle is real CPython 3.13."""
import os

out = os.path.join(os.path.dirname(__file__), "..", "..", "lab", "cppport", "setorder.txt")
os.makedirs(os.path.dirname(out), exist_ok=True)
with open(out, "w") as f:
    for w in range(1, 65):
        for h in (1, 2, 3, 8, 64):
            for q in range(w * h):
                x, y = q % w, q // w
                nb = [((y - 1) % h) * w + x, y * w + (x + 1) % w, ((y + 1) % h) * w + x, y * w + (x - 1) % w]
                for mask in range(16):
                    v = [(-1 if d % 2 else -2) if (mask >> d) & 1 else nb[d] for d in range(4)]
                    order = list({v[d] for d in range(4)} - {-1, -2})
                    f.write(f"{v[0]} {v[1]} {v[2]} {v[3]} | {' '.join(map(str, order))}\n")
```

- [ ] **Step 2: Generate the oracle and see the build fail**

Run: `env -u PYTHONPATH .venv/bin/python tools/cppport/gen_setorder.py && bots/ourbot/cpptests/build.sh`
Expected: the build fails with `pyutil.hpp: No such file or directory`.

- [ ] **Step 3: Implement `pyutil.hpp`**

```cpp
// Python semantics the port needs where C++ differs (spec §5). Every use is a deliberate match to a Python line.
#pragma once
#include <cstdint>
#include <initializer_list>
#include <stdexcept>
#include <unordered_map>
#include <utility>
#include <vector>

// a % b with Python's sign rule (result has b's sign). b > 0 at every call site.
inline int py_mod(int a, int b) { int r = a % b; return r < 0 ? r + b : r; }
// a // b, floor toward -infinity. b > 0 at every call site.
inline int py_floordiv(int a, int b) { int q = a / b; return (a % b != 0 && a < 0) ? q - 1 : q; }

// v[i] with Python's negative wrap; out of range throws like IndexError (a Python crash stays a crash).
template <class V> auto& py_at(V& v, int i)
{
    int n = static_cast<int>(v.size());
    if (i < 0) i += n;
    if (i < 0 || i >= n) throw std::out_of_range("py_at");
    return v[static_cast<std::size_t>(i)];
}

// min(xs, key=k): the FIRST element with the smallest key. Returns e if empty.
template <class It, class Key> It py_min_by(It b, It e, Key k)
{
    It best = b;
    for (It it = b; it != e; ++it) if (k(*it) < k(*best)) best = it;
    return best;
}
// max(xs, key=k): the FIRST element with the largest key.
template <class It, class Key> It py_max_by(It b, It e, Key k)
{
    It best = b;
    for (It it = b; it != e; ++it) if (k(*best) < k(*it)) best = it;
    return best;
}

// dict with Python's insertion order. Overwriting keeps the slot; erase + set moves the key to the end.
template <class K, class V, class H = std::hash<K>> class PyDict {
    std::vector<std::pair<K, V>> items_;
    std::vector<bool> live_;
    std::unordered_map<K, std::size_t, H> index_;
    std::size_t size_ = 0;
public:
    struct iterator {
        PyDict* d; std::size_t i;
        void skip() { while (i < d->items_.size() && !d->live_[i]) ++i; }
        std::pair<K, V>& operator*() const { return d->items_[i]; }
        std::pair<K, V>* operator->() const { return &d->items_[i]; }
        iterator& operator++() { ++i; skip(); return *this; }
        bool operator!=(const iterator& o) const { return i != o.i; }
        bool operator==(const iterator& o) const { return i == o.i; }
    };
    iterator begin() { iterator it{this, 0}; it.skip(); return it; }
    iterator end() { return iterator{this, items_.size()}; }
    bool contains(const K& k) const { return index_.count(k) != 0; }
    V& get(const K& k) { return items_[index_.at(k)].second; }
    const V& get(const K& k) const { return items_[index_.at(k)].second; }
    void set(const K& k, V v)
    {
        auto f = index_.find(k);
        if (f != index_.end()) { items_[f->second].second = std::move(v); return; }
        index_[k] = items_.size(); items_.emplace_back(k, std::move(v)); live_.push_back(true); ++size_;
    }
    void erase(const K& k)
    {
        auto f = index_.find(k);
        if (f == index_.end()) return;
        live_[f->second] = false; index_.erase(f); --size_;
    }
    std::size_t size() const { return size_; }
    void clear() { items_.clear(); live_.clear(); index_.clear(); size_ = 0; }
};

// CPython 3.13 set of small ints, at most 4 elements (8-slot table, never resized, no linear probes at mask 7).
// Only for attacking.chase_path (spec §6.1). hash(-1) == -2 in CPython; the probe uses (size_t)hash.
class PySmallIntSet {
    int slot_[8]; bool used_[8] = {};
    int count_ = 0;
public:
    bool contains(int v) const { for (int i = 0; i < 8; ++i) if (used_[i] && slot_[i] == v) return true; return false; }
    void add(int v)
    {
        if (contains(v)) return;
        if (count_ >= 4) throw std::logic_error("PySmallIntSet holds at most 4");
        std::uint64_t h = static_cast<std::uint64_t>(static_cast<std::int64_t>(v == -1 ? -2 : v));
        std::uint64_t perturb = h;
        std::uint64_t i = h & 7;
        while (used_[i]) { perturb >>= 5; i = (i * 5 + 1 + perturb) & 7; }
        slot_[i] = v; used_[i] = true; ++count_;
    }
    std::vector<int> values() const { std::vector<int> r; for (int i = 0; i < 8; ++i) if (used_[i]) r.push_back(slot_[i]); return r; }
    // self - others: CPython iterates self's table and adds the survivors to a new set.
    PySmallIntSet difference(std::initializer_list<int> others) const
    {
        PySmallIntSet r;
        for (int v : values()) { bool drop = false; for (int o : others) drop |= (o == v); if (!drop) r.add(v); }
        return r;
    }
    bool empty() const { return count_ == 0; }
};
```

(The emulation was checked against CPython 3.13 on 2,595,840 inputs during planning, with 0 mismatches. The test here repeats that check in C++.)

- [ ] **Step 4: Build and run**

Run: `bots/ourbot/cpptests/build.sh && bots/ourbot/cpptests/run.sh`
Expected: `8 tests, 0 failed checks`.

- [ ] **Step 5: Commit**

```bash
git add bots/ourbot/cpp/pyutil.hpp bots/ourbot/cpptests/test_pyutil.cpp tools/cppport/gen_setorder.py
git commit -m "cpp port: pyutil.hpp (py_mod/floordiv/at, first-wins min/max, PyDict, CPython small-int set order) (spec §5, §6.1)"
```

### Task 3: `pyfmt.hpp`, Python `str()` for LOG lines

**Files:**
- Create: `bots/ourbot/cpp/pyfmt.hpp`
- Test: `bots/ourbot/cpptests/test_pyfmt.cpp`

**Interfaces:**
- Produces:
  - `std::string py_str(int)`, `py_str(bool)`, `py_str(const std::string&)`, `py_str(const std::vector<int>&)`;
  - `py_tuple(...)` (variadic; a 1-element tuple prints `(x,)`);
  - `py_none()`;
  - `py_fixed3(double)` (`f"{x:.3f}"`);
  - `py_dir_repr(unswbc::Direction)` → `<Direction.NORTH: 'N'>`;
  - `void log_line(unswbc::Controller&, std::initializer_list<std::string>)`, which prints `LOG a b c` like `print("LOG", *args)`.

- [ ] **Step 1: Write the failing tests**

```cpp
#include "check.hpp"
#include "pyfmt.hpp"

TEST(pyfmt_matches_python_str) {
    CHECK_EQ(py_str(true), std::string("True"));
    CHECK_EQ(py_str(false), std::string("False"));
    CHECK_EQ(py_str(-3), std::string("-3"));
    CHECK_EQ(py_str(std::vector<int>{}), std::string("[]"));
    CHECK_EQ(py_str(std::vector<int>{0, 2}), std::string("[0, 2]"));
    CHECK_EQ(py_tuple(1, 5, 0, 1), std::string("(1, 5, 0, 1)"));
    CHECK_EQ(py_tuple(3), std::string("(3,)"));
    CHECK_EQ(py_none(), std::string("None"));
    CHECK_EQ(py_fixed3(0.5), std::string("0.500"));
    CHECK_EQ(py_fixed3(2.0 / 3.0), std::string("0.667"));
    CHECK_EQ(py_fixed3(0.0005), std::string("0.001"));   // Python: f"{0.0005:.3f}" == '0.001' (binary value is above .0005)
    CHECK_EQ(py_dir_repr(unswbc::Direction::NORTH), std::string("<Direction.NORTH: 'N'>"));
}
```

Before writing the expected strings, check each against Python: `env -u PYTHONPATH .venv/bin/python -c "print(f'{0.0005:.3f}', f'{2/3:.3f}', (3,), [0, 2])"`. If any differs, fix the test to match Python.

- [ ] **Step 2: Run, and expect a build failure** (`pyfmt.hpp` missing).

- [ ] **Step 3: Implement**

```cpp
// Python str()/repr() for the values the bot prints in LOG lines (spec §5). DEBUG only on the judge.
#pragma once
#include "helper.hpp"
#include <cstdio>
#include <string>
#include <vector>

inline std::string py_str(int v) { return std::to_string(v); }
inline std::string py_str(bool v) { return v ? "True" : "False"; }
inline std::string py_str(const std::string& s) { return s; }
inline std::string py_str(const char* s) { return s; }
inline std::string py_str(const std::vector<int>& v)
{
    std::string s = "[";
    for (std::size_t i = 0; i < v.size(); ++i) { if (i) s += ", "; s += std::to_string(v[i]); }
    return s + "]";
}
template <class... T> std::string py_tuple(const T&... xs)
{
    std::vector<std::string> parts{py_str(xs)...};
    std::string s = "(";
    for (std::size_t i = 0; i < parts.size(); ++i) { if (i) s += ", "; s += parts[i]; }
    if (parts.size() == 1) s += ",";
    return s + ")";
}
inline std::string py_none() { return "None"; }
inline std::string py_fixed3(double x) { char b[64]; std::snprintf(b, sizeof b, "%.3f", x); return b; }
inline std::string py_dir_repr(unswbc::Direction d)
{
    switch (d.value) {
        case 'N': return "<Direction.NORTH: 'N'>";
        case 'E': return "<Direction.EAST: 'E'>";
        case 'S': return "<Direction.SOUTH: 'S'>";
        default: return "<Direction.WEST: 'W'>";
    }
}
// print("LOG", *parts): space-joined, one line.
inline void log_line(unswbc::Controller&, std::initializer_list<std::string> parts)
{
    std::string s = "LOG";
    for (auto& p : parts) { s += ' '; s += p; }
    std::cout << s << '\n';
}
```

Check `Direction::value`'s type in `helper.hpp` before building; if the field is named differently, use the helper's accessor.

- [ ] **Step 4: Build and run.** Expected: all pass.
- [ ] **Step 5: Commit** `cpp port: pyfmt.hpp, Python str() for LOG lines (spec §5)`.

### Task 4: `config` (DEBUG flag)

**Files:**
- Create: `bots/ourbot/cpp/config.hpp`, `bots/ourbot/cpp/config.cpp`
- Test: `bots/ourbot/cpptests/test_config.cpp`

**Interfaces:**
- Produces: `namespace config { bool _debug_enabled(const std::string& start_dir); extern bool DEBUG; void init(); }`. `main.cpp` calls `config::init()` before `unswbc::init()`.

- [ ] **Step 1: Find the native and sandbox working directory.** Temporarily make the stub `main.cpp` print `LOG cwd <getcwd()>` on turn 1. Run one native and one `--sandbox` game with `-v`, then revert the stub. Record both cwds in `docs/specs/cpp-port/config.md`, with the user's request verbatim at the top.
- [ ] **Step 2: Write the failing tests**, ported from `tests/test_config.py`:
  - no flag → false;
  - flag in the start dir → true;
  - flag 3 parents up → true;
  - flag 4 parents up → false;
  - the walk stops at the filesystem root.
  
  Use `mkdtemp` folders under `lab/cppport/tmp/`.
- [ ] **Step 3: Implement** `_debug_enabled` exactly like `config.py:15-25`: start dir plus up to 3 parents, stopping at the root, using `std::filesystem::exists`. `init()` sets `DEBUG = _debug_enabled(<cwd found in step 1>)`. If the native cwd is `bots/ourbot/cpp/.unswbc-build/...`, keep the same "flag next to the sources" rule as Python (`touch bots/ourbot/cpp/debug.flag`).
- [ ] **Step 4: Check that the judge path gives false.** A `--sandbox` game with no flag prints no LOG lines.
- [ ] **Step 5: Commit** `cpp port: config.DEBUG from debug.flag (spec §5)`.

### Task 5: Function inventory and port order

**Files:**
- Create: `tools/cppport/inventory.py`, `tools/cppport/README.md` (user request verbatim at the top)

**Interfaces:**
- Produces: `lab/cppport/inventory.tsv` with columns `qualname  module  line  callers  callees  stage`. Every module-level function and class method of `bots/ourbot/*.py` except `helper.py`: 185 rows. `stage` is the module order in spec §8.

- [ ] **Step 1: Write the test** `tools/cppport/test_inventory.py`. It asserts:
  - 185 rows;
  - `mapping.Map.geo` is in stage 1;
  - `attacking.chase_path` lists `pathfinding.bfs` as a callee;
  - every callee has a stage ≤ its caller's stage, except pairs inside one listed cycle (`intel`↔`merge`, `movement`↔`intel`/`portalprobe`/`safety`). The script prints those cycles.
- [ ] **Step 2: Implement** with `ast`: walk the function bodies, resolve `module.func(...)`, `self.method(...)` and bare `func(...)` calls in the same module, and map imports.
- [ ] **Step 3: Run** `env -u PYTHONPATH .venv/bin/python -m pytest tools/cppport/test_inventory.py -q`. It must pass.
- [ ] **Step 4: Commit** `cpp port: tools/cppport/inventory.py, the 185-function list and port order (spec §8)`.

### Task 6: pyval, the shared state encoding

**Files:**
- Create: `tools/cppport/pyval.py`, `bots/ourbot/cpptests/pyval.hpp`
- Test: `tools/cppport/test_pyval.py`, `bots/ourbot/cpptests/test_pyval.cpp`, fixture `tools/cppport/fixtures/pyval_samples.txt`

**Interfaces:**
- Produces:
  - Python: `encode(obj) -> str`, `decode(str) -> obj`.
  - C++: a `Val` variant tree with `Val::parse(std::string_view)`, `std::string Val::str() const`, and accessors `as_int()`, `as_bool()`, `is_none()`, `items()` (list/tuple), `dict_items()` (ordered), `set_items()`, `obj_type()`, `field(name)`.
- Grammar, one value per line, no whitespace except inside strings:
  - `N` | `T` | `F` | int `-?[0-9]+` | float `f<repr>`
  - string `"..."` with `\"` and `\\` escapes
  - list `[v,v]` | tuple `(v,v)` (a 1-tuple is `(v,)`)
  - dict `{k:v,k:v}` in insertion order
  - set `s{v,v}` sorted ascending
  - object `@Type{field=v,field=v}` in `__slots__`/`__dict__` order
  - shared or identity reference `&name`, used for `&QUEEN`, `&NORMAL`, `&claimed`, `&map0`

- [ ] **Step 1: Write the fixtures and the tests.** `pyval_samples.txt` has one encoded value per line covering every grammar form, including nested ones, an empty list/dict/set, a negative int and a 1-tuple. The Python test checks `encode(decode(line)) == line` for every line. The C++ test checks `Val::parse(line).str() == line`.
- [ ] **Step 2: Run both tests; they fail.**
- [ ] **Step 3: Implement both codecs.**
- [ ] **Step 4: Run both; they pass.**
- [ ] **Step 5: Commit** `cpp port: pyval state encoding, Python and C++ (spec §7.1)`.

### Task 7: C++ state types for every module, with codecs

**Files:**
- Create: one header per module, holding only that module's state (classes and fields with the Python names, the singletons, and the per-turn caches):
  - `bots/ourbot/cpp/{policy,hyperparameters,actions,mapping,selfbody,pathfinding,communication,enemy_length,intel,portalprobe,pearls,routes,safety,normal_turn,queen_turn}.hpp`
- Create: `bots/ourbot/cpptests/world.hpp`, `bots/ourbot/cpptests/world.cpp`: `encode_world()`, `load_world(const Val&)`, and per-type `encode(const T&)` / `decode(const Val&, T&)`.
- Create: `tools/cppport/world.py`: `encode_world(modules) -> str`, the Python twin.
- Test: `bots/ourbot/cpptests/test_world.cpp`, `tools/cppport/test_world.py`

**Interfaces:**
- Produces:
  - State types:
    - `mapping::Map` with the fields at `mapping.py:150-210`;
    - `selfbody::SelfBody`;
    - `pathfinding::Search`, `pathfinding::VirtualBody`;
    - `routes::Route`;
    - `policy::Policy`, plus `policy::NORMAL` and `policy::QUEEN`;
    - `intel::Intel` (`board`) and `intel::claimed`;
    - `enemy_length::EnemyLengths` (`enemies`);
    - `portalprobe::Probe` (`probe`);
    - `communication::MergeTarget` (`merge_target`);
    - `pearls::veto` and the `pearls::claimed` reference.
  - Module globals: `routes::checks`, `routes::escape_fails`, `routes::no_pearl`; `normal_turn::{_first,_rest,pocket_left,unit_limit}`; `queen_turn::{_first,_rest}`; `actions::_sent`; the safety caches (`_safety_cache`, `_escape_cache` (a separate map for the `"escape"` key shape), `_enemy_cache`, `_friendly_cache`, `_friendly_heads`, `*_m`, `*_now`); `pathfinding::_cache`, `_cache_m`, `_cache_now`.
  - All `hp::` values with the exact defaults from `hyperparameters.py`.
- World encoding:
  - one `@World{...}` object: `hp` (dict name→value), each module's globals in a fixed module order, and each singleton's fields;
  - Map identity in caches is written as `&map0` when it is the case's Map argument and `N` otherwise.

- [ ] **Step 1: Write the test.** In Python, `test_world.py` builds a world by running the real Python modules: one `FakeCt` turn from `tests/conftest.py` through `m.update`, `body.update`, `enemies.update` and `intel.board.update`. It writes `encode_world()` to `lab/cppport/fixtures/world1.txt`. `test_world.cpp` loads that file with `load_world` and re-encodes it, and the output must be byte-equal.
- [ ] **Step 2: Run both; they fail.**
- [ ] **Step 3: Write the headers.** Field order and names copy the Python `__init__`s. Use the audit notes in spec §6:
  - `PyDict` for `defense.ends` (local, not state), `intel` reported, and `Map._portals`;
  - `std::vector<int>` for the flat Map arrays;
  - `std::optional<std::tuple<int,int,int>>` for `intel.board.queen`.
- [ ] **Step 4: Run both; they pass.** Also run `bots/ourbot/run_tests.sh -q` to show the Python suite is untouched.
- [ ] **Step 5: Commit** `cpp port: C++ state types for every module + world codec (spec §5, §7.1)`.

Split this into 7a (perception types: Map, SelfBody, EnemyLengths, Intel, Probe, MergeTarget, Policy, actions, pearls) and 7b (planning types: Search, VirtualBody, Route, routes, normal_turn and queen_turn globals, caches) if a reviewer finds one commit too large to review.

### Task 8: Tracer and golden-case recorder (Python)

**Files:**
- Create: `tools/cppport/trace.py`, `tools/cppport/pytest_trace.py` (a pytest plugin), `tools/cppport/game_trace_main.py`
- Test: `tools/cppport/test_trace.py`

**Interfaces:**
- Produces case files `lab/cppport/cases/<qualname>.cases`. Each case is these lines:

  ```
  CASE <qualname> <source>
  BEFORE <sha1>
  ARGS <pyval>
  RESULT <pyval>
  AFTER <sha1>
  STDOUT <pyval string>
  ```

  where:
  - `<source>` is `pytest:<nodeid>` or `game:<map>:<seed>:<pid>:<round>`;
  - `BEFORE` and `AFTER` name world blobs, gzipped and content-addressed in `lab/cppport/blobs/`;
  - `ARGS` is a tuple of positional args plus a dict of kwargs;
  - `RESULT` is `!raise <ExceptionType>` when the call raised.

- Behaviour:
  - `install(modules)` wraps every inventory function in place (module attributes and class attributes).
  - A wrapper records only if all of these hold:
    - fewer than 20 cases for this function in the current unit;
    - fewer than 5000 in total;
    - the (BEFORE + ARGS) hash is new;
    - no inventory attribute has been replaced by something other than our wrapper, which is how a monkeypatch shows up.
  - It captures stdout around the call with `contextlib.redirect_stdout` into a tee, so the real stdout still gets the text.
  - Functions taking a callable argument are skipped.

- [ ] **Step 1: Write the test.** Run `tests/test_pathfinding.py` with `-p tools.cppport.pytest_trace`. Assert that:
  - `lab/cppport/cases/pathfinding.free_steps.cases` exists and has ≥ 1 case;
  - every BEFORE/AFTER blob decodes with `pyval.decode`;
  - no case comes from a test that monkeypatches a bot function. Detect this by running a tiny test that monkeypatches `safety.enemy_check` and asserting zero cases from it.
- [ ] **Step 2: Run; it fails.**
- [ ] **Step 3: Implement** `trace.py` (wrappers, caps, dedup, blob store), `pytest_trace.py` (session start: import the bot modules from `bots/ourbot`, `install`; per test: reset the unit counters), and `game_trace_main.py`. The last one is the `main.py` for the pyref copy: it `install`s and then calls the original `main()`; its output goes under `lab/cppport/cases/`.
- [ ] **Step 4: Run; it passes.** Then record the whole pytest source:

```bash
rm -rf lab/cppport/cases lab/cppport/blobs
env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest bots/ourbot/tests -q -p tools.cppport.pytest_trace
```

Expected: the suite still passes (805 tests); `ls lab/cppport/cases | wc -l` reports the number of functions with cases. That number goes into the L0 report.
- [ ] **Step 5: Commit** `cpp port: tracer + golden-case recorder (pytest and game sources) (spec §7.1)`.

### Task 9: Game case recording

**Files:**
- Create: `tools/cppport/record_games.py`

**Interfaces:**
- `record_games.py --maps <files> --seeds 1 2 3 --every 10 --jobs 3`:
  - makes `lab/cppport/pyref` (`tools/getbot.sh v22`), copies `game_trace_main.py` over its `main.py` (keeping the original as `ref_main.py`) and touches `debug.flag`;
  - runs `unswbc run` unsandboxed with the turn wall limit lifted. It does this by setting `turn.WALL_LIMIT_S` inside a runner process the way `lab/cpucheck/run.py` does; reuse that code.
  - Maps: every file in `maps/` that is an official map, plus `arena/ladder/*.map`. Both colours, ourbot vs ourbot and ourbot vs botv7.

- [ ] **Step 1:** Write the script. Do a dry run on one map and one seed, and check that cases with `game:` sources appear for `mapping.Map.update` and `safety.safe_check`.
- [ ] **Step 2:** Do the full run (in the background, ≤ 3 games at a time). Report the case counts per function and the disk used.
- [ ] **Step 3: Commit** the script (data stays in `lab/`): `cpp port: game-sourced golden cases (spec §7.1)`.

### Task 10: Open-loop turn corpus and replay comparer

**Files:**
- Create: `tools/cppport/record_io.py`, `tools/cppport/replay.py`

**Interfaces:**
- `record_io.py`: like Task 9 but with **no tracer**. The pyref `main.py` is wrapped only to tee raw stdin and stdout per process to `lab/cppport/io/<game>/<pid>.in|.out`.
- `replay.py --bin lab/cppport/bin/ourbot --io lab/cppport/io`: builds the native C++ bot (`g++ -std=c++20 -O2 bots/ourbot/cpp/*.cpp`), feeds each `.in` on stdin (cwd holding a `debug.flag`, or not, following the recording's DEBUG setting), and compares stdout split at `ENDTURN`.
  - Report: per process, the first differing turn with both outputs and the turn's `TURN` line.
  - Totals: processes and turns identical, out of all.
  - Also asserts the corpus has ≥ 50 split-child first turns (Review Focus 3).

- [ ] **Step 1:** Write both scripts and a test against the stub bot: replay must report the stub as differing on turn 1, with a readable diff.
- [ ] **Step 2:** Record the corpus: every official and ladder map, both colours, seeds 1-3, ourbot vs ourbot and ourbot vs botv7. Record it twice, DEBUG on and DEBUG off.
- [ ] **Step 3: Commit** `cpp port: open-loop stdin/stdout corpus + replay comparer (spec §7.2)`.

### Task 11: Lockstep game comparer

**Files:**
- Create: `tools/cppport/lockstep.py`

**Interfaces:**
- `lockstep.py --a <botdir> --b <botdir> --vs <botdir> --maps ... --seeds ... [--sandbox-b]`. It runs `unswbc run -v --seed N map A VS` and `... B VS` (and the swapped colours), strips names, paths, points and wall times, and diffs. Output: identical games out of all, plus for each differing game the first differing log line with 5 lines of context.

- [ ] **Step 1:** Test: pyref vs pyref compared with itself gives identical; pyref vs botv7 gives differing.
- [ ] **Step 2: Commit** `cpp port: lockstep game comparer (spec §7.3)`.

### Task 12: C++ golden-case runner

**Files:**
- Create: `bots/ourbot/cpptests/cases.hpp`, `bots/ourbot/cpptests/cases.cpp` (registry, case-file reader, world load/compare, stdout capture)
- Modify: `bots/ourbot/cpptests/test_main.cpp` (adds `--cases <qualname-prefix>` mode)
- Test: `bots/ourbot/cpptests/test_cases.cpp`, fixture `bots/ourbot/cpptests/fixtures/echo.cases` + its blobs

**Interfaces:**
- Consumes: pyval `Val` (Task 6), `load_world` / `encode_world` (Task 7), the case-file format and blob store (Task 8).
- Produces:
  - `REGISTER("<qualname>", [](const Val& args, World& w) -> Val { ... })`, the adapter macro every Part B function uses;
  - `lab/cppport/bin/tests --cases <prefix>`: for every registered qualname starting with `<prefix>` that has `lab/cppport/cases/<qualname>.cases`, for each case:
    1. reset all state;
    2. `load_world(BEFORE)`;
    3. redirect `std::cout` into a buffer;
    4. call the adapter;
    5. compare `RESULT` (or `!raise`: the adapter must throw), `encode_world()` against `AFTER`, and the captured stdout against `STDOUT`.
  - Output: one line per function, `<qualname>: <matched>/<total> match`. On the first mismatch it prints the case source, the ARGS, both RESULTs and the first differing top-level world field with both values.
  - Exit code 1 if any case mismatches or a registered function has no case file (unless it is listed in `bots/ourbot/cpptests/no_cases.txt` with a reason).

- [ ] **Step 1: Write the failing test.** Register a test-only adapter `"cpptests.echo"` that returns its first argument and writes `hp::PEARL_RADIUS = 7`. Hand-write a fixture case whose AFTER has `PEARL_RADIUS=7`; a second case expects 6 and must be reported as a mismatch naming `hp.PEARL_RADIUS`. `test_cases.cpp` runs the runner on the fixture directory and checks: 1/2 match, the mismatch message names the field, and the exit status is 1.
- [ ] **Step 2: Run; it fails.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run; it passes.** Also run `--cases pathfinding.` on the real pytest-sourced cases from Task 8: every function must report "no adapter registered yet" (not a crash), which proves the reader parses the real files.
- [ ] **Step 5: Commit** `cpp port: golden-case runner (--cases) for the C++ port (spec §7.1)`.

### L0 checkpoint (stop: user review)

Report to the user:
- the infrastructure tests (counts);
- the inventory (185 functions, their stages, the cycles);
- the case counts per function from both sources, and the functions with zero cases (each needs a named reason, e.g. "takes a callable");
- the corpus size (processes, turns, split-child first turns).

**Do not start Part B until the user says go.**

---

## Part B — Module ports (levels L1 and L2)

### The per-module procedure (every Task 13-27 follows it exactly)

For module `M` with functions `f1..fk` (the order comes from `inventory.tsv`, callees first):

- [ ] **Step 1: Write the module spec** `bots/ourbot/docs/specs/cpp-port/M.md`. The orchestrator writes it, not the implementer. It contains:
  - the user's request verbatim;
  - a table with one row per function: Python signature → C++ signature, return encoding, the §6 hazards that apply (with file:line), and the edge cases from the docstring;
  - the state the module reads and writes;
  - the Python oddities to copy (from `FOUND.md`).
- [ ] **Step 2: For each function `fi`, in order:**
  1. The implementer ports `fi` into `bots/ourbot/cpp/M.cpp`, following spec §5, and adds its adapter to `bots/ourbot/cpptests/adapters_M.cpp`:

     ```cpp
     REGISTER("M.fi", [](const Val& args, World& w) -> Val { /* decode args → call M::fi → encode result */ });
     ```

  2. Build and run its cases: `bots/ourbot/cpptests/build.sh && lab/cppport/bin/tests --cases M.fi`. Expected: `M.fi: N/N match` (N > 0, or a zero-case reason from the L0 report). On a mismatch the runner prints the case source, BEFORE/ARGS, both RESULTs and the first differing world field. Fix the C++ and never the expectation.
  3. A **reviewer** (a fresh agent that did not write the code) reads `M.py:fi` and `M.cpp:fi` side by side using the Review checklist below and answers PASS or a list of findings with file:line. Fix the findings and re-run the cases.
  4. Commit: `cpp port: M.fi (spec §5)`.
- [ ] **Step 3: Module gate.** All of M's functions pass their cases (`--cases M.`); cases from pytest and from games are both 100%; `bots/ourbot/cpptests/run.sh` passes.
- [ ] **Step 4: Module review.** A fresh reviewer reads the whole module for cross-function state, cache keys and resets, singletons, and anything a single-function review can't see. Fix, then commit.

### Review checklist (L1, given to every reviewer verbatim)

1. Same control flow: every `if`/`elif`/`else`, early `return`, `break`, `continue` and loop bound, in the same order.
2. Every `%` or `//` with an operand that can be negative uses `py_mod` / `py_floordiv`.
3. Every iteration over a dict follows insertion order (`PyDict`). Every iteration over a set reaches the output only through order-free uses; the exception is `PySmallIntSet` in `attacking.chase_path`.
4. `min`/`max` → `py_min_by`/`py_max_by` (first wins). `sorted` → `stable_sort`, with `reverse=True` written as a greater-than comparator. Tuple comparisons keep the same strictness.
5. Caps and counters increment at the same point relative to their check (before vs after a `continue`).
6. None / empty / 0 truthiness is spelled out the way Python means it.
7. Each value has the same type width: no `long`, no `size_t` arithmetic that can go negative.
8. Every printed line (`LOG`, `SONAR`, `MOVE`, `SPLIT`) is produced at the same point, with the same text, by the same function.
9. A Python crash path stays a crash (`py_at`, a throw).
10. No new logic, no "fix", no reordering for speed.

### Task 13: `mapping` (22 functions)
Functions:
- `pack_occ`, `unpack_occ`
- `Map.__init__`, `idx`, `xy`, `geo`
- `build_rows`, `build_all`, `_build_row`, `_build_rows_of`
- `set_edge`, `_register_portal`, `_link_portal_pair`
- `probable_pearl`, `is_self`, `self_index`, `is_friend`, `is_enemy`, `blocked_by_dragon`
- `update`, `_update_objects` (merged into one C++ path; `_update_objects`'s cases run through `update`)
- `_build_enum_maps` (Python-only, test-only path: no port, noted in the module spec)

Hazards: §6.4 (`_portals`), §6.7, the lazy rows (§1), `next_spawn == 0` meaning both "unknown" and "round + pt == 0", and the window and edge token order (`mapping.py:566-623`). Extra cases: heads at (0,0) and (w-1,h-1) on a 64x64 and a 7x7 map, made by a small pytest-only fixture recorded with the tracer (Review Focus 2).

### Task 14: `pathfinding` (17)
Functions: `can_enter`, `VirtualBody.__init__`, `Search.*` (8), `clear_cache`, `bfs`, `free_steps`, `tiles_to_dirs`, `torus_dist`, `astar`, `astar_toward`.

Hazards: §6.2 (goal order), §6.3 (`_cache` resume and staleness), heap tuples `(f, -g, idx)`, `known_prefix = tiles[::-1].index(-1)`, and `Search(start=-1)` writing key -1. `Search.run` and `astar_toward` take callables, so they are covered through `bfs` and through their callers' cases.

### Task 15: `actions`, `selfbody` (4 + 6)
Hazards:
- `actions._sent` last-wins;
- `selfbody.py:138` empty vector;
- negative slices at `selfbody.py:162-166`;
- first-match neighbour in N/E/S/W;
- the `i`-shadowing oddity (copied);
- DEBUG `BODY` logs with `py_dir_repr`.

### Task 16: `communication`, `enemy_length` (15 + 2)
Hazards:
- §6.9: the bit layout table in the module spec, `_seal` masking, popcount, and `decode` rejections;
- `send_all` order N, E, S, W;
- `MergeTarget.hear` `>=`;
- the enemy table never being pruned.

### Task 17: `intel` (+ `merge.merging`) (13 + 1)
Hazards:
- `(now - r4) % 4` (§6.7);
- the inbox order;
- QUEEN_CLAIM falling through as a queen position;
- `_offer`'s `>=`;
- `_look` order;
- `reserved` rebuilt every turn;
- `pol is QUEEN` identity. Extra C++ test: a `_replace` copy of QUEEN is treated as non-queen (Review Focus 4).

### Task 18: `portalprobe` (6)
Hazards:
- probe words sent in d order;
- on a probe turn nothing else is sent;
- `_hits_self` capped at w+h steps;
- `reserved` replaced by a new union;
- the `PORTAL` LOG formats.

### L3 checkpoint: perception layer (stop: user review)
`lab/cppport/bin/tests --perception lab/cppport/io` replays each recorded process through perception only (`m.update`, `body.update`, `enemies.update`, `intel.board.update`, `probe.read`) and compares the world after perception with Python's. Python's version comes from `tools/cppport/perception_dump.py`, which runs the pyref modules on the same `.in` files. Expected: 100% identical over every turn. Report to the user and wait for go.

### Task 19: `safety` (21)
Hazards:
- `_safety_cache`'s two key shapes live in ONE insertion-ordered `PyDict` with a tagged key (two maps could not reproduce the interleaved encoding; ruling in Task 7b);
- the `_enemy_cache` key including `pol.name` and the sorted `ignore_heads`;
- `_friendly_heads` as a turn-first snapshot;
- `trail`'s count cap (fallback ranks on the count);
- direction order heading, +1, +3, +2;
- `final_tiles[L-3::-1]`;
- `BLOCKED = -(1<<30)` arithmetic;
- `friendly_log` written only on a cache miss with a True result.

### Task 20: `movement` (12)
Hazards:
- `py_mod` at :334;
- loop orders at :95, :113, :143, :351-353;
- `ks[-1]` crashing when `SPRINT_MAX_CHECKS ≤ 0`;
- body copies per step;
- writes to `portalprobe.probe.next_dir`;
- `intel.board.call_distress`.

### Task 21: `fallback`, `explorer`, `patrol`, `splitting`, `pearls` (4 + 2 + 1 + 5 + 3)
Hazards:
- fallback's strict `>`;
- `next(gen, SPLIT)`;
- explorer's stable sort, head-portal candidates first, and `cands[:tries]` taken after the sort;
- patrol's `not d`;
- splitting's DFS max (order-free);
- pearls' short-circuit order (portal, then enemy, then friendly), a veto for every NO_WAY_BACK checked before the first ROOM, and `-(-t//free)`.

### Task 22: `routes` (7)
Hazards:
- `ranked`: `reverse=True` over `(r/steps, r, -rank, seq)`, with the final tiebreak on the tile tuple descending;
- doubles at :278, :293, :297, :301 with the same strictness;
- the order of the ROUTE_WALKS / ROUTE_CHECKS counters;
- `escape_fails += bool`;
- `tiles_to_dirs(...) or [...]`.

### Task 23: `attacking`, `merge`, `defense`, `defendqueen` (7 + 3 + 5 + 2)
Hazards:
- `chase_path` with `PySmallIntSet` (§6.1);
- the stable sort at :69 and `reverse=True` at :126;
- `defense.ends` as a `PyDict`, and the `DEFENSE_ROOM_CHECKS` cap order;
- `astar_toward` heap order;
- the `DEFENSE` and `DEFENDQ` LOG formats.

### L3 checkpoint: decision layer (stop: user review)
Every function in Tasks 19-23 is at 100% of its cases from both sources. Report the counts and wait for go.

### Task 24: `policy` (7)
Already declared in Task 7. Port `for_id`, `_replace`, `__eq__` / `__hash__` (by value) and `__repr__` if it is printed. Identity stays pointer-based.

### Task 25: `normal_turn` (10)
Hazards:
- the step order (D, E, P, first turn, pocket, kill_queen, attack, chase, defendqueen, in_pocket, merge walk, split, routes, pearls, explore, fallback);
- every return string;
- `next(..., default)` at :156 and :305;
- `unit_limit` set by main;
- `_load_rest` has no C++ effect, but the `_first` / `_rest` flags are state and are ported.

### Task 26: `queen_turn` (8)
Hazards: the step order, `_CODE_RANK`, `_least_risky`'s strict `<`, the `_idle` spare/first-pass rule, and the `QUEEN`, `PATROL`, `IDLE` and fallback LOG formats.

### Task 27: `main`
Port `main.py:18-78` into `bots/ourbot/cpp/main.cpp`, replacing the stub. The turn order:
1. lazy rows (`build_rows` on the first turn, `build_all` on the second);
2. `m.update`;
3. `body.update`;
4. `enemies.update`;
5. `board.update`;
6. `probe.read`;
7. `planner.execute_turn`;
8. under DEBUG: the FRIENDLY lines, then the probe log, then the TURN line;
9. `body.predict`;
10. `probe.send`, or else `board.send`;
11. `end_turn`.

No gc. The planner is chosen by `pol == &policy::QUEEN`.

Gate: `tools/cppport/replay.py` at **100%** of processes and turns on both corpora (DEBUG on and off). This is the turn-layer L3 checkpoint: report to the user and wait for go.

---

## Part C — Whole-bot gates and cutover (L4)

### Task 28: Lockstep and sandbox gates
- [ ] `lockstep.py --a lab/cppport/pyref --b bots/ourbot/cpp --vs lab/cppport/pyref` on every official and ladder map, both colours, seeds 1-3. Expected: all identical.
- [ ] Same against `--vs` botv7 (`tools/getbot.sh botv7 lab/opp/botv7`). Expected: all identical.
- [ ] `lockstep.py --a bots/ourbot/cpp --b bots/ourbot/cpp --vs bots/ourbot/cpp --sandbox-b` (native vs wasm32). Expected: all identical.
- [ ] `lab/cpucheck/run.py bots/ourbot/cpp lab/cppport/pyref --maps maps/around_unsw.map maps/australia.map maps/help.map maps/stronghold.map --seeds 1 --jobs 3 --tag cpp-port`. Expected: 0 hidden restarts for the C++ bot; report the maximum and median points per turn.
- [ ] A final whole-branch review by a fresh agent covering spec §1-§9. Write the report to `docs/specs/cpp-port/REPORT.md` with the user's request verbatim at the top.

### Task 29: Cutover (only after the user approves)
- [x] `git mv` the C++ sources into `bots/ourbot/` and `git rm` the Python modules and the Python tests. The Python stays in tag `v22`. Move `cpptests` paths, and update `run_tests.sh` to build and run the C++ tests.
- [x] Update `tools/getbot.sh` if needed (tags made before the cutover still unpack the Python version).
- [x] Re-run `replay.py` and `lockstep.py` from the new location: identical. (2026-10-04, branch `feat/cpp-cutover`: the tests went to `bots/ourbot/tests` as `.cp`/`.hh`, DECISIONS 26; getbot.sh needed no change.)
- [ ] Merge `feat/cpp-port` into main with `--no-ff`. Uploading is the user's call (`tools/submit.sh <name>`).

---

## Self-review notes

- **Spec coverage:**
  - §1 → Global Constraints + checklist item 10.
  - §2 → Tasks 10, 11, 27.
  - §3 → Tasks 9, 10.
  - §4 → Task 1 + 28.
  - §5 → Tasks 2-4, 7 + the checklist.
  - §6.1-6.9 → named in Tasks 2, 12-25.
  - §7.1 → Tasks 6-9, 12.
  - §7.2 → Task 10.
  - §7.3 → Tasks 11, 27.
  - §8 → the per-module procedure + checkpoints.
  - §9 → Review Focus + module hazards.
  - §11 → open decisions, asked of the user before Task 1.
- **Deliberate per-level specs:** Part B tasks name their functions and hazards. Each module's full spec is written in its Step 1 at that level, as the user asked ("specs in between at each level"), so these are not placeholders.
