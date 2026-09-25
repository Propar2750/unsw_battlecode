# Edge-case contract

“Safe now” means our own action cannot collide given the observation. It does not
mean that an enemy will not kill us later. All enemies with a future turn before
ours matter, irrespective of ID order; visibility limits which ones can be modeled.

| Case | Implemented response | Evidence / limit |
|---|---|---|
| Arbitrary initial body length | Use protocol LENGTH, not a hard-coded three | Real-engine fixture; 64×64 long-body sandbox stress |
| Round boundary | Protocol is 0..499; special finish logic uses 499 | Real engine ran all 500 turns |
| Wrap at borders | Both axes wrap in geometry and physical edge pairing | Exhaustive slot reflection/wrap tests |
| Current tail is only destination | Collision, before the tail moves | Unit and real-engine fixtures |
| Old tail vacates inside a sprint | Later steps use updated ordered body | Unit and engine fixtures |
| Growth prevents an escape | Eat before evaluating continuation and space | Dead-end-pearl regression |
| Target arrival traps a safe first move | Retain arrival body and search its continuation | Goal-dependency regression |
| Same goal, different arrival body | Continue searching after a trapped arrival | Longer safe arrival regression |
| Goal check exhausts CPU | Retain provisional estimate; do not call interruption a trap | Budget regression |
| Pearl-funded attack beyond four steps | Separate targeted A* with paid-step index | Six-step and pearl-chain combat fixtures |
| Target shrinks or disappears | Recount current enemy parts and rebuild attack | Combat regression |
| Length two sprints | First pearl may fund step two; step-two pearl cannot pay in advance | Unit and engine fixtures |
| Later sprint letter fails | Preserve previous steps; classify remaining route fatal | Per-step wall/self/budget tests |
| Revisit eaten pearl | Track consumed set through a whole plan | Randomized independent oracle |
| Current enemy head | Explicit mutual-death trade only | Enemy/friendly collision tests |
| Friendly head | Never choose as intentional trade; avoid it even in forced loss | Regression fixture |
| Enemy body without head | Occupancy only; no fabricated head threat | Regression fixture |
| Enemy lower/higher ID | Both threaten before next turn; final-round exception | Explicit ID-order regression |
| Last friendly dragon trades | Prefer survival; forced trade may draw | Policy guard and real-engine draw test |
| Hidden enemy length | Visible count is a lower bound, not sprint limit | Six-step threat horizon remains approximate |
| Portal both directions/orientations | Land beyond paired edge with unchanged direction | Four real-engine portal cases |
| Portal exit occupied | Check actual exit cell, not geometric neighbour | Same strict collision path as ordinary moves |
| Unknown portal pair or fogged exit | One-step short-collector scout or forced fallback, never a blind sprint | Unknown-portal regressions |
| Portal body / wrap body | Order from actions and part directions, not Euclidean adjacency | Portal reconstruction regression |
| Body missing in fresh process | Keep unknown slots, permit freshly proven clear moves | Partial-body regressions |
| Blind portal observation arrives | Rebuild head+old body using actual new length | Regression for history recovery |
| Wrong body prediction | Reconcile against current length/head/visible occupancy | Prediction-rejection test; live invariant matches |
| Pearl was stolen | Fresh visible absence supersedes memory | Belief regression and goal rebuilding every turn |
| Spawn tile occupied at attempt | No guaranteed growth; timer still resets | Real-engine occupied attempt fixture |
| Future reset unknown | Keep one known attempt; decay later belief | No deterministic invented gap |
| Symmetry ambiguous | Only infer unanimous transitions | Consensus regression |
| Symmetry contradicted | Remove hypothesis; inferred data never pollutes observations | Contradiction regression |
| Portal mirror has other ID | Compare pair bijection/topology, not ID equality | Different-ID mirror regression |
| Mirrored pearl/occupancy differ | Never copy them | Map model separation |
| Terrain symmetric but clocks independent | Separate clock candidates | Clock/terrain regression |
| Illegal split sizes/team cap | Reject before output | Boundary unit tests |
| Split parent/child overlap routes | Each descendant remains an obstacle | Trapped-child regression |
| Child first turn | Fresh process, old tail becomes head, reversed body, same round | Real-engine scheduling fixture |
| Child body spans unseen portal | Reject routine split without reconstructible child body | Geometric child-vision guard |
| Child is a proposed attacker | Start at old tail; restrict vision; target must already have acted | Split-launch regression; child still replans |
| Unknown rear and no credible move | Legal emergency split is allowed with explicit uncertainty | Partial-body rescue regression |
| Only child can be saved | Long rescue can leave a length-three/four parent and preserve a large rear child | Score credible surviving length, not original parent length |
| Repeated tiny emergency children crowd board | Unverified rescue defaults to balanced; long checked rescue compares large rear pieces | Twelve-segment sealed-parent regression |
| Split merely postpones loss; enemy head reachable | Prefer exact head trade when no credible move/descendant found | Last-unit trapped-descendants regression; no voluntary attack flag needed |
| Future goal has later spawn timing | Shift space/growth checks to the arrival round | Arrival-time room regression |
| Population target drops | Stop splitting; never cull survivors | Phase logic; global count tests |
| Locally isolated but globally crowded | Use UNIT_COUNT for legality/target | Recent IDs are not a population estimate |
| Pocket smaller than body | Soft penalty plus body-state search | Area never asserted as inevitable death |
| Fertile portal pocket | Require spare space and a simulated route outside | Farming and sealed-door regressions |
| Our move removes teammate's last exit | Penalize that candidate | Cooperative-clearance regression |
| All known moves unsafe | Check useful descendants and enemy trades; uncertain portal or unverified split before forced loss | Never deliberately include friendly heads in trades |
| No wait action | Continue a legal route while considering timers | Only MOVE/SPLIT can be emitted |
| Sonar spoof / delay / self-hit | Validate syntax/age, cap utility/memory, avoid known self-rays | Message validation tests; engine delivery fixture |
| Sonar and action together | Separate command slots, one output flush | Real-engine MOVE+SONAR fixture |
| Timeout | Flush before meter limit; printed fallback alone cannot rescue timeout | Sandboxed matches and synthetic stress |
| EOF | Exit quietly, no traceback | Subprocess wire lifecycle test |

Randomized movement tests use a separate plain-grid oracle. Real-engine fixtures
provide a second independent authority for the rules where a duplicated local
simulator would be insufficient. Whole-match invariant checks verify every retained
body prediction and reject any action certified safe that kills its own mover.

## Replay-driven additions

- Separate observations of both portal endpoints must immediately update all four
  directed transitions; observing the reverse of one edge is not a second endpoint.
- A portal-only room is unreachable until its entrance is linked, and food inside
  remains undesirable if the arrival body seals the only exit.
- A few fog frontier cells cannot supply arbitrary room for a long dragon.
- Cached space warnings survive the switch from economy to general scoring.
- Credible movement beats a rescue split's absolute surviving-length score.
- Parent attack setup preserves the rear, retains both bodies as obstacles and
  abandons/replans the attack if the target changes before the next turn.

See [detailed evidence and limitations](attacks-portals-and-pockets.md).
