// policy.py:78-81. hp:: are inline variables with constant initialisers (constant-initialised before
// any dynamic initialisation), so reading them here at static-init time is safe.
#include "policy.hpp"
#include "helper.hpp"
#include "hyperparameters.hpp"

namespace policy {

const Policy NORMAL{"NORMAL", true, true, hp::ROOM_TILES, true, true, 0, true, false, 0, false,
                    unswbc::Constants::VISION_RADIUS, true, false, true, hp::EXPLORE_ALLY_PENALTY};
const Policy QUEEN{"QUEEN", true, false, hp::QUEEN_ROOM_TILES, false, false, hp::QUEEN_FOG_TILES, false, true,
                   hp::QUEEN_UNSURE_EXTRA, true, hp::QUEEN_SPRINT_RADIUS, false, true, false, 0};

}  // namespace policy
