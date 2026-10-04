// Port of config.py. DEBUG is true iff a debug.flag file exists in the start dir
// or one of its next 3 ancestors. Native: start dir = process cwd = bots/ourbot/.unswbc-build,
// so bots/ourbot/debug.flag is 1 parent up. Sandbox: cwd is "/", no flag -> false.
#include "config.hpp"
#include <filesystem>
#include <system_error>

namespace config {

bool _debug_enabled(const std::string& start_dir)
{
    namespace fs = std::filesystem;
    fs::path d = start_dir;
    std::error_code ec;
    for (int i = 0; i < 4; ++i) {            // start_dir plus up to 3 parents
        if (fs::exists(d / "debug.flag", ec)) return true;
        fs::path parent = d.parent_path();
        if (parent == d) break;              // reached the filesystem root
        d = parent;
    }
    return false;
}

bool DEBUG = false;

void init()
{
    std::error_code ec;
    DEBUG = _debug_enabled(std::filesystem::current_path(ec).string());
}

}  // namespace config
