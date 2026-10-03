#include "check.hpp"
#include "config.hpp"
#include <cstdlib>
#include <filesystem>
#include <fstream>

namespace fs = std::filesystem;

namespace {
struct TmpDir {
    fs::path path;
    TmpDir() {
        fs::create_directories("lab/cppport/tmp");
        std::string tmpl = (fs::current_path() / "lab/cppport/tmp/cfgXXXXXX").string();
        path = ::mkdtemp(tmpl.data());
    }
    ~TmpDir() { std::error_code ec; fs::remove_all(path, ec); }
};
void touch(const fs::path& p) { std::ofstream(p).put('\n'); }
}

TEST(config_no_flag_is_false) {
    TmpDir t;
    CHECK(!config::_debug_enabled(t.path.string()));
}

TEST(config_flag_in_start_dir) {
    TmpDir t;
    touch(t.path / "debug.flag");
    CHECK(config::_debug_enabled(t.path.string()));
}

TEST(config_flag_three_parents_up) {
    TmpDir t;
    fs::path deep = t.path / "a" / "b" / "c";
    fs::create_directories(deep);
    CHECK(!config::_debug_enabled(deep.string()));
    touch(t.path / "debug.flag");
    CHECK(config::_debug_enabled(deep.string()));
}

TEST(config_flag_four_parents_up_not_found) {
    TmpDir t;
    fs::path deep = t.path / "a" / "b" / "c" / "d";
    fs::create_directories(deep);
    touch(t.path / "debug.flag");
    CHECK(!config::_debug_enabled(deep.string()));
}

TEST(config_walk_stops_at_root) {
    CHECK(!config::_debug_enabled("/"));
    CHECK(!config::_debug_enabled("/nonexistent_dir_for_cpp_port_test"));
}
