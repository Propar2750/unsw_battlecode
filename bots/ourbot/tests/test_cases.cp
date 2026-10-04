// Golden-case runner tests (Task 12; spec §7.1, task-12-addendum.md). The fixture is
// bots/ourbot/tests/fixtures/cases/, written by tools/cppport/gen_cases_fixture.py from the real
// world.encode_world(). The test adapters are in a local registry, so `--cases` never sees them.
#include "cases.hh"
#include "check.hh"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>

// A test-only argument type whose decode works and whose encode throws (the round-trip re-encode).
struct Throwy {};
template <> struct cases::ArgCodec<Throwy> {
    static Throwy dec(const Val&, cases::CaseCtx&) { return Throwy{}; }
    static Val enc(const Throwy&, const world::Args&) { throw std::runtime_error("Throwy does not encode"); }
};

namespace {

const char* FIX = "bots/ourbot/tests/fixtures/cases";
bool board_bound = false;          // set by cpptests.board_ref: arg 0 was intel::board itself
bool enemies_separate = false;     // set by cpptests.inline_enemies: arg 0 was not enemy_length::enemies

Val echo(cases::CaseCtx& c)
{
    int x = c.int_arg(0);
    if (x < 0) throw std::invalid_argument("negative");
    hp::PEARL_RADIUS = 7;
    std::cout << "LOG echo " << x << "\n";
    return Val::integer(x + 1);
}

cases::Registry test_registry()
{
    cases::Registry r;
    r["cpptests.echo"] = echo;
    r["cpptests.raise_after"] = echo;
    r["cpptests.board_ref"] = [](cases::CaseCtx& c) -> Val {
        intel::Intel& b = c.arg<intel::Intel>(0);
        board_bound = &b == &intel::board;
        b.claim = 40;
        return Val::none();
    };
    r["cpptests.map_ref"] = [](cases::CaseCtx& c) -> Val {
        mapping::Map& m = c.arg<mapping::Map>(0);
        bool same = pathfinding::_cache_m == &m;
        m.my_length = 9;
        return Val::boolean(same);
    };
    r["cpptests.search_ref"] = [](cases::CaseCtx& c) -> Val {
        pathfinding::Search& s = c.arg<pathfinding::Search>(0);
        bool same = s.m != nullptr && s.m == pathfinding::_cache_m;
        return Val::tuple({Val::boolean(same), Val::integer(c.kw<int>("k"))});
    };
    r["cpptests.inline_enemies"] = [](cases::CaseCtx& c) -> Val {
        enemy_length::EnemyLengths& e = c.arg<enemy_length::EnemyLengths>(0);
        enemies_separate = &e != &enemy_length::enemies;
        e.table.set(7, std::tuple<int, bool, int>(3, true, 4));
        return Val::boolean(enemies_separate);
    };
    r["cpptests.untouched"] = [](cases::CaseCtx&) -> Val { return Val::none(); };
    r["cpptests.drop"] = [](cases::CaseCtx&) -> Val { return Val::none(); };
    r["cpptests.drop_all"] = [](cases::CaseCtx&) -> Val { return Val::none(); };
    r["cpptests.listed"] = [](cases::CaseCtx&) -> Val { return Val::none(); };
    r["cpptests.unlisted"] = [](cases::CaseCtx&) -> Val { return Val::none(); };
    return r;
}

struct Run { int code; std::string out; };
cases::Options fixture_options(const std::string& prefix)
{
    cases::Options o;
    o.prefix = prefix;
    o.roots = {FIX};
    o.blobs = {std::string(FIX) + "/blobs"};
    o.no_cases = std::string(FIX) + "/no_cases.txt";
    o.retired = "";                              // nothing retired unless a test says so
    return o;
}
Run run_with(const cases::Options& o, const cases::Registry& reg)
{
    std::ostringstream out;
    int code = cases::run(o, reg, out);
    return {code, out.str()};
}
Run run_fixture(const std::string& prefix, const cases::Registry& reg, bool strict = false)
{
    cases::Options o = fixture_options(prefix);
    o.strict = strict;
    return run_with(o, reg);
}
// --case <qualname>
Run run_exact(const std::string& qualname, const cases::Registry& reg, bool strict = false)
{
    cases::Options o = fixture_options(qualname);
    o.exact = true;
    o.strict = strict;
    return run_with(o, reg);
}
// a copy of the fixture blobs under lab/cppport/tmp (the worktree's own) with the default world's blob
// (BEFORE of every echo case) replaced by `bytes`
std::string blobs_with_bad_w0(const std::string& name, const std::string& bytes)
{
    namespace fs = std::filesystem;
    const fs::path dir = fs::path("lab/cppport/tmp") / name;
    fs::remove_all(dir);
    fs::create_directories(dir.parent_path());
    fs::copy(std::string(FIX) + "/blobs", dir, fs::copy_options::recursive);
    std::ofstream(dir / "26" / "26bd5387250395d90e25330cd64281f00baec41b.gz", std::ios::binary | std::ios::trunc) << bytes;
    return dir.string();
}
bool has(const std::string& text, const std::string& part) { return text.find(part) != std::string::npos; }

}  // namespace

