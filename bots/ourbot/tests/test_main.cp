#include "check.hh"
#include <cstring>

// tests [name-substring]: the unit tests (run.sh)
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
