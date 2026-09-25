# Exploration diagnosis and design

## Failure mechanism and Claude 9 comparison

Claude 9's `cb/pathing.py` visits each reached tile once, with a much larger node
ceiling. Its target layer accepts unknown terrain as an exploration destination
and uses stable score ordering. GPTBot's bounded search preserves alternative
first directions, spending some of its 160 expansions on duplicate tiles. More
seriously, its arrival check started a space search at an unseen target: that
search stopped immediately with no known room, so it rejected the exploration
goal. Claude’s flood expands its starting node before stopping at unseen
neighbours, so it can still find known room behind a frontier target. Our cutoff
ran before expanding that node. The space-only fallback then repeatedly favoured
familiar routes.

Simply raising the unknown-food probability would not fix that rejection.
Exploration also cannot depend entirely on pearl-spawn capability: a non-spawning
passage may reveal useful territory beyond it. Stable score ordering now avoids
using incidental node indices as movement preferences.

## Implemented policy

`economy.information_gain` examines the wrapped 7×7 view that each legal ordinary
endpoint would reveal. Never-observed cells have unit information value; old cells
receive at most one quarter of that value after a twelve-round minimum age.
Already visible cells receive none. Total gain is capped at seven to prevent a
known portal jump from receiving an excessive information bonus.

The exploration utility is `0.30 * gain / 14`, at most 0.15 for an ordinary first
step. An immediately available pearl scores 0.5 before competition, so information
normally beats aimless movement, not nearby food. These are heuristic weights,
not game rules. The function is bounded to four windows, with no full-map scan.

More distant unknown search targets are shortened to their last observed route
waypoint. Multiple unknown targets leading to that same waypoint/first direction
are deduplicated before spending body-search work. Food still uses the competition
discount; exploration is not a contested single pearl and does not use that discount.

All candidates still pass strict immediate physics, hostile-endpoint filtering,
friendly-exit checks and post-move space checks. Every selected goal route retains
intermediate body and consumed-pearl states, arrival-space checks, and a continuation.
Only its first action is emitted. The next observation triggers replanning; no
unknown tile is promoted to observed or certified empty by this process.

## Edge cases and limits

- Both map axes wrap when scoring vision, including across corners.
- Unknown portals are not authorized by information value. First-step legality
  still requires an observed transition and visible destination.
- Spawn-free terrain can have exploration value.
- Partial bodies keep the existing conservative future-fog restriction.
- A known tail route remains useful for survival, but is not a reason to reject
  every safe route that gains information.
- A newly split child has independent map memory. No team-wide coverage is
  fabricated; coverage in benchmark reports is host-side instrumentation only.
- The bot does not force a coil shape. It seeks useful space and food while
  respecting the current body. A safe straight sweep through fresh terrain is useful.
- Exploration is bounded and local. It does not guarantee complete coverage,
  future survival or a win against every opponent.

## Isolated evidence

In the 160-turn movement-only empty-torus probe, lengths 3 and 12 each observed
896 tiles before this change and 1,162 afterward; distinct head positions rose
from 128 to 160. Length 24 improved from 1,024 to 1,162 observed tiles. The probe
also checks a valid length-80 body (1,162 tiles, 160 distinct head positions). It
has no food, opponents or splitting, uses known open geometry, and measures
movement policy rather than judge performance. See `results/exploration-probe-*.json`.

Full matches, CPU and safety results are recorded separately in [validation](validation.md).

Long dragons now require observed room plus the limited frontier allowance to
support their size before frontier cells earn an escape bonus. Two fog-facing
exits alone cannot certify room for a 56-segment body. Long-body synthetic probes
seed previously observed cells along the retained body, consistent with the
history required to know that body. Portal scouting by small expendable dragons
and its cooldown are described in [the portal update](attacks-portals-and-pockets.md).
