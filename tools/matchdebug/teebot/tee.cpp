// Tee bot for `python -m tools.matchdebug selftest`: runs the compiled bot named in ../tee.cfg (line 1) and
// records the exact stdin the engine wrote to this process in <line 2>/<pid>.in. Local, non-sandboxed runs
// only. The engine hands bots an empty environment and runs a native C++ bot in <bot dir>/.unswbc-build, so
// the settings come from tee.cfg, which selftest writes next to a temporary copy of this file.
// Two pumps: engine -> (log, child) on a thread, child -> engine on the main thread, raw bytes, so the wrapper
// never has to understand the protocol.
#include <cstdio>
#include <fstream>
#include <string>
#include <thread>
#include <unistd.h>
#include <sys/wait.h>

int main()
{
    std::ifstream cfg("../tee.cfg");
    std::string bin, dir;
    std::getline(cfg, bin);
    std::getline(cfg, dir);
    int to_child[2], from_child[2];
    if (pipe(to_child) || pipe(from_child)) return 1;
    pid_t pid = fork();
    if (pid == 0) {
        dup2(to_child[0], 0);
        dup2(from_child[1], 1);
        close(to_child[1]);
        close(from_child[0]);
        if (chdir(dir.c_str())) _exit(1);
        execl(bin.c_str(), bin.c_str(), (char*)nullptr);
        _exit(127);
    }
    close(to_child[0]);
    close(from_child[1]);
    std::string log_path = dir + "/" + std::to_string(getpid()) + ".in";
    std::thread in([&] {
        FILE* log = std::fopen(log_path.c_str(), "w");
        char buf[65536];
        for (ssize_t n; (n = read(0, buf, sizeof buf)) > 0;) {
            std::fwrite(buf, 1, static_cast<size_t>(n), log);
            std::fflush(log);
            if (write(to_child[1], buf, static_cast<size_t>(n)) != n) break;
        }
        std::fclose(log);
        close(to_child[1]);
    });
    in.detach();
    char buf[65536];
    for (ssize_t n; (n = read(from_child[0], buf, sizeof buf)) > 0;)
        if (write(1, buf, static_cast<size_t>(n)) != n) break;
    int status = 0;
    waitpid(pid, &status, 0);
    return 0;
}
