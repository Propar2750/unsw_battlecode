// Port of v22 tests/test_config.py (5 tests; 4 ported, 1 not ported: see NOT_PORTED).
#include "check.hh"
#include "config.hpp"
#include "pt_fake.hh"
#include <filesystem>
#include <fstream>

using namespace pt;
namespace fs = std::filesystem;

namespace {
// pytest's tmp_path: a fresh directory removed at scope end.
struct Tmp {
    fs::path path;
    Tmp()
    {
        std::string tmpl = (fs::temp_directory_path() / "ptcfgXXXXXX").string();
        path = ::mkdtemp(tmpl.data());
    }
    ~Tmp() { std::error_code ec; fs::remove_all(path, ec); }
};
void write_flag(const fs::path& dir) { std::ofstream(dir / "debug.flag"); }
}  // namespace

PT_TEST(config__test_debug_follows_marker_file)
{
    Tmp t;
    CHECK(config::_debug_enabled(t.path.string()) == false);
    write_flag(t.path);
    CHECK(config::_debug_enabled(t.path.string()) == true);
}

PT_TEST(config__test_debug_found_from_a_build_dir_up_to_three_parents)
{
    Tmp t;
    fs::path build_dir = t.path / "sub" / "build";
    fs::create_directories(build_dir);
    CHECK(config::_debug_enabled(build_dir.string()) == false);
    write_flag(t.path);
    CHECK(config::_debug_enabled(build_dir.string()) == true);
}

PT_TEST(config__test_debug_not_found_beyond_three_parents)
{
    Tmp t;
    fs::path deep_dir = t.path / "a" / "b" / "c" / "d" / "e";
    fs::create_directories(deep_dir);
    write_flag(t.path);
    CHECK(config::_debug_enabled(deep_dir.string()) == false);
}

PT_TEST(config__test_debug_is_a_bool)
{
    CHECK(config::DEBUG == true || config::DEBUG == false);
}
