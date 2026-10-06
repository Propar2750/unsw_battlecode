// Port of splitting.py (spec docs/specs/cpp-port/splitting.md): when a dragon splits and how big the child is.
#pragma once
#include "helper.hpp"
#include "mapping.hpp"
#include "policy.hpp"
#include "selfbody.hpp"
#include <functional>
#include <set>
#include <vector>

namespace splitting {

// splitting.py:29. Segments to split off this turn, or 0. Logs under DEBUG. Rule 1 is unconditional again (spec
// 2026-10-06-child-task revision 5): no child-task ray gate; the TASK word goes out only if a sure ray reaches the
// child (childtask::send). The split-trap check (issue #28) still runs.
int decide(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now, const policy::Policy& pol);
// splitting.py:64. A pearl will be on idx when the child arrives in round `arrive`.
bool is_candidate(const mapping::Map& m, int idx, int now, int arrive);
// splitting.py:78. Rule E's H.
int head_pearls(const mapping::Map& m, const std::vector<int>& tiles, int head, int now, int length);
// splitting.py:100. Rule E's T.
int tail_pearls(const mapping::Map& m, const std::vector<int>& tiles, int now, int k);
// splitting.py:121. The most pearls (eats(tile) per tile) on any path of up to depth steps from start.
int _most_pearls(const mapping::Map& m, int start, const std::vector<int>& body, const std::set<int>& blocked, int depth,
                 int now, const std::function<int(int)>& eats, const std::function<bool(int, int, int)>& ok);

}  // namespace splitting