TEST(cases_echo_counts_matches_and_names_the_world_field)
{
    const std::string before = world::encode_world();
    Run r = run_fixture("cpptests.echo", test_registry());
    CHECK_EQ(r.code, 1);
    CHECK(has(r.out, "cpptests.echo: 2/3 match, 0 dropped (3/0)\n"));
    CHECK(has(r.out, "fixture:echo_wrong_after"));
    CHECK(has(r.out, "world: first difference at hp.PEARL_RADIUS: python 6 | c++ 7"));
    CHECK(!has(r.out, "fixture:echo_match"));         // only the first mismatch is printed, and it is case 2
    CHECK(has(r.out, "result: python 2 | c++ 2"));
    CHECK_EQ(world::encode_world(), before);           // run() leaves the world as it found it
    if (r.code != 1) std::cerr << r.out;
}

TEST(cases_cpp_throw_where_python_returned_is_a_mismatch)
{
    cases::Registry reg;
    reg["cpptests.echo"] = [](cases::CaseCtx&) -> Val { throw std::runtime_error("boom"); };
    Run r = run_fixture("cpptests.echo", reg);
    CHECK_EQ(r.code, 1);
    CHECK(has(r.out, "cpptests.echo: 1/3 match, 0 dropped (3/0)\n"));   // only the Python raise matches
    CHECK(has(r.out, "fixture:echo_match"));
    CHECK(has(r.out, "c++ !raise (boom)"));
}

TEST(cases_unencodable_cpp_state_is_a_mismatch_never_a_raise)
{
    // a result the codec refuses must not pass as "C++ threw" where Python raised (case 3)
    cases::Registry reg;
    reg["cpptests.echo"] = [](cases::CaseCtx& c) -> Val {
        actions::Action a;
        a.kind = "bogus";
        return c.enc(a);
    };
    Run r = run_fixture("cpptests.echo", reg);
    CHECK_EQ(r.code, 1);
    CHECK(has(r.out, "cpptests.echo: 0/3 match, 0 dropped (3/0)\n"));
    CHECK(has(r.out, "adapter error: the result does not encode: world: action kind bogus"));
    // a world the codec refuses is a mismatch shown as its error, not a crash
    cases::Registry reg2;
    reg2["cpptests.echo"] = [](cases::CaseCtx& c) -> Val {
        safety::SafetyKey k;
        k.unseen_counts_as_room = true;           // never in a room key: the encoder throws
        safety::_safety_cache.set(k, safety::SafetyVal(std::tuple<int, int>(0, 0)));
        return Val::integer(c.int_arg(0) + 1);
    };
    Run w = run_fixture("cpptests.echo", reg2);
    CHECK_EQ(w.code, 1);
    CHECK(has(w.out, "cpptests.echo: 0/3 match, 0 dropped (3/0)\n"));
    CHECK(has(w.out, "<the C++ world does not encode: world: a room key has no unseen_counts_as_room>"));
    CHECK(safety::_safety_cache.size() == 0);    // run() put the world back
}

