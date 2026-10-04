// Port of enemy_length.py (state only so far): length estimates for enemy dragons.
#pragma once
#include "helper.hpp"
#include "mapping.hpp"
#include "pyutil.hpp"
#include <tuple>

namespace enemy_length {

// enemy_length.py:57-63. table: dragon id -> (last_seen, sure, est_length_min), insertion order.
class EnemyLengths {
public:
    PyDict<int, std::tuple<int, bool, int>> table;

    // enemy_length.py:62. An empty table (the default constructor does exactly that).
    EnemyLengths() = default;
    // enemy_length.py:66. Re-estimates every enemy dragon in view from m.enemy_view; ct is unused (as in Python).
    void update(unswbc::Controller& ct, mapping::Map& m);
};

inline EnemyLengths enemies;   // enemy_length.py:133

}  // namespace enemy_length
