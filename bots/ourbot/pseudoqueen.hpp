// Spec docs/specs/2026-10-09-pseudo-queen.md: endgame pseudo queens. After round PSEUDO_QUEEN_ROUND a normal dragon
// longer than PSEUDO_QUEEN_LENGTH plays the queen's behaviour tree for the turn and calls distress with a tagged
// word that carries its length; the real queen and how others treat her stay as they were.
#pragma once

namespace pseudoqueen {

// Spec §1: this process's dragon is a pseudo queen this turn. main sets it every turn, before intel::board.update,
// from is_pseudo; false in the queen's process (is_pseudo never holds for ids 0 and 1), so every real-queen path is
// unchanged. Read by intel (distress receive), movement::_trapped and queen_turn::_fallback (the last split slot stays
// the real queen's) and main (which planner, DEBUG role, portal probes).
inline bool active = false;

// Spec §1: hp::PSEUDO_QUEEN && id > 1 && now > hp::PSEUDO_QUEEN_ROUND && length > hp::PSEUDO_QUEEN_LENGTH, length =
// ct.get_length() at turn start. All three bounds are strict: round 440 exactly or length 30 exactly is not one; the
// real queen (id 0 or 1) never is, whatever her round or length. A dragon that splits to 30 or less is normal again
// from its next turn; a split child born after r440 longer than 30 is one from its first turn.
bool is_pseudo(int id, int now, int length);

}  // namespace pseudoqueen
