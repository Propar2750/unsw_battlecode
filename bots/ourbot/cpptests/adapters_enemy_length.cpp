// Golden-case adapters for enemy_length.py (spec docs/specs/cpp-port/enemy_length.md).
#include "cases.hpp"
#include "enemy_length.hpp"

REGISTER("enemy_length.EnemyLengths.__init__", [](cases::CaseCtx& c) -> Val {
    c.init_self(enemy_length::EnemyLengths());
    return Val::none();
});

REGISTER("enemy_length.EnemyLengths.update", [](cases::CaseCtx& c) -> Val {
    // update never reads ct (enemy_length.py:66), so the recorded Controller is left unrequested (re-emitted
    // as recorded) and a dummy is passed: decoding it throws "duplicate tile position" on boards narrower
    // than the window, where the C++ helper's Vision refuses repeated tiles but Python's allows them.
    unswbc::Controller dummy(0, unswbc::Team::A, unswbc::Direction::NORTH, unswbc::Vision(), 1);
    c.arg<enemy_length::EnemyLengths>(0).update(dummy, c.arg<mapping::Map>(2));
    return Val::none();
});