TEST(cases_encoder_throw_while_decoding_is_a_drop_never_a_raise)
{
    // echo case 3 is a Python raise with an unchanged world: a throw out of arg<T>'s re-encode must not
    // pass as "C++ threw"
    cases::Registry reg;
    reg["cpptests.echo"] = [](cases::CaseCtx& c) -> Val {
        (void)c.arg<Throwy>(0);
        throw std::runtime_error("unreached");
    };
    Run r = run_fixture("cpptests.echo", reg);
    CHECK_EQ(r.code, 1);
    CHECK(has(r.out, "cpptests.echo: 0/3 match, 3 dropped (3/0)\n"));
    CHECK(has(r.out, "first drop: fixture:echo_match: arg 0: the C++ codec can't re-encode it: Throwy does not encode"));
}

TEST(cases_world_singleton_argument_binds_the_global)
{
    board_bound = false;
    Run r = run_fixture("cpptests.board_ref", test_registry());
    CHECK_EQ(r.code, 0);
    CHECK(has(r.out, "cpptests.board_ref: 1/1 match, 0 dropped (1/0)\n"));
    CHECK(board_bound);
    if (r.code != 0) std::cerr << r.out;
}

TEST(cases_map_identity_through_args_and_implicit_maps)
{
    Run m = run_fixture("cpptests.map_ref", test_registry());
    CHECK_EQ(m.code, 0);
    CHECK(has(m.out, "cpptests.map_ref: 1/1 match, 0 dropped (1/0)\n"));
    if (m.code != 0) std::cerr << m.out;
    Run s = run_fixture("cpptests.search_ref", test_registry());
    CHECK_EQ(s.code, 0);
    CHECK(has(s.out, "cpptests.search_ref: 1/1 match, 0 dropped (1/0)\n"));
    if (s.code != 0) std::cerr << s.out;
}

TEST(cases_undecodable_world_is_dropped_and_reported)
{
    Run r = run_exact("cpptests.drop", test_registry());
    CHECK_EQ(r.code, 0);                               // one match, one drop: passes without --strict
    CHECK(has(r.out, "cpptests.drop: 1/2 match, 1 dropped (2/0)\n"));
    CHECK(has(r.out, "first drop: fixture:drop: BEFORE"));
    CHECK(has(r.out, "aliasing broken"));
    CHECK(!has(r.out, "cpptests.drop_all"));           // --case is exact
    Run s = run_exact("cpptests.drop", test_registry(), true);
    CHECK_EQ(s.code, 1);                               // --strict: a drop fails
    Run p = run_fixture("cpptests.drop", test_registry());
    CHECK(has(p.out, "cpptests.drop_all: 0/1 match, 1 dropped (1/0)\n"));   // --cases is a prefix
}

TEST(cases_function_with_cases_and_no_match_fails)
{
    Run r = run_exact("cpptests.drop_all", test_registry());
    CHECK_EQ(r.code, 1);                               // all dropped: nothing compared is no pass
    CHECK(has(r.out, "cpptests.drop_all: 0/1 match, 1 dropped (1/0)\n  first drop:"));
    CHECK(has(r.out, "  FAIL: no case matched\n"));
}

TEST(cases_missing_or_corrupt_blob_is_a_hard_error)
{
    namespace fs = std::filesystem;
    fs::create_directories("lab/cppport/tmp/empty_blobs");
    cases::Options o = fixture_options("cpptests.echo");
    o.blobs = {"lab/cppport/tmp/empty_blobs"};
    Run e = run_with(o, test_registry());
    CHECK_EQ(e.code, 1);
    CHECK(has(e.out, "cpptests.echo: case error: fixture:echo_match: BEFORE: blob 26bd5387250395d90e25330cd64281f00baec41b not found\n"));
    CHECK(has(e.out, ", 1 with errors;"));
    o.blobs = {blobs_with_bad_w0("blobs_plain", "@World{}")};          // not gzip
    Run p = run_with(o, test_registry());
    CHECK_EQ(p.code, 1);
    CHECK(has(p.out, "cpptests.echo: case error: fixture:echo_match: BEFORE: "));
    CHECK(has(p.out, "is not gzip"));
    std::ifstream real(std::string(FIX) + "/blobs/26/26bd5387250395d90e25330cd64281f00baec41b.gz", std::ios::binary);
    const std::string gz((std::istreambuf_iterator<char>(real)), std::istreambuf_iterator<char>());
    o.blobs = {blobs_with_bad_w0("blobs_truncated", gz.substr(0, gz.size() / 2))};
    Run t = run_with(o, test_registry());
    CHECK_EQ(t.code, 1);
    CHECK(has(t.out, "cpptests.echo: case error: fixture:echo_match: BEFORE: gzip error in "));
    if (e.code != 1 || p.code != 1 || t.code != 1) std::cerr << e.out << p.out << t.out;
}

