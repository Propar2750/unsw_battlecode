// Spec docs/specs/2026-10-09-pseudo-queen.md: endgame pseudo queens (§1 who, §2 the turn).
#include "pseudoqueen.hpp"
#include "hyperparameters.hpp"

namespace pseudoqueen {

bool is_pseudo(int id, int now, int length)
{
    return hp::PSEUDO_QUEEN && id > 1 && now > hp::PSEUDO_QUEEN_ROUND && length > hp::PSEUDO_QUEEN_LENGTH;
}

}  // namespace pseudoqueen
