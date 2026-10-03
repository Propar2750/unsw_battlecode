// Golden-case adapters for mapping (Task 13; module spec docs/specs/cpp-port/mapping.md).
#include "cases.hpp"
#include "helper.hpp"
#include "mapping.hpp"
#include <cstdint>
#include <tuple>
#include <vector>

using mapping::Map;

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
