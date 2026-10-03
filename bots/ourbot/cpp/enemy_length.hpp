// Port of enemy_length.py (state only so far): length estimates for enemy dragons.
#pragma once
#include "pyutil.hpp"
#include <tuple>

namespace enemy_length {

// enemy_length.py:57-63. table: dragon id -> (last_seen, sure, est_length_min), insertion order.
class EnemyLengths {
public:
    PyDict<int, std::tuple<int, bool, int>> table;
};

inline EnemyLengths enemies;   // enemy_length.py:133

}  // namespace enemy_length
