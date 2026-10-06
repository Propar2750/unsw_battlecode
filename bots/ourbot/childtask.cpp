// The child task. Spec docs/specs/2026-10-06-child-task.md §3-4.
#include "childtask.hpp"
#include "communication.hpp"
#include "config.hpp"
#include "fogclusters.hpp"
#include "hyperparameters.hpp"
#include "movement.hpp"
#include "symmetry.hpp"
#include <optional>
#include <string>
#include <variant>

namespace childtask {

namespace {
// "x,y" of tile t, or "none"
std::string xy_or_none(const mapping::Map& m, int t) { return t >= 0 ? m.xy_str(t) : "none"; }
}  // namespace

void reset()
{
    listened = false;
    target = -1;
    birth_round = -1;
}

int facing(const mapping::Map& m, const std::vector<int>& body)
{
    if (body.size() < 2) return -1;
    const int head = body[body.size() - 1], neck = body[body.size() - 2];
    if (head < 0 || neck < 0) return -1;
    for (int d = 0; d < 4; ++d)
        if (m.nbr[static_cast<std::size_t>(neck * 4 + d)] == head) return d;
    return -1;
}

std::uint64_t word(const mapping::Map& m, int candidates, int t)
{
    const int mask = candidates == 0 ? 0b111 : candidates;
    if (t < 0) return communication::encode_task(mask, false, 0, 0);
    return communication::encode_task(mask, true, t % m.w, t / m.w);
}

bool send(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now)
{
    if (!hp::CHILD_TASK || !body.last_action || body.last_action->kind != "split") return false;
    const int d = body.predicted ? facing(m, *body.predicted) : -1;
    if (d < 0) {
        if (config::DEBUG) ct.output_log("TASK nofacing", now);
        return false;
    }
    const fogclusters::Target t = fogclusters::target(m, body.predicted->back(), symmetry::sym.resolved());
    const int mask = symmetry::sym.candidates == 0 ? 0b111 : symmetry::sym.candidates;
    ct.send_sonar(movement::DIRS[static_cast<std::size_t>((d + 2) & 3)], word(m, symmetry::sym.candidates, t.tile));
    if (config::DEBUG) ct.output_log("TASK sent", t.k, xy_or_none(m, t.tile), mask);
    return true;
}

void receive(unswbc::Controller& ct, const mapping::Map& m, int now)
{
    if (listened) return;
    listened = true;
    for (std::uint64_t w : ct.get_sonar_messages()) {
        const std::optional<communication::Decoded> dec = communication::decode(w);
        if (!dec || !std::holds_alternative<communication::TaskMsg>(*dec)) continue;
        const communication::TaskMsg& msg = std::get<communication::TaskMsg>(*dec);
        const int both = symmetry::sym.candidates & msg.mask;
        if (both != 0) symmetry::sym.candidates = both;   // 0: a contradiction, keep our own
        if (msg.has && msg.x < m.w && msg.y < m.h) {
            target = m.idx(msg.x, msg.y);
            birth_round = now;
        }
        if (config::DEBUG) ct.output_log("TASK heard", msg.mask, xy_or_none(m, target));
        return;
    }
    if (config::DEBUG) ct.output_log("TASK none");
}

}  // namespace childtask
