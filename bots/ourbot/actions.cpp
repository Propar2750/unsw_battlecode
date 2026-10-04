// Port of actions.py: the only way the bot sends an action. Each call records what it sent, then forwards
// to the helper (which prints the protocol line). Spec docs/specs/cpp-port/actions.md.
#include "actions.hpp"

namespace actions {

void move(unswbc::Controller& ct, unswbc::Direction d)
{
    _sent = Action{"move", {d}, 0};
    ct.make_move(d);
}

void moves(unswbc::Controller& ct, const std::vector<unswbc::Direction>& dirs)
{
    std::vector<unswbc::Direction> copy = dirs;       // dirs = list(dirs)
    _sent = Action{"move", copy, 0};
    ct.make_moves(copy);
}

void split(unswbc::Controller& ct, int k)
{
    _sent = Action{"split", {}, k};
    ct.do_split(k);
}

bool may_split(const unswbc::Controller& ct, int k, bool last_slot)
{
    return ct.can_split(k) && (last_slot || ct.get_unit_count() < ct.unit_limit - 1);
}

std::optional<Action> take()
{
    std::optional<Action> a = std::move(_sent);
    _sent.reset();
    return a;
}

}  // namespace actions
