# Sonar implementation design

Status: implementation specification, not implemented code. Reviewed against this checkout and the official rules on 2026-09-27.

This document turns [sonaridea.md](../../../documentation/onlyhuman/ourbotstrat/sonaridea.md) into a coding plan: what each signal contains, when and where it is sent, how receivers use it, and how failures affect the strategy. The main goals are static map sharing, useful assignments for split children, and deliberate communication between allies. A child receives a small, useful starting context, not a copy of its parent's memory.

The target is `bots/botv1`, as specified by the repository's [current-bot instructions](../../../CLAUDE.md). The older `bots/ourbot` map uses similar conventions, but `botv1` has the live turn loop, action wrapper, and body tracker. This generated design lives with the bot, following [the repository documentation convention](../../../Readme.md).

## 1. Scope and implementation order

| Strategy in sonaridea.md | Implementation decision |
| --- | --- |
| Use 0: share static maps | First release. Complete portal pairs first, partial endpoints next, then terrain near portals, then other kelp/open edges. |
| Use 1: pass memory to children | First release. One atomic bootstrap packet carries a goal; a dedicated packet can carry a complete portal pair and a courier assignment together. Other context is best effort. |
| Use 2: prioritize a newly discovered portal | First release. Bounded urgent dissemination, duplicate suppression, optional explicit receipts. |
| Portal exploration child | Add after bootstrap and routing tests pass. Separate exploring an unknown portal from carrying an already known connection. |
| Attacking child | Add after bootstrap. Parent suggests a target; child checks its current view and computes its own attack. |
| Endgame feeding between allies | Later phase, behind its own switch. Requires a transaction and local safety checks; no death triggered by an isolated message. |
| Enemy length estimation from multiple views | Later experiment. Exchange sightings/lower bounds first; do not add overlapping body counts. |
| Defender child / guarding a large snake | Reserved only. The notes explicitly say to skip this complicated mechanism for now despite the later discussion. |
| Echo-based scouting and coordinated long-snake attack | Excluded, as requested in the notes. |

Phases are dependencies, not claims that the optional behaviours already exist. Deliver the communication foundation before enabling strategies that depend on it.

## 2. Rules that constrain the design

