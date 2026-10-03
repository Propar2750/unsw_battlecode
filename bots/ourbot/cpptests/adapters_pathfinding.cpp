// Golden-case adapters for pathfinding (Task 14; module spec docs/specs/cpp-port/pathfinding.md).
#include "cases.hpp"
#include "mapping.hpp"
#include "pathfinding.hpp"
#include <optional>
#include <set>
#include <vector>

using mapping::Map;

REGISTER("pathfinding.free_steps", [](cases::CaseCtx& c) -> Val {
    return Val::integer(pathfinding::free_steps(c.int_arg(0)));
});

REGISTER("pathfinding.tiles_to_dirs", [](cases::CaseCtx& c) -> Val {
    return c.enc(pathfinding::tiles_to_dirs(c.arg<Map>(0), c.int_arg(1), c.arg<std::vector<int>>(2)));
});

REGISTER("pathfinding.torus_dist", [](cases::CaseCtx& c) -> Val {
    return Val::integer(pathfinding::torus_dist(c.arg<Map>(0), c.int_arg(1), c.int_arg(2)));
});