TEST(cases_strict_fails_a_selected_case_file_without_adapter)
{
    Run r = run_fixture("cpptests.no_adapter", test_registry(), true);
    CHECK_EQ(r.code, 1);
    CHECK(has(r.out, "cpptests.no_adapter: no adapter registered yet (1 cases)\n"));
    Run x = run_exact("cpptests.no_adapter", test_registry(), true);
    CHECK_EQ(x.code, 1);
}

TEST(cases_no_adapter_listed_in_no_cases_is_skipped_and_unlisted_fails_strict)
{
    Run l = run_exact("cpptests.skip_listed", test_registry(), true);
    CHECK_EQ(l.code, 0);
    CHECK(has(l.out, "cpptests.skip_listed: skipped (no_cases.txt: test-only: case file without an adapter, cases not replayable)\n"));
    CHECK(!has(l.out, "no adapter registered yet"));
    Run u = run_exact("cpptests.no_adapter", test_registry(), true);
    CHECK_EQ(u.code, 1);
    CHECK(has(u.out, "cpptests.no_adapter: no adapter registered yet (1 cases)\n"));
}

TEST(cases_unread_argument_changed_by_python_is_a_mismatch)
{
    Run r = run_exact("cpptests.untouched", test_registry());
    CHECK_EQ(r.code, 1);
    CHECK(has(r.out, "cpptests.untouched: 0/1 match, 0 dropped (1/0)\n"));
    CHECK(has(r.out, "args after: first difference at args[0]: python [1,2,3] | c++ [1,2]"));
}

TEST(cases_raise_with_a_different_after_world_is_a_mismatch)
{
    Run r = run_exact("cpptests.raise_after", test_registry());
    CHECK_EQ(r.code, 1);
    CHECK(has(r.out, "cpptests.raise_after: 0/1 match, 0 dropped (1/0)\n"));
    CHECK(has(r.out, "result: python !raise ValueError | c++ !raise (negative)"));
    CHECK(has(r.out, "world: first difference at hp.PEARL_RADIUS: python 7 | c++ 5"));
}

TEST(cases_inline_object_of_a_singleton_type_stays_separate)
{
    enemies_separate = false;
    Run r = run_exact("cpptests.inline_enemies", test_registry());
    CHECK_EQ(r.code, 0);
    CHECK(has(r.out, "cpptests.inline_enemies: 1/1 match, 0 dropped (1/0)\n"));
    CHECK(enemies_separate);
    CHECK(enemy_length::enemies.table.size() == 0);
    if (r.code != 0) std::cerr << r.out;
}

TEST(cases_without_adapter_and_adapters_without_cases)
{
    Run n = run_fixture("cpptests.no_adapter", test_registry());
    CHECK_EQ(n.code, 0);
    CHECK(has(n.out, "cpptests.no_adapter: no adapter registered yet (1 cases)\n"));
    Run u = run_fixture("cpptests.unlisted", test_registry());
    CHECK_EQ(u.code, 1);
    CHECK(has(u.out, "cpptests.unlisted: 0 cases, not in no_cases.txt\n"));
    Run l = run_fixture("cpptests.listed", test_registry());
    CHECK_EQ(l.code, 0);
    CHECK(has(l.out, "cpptests.listed: 0 cases (no_cases.txt: test-only: registered with no cases and listed here)\n"));
    Run z = run_fixture("nothing.matches", test_registry());
    CHECK_EQ(z.code, 1);                               // an empty selection never passes
}

