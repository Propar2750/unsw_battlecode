// Body tracking: the round each cell of another dragon is expected to be free. Spec
// docs/specs/2026-10-05-body-tracking.md. Writes Map::vacate / Map::vacate_id; nothing reads them yet.
//
// Rule (spec §1): number another dragon's segments from its tail (tail k = 0); segment k is free from our turn in
// round now + k + 1 if the dragon neither eats nor splits (the same for lower and higher ids). A label is that raw
// earliest round: eating keeps the tail one round longer per pearl and a split hands the cells to a new id, so
// consumers add their own slack. Labels carry over between turns and are checked against each new view.
//
// Reading another dragon's cell from occ: id v >> 5, head bit (v >> 2) & 1, facing (v >> 3) & 3. A body segment
// faces the next segment toward the head (nbr[c*4 + facing], through linked portals); a head faces its heading.
#pragma once
#include "mapping.hpp"
#include <vector>

namespace bodytrack {

// Spec §3 steps 1-3, every turn after Map::update and symmetry's mirror-fill (so mirror-filled portal links are
// in nbr). Only cells of m.window are checked or walked from; "in view" = last_seen == now.
//   1. A carried label on a window cell is cleared when the cell is empty, held by another id (e.g. a split child),
//      or still held by the same id at its round or later (vacate <= now: it ate or split; dropped, never guessed).
//      Labels on cells outside the window are left as they are (consumers judge them by last_seen).
//   2. Every non-head part in the window that confirmed_tail accepts is labelled now + 1 and walked from (fresh).
//   3. Every window cell that kept a carried label in step 1 is walked from (carried), after all fresh walks,
//      from the label it holds by then (an earlier carried walk may have rewritten it). A start a fresh walk
//      relabelled is skipped: the rest of its chain is fresh too.
// Edge cases: our own cells have occ 0, so they are never labelled and any label on them is cleared; a map under
// 7 wide or high repeats window idxs (each check is idempotent); an empty window does nothing.
void update(mapping::Map& m, int now);

// True when idx, a non-head part of another dragon in view, is surely that dragon's tail: no part of the same
// dragon can be behind it. Its four neighbours q = nbr[idx*4 + d] decide:
//   q == -1 (kelp): fine;  q < -1 (unknown portal exit): not sure -> false;  last_seen[q] != now: not sure -> false;
//   q a non-head part with the same id facing idx (nbr[q*4 + facing(q)] == idx): idx is not the tail -> false;
//   a head with the same id is ignored, even facing idx (its facing is its heading: a dragon may face its own
//   tail); another dragon's part, or an empty cell, is fine.
// False when idx itself is empty, a head, or out of view.
bool confirmed_tail(const mapping::Map& m, int idx, int now);

// Labels idx with `label` and walks toward the head: from a non-head cell c labelled R, the next segment
// nx = nbr[c*4 + facing(c)] gets R + 1 (vacate_id = this dragon) and the walk goes on from it. Stops at a head
// (which is labelled), at nx < 0 (kelp or an unknown portal exit), at nx out of view, at nx not of the same id,
// or after 49 steps (cycle guard: a ring of segments with no head is never a real dragon, but can't hang the turn).
// A fresh walk (from a confirmed tail) writes every cell it passes and records it in fresh_cells; a carried walk
// (fresh false) skips writing the cells in fresh_cells (a fresh label this turn wins) and writes all others, carried
// or unlabelled. Writes nothing when idx is empty or out of view.
void walk(mapping::Map& m, int idx, int label, int now, bool fresh, std::vector<int>& fresh_cells);

}  // namespace bodytrack
