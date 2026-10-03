// Port of merge.py (merging only so far). Spec docs/specs/cpp-port/merge.md.
#include "merge.hpp"
#include "helper.hpp"
#include "hyperparameters.hpp"

namespace merge {

bool merging(int now)
{
    return now >= unswbc::Constants::MAX_ROUNDS - hp::MERGE_ROUNDS;
}

}  // namespace merge
