#include "cases.hpp"
#include "check.hpp"
#include <cstring>

// tests [name-substring]             the unit tests (run.sh)
// tests --cases <prefix> | --list    the golden-case runner (cases.hpp)
int main(int argc, char** argv)
{
    if (argc > 1 && std::strncmp(argv[1], "--", 2) == 0) return cases::cli(argc, argv);
    int run = 0;
    for (auto& t : check::registry()) {
        if (argc > 1 && std::strstr(t.name, argv[1]) == nullptr) continue;
        t.fn();
        ++run;
    }
    std::fprintf(stderr, "%d tests, %d failed checks\n", run, check::failures);
    return check::failures == 0 ? 0 : 1;
}