Use the local [Sonar rules](../../../documentation/official/sonar.md), [execution order](../../../documentation/official/execution-order.md), [splitting rules](../../../documentation/official/splitting.md), [portal rules](../../../documentation/official/kelp-and-portals.md), and [protocol upgrade](../../../documentation/official/protocol-upgrade.md) as the implementation references. The live [Sonar](https://game.battlecode.au/docs/sonar), [execution-order](https://game.battlecode.au/docs/execution-order), and [upgrade](https://game.battlecode.au/docs/protocol-upgrade) pages were also checked.

1. Select one action, then plan Sonar against the state **after the entire action**. A sprint's intermediate head position is not the launch position. A dead sender sends nothing.
2. There are four direction slots. Repeated writes to a slot replace its previous value; they do not create additional packets. Emit each selected slot once, in N/E/S/W order.
3. The special tail launch is selected by `opposite(post_action_facing)`. It starts at the surviving parent's tail and travels away from its body. Another direction that later hits our body stops there; it does not create a second tail launch.
4. Transmission resolves immediately during the sender's turn. Reading happens at the recipient's next turn. A packet is not still travelling while other dragons move.
5. Each received item is only an integer: no sender ID, team, incoming direction, distance, or recipient ID is supplied.
6. Echoes are five aggregate, disjoint hit counts: kelp, ally body, ally head, enemy body, enemy head. Self-hits count as ally hits. Counts are neither packet acknowledgements nor a count of distinct allies.
7. Static terrain remains useful after delivery. Enemy locations, lengths, and free space may already have changed when read. Even same-round observations are separated by intervening turns.

The strategy's split-to-child idea is sound for a verified body connection: the parent's new tail points toward the child's new tail, so the tail-launched ray reaches the child. That geometric claim needs exact body links, including portal crossings. It does **not** imply that the other three rays also reach the child.

## 3. Existing code and required changes

| File | Current behaviour | Required integration |
| --- | --- | --- |
| `helper.py` | Already supports protocol 3, directed uint64 sends, optional input `ECHOES`, and protocol negotiation in `end_turn()`. | Keep this API; add regression coverage. Do not replace it with the older helper from `ourbot`. |
| `main.py` | Updates map/body, chooses and sends an action, predicts body, ends turn. | Receive before planning; schedule Sonar after the final action and body prediction. |
| `actions.py` | Only action-output gateway; records the last action. `take()` consumes the record. | Preserve the gateway. Sonar must not consume the action record or send a second action. |
| `selfbody.py` | Stores `tiles` **tail first, head last**; `predict()` calls `actions.take()` and stores `last_action`/`predicted`. Unknown segments are `-1`. | Expose a read-only post-action descriptor with facing, split child, link directions, and confidence. Prediction alone is not a proof of survival. |
| `mapping.py` | Direct static observations, portal pairing, dynamic occupancy, and the self layer. Unknown `nbr` entries can be optimistic. | Add a separate shared-static overlay and provenance-aware queries. Never make optimistic neighbours count as proven ray paths. |
| `decisions.py`, `movement.py` | Existing pearl/movement decisions and safety checks. | Accept mission suggestions while retaining final local movement checks. |
| `config.py` | Debug configuration. | Add feature switches and communication budgets. |
| `bot.toml` | Submission source selection. | Ensure every added runtime module and key configuration is included; test the extracted artifact. |

Create these small modules in `bots/botv1/`:

```text
sonar_types.py       # packet kinds, immutable records, mission enums, limits
sonar_codec.py       # field packing, authentication, validation; no map mutation
sonar_state.py       # per-dragon queues, duplicate cache, receipts, previous sends
sonar_map.py         # shared static records, conflicts, canonical portal pairing
sonar_routing.py     # post-action launch and bounded ray prediction
sonar_scheduler.py   # assign at most one packet to each of four direction slots
sonar.py             # coordinator: begin_turn(), finish_turn(), emit()
missions.py          # bootstrap, courier, explorer, attacker state transitions
sonar_endgame.py     # later: feeding transaction; disabled initially
```

Do not import `main` from these modules. Pass state explicitly. The codec cannot call the planner; the scheduler cannot move the dragon; map updates cannot issue goals. Each process owns its own `SonarState` and mission state. No shared memory or files between dragons are assumed.

### 3.1 Interfaces to implement first

```python
encode(packet, context, sent_round) -> int
decode(value, context, now) -> DecodedPacket | None
# DecodedPacket includes the authenticated sent_round, not an engine sender ID.

make_post_action(ct, map_state, body, split_intent) -> PostAction
trace_ray(post_action, direction, map_view, visible_parts) -> RayResult

sonar.begin_turn(ct, game, map_state, body) -> ReceivedEvents
missions.update(received_events, observation, existing_mission) -> Mission
sonar.finish_turn(ct, game, map_state, body, post_action, mission) -> SonarPlan
sonar.emit(ct, sonar_plan) -> None
```

`PostAction` contains the final action, parent body, child body if split, final head/facing, known link directions, and a confidence flag. `RayResult` is one of `ALLY(id)`, `CHILD`, `SELF`, `ENEMY(id)`, `KELP`, `LOST`, or `UNKNOWN`. Include hit cell and whether the entire route was verified.

`SonarPlan` is a fixed four-slot collection of optional `(packet, uint64, predicted_route)` values. It also contains the semantic records actually sent so next turn's echoes can be associated with the batch.

## 4. Protocol lifecycle and turn integration

The first input to an initial dragon can omit `ECHOES`. A child can receive `ECHOES` on its very first input because it inherits its parent's protocol. Detect the line, not whether this is the first iteration of the process. The current helper already does this correctly.

Our new packets are generally above `2**32 - 1`; protocol-2 recipients discard them. Keep negotiating protocol 3 on every reply. Do not create a child whose role depends on a 64-bit bootstrap until the parent has completed a protocol-3 negotiation turn. A round-zero emergency split may still be legal, but its child must work independently without a guaranteed bootstrap. This avoids relying on the ordering of version changes and child creation in that initial reply.

The revised loop should have this order:

```python
while unswbc.update(ct, game):
    now = game.get_round_num()
    m.update(ct, now)                   # direct observations take precedence
    body.update(ct, m)
    events = sonar.begin_turn(ct, game, m, body)
    mission = missions.update(events, current_observation, mission)

    # Chooses one final action, sends it through actions.py, and returns its intent.
    split_intent = execute_turn(mission)
    body.predict(ct, m)                 # sole consumer of actions.take()
    post = make_post_action(ct, m, body, split_intent)
    plan = sonar.finish_turn(ct, game, m, body, post, mission)
    sonar.emit(ct, plan)
    unswbc.end_turn()
```

These are proposed interfaces, not calls available today. `execute_turn` currently returns nothing; extend it to return optional child intent without changing the single-action rule. Sonar reads `body.last_action` after prediction rather than calling `actions.take()` again. Preserve the pre-action child slice before prediction, or obtain it from an explicitly returned prediction record; do not depend on private `_dropped` as an API.

If an optional communication operation fails, discard that operation and finish the already selected valid action. Do not omit `ENDTURN`, emit another move, or let a decoding error kill the dragon. Unit tests should fail loudly on unexpected internal errors; production logs remain bounded and behind `DEBUG`.

## 5. Exact 64-bit packet format

### 5.1 Envelope and protection against misuse

Use one fixed wire version initially:

```text
bits 63..60       bits 59..20       bits 19..0
kind: 4 bits      payload: 40      authentication tag: 20
```

Every packet is self-contained unless explicitly marked as optional additional context. A map packet does not need its preceding or following packet to be understood.

Use keyed BLAKE2s from `hashlib`, with a team build key. The key is a build input shared by all our dragon processes; never transmit or log it. Version and transmission round are bound into the tag instead of spending payload bits on them:

```python
body44 = (kind << 40) | payload
data = (b"ourbot-sonar-v1\0"
        + team_letter.encode("ascii")       # exactly A or B
        + bytes((width, height))
        + sent_round.to_bytes(2, "big")
        + body44.to_bytes(6, "big"))
tag20 = int.from_bytes(
    hashlib.blake2s(data, key=team_key, digest_size=3).digest(), "big"
) >> 4
wire = (body44 << 20) | tag20
```

Use a 32-byte random build key; reproducible tests use a fixed test-only key. Require the real key when building an enabled submission. Verify keyed BLAKE2s availability and cost in the actual WASI build before enabling it. No silent fallback to unkeyed hashing, XOR, Python `hash()`, or a magic prefix. If key setup is missing, disable Sonar features and keep normal play working.

For ordinary packets, try the current round and previous round when checking the tag: those cover normal engine delivery. At round zero, only try zero. A child command must authenticate for the **current** round. Return the round that matched. All fields are validated before they can allocate persistent state or influence decisions.

This is spoof resistance, not perfect security. A 20-bit truncated tag can be guessed, enemies can intercept/replay a valid current packet, and an exposed bot binary may reveal the key. There is no match identifier in the inspected init protocol, so this format cannot guarantee protection against replay at the same round in another match with the same dimensions and key. It also provides no confidentiality. Do not claim that encoding alone prevents enemy misuse. Local safety checks, bounded state, replay suppression, and restricted commands are still required.

### 5.2 Coordinate and field conventions

The official map dimensions are at most 64 in each axis. Use an independent 12-bit wire cell:

```python
cell12 = (y << 6) | x       # not y * map_width + x
x = cell12 & 63
y = cell12 >> 6
map_idx = y * map_width + x
```

Validate `x < width` and `y < height`. A canonical physical edge uses 13 bits:

```text
edge13 = (cell12 << 1) | orientation
orientation: 0 = that tile's N edge; 1 = that tile's W edge
```

Canonicalize an E edge to the east neighbour's W edge and an S edge to the south neighbour's N edge, wrapping coordinates. This is geometric adjacency, not a portal traversal. Endpoint pairs must contain two distinct edges with equal orientation; sort their encoded values for a stable identity.

Nine-bit observation rounds hold the complete standard match round, without modulo wrap. `511` means unknown original observation round, allowed for static records only. Check other rounds against the current round; reject future observations. Packet transmission round and original observation round are different values.

Widths below are in **most-significant to least-significant payload order**. Pack by shifting and OR; require every field to fit before packing. All reserved bits must be zero.

| Kind | Name | Payload fields, totaling 40 bits | Meaning |
| --- | --- | --- | --- |
| 0 | Invalid | — | Reject. |
| 1 | `PORTAL_END` | portal ID 16, edge 13, observed round 9, urgent 1, reserved 1 | One endpoint with its actual engine portal ID. |
| 2 | `PORTAL_PAIR` | edge A 13, edge B 13, observed round 9, urgent 1, reserved 4 | Complete connection, independent of portal ID. |
| 3 | `EDGE_PATCH` | anchor edge 13, eight edge states 16, observed round 9, reserved 2 | Small static terrain patch. |
| 4 | `CHILD_BOOT` | child spawn cell 12, role 3, target 13, birth round 9, flags 3 | Atomic goal assignment. |
| 5 | `CHILD_PORTAL` | child spawn cell 12, edge A 13, edge B 13, delivery target code 2 | Atomic courier assignment **and** complete portal connection. Birth is the authenticated current transmission round. |
| 6 | `CHILD_TARGET` | child spawn cell 12, enemy ID 16, birth round 9, reserved 3 | Optional target identity supplement for an attacking child. |
| 7 | `MAP_ACK` | record fingerprint 24, acknowledging dragon ID 16 | Receipt of a complete portal pair. |
| 8 | `ALLY_STATUS` | dragon ID 16, length 13, observed round 9, reserved 2 | Sender's own length, fresh enough for negotiation only. |
| 9 | `FEED_OFFER` | donor ID 16, collector ID 16, nonce 8 | Collector proposes a feeding transaction. |
| 10 | `FEED_READY` | donor ID 16, collector ID 16, nonce 8 | Donor conditionally accepts. |
| 11 | `FEED_COMMIT` | donor ID 16, collector ID 16, nonce 8 | Collector confirms; donor must still recheck locally. |
| 12 | `ENEMY_SIGHT` | enemy ID 16, cell 12, observed round 9, direction 2, is-head 1 | One directly observed enemy segment. |
| 13 | `ENEMY_BOUND` | enemy ID 16, lower bound 13, observed round 9, reserved 2 | Count of distinct enemy segments visible to one observer. |
| 14 | `ENEMY_BOUNDARY` | enemy ID 16, cell 12, observed round 9, continuation direction 2, boundary side 1 | Reserved for the later validated body-continuation algorithm. Reject while disabled. |
| 15 | Reserved | — | Reject until a separately specified version. |

The 64-living-dragons limit is **not** a limit on dragon IDs over the match. IDs and portal IDs have no established 16-bit bound in the inspected protocol. If an ID does not fit, skip that ID-bearing packet/feature; do not truncate it. Complete portal pairs still work without an ID. The 13-bit length fields cover standard board occupancy; reject out-of-range values instead of wrapping. Custom maps larger than 64 disable this codec, not movement.

`EDGE_PATCH` enumerates eight consecutive canonical edges. Convert the anchor to `j = 2 * (y * width + x) + orientation`; edge `i` has index `(j + i) % (2 * width * height)`. Decode each index back to a tile and N/W orientation. State `i` occupies bits `2*i + 1 .. 2*i` of the 16-bit states field: `0=not included`, `1=open`, `2=kelp`, `3=invalid`. Portals have their own packet types. “Not included” must never erase existing knowledge.

`CHILD_BOOT` roles: `0=explore`, `1=portal explorer`, `2=attacker`; `3=defender` and `4..7` are rejected initially. For portal explorers the target is `edge13`; for other supported roles it is `cell12` with its extra high bit zero. Flags: bit 0 says a target is present, bit 1 advises extra caution, bit 2 is reserved. A missing target has zero target bits. The attacker role requires a target. Courier assignments exclusively use `CHILD_PORTAL` so a courier cannot start without the connection it must carry.

For `CHILD_PORTAL`, delivery target codes `0,1,2,3` mean `3,1,2,4` distinct receipts respectively. The packet omits the original observation round; the receiver stores that as unknown, not as a fresh observation of exit safety. Its default mission deadline is birth round + 12.

`MAP_ACK` fingerprints use unkeyed BLAKE2s with a three-byte digest over `b"portal-pair-v1\0" + min_edge.to_bytes(2,"big") + max_edge.to_bytes(2,"big")`. The enclosing packet is authenticated. Fingerprints identify records probabilistically; if locally stored records collide, do not credit receipts to either ambiguous record.

### 5.3 Validation order

1. Require an integer, excluding booleans, in `[0, 2**64 - 1]`.
2. Extract kind/payload/tag; reject unsupported kinds and nonzero reserved bits.
3. Check field ranges, coordinates, legal role/target combinations, and timestamps.
4. Verify the tag within the bounded round window.
5. Apply recipient and lifetime checks, then semantic duplicate/conflict checks.
6. Produce an event. The codec itself never modifies the map or mission.

Keep unsigned arithmetic explicit in a future C/C++ port. In Python there is no need to use floats. Never route packet values through JavaScript numbers, which cannot preserve every uint64 value.

### 5.4 Fixed test vector

Use this checked vector to catch disagreement about field order, coordinates, digest truncation, or byte order. The key below is for tests only.

```text
team_key = bytes(range(32))
team = A; width = 11; height = 11; sent_round = 17
kind = 5 (CHILD_PORTAL)
child spawn = (2, 5)      -> cell12 = 322
portal A = (4, 3), W     -> edge13 = 393
portal B = (7, 8), W     -> edge13 = 1039
delivery target code = 0 -> target of 3 receipts

payload = (322 << 28) | (393 << 15) | (1039 << 2) | 0
        = 86449098812
tag20   = 31516
wire    = 5855255973270158108
        = 0x51420c4903c07b1c
```

The child-command decoder accepts this vector only during round 17; mission validation additionally requires the encoded spawn cell and the process's first decision turn. During round 18 its tag is mathematically valid for the previous round, but the stricter child-command freshness rule rejects it.

## 6. Static map sharing and trust

### 6.1 Storage

Preserve `Map.edge`, `portal_id`, `nbr`, and the dynamic/self arrays as the direct-observation layer. Add a `SharedStatic` overlay, owned by `SonarState`, containing canonical edges and portal connections with provenance, first-received round, original-observed round if known, conflict state, and last-sent round.

Expose a `MapView` for strategic navigation:

```text
direct observation > consistent shared report > symmetry inference > unknown
```

A shared open edge or portal connection can improve strategic route scoring. It must not authorize a collision-sensitive step or certify that a portal exit has no dragon. Immediate safety and guaranteed message routing use direct terrain, current visible occupancy, and exact own-body information. A conservative shared kelp report may penalize a route, but cannot permanently remove it from the direct map.

Do not write received reports into `occ`, `self_seq`, `last_seen`, `pearl`, `next_spawn`, or `self_view`. Do not make shared data count as independent direct evidence for symmetry inference. This avoids the existing optimistic `nbr` array being mistaken for verified terrain.

### 6.2 Portal records

A `PORTAL_END` lets two dragons combine observations with the same actual portal ID. The receiver stores distinct canonical endpoints per ID. Two endpoints with matching orientation form a candidate pair. One endpoint is incomplete; three endpoints, mismatched orientations, or conflicting direct IDs quarantine the shared record. Repeated views of both sides of one physical edge count as one endpoint.

A `PORTAL_PAIR` carries connectivity without an ID and is immediately useful to the shared overlay. Do not invent an engine portal ID or pass a fabricated ID to `Map.set_edge()`. When a local endpoint is observed, associate its real ID if consistent; observing both ends promotes the connection to direct knowledge through the normal map path. Reverse traversal and both sides of both portals must work.

The existing portal registration code assumes valid direct input and is not a received-message validator. In particular, it does not safely resolve arbitrary third-endpoint reports. Keep untrusted writes out of it, and add conflict/invalidation handling to the overlay before integration. Invalidate strategic route caches when the overlay changes or is contradicted.

If shared and direct data conflict, direct data wins immediately. Quarantine the conflicting shared fact and suppress its retransmission. Two conflicting shared records do not resolve themselves by repetition or “majority”: relayed copies are not independent observations. New direct evidence can resolve a quarantine.

### 6.3 Choosing map information to send

Maintain a queue of semantic records updated when observations add information. Do not rescan the entire map every turn. Default order:

1. Newly discovered complete portal pairs marked urgent.
2. Other complete portal pairs, whether directly explored or consistently received.
3. Partial portal endpoints.
4. Known open/kelp edges near portal endpoints, especially exit surroundings.
5. Other useful kelp/open patches.

Among equal priorities, choose least recently sent, then stable record identity. After three ordinary turns spent only on complete pairs, allow a queued partial endpoint or patch one slot to prevent starvation. Child and transaction traffic still takes priority over routine sharing.

For a known child receiver, suppress terrain already inside its predicted first 7×7 view, including wrap. A portal mate outside that view remains valuable even when one endpoint is visible. For a known ordinary ally, its currently visible head can provide a similar view estimate. For anonymous broadcasts, assume no knowledge of the receiver's map.

Every report is an independently useful fact. A whole map will spread over many turns and dragons if routes exist; there is no guaranteed completion time and no all-or-nothing map transfer.

## 7. Routing and four-slot scheduling

### 7.1 Build the post-action geometry correctly

For a split of `k` segments, with existing tail-first body `T`:

```python
parent_after = T[k:]
child_after = list(reversed(T[:k]))   # also tail first, head last
child_head = T[0]
parent_tail = T[k]
child_tail = T[k - 1]
```

Validate `2 <= k <= length - 2` and the current unit limit before selecting the split. A split does not move the parent's head. Its Sonar tail origin is the **new** tail, not `T[0]`.

For movement, use all resulting body changes, pearl growth, sprint shrinkage, and final facing. `SelfBody.predict()` currently tolerates unknown exits and impossible actions so it can reconcile next turn; therefore `predicted` is not automatically “safe”. A `-1` head/tail, unknown intermediate transition, or inconsistent length produces an uncertain post-action descriptor. Skip guaranteed delivery claims and mission-critical bootstrap in that case.

Derive tail direction from a retained body link or a current segment direction that points toward the head, then reverse it. Coordinate subtraction alone fails when two adjacent body segments are connected through a portal or wrap. Extend the body tracker with link direction/confidence, or derive a link only if exactly one verified directional transition connects the two segments. If multiple directions fit, keep it unknown.

### 7.2 Trace algorithm

1. For `d == opposite(post.facing)`, start at the parent tail using its outward link direction. Otherwise start at the final head in `d`.
2. For at most `width + height` transitions, check the crossed edge, then the destination occupant. Kelp stops before entry. A known portal maps to its partner's opposite side and preserves compass direction.
3. Overlay the post-action parent and child over current occupancy. Remove vacated own segments; do not leave the pre-split child marked as the parent. Other dragons have not taken a turn during this action.
4. Stop on the first body/head, including our own. Stop with `UNKNOWN` at uncertain terrain or unobserved foreign occupancy. Empty memory from an earlier turn is not proof of an empty tile now.
5. Exhausting the range yields `LOST`. Do not infer a hidden portal from a self-return alone.

A verified split link can prove the first transition into the child even across a portal. Treat the child as a symbolic recipient until its real ID is observed; do not guess `parent_id + 1`. Unknown newborn ID does not prevent delivery to its predicted body.

### 7.3 Assign slots once

Priority for each available direction:

| Priority | Candidate |
| --- | --- |
| 0 | Essential child bootstrap on a proven child route. Reserve the tail-launch slot first. |
| 1 | Due feeding handshake message, once that feature is enabled and the route is verified. |
| 2 | Urgent portal pair or a receipt for it. |
| 3 | Optional child context on another independently proven child route. |
| 4 | Routine static sharing. |
| 5 | Fresh enemy/ally hints enabled for a specific strategy. |

Prefer routes to known allies, then unknown routes for ordinary static broadcasts. Avoid known self-hits, kelp, enemies, or lost paths when a better slot exists. Unknown routes may carry static packets but cannot count as delivery or carry commands that require a particular recipient. Never change a safe movement into a dangerous movement merely to improve a broadcast.

If several slots reach the same ally, send different useful records rather than four duplicates, except where intentionally repeating an urgent fact. Use a deterministic direction rotation based on `(dragon_id + round) % 4` for equal anonymous routes. This provides varied coverage without costly random state.

Keep the chosen packet per direction in a local array. Only `sonar.emit()` calls `ct.send_sonar(Direction, value)`. No subsystem emits directly, so a routine packet cannot accidentally overwrite a child command. Copy the emitted plan to `last_tx`; discard unsent candidates without recording them as sent.

## 8. Child bootstrap and missions

### 8.1 Receiving a bootstrap

Accept a bootstrap only during the process's first decision turn, with the current head equal to its encoded child spawn cell, a current-round tag, and matching birth round where provided. These checks bind an assignment to the intended newborn location without needing an unknowable child ID. A fresh process is not conclusive proof of birth, so accepted instructions remain locally checked goals.

Require a unique compatible bootstrap. Two conflicting commands for the same birth location result in the normal safe exploration role, not “last packet wins”. Duplicate identical commands are harmless. An established dragon ignores child commands. A matching `CHILD_TARGET` without an attacker bootstrap creates no mission.

If no bootstrap arrives, initialize map/body from the child's observation and follow normal decisions. Never wait motionless for context: every turn still needs an action. Expire optional first-turn context after that turn, so a stale supplement cannot bind to a later mission.

### 8.2 Explore and portal-explorer children

An ordinary child may receive an exploration target. A portal-explorer child receives an entrance edge and independently checks whether approaching or entering is viable. The original length-13 split example needs correct rear-segment placement: `SPLIT 4` creates a length-4 child at the old tail, and leaves a length-9 parent. It does not create the child at the parent's head.

A length-4 explorer can later split into two length-2 dragons if it survives entry and the team has capacity. Entering a portal and splitting are separate turns; the explorer may die on entry or before its next turn. If it dies, its Sonar cannot rescue the information. If it emerges alive but cannot split, it should attempt ordinary urgent transmission instead of an illegal split.

An explorer mission expires after 12 rounds without useful progress or immediately if its target conflicts with direct terrain. Finishing exploration queues the connection and nearby terrain. Finding an enemy near the exit may queue a short-lived sighting; it does not mark the portal permanently unsafe.

### 8.3 Portal courier child: preserve the essential information in one ray

Use `CHILD_PORTAL` rather than `CHILD_BOOT` followed by a required map packet. This single packet gives the child both endpoints and the role. That solves the one-guaranteed-route bottleneck for the special child described in the strategy.

State transitions:

```text
NEW -> CARRYING(pair, receipt_target, deadline)
CARRYING -> CARRYING after a send or an unconfirmed echo
CARRYING -> NORMAL after enough distinct credited receipts
CARRYING -> NORMAL at the deadline, retaining the pair for routine gossip
CARRYING -> NORMAL if direct evidence disproves the pair
```

While carrying, prioritize survival and transmitting the pair. Do not select a speculative sacrificial attack. A received ordinary urgent pair gets a bounded relay task but does not permanently override an existing combat/survival mission.

Do not require creating grandchildren just to increase dissemination. If the normal strategy already selects a legal split and a courier handoff is verified, the same atomic bootstrap can assign the grandchild. The parent must not assume that a newborn survives until its turn, or that sending proves it has safely handed off its responsibility. Initially keep voluntary courier sacrifice disabled; adding it later needs an explicit receipt policy.

### 8.4 Attacking child

The parent checks the enemy's value, child size/sprint budget, child head position, and the intended geometry before splitting. An enemy threshold such as length >= 7 is a strategy parameter, not something the Sonar layer can prove from a small visible section.

Send `CHILD_BOOT(role=attacker, target=last_seen_enemy_head_cell)` through the reserved route. If another route reaches that child, send `CHILD_TARGET` with the actual enemy ID. Without that supplement, the target cell is only an approach goal; the child must identify an enemy in its own view before attacking. Do not make the mission depend on an ID packet that may never arrive.

At its turn the child checks the current target, current length, sprint costs, own-body collisions, and escape/trade value. If the enemy moved, split, disappeared, or the route is no longer justified, abort the attack. Parent-computed moves are never executed blindly. Attack intent expires after two rounds unless refreshed by the child's own observation and local policy.

The birth packet may advise caution but cannot enumerate all threats. Nearby terrain supplements remain lower priority than the role/target and skip the child's own 7×7 region, as requested in the strategy.

## 9. Urgent relaying, duplicates, receipts, and echoes

### 9.1 Duplicate suppression and bounded dissemination

Deduplicate by semantic content, not raw uint64: retransmission changes the authentication tag every round. For a portal pair use the sorted endpoints; for an endpoint use `(portal_id, edge)`; for terrain use the individual edge/value. A newer observation can refresh metadata but does not create a new discovery if the static content is unchanged.

For an urgent pair, initialize a local relay task once with at most eight outgoing rays over at most 12 rounds. Duplicate packets do not reset its counter or deadline. Allow one urgent data packet per ordinary turn, with extra slots allowed for a just-created courier's first transmission batch. Record every emitted ray against the budget. Afterward retain the fact for slow ordinary map sharing, with a minimum 16-round resend interval per unchanged record. These are initial tunable defaults, not game rules.

New relay recipients may forward the fact, but each retains a match-long “already relayed” marker for that pair while it remains in the bounded record store. Evicting old records can allow later rediscovery; global traffic and storage budgets still apply. Never recursively requeue receipts or dynamic combat hints as urgent map data.

### 9.2 Receipts

On accepting a complete pair, queue `MAP_ACK(pair_fingerprint, my_id)` at most once per pair per four rounds, with at most two attempts per newly received pair. Send only when there is a verified ally route; a receipt may miss the original sender. Any dragon carrying that pair can use a matching receipt, but receivers do not relay receipts.

Count a receipt only if its fingerprint unambiguously matches a stored pair, its authenticated transmission is no earlier than the carrier's first send of that pair, and the acknowledging ID differs from our own ID. Deduplicate IDs. These are application-level, authenticated **claims of receipt**, not identities verified by the engine. A same-team implementation shares the key; an ID field is not external sender metadata.

A courier default target is three distinct credited receipts. This goal may be unreachable because a return path does not exist. Its deadline prevents permanent courier behaviour. A child without a representable 16-bit ID can still relay pairs but cannot send an ID-bearing receipt.

### 9.3 Echo interpretation

Process echoes against `last_tx` from the previous turn only. `ally + ally_head` measures allied impacts, including repeated hits on one dragon and our own body. A mixed batch containing bootstrap, map, and status packets has no per-packet hit attribution. Do not increment a pair's receipt count from that aggregate.

Even an all-identical batch shows impacts, not decoding, unique recipients, survival, or onward transmission. Use such echoes only as a delivery-attempt metric and to tune how often to try a route. A single ray can sometimes attribute its hit class, but it still gives no ID or distance. This design does not restore the excluded echo-scouting feature.

## 10. Later feature: endgame feeding transaction

Implement this separately after the core works. Keep `SONAR_FEEDING_ENABLED=False` initially. The intended start window is the last 50–100 rounds, parameterized as a remaining-round threshold rather than a hard-coded packet field.

1. When nearby allies have a usable post-action route, exchange `ALLY_STATUS`. Status must describe the sender's own current length; discard it after one round. Received IDs remain claims, checked against locally visible allies where possible.
2. The larger collector chooses one smaller donor and sends `FEED_OFFER(donor, collector, nonce)`. Require a fresh length comparison and a feasible collection plan. Equal-length ties do not start a donation transaction.
3. The addressed donor checks the offer, its local situation, and whether the collector is a current ally it can identify. If acceptable, it sends `FEED_READY` while continuing a safe move. It does not die yet.
4. The collector rechecks the current geometry and sends `FEED_COMMIT` only for its pending transaction.
5. The donor accepts the commit only in its matching ready state and within the transaction deadline, then performs its own final safety and value checks. Failure aborts the transaction and resumes ordinary movement.

Only one active transaction per dragon. Key state by `(donor_id, collector_id, nonce, offer_sent_round)`. Subsequent messages carry the first three fields and must match the sole live transaction; use the authenticated transmission round for freshness. Expire the whole transaction three rounds after the offer. Never reuse a nonce with the same peer within that lifetime. Missing messages, death, a changed peer, or expired status abort; do not wait for a packet indefinitely. The handshake can take several turns and is not guaranteed to finish in two rounds.

Final donor checks require a visible living collector, a fresh relative-length comparison, a current collection route, and no observed or unresolved plausible enemy race to the drop region. If the necessary region is outside trustworthy vision, postpone rather than treating “no enemy seen” as safe. Account for ID order: a collector that already acted waits until next round; other dragons can act before collection. Predict dropped pearls from the donor's **current** body, not the body when the offer was sent.

Donation converts only every second segment into pearls; it does not transfer the entire donor length. Compare the collector's reachable gain with score/survival costs and the remaining turns. Maintain at least one viable living teammate, and do not mistake head-to-head collision for a safe donation.

If the strategy deliberately chooses death, route that choice through an explicit action-layer API such as `actions.donate(ct)` with a clearly tested engine action (for example an intentionally illegal `SPLIT 1`). Keep it distinguishable from accidental illegal splits in metrics. Do not implement it as a crash, timeout, malformed output, or missing `ENDTURN`. Sonar is suppressed on the death turn, so all coordination must already be complete. The collector confirms the resulting board from its next observation before moving onto pearls.

## 11. Later feature: enemy sightings and length estimates

`ENEMY_SIGHT` and `ENEMY_BOUND` provide a conservative first step. Sightings expire after at most one round and are advisory; they never enter authoritative occupancy. A bound is the count of distinct cells of that enemy in one observer's view. Shared bounds can suggest inspection, but a past bound can become false after that enemy splits or pays for a sprint. It cannot by itself justify a sacrificial attack.

The two-boundary idea needs more than one packet: enemy ID, observed segment count, boundary cells, continuation directions, and enough observation identity to prevent assembling unrelated pieces. A 7×7 window may show several disconnected pieces of one body, so there may be more than two boundaries. Portal and wrap crossings must also be represented.

Do not add counts from two allies: the views may overlap, and even non-overlapping positions observed in one round may contain the same moving segments at different turns. Initially combine only by taking the maximum of still-relevant individual lower-bound hints, then revalidate locally. That remains an estimate, not a current guaranteed length.

Keep kind 14 disabled until a separate fragment/reassembly format carries reporter identity, observation turn, group identity, piece index, and complete-run topology. Reassembly must have a short deadline and memory cap; missing pieces produce no merged bound. Require deterministic overlap, multi-run, movement, portal, and enemy-split tests before enabling any stronger inference. The core implementation does not depend on this experimental algorithm.

## 12. Runtime budgets and failure behaviour

Initial limits, configurable and measured in the judge runtime:

| Resource | Initial bound / policy |
| --- | --- |
| Outgoing rays | Four per turn, one per compass direction. |
| Ray prediction | At most four traces of `width + height` transitions. |
| Inbox semantic work | Up to 64 packets per turn; codec validation and hashing included. |
| Inbox draining | Read every engine-provided message even if semantic processing is capped, to preserve framing. |
| Static shared records | At most 256 portal pairs/endpoints and 512 terrain edges; evict low-priority, old unobserved records first. |
| Pending outbound records | 64, coalesced by semantic identity. |
| Active urgent relay tasks | Eight. |
| Receipt IDs | At most eight per tracked pair; already enough for supported receipt targets. |
| Dynamic hints | 32 records, short expiry. |
| Active child mission / feeding transaction | One of each at most; conflicting goals resolve before movement. |

Do not always decode only the first 64 arrivals: an adversarial stream can starve important later messages. Use a bounded selection pass over the inbox that gives first-turn child packet kinds a reserved portion and samples other kinds deterministically across the full list. Packet kind is unauthenticated until checked, so no selection policy guarantees delivery under flooding. Rejects cannot allocate map state. Hash at most two round candidates per selected packet and stop optional work at the communication budget.

The helper currently materializes all messages and `get_sonar_messages()` copies them. Measure worst-case input parsing/copying separately from the decode budget; capping semantic processing does not cap input cost. If needed, add an iterator/read-only view to the helper adapter without changing how many lines are consumed. The current game can supply far more than four incoming packets to a receiver: the four-ray limit is per sender.

On budget exhaustion, emit fewer optional packets and continue safe play. A mission-critical split is selected only if its bootstrap can be prepared within the reserved budget. Before emitting it, the scheduler must still verify that the final action actually remained that split; otherwise drop the bootstrap.

## 13. Implementation milestones and acceptance tests

Tests belong under `bots/botv1/tests/`. The root test configuration selects other bots by default, so invoking only the root suite is not evidence that this bot was tested. Use the bot's existing test runner and isolated imports.

### Milestone 1 — protocol and pure codec

Add `sonar_types.py`, `sonar_codec.py`, and configuration without enabling strategy changes.

- Initial input without echoes; protocol-3 input with echoes; child first input with echoes; empty inbox; several values; uint64 maximum; EOF.
- Exact packet field sizes and fixed-key golden vectors; encode/decode every supported kind at boundaries; reject floats, booleans, negatives, overflow, reserved bits, wrong map dimensions, unsupported IDs, and out-of-map coordinates.
- Authentication rejects wrong team, key, version domain, altered payload, and old transmission rounds. Validate current/previous-round delivery and stricter current-round child commands.
- Child protocol negotiation before dependent splits. Four unique direction commands and exactly one valid action/`ENDTURN` sequence.

### Milestone 2 — routing and split bootstrap

Add `PostAction`, `sonar_routing.py`, and scheduler tests against the actual engine, not only a copied simulator.

- Straight, bent, wrapped, and portal-spanning parent bodies; verify the backward ray's origin and first recipient after splitting.
- Confirm a child gets the message on its first turn, even when hit on its tail. Confirm the parent receives an ally-body echo for that case.
- Length-2 surviving parent; unknown body segment; ambiguous portal link; illegal split rejected before planning; capacity limit.
- Final sprint position/facing, eaten pearls, shrunk tail, vacated cells, and death on an intermediate sprint step.
- First kelp, ally head/body, enemy head/body, self-hit, range exhaustion, and portal loops; duplicate direction uses the last value in engine behaviour.
- Prove the optional second child packet is omitted unless another route independently reaches the child.
- Regression: Sonar never calls `actions.take()` or bypasses the action wrapper; body prediction remains identical with Sonar disabled.

### Milestone 3 — static overlay and ordinary sharing

- Complementary endpoints produce one pair; duplicate physical sides do not produce a false pair; third endpoint/orientation/ID conflicts quarantine.
- Complete pair packet works without a portal ID, in all four traversal slots, including border edges.
- Direct observations override shared information and invalidate strategic routes. Shared records never mutate dynamic/self arrays or direct terrain.
- Edge patch order and wrapping; skipped states retain knowledge; portal state is never invented by a patch.
- Priority order, starvation prevention, child's visible-region suppression, bounded records/queues, and no accidental slot overwrites.

### Milestone 4 — missions and urgent propagation

- Correct child accepts a unique assignment; existing dragons and wrong birth locations ignore it; conflicting assignments fall back safely.
- `CHILD_PORTAL` alone starts a useful courier; a courier never depends on receiving a second packet.
- Wrong/missing attacker supplement does not cause an attack on an unrelated dragon. Local target disappearance and changed sprint budget abort.
- Duplicate urgent records do not refresh the relay budget. Repeated ACK IDs count once; self-ACKs and ambiguous fingerprints count zero.
- Mixed echo batches do not certify delivery of any particular record. Self-hits/repeated recipients do not meet the distinct-receipt target.
- Explorer dies entering portal; explorer survives but cannot split; child dies before its first turn; no return route; no ACK; deadline exits courier mode.

### Milestone 5 — optional strategy modules

Implement endgame transactions only after tests for lost/replayed messages, both ID orders, moving participants, peer death, enemy approach, partial collection, and insufficient remaining time. Keep enemy-boundary reconstruction and defender behaviour disabled until their own specifications and tests exist.

### Milestone 6 — performance and match validation

Build and test the exact packaged bot in the sandbox. Verify key availability and `hashlib` support there. Run seeded comparisons with Sonar off, static sharing only, bootstrap enabled, and urgent courier enabled. Measure useful portal facts learned, time to learn pairs, child assignment acceptance, local conflicts, transmission/receipt counts, CPU points, invalid-action deaths, and match score. Do not enable a feature solely because it sends many messages.

Log aggregate debug counters such as `sonar_bad_tag`, `sonar_conflict`, `sonar_boot_accepted`, `sonar_unknown_route`, `sonar_relay_expired`, and `sonar_budget_drop`. Do not log the team key or every packet during competitive play.

## 14. What was verified while preparing this design

The existing `botv1` helper was inspected: it already handles optional `ECHOES`, uint64 directed sends, and `PROTOCOL 3`. The action/body integration described above comes from the actual `actions.take()` and tail-first `SelfBody` implementation, not from the head-first representation used in some other bots.

A small in-memory probe ran against the locally installed `unswbc.engine.EngineModule` on an 11×11 map. A length-6 east-facing dragon first negotiated protocol 3, then issued `SPLIT 2` with a westward Sonar value of `2**40`. The new child received that value in its first turn in the same round, and its first input already contained `ECHOES`. The parent received `ECHOES 0 1 0 0 0` on its following turn, confirming that the ray hit the child's body. The initial parent's first input had no `ECHOES` line.

This verifies the basic bootstrap path and protocol inheritance on the installed engine. Bent/wrapped/portal-spanning split routes, all codec layouts, security behaviour, and runtime budgets remain the explicit implementation tests above; they are not claimed to have been executed by writing this document.
