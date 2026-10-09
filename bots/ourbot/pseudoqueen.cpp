// Spec docs/specs/2026-10-09-pseudo-queen.md: endgame pseudo queens (§1 who, §2 the turn).
#include "pseudoqueen.hpp"
#include "distress.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "merge.hpp"
#include "queen_turn.hpp"

namespace pseudoqueen {

bool is_pseudo(int id, int now, int length)
{
    return hp::PSEUDO_QUEEN && id > 1 && now > hp::PSEUDO_QUEEN_ROUND && length > hp::PSEUDO_QUEEN_LENGTH;
}

std::string execute_turn(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now)
{
    if (intel::board.distress_order.has_value()) {   // §2.1: as a normal dragon obeys (filtered in intel, §3)
        const std::string did = distress::obey(ct, m, body.tiles, *intel::board.distress_order, now);
        if (!did.empty()) return did;
    }
    if (merge::merging(now) && merge::suicide_now(ct, m, now)) return "merge-suicide";   // §2.2: still merges
    const unswbc::Position pos = ct.get_position();
    const int head = m.idx(pos.x, pos.y);
    const std::string did = queen_turn::_chain(ct, m, body, now, true);   // §2.3
    queen_turn::_early_distress(ct, m, body.tiles, head, now);
    return did;
}

}  // namespace pseudoqueen
