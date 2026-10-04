// Port of main.py (spec docs/specs/2026-10-03-cpp-port.md §5, plan Task 27): the per-turn driver.
// Every turn: update the map, our body, enemy lengths and sonar intel, then this dragon's turn, then sonar.
//
// main.py's gc.disable/gc.freeze/gc.enable and the lazy planner imports (queen_turn / normal_turn, and safety
// under DEBUG) have no C++ equivalent and are dropped: both planners are linked in, and the one played is
// picked by the Policy's identity (pol is policy.QUEEN), as in Python.
#include "config.hpp"
#include "enemy_length.hpp"
#include "helper.hpp"
#include "hyperparameters.hpp"
#include "intel.hpp"
#include "mapping.hpp"
#include "normal_turn.hpp"
#include "policy.hpp"
#include "portalprobe.hpp"
#include "pyutil.hpp"
#include "queen_turn.hpp"
#include "safety.hpp"
#include "selfbody.hpp"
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
    mapping::Map m(w, h, true);                           // lazy nbr
    selfbody::SelfBody body;
    const policy::Policy& pol = policy::for_id(ct.get_id());
    const std::string& role = pol.name;
    Planner planner;
    if (&pol == &policy::QUEEN) {
        planner = queen_turn::execute_turn;
    } else {
        planner = normal_turn::execute_turn;
        normal_turn::unit_limit = game.get_unit_limit();  // pocket routes: "team below the unit limit"
    }

    bool first = true;
    while (unswbc::update(ct, game)) {
        int now = game.get_round_num();
        if (!m.complete) {                                // lazy nbr: the band round the head first, the rest next turn
            if (first)
                m.build_rows(ct.get_position().y, hp::FIRST_TURN_ROWS);
            else
                m.build_all();
        }
        first = false;
        m.update(ct, now);                                // vision -> map (pearls, edges, other dragons)
        body.update(ct, m);                               // last turn's prediction, checked -> self layer
        enemy_length::enemies.update(ct, m);              // enemy segments in view -> length estimates
        intel::board.update(ct, m, now, pol);             // sonar inbox -> queen position, enemy reports, merge, claims
        portalprobe::probe.read(ct, m, now, pol);         // portal probes: walls / avoid / peers for this turn
        std::string did = planner(ct, m, body, now);
        if (config::DEBUG) {
            for (const PyLogLine& line : safety::friendly_log) print_log(line);   // FRIENDLY <round> <idx> <x,y>
            safety::friendly_log.clear();
            for (const PyLogLine& line : portalprobe::probe.log) print_log(line);
            portalprobe::probe.log.clear();
            ct.output_log("TURN", now, role, did);        // what the turn did: pearl, explore, fallback, split, ...
        }
        body.predict(ct, m);                              // replay this turn's action for next turn
        if (!portalprobe::probe.send(ct, m, body, now, pol))   // next to a portal: probes only
            intel::board.send(ct, m, body, now, pol);     // one sonar word
        unswbc::end_turn();
    }
}