TEST(cases_stdout_lines_follow_the_tracer_tee)
{
    using V = std::vector<std::string>;
    CHECK(cases::stdout_lines("") == V{});
    CHECK(cases::stdout_lines("a\n") == V{"a"});
    CHECK(cases::stdout_lines("a\nb") == (V{"a", "b"}));     // a final partial line is kept
    CHECK(cases::stdout_lines("\n") == V{""});
    CHECK(cases::stdout_lines("a\n\nb\n") == (V{"a", "", "b"}));
}

TEST(cases_list_and_global_register)
{
    cases::Options o;
    o.roots = {FIX};
    std::ostringstream out;
    cases::list(o, test_registry(), out);
    CHECK(has(out.str(), "cpptests.echo\t3\n"));
    CHECK(has(out.str(), "cpptests.listed\t0\n"));
    CHECK(cases::registry().count("mapping.pack_occ") == 1);  // adapters_mapping.cp, through REGISTER
}

// The cached_twin rule: an adapter that finds a twin is run both ways, each from a clean BEFORE; the case
// passes if either interpretation matches. Here the cached interpretation is wrong and the fresh one right.
TEST(cases_twin_case_passes_when_the_fresh_interpretation_matches)
{
    int calls = 0, fresh_calls = 0;
    cases::Registry reg;
    reg["cpptests.echo"] = [&](cases::CaseCtx& c) -> Val {
        ++calls;
        c.note_twin();
        if (c.fresh_twin()) {
            ++fresh_calls;
            return echo(c);
        }
        hp::PEARL_RADIUS = 99;                     // the wrong interpretation dirties the world too
        return Val::integer(c.int_arg(0) + 5);
    };
    Run r = run_fixture("cpptests.echo", reg);
    CHECK(has(r.out, "cpptests.echo: 2/3 match, 0 dropped (3/0)\n"));   // same as the plain adapter
    CHECK_EQ(calls, 6);                            // each of the 3 cases ran both ways (case 3 raises in both)
    CHECK_EQ(fresh_calls, 3);
    // neither interpretation right: still a mismatch, reported from the first (cached) run
    cases::Registry bad;
    bad["cpptests.echo"] = [](cases::CaseCtx& c) -> Val {
        c.note_twin();
        return Val::integer(c.int_arg(0) + 5);
    };
    Run b = run_fixture("cpptests.echo", bad);
    CHECK_EQ(b.code, 1);
    CHECK(has(b.out, "cpptests.echo: 0/3 match, 0 dropped (3/0)\n"));
}

