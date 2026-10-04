// Port of v22 tests/test_no_raw_sends.py (1 test; 1 ported, 0 not ported: see NOT_PORTED).
// Guard: every action goes through actions.cpp, or the body tracker silently drifts. Scans the bot's own
// .cpp/.hpp (not tests/, docs/, build dirs) for raw sends outside actions.* and helper.*.
#include "check.hh"
#include "pt_fake.hh"
#include <filesystem>
#include <fstream>
#include <regex>
#include <string>
#include <vector>

PT_TEST(no_raw_sends__test_no_raw_sends_outside_actions)
{
    namespace fs = std::filesystem;
    const std::regex pattern(R"(make_move|make_moves|do_split|cout\s*<<\s*"(MOVE|SPLIT))");
    const std::vector<std::string> allowed{"actions.cpp", "actions.hpp", "helper.cpp", "helper.hpp"};
    std::vector<std::string> offenders;
    std::size_t scanned = 0;
    for (const auto& e : fs::directory_iterator("bots/ourbot")) {   // tests run from the repo root
        if (!e.is_regular_file()) continue;
        const std::string name = e.path().filename().string();
        const std::string ext = e.path().extension().string();
        if ((ext != ".cpp" && ext != ".hpp") || std::find(allowed.begin(), allowed.end(), name) != allowed.end())
            continue;
        ++scanned;
        std::ifstream f(e.path());
        std::string line;
        for (int n = 1; std::getline(f, line); ++n)
            if (std::regex_search(line, pattern)) offenders.push_back(name + ":" + std::to_string(n) + ": " + line);
    }
    CHECK(scanned > 10u);   // the scan found the bot's sources
    CHECK_EQ(offenders, pt::Strs{});
}
