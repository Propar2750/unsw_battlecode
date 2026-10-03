// Golden-case adapters for mapping (Task 13; module spec docs/specs/cpp-port/mapping.md).
#include "cases.hpp"
#include "helper.hpp"
#include "mapping.hpp"
#include <cstdint>
#include <tuple>
#include <vector>

using mapping::Map;

// Positional i, else keyword `name` (the tests pass now= / max_age= by keyword).
static int int_param(cases::CaseCtx& c, int i, const char* name)
{
    return c.n_args() > i ? c.int_arg(i) : c.kw<int>(name);
}

REGISTER("mapping.pack_occ", [](cases::CaseCtx& c) -> Val {
    return Val::integer(mapping::pack_occ(c.int_arg(0), c.int_arg(1), c.int_arg(2), c.int_arg(3)));
});

REGISTER("mapping.unpack_occ", [](cases::CaseCtx& c) -> Val {
    const auto [team, is_head, d, id] = mapping::unpack_occ(c.int_arg(0));
    return Val::tuple({Val::integer(team), Val::integer(is_head), Val::integer(d), Val::integer(id)});
});

// _build_enum_maps builds test-only helper-enum tables (_DIR_MAP, _TEAM_MAP, _EDGE_MAP, _DIR_LIST) that the
// world excludes; C++ has no such globals (spec §5: one update path). A no-op returning None, as Python returns.
REGISTER("mapping._build_enum_maps", [](cases::CaseCtx&) -> Val { return Val::none(); });

REGISTER("mapping.Map.__init__", [](cases::CaseCtx& c) -> Val {
    const int w = c.int_arg(1), h = c.int_arg(2);
    bool lazy = false;
    if (c.n_args() > 3) lazy = c.bool_arg(3);
    else if (c.has_kw("lazy")) lazy = c.kw<bool>("lazy");
    c.init_self(Map(w, h, lazy));
    return Val::none();
});

REGISTER("mapping.Map.idx", [](cases::CaseCtx& c) -> Val {
    return Val::integer(c.arg<Map>(0).idx(c.int_arg(1), c.int_arg(2)));
});

REGISTER("mapping.Map.xy", [](cases::CaseCtx& c) -> Val {
    return c.enc(c.arg<Map>(0).xy(c.int_arg(1)));
});

REGISTER("mapping.Map.geo", [](cases::CaseCtx& c) -> Val {
    return Val::integer(c.arg<Map>(0).geo(c.int_arg(1)));
});

REGISTER("mapping.Map.build_rows", [](cases::CaseCtx& c) -> Val {
    c.arg<Map>(0).build_rows(c.int_arg(1), c.int_arg(2));
    return Val::none();
});

REGISTER("mapping.Map.build_all", [](cases::CaseCtx& c) -> Val {
    c.arg<Map>(0).build_all();
    return Val::none();
});

// Python's ids (range(n) / list(range(n)), recorded as a list) is always 0..n-1 in the bot; the C++
// _build_row takes ids[k] == k, so any other ids can't be expressed: an AdapterError (a loud mismatch).
REGISTER("mapping.Map._build_row", [](cases::CaseCtx& c) -> Val {
    Map& m = c.arg<Map>(0);
    const int y = c.int_arg(1);
    const std::vector<int>& ids = c.arg<std::vector<int>>(2);
    if (static_cast<int>(ids.size()) != m.n) throw cases::AdapterError{"_build_row: ids is not range(n)"};
    for (int k = 0; k < m.n; ++k)
        if (ids[static_cast<std::size_t>(k)] != k) throw cases::AdapterError{"_build_row: ids is not range(n)"};
    m._build_row(y);
    return Val::none();
});

REGISTER("mapping.Map._build_rows_of", [](cases::CaseCtx& c) -> Val {
    Map& m = c.arg<Map>(0);
    std::vector<int> tiles;
    for (int i = 1; i < c.n_args(); ++i) tiles.push_back(c.int_arg(i));
    m._build_rows_of(tiles);
    return Val::none();
});

REGISTER("mapping.Map.set_edge", [](cases::CaseCtx& c) -> Val {
    c.arg<Map>(0).set_edge(c.int_arg(1), c.int_arg(2), c.int_arg(3), c.int_arg(4));
    return Val::none();
});

REGISTER("mapping.Map._register_portal", [](cases::CaseCtx& c) -> Val {
    c.arg<Map>(0)._register_portal(c.int_arg(1), c.int_arg(2), c.int_arg(3), c.int_arg(4));
    return Val::none();
});

REGISTER("mapping.Map._link_portal_pair", [](cases::CaseCtx& c) -> Val {
    c.arg<Map>(0)._link_portal_pair(c.int_arg(1), c.int_arg(2), c.int_arg(3));
    return Val::none();
});

REGISTER("mapping.Map.probable_pearl", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(c.arg<Map>(0).probable_pearl(int_param(c, 1, "idx"), int_param(c, 2, "now")));
});

REGISTER("mapping.Map.is_self", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(c.arg<Map>(0).is_self(c.int_arg(1)));
});

REGISTER("mapping.Map.self_index", [](cases::CaseCtx& c) -> Val {
    return Val::integer(c.arg<Map>(0).self_index(c.int_arg(1)));
});

REGISTER("mapping.Map.is_friend", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(c.arg<Map>(0).is_friend(int_param(c, 1, "idx"), int_param(c, 2, "now"), int_param(c, 3, "max_age")));
});

REGISTER("mapping.Map.is_enemy", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(c.arg<Map>(0).is_enemy(int_param(c, 1, "idx"), int_param(c, 2, "now"), int_param(c, 3, "max_age")));
});

REGISTER("mapping.Map.blocked_by_dragon", [](cases::CaseCtx& c) -> Val {
    return Val::boolean(c.arg<Map>(0).blocked_by_dragon(int_param(c, 1, "idx"), int_param(c, 2, "now"), int_param(c, 3, "max_age")));
});

// Both Python update paths (the raw lines and _update_objects, the tests' FakeCt) run the one C++
// Map::update (spec §5; controller ruling for Task 13).
static Val update_adapter(cases::CaseCtx& c)
{
    Map& m = c.arg<Map>(0);
    unswbc::Controller& ct = c.arg<unswbc::Controller>(1);
    m.update(ct, c.int_arg(2));
    return Val::none();
}
REGISTER("mapping.Map.update", update_adapter);
REGISTER("mapping.Map._update_objects", update_adapter);
