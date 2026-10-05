// Function-call tracer for tools/matchdebug. Linked only into the traced build of a bot
// (clang++ -finstrument-functions-after-inlining ... trace_rt.cpp); never into a bot that is submitted.
//
// Every instrumented function entry/exit lands here. Calls are folded into a tree per call of main's direct
// children ("steps": map update, planner, sonar send, ...): siblings with the same function are merged, so a
// node holds a call count and the inclusive wall time. When a step returns, its tree is appended as one line
// to ./trace.jsonl (cwd = the run folder) and the tree is dropped:
//     [address, calls, nanoseconds, [children...]]
// Addresses are offsets from the image's load address, so `nm -n` on the binary names them. The harness
// reads the new lines after each ENDTURN: every step of a turn has returned by then (end_turn is called by
// main after the last one), and the step that blocks reading the next turn's input lands in the next turn.
//
// Edge cases:
// - Recursion deeper than MAX_DEPTH is folded into the node at MAX_DEPTH (counts and time still add up).
// - Functions the compiler inlined do not appear: they count as part of their caller.
// - main is found by its offset in ./trace.cfg (the harness writes it from nm). Static initialisers run before
//   main and are not recorded; main itself is never written (it does not return while the game runs).
#include <cstdint>
#include <cstdio>
#include <ctime>
#include <mach-o/dyld.h>
#include <vector>

#define NOINST __attribute__((no_instrument_function))

namespace {

constexpr int MAX_DEPTH = 48;

struct Node {
    std::uintptr_t fn;
    std::uint32_t calls;
    std::uint64_t ns;
    std::vector<int> kids;
};

struct State {
    std::vector<Node> nodes;
    std::vector<int> stack;          // node index per depth (depth 1 = a step)
    std::vector<std::uint64_t> t0;   // entry time per depth
    int depth = 0;                   // open instrumented calls
    int main_depth = -1;             // depth of main once entered; steps are at main_depth + 1
    std::uintptr_t main_off = ~std::uintptr_t{0};
    int overflow = 0;                // calls deeper than MAX_DEPTH currently open
    std::uintptr_t base = 0;
    FILE* out = nullptr;
};

State* st = nullptr;
bool busy = false;

NOINST std::uint64_t now_ns() { return clock_gettime_nsec_np(CLOCK_UPTIME_RAW); }

NOINST void write_node(FILE* f, const State& s, int i)
{
    const Node& n = s.nodes[static_cast<std::size_t>(i)];
    std::fprintf(f, "[%lu,%u,%llu,[", static_cast<unsigned long>(n.fn), n.calls, static_cast<unsigned long long>(n.ns));
    for (std::size_t k = 0; k < n.kids.size(); ++k) {
        if (k) std::fputc(',', f);
        write_node(f, s, n.kids[k]);
    }
    std::fputs("]]", f);
}

NOINST int child(State& s, int parent, std::uintptr_t fn)
{
    if (parent >= 0)
        for (int k : s.nodes[static_cast<std::size_t>(parent)].kids)
            if (s.nodes[static_cast<std::size_t>(k)].fn == fn) return k;
    s.nodes.push_back(Node{fn, 0, 0, {}});
    int idx = static_cast<int>(s.nodes.size()) - 1;
    if (parent >= 0) s.nodes[static_cast<std::size_t>(parent)].kids.push_back(idx);
    return idx;
}

}  // namespace

extern "C" NOINST void __cyg_profile_func_enter(void* fn, void*)
{
    if (busy) return;
    busy = true;
    if (!st) {
        st = new State();
        st->base = reinterpret_cast<std::uintptr_t>(_dyld_get_image_header(0));
        st->out = std::fopen("trace.jsonl", "w");
        st->stack.assign(MAX_DEPTH + 2, -1);
        st->t0.assign(MAX_DEPTH + 2, 0);
        if (FILE* cfg = std::fopen("trace.cfg", "r")) {      // line 1: main's offset, from nm
            unsigned long off = 0;
            if (std::fscanf(cfg, "%lx", &off) == 1) st->main_off = off;
            std::fclose(cfg);
        }
    }
    State& s = *st;
    std::uintptr_t f = reinterpret_cast<std::uintptr_t>(fn) - s.base;
    if (s.depth >= MAX_DEPTH) {
        ++s.overflow;
        busy = false;
        return;
    }
    ++s.depth;
    if (s.main_depth < 0) {          // before main (static initialisers) or main itself: not recorded
        if (f == s.main_off) s.main_depth = s.depth;
        busy = false;
        return;
    }
    const bool step = s.depth == s.main_depth + 1;
    if (step) s.nodes.clear();
    int idx = child(s, step ? -1 : s.stack[static_cast<std::size_t>(s.depth - 1)], f);
    s.nodes[static_cast<std::size_t>(idx)].calls++;
    s.stack[static_cast<std::size_t>(s.depth)] = idx;
    s.t0[static_cast<std::size_t>(s.depth)] = now_ns();
    busy = false;
}

extern "C" NOINST void __cyg_profile_func_exit(void*, void*)
{
    if (busy || !st) return;
    busy = true;
    State& s = *st;
    if (s.overflow > 0) {
        --s.overflow;
    } else if (s.depth > 0) {
        if (s.main_depth >= 0 && s.depth > s.main_depth) {
            int idx = s.stack[static_cast<std::size_t>(s.depth)];
            s.nodes[static_cast<std::size_t>(idx)].ns += now_ns() - s.t0[static_cast<std::size_t>(s.depth)];
            if (s.depth == s.main_depth + 1 && s.out) {
                write_node(s.out, s, idx);
                std::fputc('\n', s.out);
                std::fflush(s.out);
            }
        }
        --s.depth;
    }
    busy = false;
}