// retired.txt: an `all` line retires a case file without reading it, adapter or not (no "no adapter" under
// --strict); a BEFORE-field line retires only the cases whose BEFORE world has that value, an args~ line only
// those whose ARGS text contains its text; a `*` line is the rule of every function without its own. Retired
// cases are
// never run, never drops, and counted; a function whose every case is retired passes, one with cases left
// must still match one of them; a malformed line is a hard error.
TEST(cases_retired_cases_are_counted_and_never_run)
{
    namespace fs = std::filesystem;
    fs::create_directories("lab/cppport/tmp");
    auto with_retired = [](const std::string& prefix, const std::string& text) {
        const std::string path = "lab/cppport/tmp/retired_test.txt";
        std::ofstream(path, std::ios::trunc) << text;
        cases::Options o = fixture_options(prefix);
        o.exact = true;
        o.strict = true;
        o.retired = path;
        return o;
    };
    Run n = run_with(with_retired("cpptests.no_adapter", "# a comment\ncpptests.no_adapter all gone on purpose\n"),
                     test_registry());
    CHECK_EQ(n.code, 0);
    CHECK(has(n.out, "cpptests.no_adapter: 1 cases retired (retired.txt: gone on purpose)\n"));
    CHECK(has(n.out, " 0 dropped (strict), 1 retired, 0 with errors; 0 case files without an adapter\n"));
    int calls = 0;
    cases::Registry counting;
    counting["cpptests.echo"] = [&](cases::CaseCtx&) -> Val { ++calls; throw std::runtime_error("ran"); };
    Run e = run_with(with_retired("cpptests.echo", "cpptests.echo normal_turn._first=T first-turn cases\n"), counting);
    CHECK_EQ(e.code, 0);                               // every case retired: no "no case matched"
    CHECK(has(e.out, "cpptests.echo: 0/0 match, 0 dropped, 3 retired (3/0)\n  retired (retired.txt: first-turn cases)\n"));
    CHECK(has(e.out, "total: 1 functions, 0/0 match, 0 mismatched, 0 dropped (strict), 3 retired,"));
    CHECK_EQ(calls, 0);
    Run f = run_with(with_retired("cpptests.echo", "cpptests.echo normal_turn._first=F not these\n"), test_registry());
    CHECK_EQ(f.code, 1);                               // no BEFORE has the value: all run, as without the line
    CHECK(has(f.out, "cpptests.echo: 2/3 match, 0 dropped (3/0)\n"));
    Run a = run_with(with_retired("cpptests.echo", "cpptests.echo args~((5,) the args-5 case\n"), test_registry());
    CHECK_EQ(a.code, 1);                               // echo_match retired; echo_wrong_after still mismatches
    CHECK(has(a.out, "cpptests.echo: 1/2 match, 0 dropped, 1 retired (3/0)\n"));
    Run star = run_with(with_retired("cpptests.echo", "* args~((5,) any function\n"), test_registry());
    CHECK(has(star.out, "cpptests.echo: 1/2 match, 0 dropped, 1 retired (3/0)\n"));
    Run own = run_with(with_retired("cpptests.echo", "* args~((5,) any function\ncpptests.echo args~((1,) its own\n"),
                       test_registry());
    CHECK_EQ(own.code, 0);                             // its own line wins: echo_wrong_after retired, echo_match runs
    CHECK(has(own.out, "cpptests.echo: 2/2 match, 0 dropped, 1 retired (3/0)\n"));
    Run d = run_with(with_retired("cpptests.drop", "cpptests.drop pearls.claimed=&intel.claimed the match\n"),
                     test_registry());
    CHECK_EQ(d.code, 1);                               // the one left is a drop: nothing matched
    CHECK(has(d.out, "cpptests.drop: 0/1 match, 1 dropped, 1 retired (2/0)\n"));
    CHECK(has(d.out, "  FAIL: no case matched\n"));
    for (const char* bad : {"cpptests.echo all\n", "cpptests.echo first_turn why\n", "cpptests.echo .x=T why\n",
                            "cpptests.echo a.=T why\n", "cpptests.echo a.b= why\n", "cpptests.echo args~ why\n", "* all why\n",
                            "cpptests.echo all a\ncpptests.echo all b\n"}) {
        Run b = run_with(with_retired("cpptests.echo", bad), test_registry());
        CHECK_EQ(b.code, 1);
        CHECK(has(b.out, "error: lab/cppport/tmp/retired_test.txt: "));
    }
    cases::Options missing = fixture_options("cpptests.echo");
    missing.retired = "lab/cppport/tmp/no_such_retired.txt";
    Run m = run_with(missing, test_registry());
    CHECK_EQ(m.code, 1);
    CHECK(has(m.out, "error: cannot read lab/cppport/tmp/no_such_retired.txt\n"));
}

// The v22-only world fields (world.hh) aren't compared in AFTER: a C++ world that differs from Python's only
// there still matches; anywhere else it is still a mismatch.
TEST(cases_v22_only_fields_are_not_compared_after_the_call)
{
    cases::Registry reg;
    reg["cpptests.echo"] = [](cases::CaseCtx& c) -> Val {
        world::v22_only.nt_rest = true;          // Python's AFTER has F
        world::v22_only.first_turn_rows = 9;
        return echo(c);
    };
    Run r = run_fixture("cpptests.echo", reg);
    CHECK(has(r.out, "cpptests.echo: 2/3 match, 0 dropped (3/0)\n"));   // as with the plain echo adapter
    CHECK(has(r.out, "world: first difference at hp.PEARL_RADIUS: python 6 | c++ 7"));
    CHECK(!world::v22_only.nt_rest);             // run() put the world back
}
