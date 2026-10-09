// Port of queen_turn.py: the queen's whole turn. Spec docs/specs/cpp-port/queen_turn.md.
// No state: POL (= policy::QUEEN) and _CODE_RANK are constants. Issue #9: no special first turn (first_turn,
// _first, _rest and _load_rest are gone); every turn, the first included, runs execute_turn's whole chain.
#pragma once
#include "helper.hpp"
#include "mapping.hpp"
#include "selfbody.hpp"
#include <string>
#include <vector>

namespace queen_turn {

std::string execute_turn(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body,
                         int now);                                                                       // :102
// execute_turn's chain without the early distress call: defense, step 1b split (before QUEEN_SPLIT_UNTIL_ROUND), route,
// pearl, remembered pearl, explore, idle, fallback, all under policy::QUEEN. pseudo = false is the real queen's chain,
// unchanged. pseudo = true (spec 2026-10-09-pseudo-queen §2.3, pseudoqueen::execute_turn): after defense, (a) a pocket
// tag (normal_turn::pocket_left > 0) is decremented and normal_turn::_in_pocket runs with policy::QUEEN and
// allow_pocket (its "route" / "split" returned; "" goes on, the tag cleared); (b) in the merge window,
// merge::walk ("merge-walk"); the route is routes::plan with allow_pocket and normal_turn's can_split_later
// (POCKET_ROUTES, below the unit limit, at most POCKET_MAX_UNITS dragons), sent by normal_turn::_send_route (claims,
// pocket tag); a pearl sprint claims its pearl (normal_turn::_claim). Step 1b never fires after r440 (round < 75).
std::string _chain(unswbc::Controller& ct, const mapping::Map& m, const selfbody::SelfBody& body, int now,
                   bool pseudo = false);
// Spec docs/specs/2026-10-05-queen-early-distress.md, run by execute_turn after its chain. If the action sent this
// turn (actions::_sent, not cleared) is a move: her body after it (each step through m.nbr from head, the tail kept
// on a step whose tile has a pearl) and, if movement::boxed_after, intel::board.call_distress at the new head. No
// call: a split or no action, head < 0, no tiles, or a step onto an unknown tile (nbr < 0, e.g. an unknown portal).
// DEBUG after a call: "QUEEN early distress <round> <id> <side>", or "... <round> none" when no ally is next to her.
void _early_distress(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head, int now);
bool _split_safe(const mapping::Map& m, const std::vector<int>& tiles, int head, int k, int now);       // :166
bool _idle(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head, int now,
           int heading);                                                                                 // :217
// Spec 2026-10-08-queen-fallback-escape-split: if fallback_dir's step lands on a certaintrap::tiles tile and
// movement::escape_split gives a k > 0 that may_split allows (the last slot too; not for a pseudo queen, spec
// 2026-10-09-pseudo-queen §4), she splits k, calls distress and returns "split" (DEBUG "QUEEN fallback <round> escape
// <k> <L>"); otherwise she takes the step ("fallback").
// The stay (spec 2026-10-09-queen-stay §S3): if stay::can and _split_safe(m, tiles, head, stay::K, now), the adjacent
// allies (stay::allies_next_to) go to fallback_dir as the stay's candidates; on STAY she splits 2 with a distress call
// naming the ally on the chosen side (stay::act "fallback") and returns "stay". No stay possible (length < 4, a -1
// tile, the last slot, an enemy reaching her tile, no adjacent ally): fallback_dir is asked as before.
std::string _fallback(unswbc::Controller& ct, const mapping::Map& m, const std::vector<int>& tiles, int head,
                      int now, int heading);                                                             // :281
int _least_risky(const mapping::Map& m, const std::vector<int>& tiles, int head, int now);              // :300

}  // namespace queen_turn
