// Port of main.py (spec docs/specs/2026-10-03-cpp-port.md §5, plan Task 27): the per-turn driver.
// Every turn: update the map (then, on the process's first turn, the parent's TASK word; then its symmetry
// mirror-fill and other dragons' body tracking), our body, enemy lengths and sonar intel, then this dragon's turn,
// then sonar (on a split turn the TASK word to the child last: spec docs/specs/2026-10-06-child-task.md).
//
// main.py's gc.disable/gc.freeze/gc.enable and the lazy planner imports (queen_turn / normal_turn, and safety
// under DEBUG) have no C++ equivalent and are dropped: both planners are linked in, and the one played is
// picked by the Policy's identity (pol is policy.QUEEN), as in Python.
// Since issue #9 (docs/specs/2026-10-04-first-turn-normal.md) the map is linked whole from the start and a
// process's first turn runs the same planner as every later turn.
// Spec 2026-10-09-pseudo-queen §1-§2, §4: every turn, before the sonar inbox, pseudoqueen::active is decided from the
// turn-start length (never in the queen's process). A pseudo turn plays pseudoqueen::execute_turn, logs role "PSEUDO",
// and reads / sends portal probes as the queen does (none); intel keeps the process's own policy (NORMAL).
#include "bodytrack.hpp"
#include "childtask.hpp"
#include "config.hpp"
#include "enemy_length.hpp"
#include "helper.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "normal_turn.hpp"
#include "policy.hpp"
#include "portalprobe.hpp"
#include "pseudoqueen.hpp"
#include "pyutil.hpp"
#include "queen_turn.hpp"
#include "safety.hpp"
#include "selfbody.hpp"
#include "symmetry.hpp"
#include <iostream>
#include <string>
#include <variant>

namespace {

// ct.output_log(*line) = print("LOG", *line) of a tuple of ints and strs: str() of each item, space-joined.
void print_log(const PyLogLine& line)
{
    std::string s = "LOG";
    for (const PyLogItem& it : line) {
        s += ' ';
        s += std::holds_alternative<int>(it) ? std::to_string(std::get<int>(it)) : std::get<std::string>(it);
    }
    std::cout << s << '\n';
}

using Planner = std::string (*)(unswbc::Controller&, const mapping::Map&, const selfbody::SelfBody&, int);

}  // namespace

int main()
{
    config::init();                                       // Python: config's import-time DEBUG check
    auto [ct, game] = unswbc::init();
    auto [w, h] = game.get_map_size();
    mapping::Map m(w, h);                                 // every row linked from the first turn (issue #9)
    selfbody::SelfBody body;
    const policy::Policy& pol = policy::for_id(ct.get_id());
    const bool is_queen = &pol == &policy::QUEEN;
    Planner planner;
    if (is_queen) {
        planner = queen_turn::execute_turn;
    } else {
        planner = normal_turn::execute_turn;
        normal_turn::unit_limit = game.get_unit_limit();  // pocket routes: "team below the unit limit"
    }
    static const std::string PSEUDO_ROLE = "PSEUDO";

    while (unswbc::update(ct, game)) {
        int now = game.get_round_num();
        // spec 2026-10-09-pseudo-queen §1: a long dragon after r440 plays the queen's turn (never the queen herself)
        pseudoqueen::active = !is_queen && pseudoqueen::is_pseudo(ct.get_id(), now, ct.get_length());
        const policy::Policy& probe_pol = pseudoqueen::active ? policy::QUEEN : pol;   // §4: no probes, as the queen
        const std::string& role = pseudoqueen::active ? PSEUDO_ROLE : pol.name;
        m.update(ct, now);                                // vision -> map (pearls, edges, other dragons)
        childtask::receive(ct, m, now);                   // first turn only: birth tile, the parent's TASK word
        symmetry::sym.update(m, now);                     // narrow down the map's symmetry; once known, mirror-fill
        bodytrack::update(m, now);                        // other dragons' cells -> the round each is free (vacate)
        body.update(ct, m);                               // last turn's prediction, checked -> self layer
        enemy_length::enemies.update(ct, m);              // enemy segments in view -> length estimates
        intel::board.update(ct, m, now, pol);             // sonar inbox -> queen position, enemy reports, merge, claims
        portalprobe::probe.read(ct, m, now, probe_pol);   // portal probes: walls / avoid / peers for this turn
        std::string did = pseudoqueen::active ? pseudoqueen::execute_turn(ct, m, body, now) : planner(ct, m, body, now);
        if (config::DEBUG) {
            for (const PyLogLine& line : safety::friendly_log) print_log(line);   // FRIENDLY <round> <idx> <x,y>
            safety::friendly_log.clear();
            for (const PyLogLine& line : portalprobe::probe.log) print_log(line);
            portalprobe::probe.log.clear();
            if (symmetry::sym.resolved_round == now)       // once: the turn the symmetry resolved
                ct.output_log("SYM", symmetry::NAMES[static_cast<std::size_t>(symmetry::sym.resolved())], now);
            if (symmetry::sym.off_round == now)            // once: a contradiction turned symmetry off
                ct.output_log("SYM", "none", now);
            ct.output_log("TURN", now, role, did);        // what the turn did: pearl, explore, fallback, split, ...
        }
        body.predict(ct, m);                              // replay this turn's action for next turn
        if (!portalprobe::probe.send(ct, m, body, now, probe_pol))   // next to a portal: probes only
            intel::board.send(ct, m, body, now, pol);     // one sonar word
        childtask::send(ct, m, body, now);                // a split turn: the TASK word out of our tail, sent last
        unswbc::end_turn();
    }
}
