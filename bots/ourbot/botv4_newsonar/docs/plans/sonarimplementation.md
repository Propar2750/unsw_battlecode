# Sonar Implementation Plan

> **For the implementer:** Work through the tasks in dependency order. Steps use checkbox (`- [ ]`) syntax for tracking. This is a planning document; creating it does not authorize implementation of the bot changes below.

**Goal:** Give `botv4_newsonar` one sonar system for sharing useful static map facts, giving split children a compact role and goal, spreading portal discoveries, and coordinating nearby allies. Every dragon must still choose a sensible action when no message arrives.

**Architecture:** A per-dragon `Sonar` object in `sonar.py` owns encoding, decoding, incoming-message validation, persistent communication state, use-case-specific message selection, and a four-direction outgoing scheduler. `main.py` calls its public use-case methods. `mapping.py` owns static-map integration; the existing movement, attack, and safety modules own action feasibility. `actions.py` remains the only movement/split sender. Sonar is flushed once, after `SelfBody.predict`, before `end_turn`.

**Tech Stack:** Existing Python bot and flat module imports, standard library only, pytest through the `botv4_newsonar` runner, and the existing sandbox arena harness. Protocol 3 is already present in `botv4_newsonar/helper.py`.

**Spec:** [sonaridea.md](git/documentation/onlyhuman/ourbotstrat/sonaridea.md), including its updates about the 64-bit limit and role-specific child information.

**Plan references:** [Self-body tracking plan](git/bots/ourbot/botv3/docs/plans/2026-09-26-self-body-tracking.md) and [Pearl search rework plan](git/bots/ourbot/botv3/docs/plans/2026-09-27-pearl-search-rework.md). This document follows their Goal / Architecture / Constraints / Review Focus / Files / Interfaces / numbered-task structure. Their historical `botv1` paths and attribution lines do not apply here.

## Global Constraints

- This document lives at `unsw/git/bots/ourbot/botv4_newsonar/docs/plans/sonarimplementation.md`. Implementation paths below are relative to the repository root (`unsw/git/`) unless stated otherwise.
- The current implementation target is `bots/ourbot/botv4_newsonar/`, as specified by [AGENTS.md](git/AGENTS.md). `botv3` is the formatting reference.
- Preserve every existing `Human:` comment verbatim. Ignore the claudebot implementations.
- When implementation is authorized, use a feature branch such as `feat/botv4-newsonar`, make one coherent atomic commit per task, and merge only through the agreed repository workflow. Preserve pre-existing work in the checkout.
- Do not edit the vendored `helper.py`. Use `ct.send_sonar(Direction, word)`, `ct.get_sonar_messages()`, and `ct.get_sonar_echoes()`.
- A word is an unsigned 64-bit integer. Reject out-of-range coordinates, full IDs, lengths, and words. The only intentional ID reduction is the explicitly defined `sender_id8` short ID, which requires local collision resolution.
- Directions are N=0, E=1, S=2, W=3; tile index is `y*w+x`; map slot is `tile*4+direction`.
- Bodies in `SelfBody.tiles` and `SelfBody.predicted` are **tail first, head last**. Unknown positions are `-1`.
- Static information and dynamic information have separate storage and trust rules. A sonar report never updates `last_seen`, `occ`, pearls, pearl timers, or the self-body layer.
- Every turn emits at most one word per direction. A child handoff or directed coordination message reserves its direction before background map sharing.
- New settings are read as `hyperparameters.NAME` at call time. Logging stays behind `config.DEBUG`; no per-packet production logs.
- Feature flags allow isolated evaluation of map sharing, child roles, portal couriers, merge coordination, and experimental enemy reports.
- No live behavior is changed by writing this plan. Test names, APIs, packet layouts, and tuning values below are proposed implementation contracts, not claims that they already exist.

## Current Code and Integration Points

| Existing file | Current behavior | Required change |
|---|---|---|
| `communication.py` | Fixed `TEAM_TAG`, head position and length; four-direction broadcasts; proximity-based merge suicide | Replace the active wire protocol and merge decision with the new sonar system |
| `main.py` | Reads merge messages inside `execute_turn`; calls `send_status` after prediction | Read sonar once before planning; queue use cases; flush once after prediction |
| `mapping.py` | `set_edge` writes both physical edge slots; `_portals` joins endpoints by portal ID | Add provenance, validated shared-fact merging, and safe correction of linked portals |
| `selfbody.py` | `predict` consumes `actions.take()` and saves `last_action` | Reuse `last_action` after prediction; do not consume the action twice |
| `actions.py` | Sole owner of movement/split output | Keep that responsibility; sonar does not silently issue a split |
| `explorer.py` | Chooses unseen territory or an unknown portal | Add goal-directed portal exploration for assigned children |
| `attacking.py` | Checks currently visible enemy heads and simulates sprint attacks | Reuse for attack children; a parent's message is a goal, not permission to attack blindly |
| `enemy_length.py` | Records local enemy length estimates | Keep local estimates authoritative; experimental reports remain separate |
| `tests/conftest.py` | `FakeCt` records sonar output and exposes an inbox | Add echoes and a separate ordered delivery fixture |

The existing `communication.py` comment that received dynamic data is current is too strong: another dragon can kill, block, or otherwise affect the sender between transmission and reception. A received location/length is a recent report, subject to local revalidation.

## Rules That the Implementation Must Preserve

These rules come from the checked-in [sonar documentation](git/documentation/official/sonar.md), [execution order](git/documentation/official/execution-order.md), [splitting rules](git/documentation/official/splitting.md), and [portal rules](git/documentation/official/kelp-and-portals.md).

1. **The action happens before sonar.** Output can be queued during planning, but the engine casts it from the resulting body only if the sender survives. A fatal sprint sends no farewell message.
2. **The direction opposite the final heading uses TIR.** It emits from the resulting tail, pointing away from the body. Select this direction from the final action, not an old heading after a turn or sprint.
3. **Splitting and moving are different actions.** A dragon cannot enter a portal and split in the same turn. It must survive entry and the intervening turns before it can split.
4. **A split child is reversed.** For tail-first body `B` and split size `k`, the parent keeps `B[k:]`, while the child's tail-first body is `reversed(B[:k])`; its head is the parent's old tail `B[0]`.
5. **Child delivery uses the split boundary.** A rearward sonar from a surviving, legally split parent should meet the adjacent child body through TIR. Pin this against the engine for straight, bent, wrapped, and portal-crossing bodies before depending on it. Unknown bot-side geometry must not manufacture a route or target.
6. **Receivers act in ID order.** A higher-ID receiver reads the message later in the same round; a lower-ID receiver reads it next round. New children act later in the split round, with fresh process memory.
7. **The inbox contains words only.** It contains no trusted sender ID, team, incoming direction, or distance. These cannot be inferred from the order of received words.
8. **Delivery is opportunistic.** Rays wrap, cross portals, stop at kelp or the first dragon, and disappear after `w+h` steps if nothing is reached. A visible ally need not be reachable by sonar.
9. **Echoes are aggregate hit counts.** `ally` counts body hits, including our own; `ally_head` counts friendly heads. Neither is a count of distinct teammates, an acknowledgement, nor evidence of which outgoing packet arrived.
10. **No signal does not diagnose a portal.** Silence can mean missed delivery, interception, death, no cast, or no receiver. It does not establish that a portal exit contains an enemy or is unsafe.

## Scope and Delivery Order

| Idea use case | Implementation decision | Owning tasks |
|---|---|---|
| Use 0: share static map | Core feature; portal endpoints first, portal surroundings next, general kelp last | 2–6 |
| Use 1: pass memory to child | One self-contained role/goal packet, followed by useful map facts when delivery is possible | 7–8 |
| Use 2: unknown portal information | Urgent, deduplicated portal dissemination with bounded retries | 9 |
| Special portal child | Separate explorer and courier roles; survive entry before attempting the next split | 8–9 |
| Special attacking child | Target assignment plus fresh child-side attack validation | 10 |
| Use 2: endgame eating | Local status/offer/ready protocol with fresh safety and collection checks | 11 |
| Use 2: enemy body information | Experimental extension after core release; no unsupported addition of overlapping lengths | 13 |
| Defender child / head-covering loop | Deferred: the idea explicitly says to skip this mechanism for now | Reserved role only |
| Directional echo reconnaissance | Excluded, as requested in the idea | None |
| Coordinated head/tail attack | Excluded, as requested in the idea | None |

Tasks 1–12 form the implementation and validation sequence. Task 13 is a separate, disabled experiment; it must not delay a tested core release. Numerical defaults below are starting values for measurement, not conclusions from matches already run.

## Review Focus

1. A normal map broadcast never overwrites the only child handoff ray (Tasks 5, 7).
2. No code treats four sonar words as a full-map transfer, or assumes the four words reach the same recipient (Tasks 2, 6).
3. Two allies that know opposite endpoints of one portal can eventually combine them, regardless of arrival order (Task 3).
4. A false shared endpoint cannot permanently corrupt `_portals` or leave stale links after direct observation corrects it (Task 3).
5. A fresh child receives its mission before the existing first-turn fallback branch runs (Tasks 7, 8).
6. Portal entry, splitting, and child action occur on the actual engine timeline; death before casting loses the message (Tasks 1, 9).
7. Repeated hits on the same ally or ourselves never complete a distinct-recipient delivery quota (Task 9).
8. A spoofed, stale, misaddressed, or replayed packet alone cannot trigger suicide or a blind attack (Tasks 2, 10, 11).
9. Every early return in `execute_turn` still reaches the one prediction/flush/end-turn path (Task 6).
10. Startup/import cost and a busy inbox fit the judge budget, especially for newborn children (Tasks 1, 12).

---

## Protocol Contract

### Compact common header: 8 bits total

Use the requested minimum common overhead. Every packet begins with a 4-bit common team code and a 4-bit case/subcase discriminator; everything else belongs to that message's data layout.

| Bits | Width | Field |
|---|---:|---|
| 63–60 | 4 | `TEAM_CODE`, the same configured code for all our dragons |
| 59–56 | 4 | `kind`, identifying the case/subcase decoder |
| 55–0 | 56 | Case-specific data, including sender identity only where needed |

`4 + 4 + 56 = 64`. There is **no common sender ID, timestamp, schema version, or authentication-tag field**. Static map messages spend all 56 data bits on map facts. Identity-sensitive messages allocate 8 of those bits to the sender, leaving 48 bits for their other fields. A 9-bit absolute round is carried only by child assignments and dynamic coordination messages, where freshness matters.

The four-bit kind is a combined case/subcase code, rather than separately charging every packet for a use number and a subcase number. Sixteen wire kinds are available. `CHILD_ASSIGN` additionally needs a role inside its own payload because its subcases have different goals. All dragons in one build use the same layout; changing it requires updating all encoders/decoders together. There is no mixed-version negotiation, and legacy `TEAM_TAG` messages are not a supported compatibility format.

Proposed codec:

```python
encode(kind, fields, team_code, width, height) -> int
decode(word, now, team_code, width, height) -> Packet | None
```

`fields` is the typed data for that kind, not an assumed universal payload structure. `Packet` contains validated `kind`, decoded data, and optional `sender_id8` / `sent_round` only for kinds that carry them. Decoding checks the 4-bit code first, dispatches by kind, then checks that kind's ranges, coordinates, flags, and freshness. It never mutates the map or issues actions. Reject booleans as integers, negatives, u64 overflow, unknown kinds, and invalid kind-specific fields. Do not attempt to read absent ID/round fields from static-map bits.

### What the 4-bit team code verifies

`TEAM_CODE` is a lightweight format/team marker, as requested. Configure a common value in `0..15`; for examples/tests a code such as `0b1010` is sufficient. The engine does not provide the sender's team alongside a received word, so a matching code means only “candidate message using our code”.

A uniformly random enemy word matches four fixed bits with probability **1/16**. If an opponent uses the same code or copies ours, all of its matching-code packets pass this first filter. The code is not encryption, a checksum, or proof of friendly origin. Fixed scattered bit positions would not change that property. Remove the previous proposed 16-bit keyed tag, BLAKE2s dependency, and universal round/version overhead.

After the marker check, validate the packet's structure and use-case context. Static reports remain shared candidates subordinate to direct observations. Dangerous coordination requires a freshly visible friendly dragon and local action checks; a matching code alone never authorizes suicide or an attack. Correctly formatted enemy packets cannot be guaranteed to be rejected by this compact protocol.

### Sender ID: 8 bits only for messages that need it

Use **8 bits**, rather than 6, in `ALLY_STATUS`, `MERGE_OFFER`, `MERGE_READY`, and `FACT_ACK`. This spends identity bits mainly on Use 2, particularly eating each other, and on acknowledgements that must distinguish recipients. Ordinary static facts and child role assignments do not carry a sender ID. The kind determines whether an ID exists, so no separate “ID present” flag is needed.

The [protocol](git/documentation/official/protocol.md) defines a game-unique dragon ID; the [splitting rules](git/documentation/official/splitting.md) assign each child the next unused ID. The 64-dragon limit is a **living-team limit**, not a limit of 64 possible IDs over the match. Six bits represent only 0–63; eight bits represent only 0–255. Neither width is a documented bound on full IDs.

Therefore define `sender_id8 = full_dragon_id % 256` as an explicit **short ID**. It is the full value only when the actual ID fits. This is intentional compression, not silent overflow, and the full engine ID remains in local state.

- Resolve identity by the packet's sender-head coordinate, a currently visible friendly head there, and agreement between its full observed ID modulo 256 and `sender_id8`.
- For status and ACK, use their `head12`. For an offer the sender is the collector; for ready the sender is the donor. Thus every identity-bearing kind also supplies its sender position without a separate universal coordinate field.
- Do **not** discard a message solely because its short ID equals ours: IDs 7 and 263 both encode as 7. Treat it as a self-return when its sender coordinate is our current head and the short ID agrees, or when an otherwise unambiguous locally verified identity is our full ID. Ambiguous identity means ignore/defer the coordination action.
- Compare/store full resolved IDs for peer state and distinct-ally ACK counts. Never merge peer records or count recipients by the 8-bit value alone.
- No locally verifiable sender means the report cannot start or advance dangerous coordination. Do not assume an 8-bit match authenticates a sender.
- A full-ID extension can be specified later if nonlocal identity is needed. Do not reserve additional ID bits in every packet now. Static self-returns are harmless duplicate facts and need no identity field.

### Compact coordinates and case-specific layouts

Use fixed coordinate packing independent of actual board width:

- `tile12 = (y << 6) | x`, with `x < w` and `y < h` checked on decode.
- `edge13 = (tile12 << 1) | orientation`, where orientation 0 means the tile's north edge and 1 means its west edge.
- Convert east/south slots to their wrapped west/north canonical equivalent before encoding. Decode to the map's `idx*4+d` convention only after validation.

Every row below totals **56 data bits**. Fields are listed most significant first; the shared 8-bit header is additional.

| Kind | Value | Case-specific 56-bit data | Purpose / identity requirement |
|---|---:|---|---|
| `PORTAL_ENDPOINT` | 0 | `edge13 + portal_id42 + urgent1` | Use 0 / urgent portal sharing; no sender ID |
| `STATIC_EDGES` | 1 | Four entries of `edge13 + state1` | Use 0: up to four open/kelp edges; no sender ID |
| `CHILD_ASSIGN` | 2 | `round9 + child_head12 + role3 + goal13 + flags3 + context16` | Use 1: newborn role, goal, and role-specific context; no sender ID |
| `ALLY_STATUS` | 3 | `sender_id8 + round9 + head12 + length13 + tail12 + flags2` | Use 2 eating: position/length and optional collection context |
| `MERGE_OFFER` | 4 | `sender_id8 + round9 + collector_head12 + donor_head12 + token8 + flags7` | Use 2 eating: sender is the collector |
| `MERGE_READY` | 5 | `sender_id8 + round9 + collector_head12 + donor_head12 + token8 + flags7` | Use 2 eating: sender is the donor |
| `FACT_ACK` | 6 | `sender_id8 + round9 + head12 + fact_digest27` | Use 2 portal sharing: locally resolve the acknowledging ally |
| `EXT_FRAGMENT` | 7 | `origin_head12 + transfer4 + index3 + final1 + chunk36` | Extended static records; transaction address, no sender ID |
| `PORTAL_PAIR` | 8 | `edge_a13 + edge_b13 + portal_id29 + urgent1` | Use 0 / urgent sharing: a complete portal connection in one word |
| Reserved | 9–15 | No accepted decoder until specified | Further case/subcase extensions |

For `STATIC_EDGES`, `state1` is 0=open or 1=kelp, mapped to the existing map enum values 1 and 2. Sort edges canonically; if fewer than four facts are available, repeat the last entry to fill the packet. The receiver deduplicates entries. Do not send an empty packet, mix contradictory states for the same edge, or represent portals with this kind. This uses all 56 bits without count/padding overhead.

For `PORTAL_PAIR`, sort the two distinct canonical edges, require equal orientation, and validate their common ID against local knowledge. Apply both endpoints atomically or reject the conflicting pair. IDs below `2**29` fit the complete-pair form. Larger IDs use independently useful endpoint packets up to `2**42-1`; still larger supported IDs use the extension below. A one-sided discovery uses `PORTAL_ENDPOINT` regardless of ID size. Never clip or mask portal IDs.

`length13` must satisfy `2 <= length <= w*h`. In `ALLY_STATUS`, flags bit 0 means the tail coordinate is known; otherwise zero `tail12`. Bit 1 means the sender is available to participate in collection. A reported tail is advisory and does not establish the intervening body or a safe collection route.

For merge flags, `MERGE_OFFER` bit 0 distinguishes initial offer (0) from renewed collection commitment (1); bits 1–6 must be zero for now. `MERGE_READY` flags must be zero. These spare bits remain available **inside this subcase**, not as common overhead; allocate them only when an actual field is defined. A renewed bit without a matching locally established transaction does not authorize sacrifice.

### Separate encoding and decoding for every subcase

Only `pack_header(team_code, kind, payload56)` and `unpack_header(word)` are shared. They do not decide the meaning of data bits. Use an encoder/decoder registry keyed by `kind`:

| Message kind | Payload encoder | Payload decoder |
|---|---|---|
| `PORTAL_ENDPOINT` | `encode_portal_endpoint` | `decode_portal_endpoint` |
| `PORTAL_PAIR` | `encode_portal_pair` | `decode_portal_pair` |
| `STATIC_EDGES` | `encode_static_edges` | `decode_static_edges` |
| `CHILD_ASSIGN` | `encode_child_assignment` (dispatches by role) | `decode_child_assignment` (dispatches by role) |
| `ALLY_STATUS` | `encode_ally_status` | `decode_ally_status` |
| `MERGE_OFFER` | `encode_merge_offer` | `decode_merge_offer` |
| `MERGE_READY` | `encode_merge_ready` | `decode_merge_ready` |
| `FACT_ACK` | `encode_fact_ack` | `decode_fact_ack` |
| `EXT_FRAGMENT` | `encode_ext_fragment` | `decode_ext_fragment` |

Each payload encoder accepts only its typed subcase fields and returns a 56-bit payload. Each decoder interprets only that schema and returns its typed record or `None`. The outer `encode`/`decode` functions perform header packing/checking and registry dispatch. Unknown kind means rejection, never fallback to a default decoder.

Child assignments have a second dispatch layer: parse their `round9 + child_head12 + role3` prefix, then pass the remaining 32 bits to `encode/decode_child_normal`, `encode/decode_child_portal_explorer`, `encode/decode_child_portal_courier`, or `encode/decode_child_attacker`. Those subcase functions own the meanings and validation of `goal13 + flags3 + context16`. A courier's counterpart-edge bits must never be interpreted as an attacker's enemy-ID bits. Unknown/disabled roles are rejected.

Likewise, offer and ready are distinct codecs even though some field widths coincide: they have different sender roles and flag rules. Extended-record assembly dispatches by `record_type` only after the record is complete. Future subcases must define their own exact bit budget, typed fields, encoder, decoder, and tests before their kind/role is accepted.

For example, the sender ID occupies data bits 55–48 in `ALLY_STATUS`; the same positions are part of the edge coordinate in `PORTAL_ENDPOINT`. No common parser reads them as an ID before dispatch. Similarly, static bits are never treated as a timestamp. Tests must cover round trips per subcase and correct routing of identical raw data bits under different discriminators; a changed discriminator is not automatically detectable as tampering by a four-bit team marker.

### Extended static records

Define the first extended record as `PORTAL_ENDPOINT_EXT`. Its bitstream is:

`record_type2 + record_bit_length7 + edge13 + portal_id64 + urgent1`

This is 87 bits, padded with zeros to **three 36-bit chunks**. `record_bit_length` is 78, the body length after the 9-bit prefix. Support nonnegative portal IDs below `2**64`; larger IDs are explicitly unsupported and skipped without modifying the map. Confirm actual engine/map ranges in Task 1 and record this wire limit. The common short endpoint already handles IDs below `2**42`.

Reassembly key: `(origin_head12, transfer4)`. The origin coordinate stays fixed for this transfer even if its sender moves. It is a transaction namespace, not an authenticated sender identity. Retire transfer numbers for longer than the reassembly TTL before reuse at that origin; conflicting fragments invalidate the assembly. Validate the complete record, bounds, padding, final index, and expected number of chunks before applying it. Partial records have no effect.

Cap assemblies at eight per dragon and expire them 12 rounds after first reception. Static fragments contain no transmission round; local assembly age limits memory use, not replay by an adversary. Loss, conflicting replay, or namespace collision causes discard/retry, not a guessed record. Child roles and dynamic merge messages never depend on fragmentation. Relays forward complete decoded facts using their own transfer identity.

### Child roles and goal interpretation

| Role | Value | `goal13` | `flags3` and `context16` |
|---|---:|---|---|
| `NORMAL` | 0 | Optional target tile in low 12 bits; high bit zero | Flag bit 0 = goal present; otherwise zero goal. Context and other flags zero |
| `PORTAL_EXPLORER` | 1 | Canonical portal edge | Flag bit 0 = portal ID present in context16; omit it if unknown or too large, never truncate |
| `PORTAL_COURIER` | 2 | Canonical discovery endpoint | Flag bit 0 = counterpart supplied in low 13 context bits; high three context bits zero |
| `ATTACKER` | 3 | Enemy head tile in low 12 bits; high bit zero | Flag bit 0 = full target enemy ID supplied in context16; omit if it does not fit |
| `DEFENDER` | 4 | Reserved | Reject until its deferred planner exists |
| Reserved | 5–7 | Reserved | Reject |

For special roles, flags bits 1–2 are zero; when flag bit 0 is clear, context is zero. Context IDs here are **full IDs when representable**, distinct from the deliberate 8-bit sender short ID. A courier may receive both endpoint coordinates in the core, but still needs the portal ID from local observation or a received fact before inserting a pair into the map's ID-based registry. Unknown-ID endpoint geometry remains pending context, not a fabricated portal registration.

An attacker assignment names a goal to re-identify locally. If a full target ID was supplied, require an exact local match; otherwise bind the locally visible enemy ID on receipt. Cancel on missing or changed identity. A child's own ID is not known in advance by assumption; `child_head12`, birth round, and split context address the assignment.

### Freshness, self-returns, and deduplication

- Static edge/endpoint/pair packets carry **no timestamp**. Accepted facts persist; replayed identical facts are deduplicated. Direct observations and conflict handling prevent a repeated report from overwriting stronger evidence. Do not promise packet-age rejection for these kinds.
- Child and dynamic coordination packets carry an absolute 9-bit round, covering 0–500. Reject 501–511, future rounds, and expired packets; no modulo-round age calculation is needed. Dynamic orders are not relayed or re-stamped.
- Accept `CHILD_ASSIGN` only on the process's first turn, for its current head coordinate, with send round equal to the current round. Require positive split context from the TIR/nearby parent geometry where observable. A restarted process must not adopt arbitrary ambient assignments; ambiguity falls back to normal behavior.
- Accept status/merge/ack packets only at age 0 or 1, and expire each local handshake after two rounds without progress. Resolve their short sender IDs using visible head/full-ID evidence before acting on them.
- Deduplicate exact words within the receive window, static facts by canonical content, and merge messages by **resolved full peer ID**, token, and stage. Self-returned static facts need no special sender test; they are duplicates.
- `FACT_ACK` contains a 27-bit digest of a normalized complete pair. Locally resolve its sender, exclude self, and count each full ally ID once for a pending fact. Ignore unknown senders or a digest matching more than one pending fact. This is best-effort evidence, not engine-provided attribution.
- Bound receive work, queues, caches, acknowledgements, and assemblies. Many dragons can hit us, so the incoming word count is not limited to four.

---

## Public Interfaces and Turn Order

All public communication methods live in `sonar.py`. Internal helpers may be private functions/classes in the same module; avoid exposing packet bit manipulation to `main.py`.

```python
Sonar(team, width, height)
Sonar.receive(ct, m, body, now, first_turn) -> ReceivedEvents
Sonar.share_static_map(m, now) -> None
Sonar.pass_memory_to_child(m, body, child_size, role, goal, now) -> bool
Sonar.communicate_with_ally(m, ally_id, purpose, context, now) -> bool
Sonar.plan_role(ct, m, body, now) -> RoleDecision | None
Sonar.flush(ct, m, body, now) -> SendSummary
```

- `ReceivedEvents` contains validated assignments, static changes, and advisory peer reports. It is not a list of actions to execute blindly.
- `pass_memory_to_child` queues a **pending split intent** and captures the known child head, intended size, role, and goal. It does not send `SPLIT`. A `False` result means the special handoff cannot be prepared; an emergency split may still proceed with an ordinary child.
- `communicate_with_ally` validates current visibility/reachability and queues a purpose-specific packet. Its result means “queued”, never “delivered”.
- `RoleDecision` is an explicit movement/split/attack proposal, checked through existing safety and action code. A role never writes raw movement commands from the codec.
- `SendSummary` records direction, packet kind, fact/transaction key, and expected route status for next-turn echo bookkeeping. It records no fabricated delivery confirmation.

Proposed loop:

```python
while unswbc.update(ct, game):
    now = game.get_round_num()
    m.update(ct, now)                  # direct observations win
    body.update(ct, m)                 # current own body
    events = sonar.receive(ct, m, body, now, first_turn)
    pathfinding.clear_cache()          # after any shared topology changes
    enemies.update(ct, m)              # local dynamic evidence only
    execute_turn()                    # roles / coordination / normal planners
    body.predict(ct, m)                # consumes actions.take exactly once
    sonar.share_static_map(m, now)     # offers facts, does not send yet
    sonar.flush(ct, m, body, now)      # uses predicted body and last_action
    unswbc.end_turn()
```

The sonar object persists for the life of one dragon process. It is recreated, with empty role/queues/caches, in each child process. `first_turn` is consumed only after incoming assignments have been considered.

### Outgoing priorities

For each direction, select one candidate in this order:

1. Matching split-child core assignment.
2. Active local merge transaction or directed acknowledgement.
3. Urgent portal fact from an active courier.
4. Endgame status needed to start or maintain a transaction.
5. Routine static-map fact.

The scheduler resolves conflicts before emitting. `share_static_map` fills only available directions; it never sends a second word over a reserved direction. With no eligible fact, leave the direction unused.

Default broadcast repeats the selected high-value fact on all free directions for reach. A `PORTAL_PAIR` conveys both endpoints in one word when its ID fits; otherwise rotate the two endpoint records on subsequent turns. Do not send one endpoint once north and the other once south and assume anyone acquired both. Targeted links likewise transmit one core word per reachable direction per turn.

Route prediction uses final heading/body. Treat unknown terrain, an unknown tail, a hidden blocking dragon, or an unknown portal exit as uncertain. Routine broadcasts can use uncertain rays; targeted dangerous coordination requires a known current route and still waits for the protocol's next step.

## File Structure

All implementation paths in this table are under `bots/ourbot/botv4_newsonar/`.

| File | Responsibility |
|---|---|
| `sonar.py` | **New:** codec, typed payloads, receive validation, queues, use-case state, roles, scheduler |
| `mapping.py` | **Modify:** static provenance, shared edge/portal merge, conflict repair, dirty facts |
| `main.py` | **Modify:** receive/plan/predict/flush order and special-role dispatch |
| `communication.py` | **Retire from active use:** no second encoder, sender, or suicide decision |
| `hyperparameters.py` | **Modify:** flags and bounded communication/role settings |
| `explorer.py` | **Modify:** safe goal-directed portal child movement |
| `attacking.py` | **Modify if needed:** child-specific target validation using existing sprint simulation |
| `actions.py`, `selfbody.py` | Reuse existing contracts; change only if a pinned integration test proves a missing interface |
| `enemy_length.py` | Experimental advisory integration only in Task 13 |
| `run_tests.sh` | **Fix:** interpreter path for this checkout |
| `tests/conftest.py` | Echo fixtures, sonar inbox setup, fresh state isolation |
| `tests/sonar_world.py` | **New:** ordered multi-dragon fixture, cross-checked against engine replay cases |
| `tests/test_sonar_codec.py` | Common-header vectors, separate subcase codecs, field bounds, and short-ID collisions |
| `tests/test_sonar_map.py` | Map merge, provenance, portal pairing, correction |
| `tests/test_sonar_receive.py` | Expiry, dedup, flooding, extended records |
| `tests/test_sonar_scheduler.py` | Direction ownership, priorities, TIR, post-action addressing |
| `tests/test_sonar_children.py` | Birth handoff and role lifecycle |
| `tests/test_sonar_portal.py` | Portal explorer/courier timeline and retry bounds |
| `tests/test_sonar_merge.py` | Local merge state machine and collection safety |
| `tests/test_sonar_integration.py` | Whole-turn ordering and failure paths |
| `tests/test_sonar_cost.py` | Bounded work regressions; actual judge cost measured in arena |
| `tests/test_main.py`, `tests/test_communication.py`, `tests/test_no_raw_sends.py` | Migrate old assumptions and enforce sole output ownership |

---

### Task 1: Establish the baseline and pin the engine contract

**Files:**
- Modify: `bots/ourbot/botv4_newsonar/run_tests.sh`
- Modify: `bots/ourbot/botv4_newsonar/tests/conftest.py`
- Create: `bots/ourbot/botv4_newsonar/tests/sonar_world.py`
- Create: `bots/ourbot/botv4_newsonar/tests/test_sonar_integration.py`

**Interfaces:**
- Consumes: official protocol-3 helper and documented movement/split semantics.
- Produces: a clean test command, recorded baseline, and delivery fixtures with independent engine evidence.

- [ ] **Step 1: Inspect the checkout and interpreter.** Preserve unrelated changes, record baseline commit and Python/engine versions, then create the feature branch. This checkout has `.venv` beside `git/`, while the current runner changes to the repo root and invokes `.venv/bin/python` there. Fix the runner to select the actual environment through a documented override/default; keep `PYTHONPATH` cleared and plugin autoload disabled.
- [ ] **Step 2: Run the existing botv4_newsonar suite and save its real result.** Resolve baseline failures separately; do not label existing failures as sonar regressions or invent a test count.
- [ ] **Step 3: Add inbox, echo, and ordered-turn fixtures.** Keep raw command recording separate from action application and sonar delivery. The fixture must apply the final action, cast surviving rays, append new children, and expose messages only when the recipient acts.
- [ ] **Step 4: Pin engine cases.** Cover all directions, same-direction last-write-wins, wrap, kelp, ordinary and portal-blocked rays, range exhaustion, self-hit, same-round versus next-round reception, fatal-action suppression, and TIR after split. Compare straight/bent/wrapped/portal split cases to actual engine replays; a hand-written fake alone is not proof.
- [ ] **Step 5: Verify range/startup assumptions.** Check the actual round-zero/newborn behavior, portal ID representation, monotonically allocated dragon IDs (including values above 255), maximum map size, and whether sonar reaches a child's first input before it has replied with protocol 3. A newborn u64 limitation is a release blocker for this wire design, not permission to silently truncate it.
- [ ] **Step 6: Commit the harness and runner fix.** Suggested message: `botv4-newsonar: pin sonar delivery and split timing contracts`.

**Run:** `bots/ourbot/botv4_newsonar/run_tests.sh`

**Expected:** Existing behavior remains covered; delivery-contract fixtures match engine observations. Record any spec/engine disagreement before proceeding with dependent behavior.

---

### Task 2: Implement the pure 64-bit codec

**Files:**
- Create: `bots/ourbot/botv4_newsonar/sonar.py`
- Create: `bots/ourbot/botv4_newsonar/tests/test_sonar_codec.py`
- Modify: `bots/ourbot/botv4_newsonar/hyperparameters.py`

**Interfaces:**
- Produces: `Packet`, message/role constants, canonical edge conversion, `encode`, and `decode` from the protocol contract.
- No map mutation, helper output, movement, or role transition occurs in this task.

- [ ] **Step 1: Write failing round-trip and golden-vector tests.** Use a test-only 4-bit team code and pin exact words for every kind and child subcase, x/y 0 and 63, both edge orientations, wrapped canonical edges, round 0 and 500 where present, and payload limits. Assert static kinds have no sender-ID or timestamp overhead.
- [ ] **Step 2: Add rejection cases.** Negative values, booleans, `2**64`, out-of-map coordinates, conflicting duplicate edge states, invalid flags/padding, unsupported roles/kinds, and a wrong team code return `None` on decode or a defined encoding error on construction. Test future/stale rounds only for kinds carrying a round. Test 4-bit marker matches as candidates, not proof of an ally.
- [ ] **Step 3: Implement the common header and separate subcase codecs.** Document bit shifts and dispatch tables next to the code. Each encoder/decoder owns its own payload fields; child role dispatch has separate role codecs as well. Test unknown kinds/roles, missing required fields, illegal fields from a different schema, and role-specific interpretation. Do not add a universal sender, round, version, or keyed tag.
- [ ] **Step 4: Encode the short portal endpoint and extended-record stream.** Test portal IDs at the `2**29` pair boundary, `2**42` endpoint boundary, `2**64-1`, and the unsupported upper boundary; test three-chunk extended records. Separately test sender IDs 7 and 263: both encode short ID 7, but visible full identity keeps them distinct and does not falsely drop the other ally as self.
- [ ] **Step 5: Run targeted tests and commit.** Suggested message: `botv4-newsonar: add validated sonar packet codec`.

**Run:** `bots/ourbot/botv4_newsonar/run_tests.sh -k sonar_codec`

**Expected:** Exact bit widths and subcase-specific round trips; structurally invalid traffic is rejected. A valid-looking packet with the right 4-bit marker still needs contextual validation, and a short-ID collision never becomes a full-identity match.

---

### Task 3: Add static-map provenance and safe merging

**Files:**
- Modify: `bots/ourbot/botv4_newsonar/mapping.py`
- Create: `bots/ourbot/botv4_newsonar/tests/test_sonar_map.py`

**Interfaces:**
- Produces: `Map.merge_static_fact(fact) -> bool`, direct/shared provenance, and a bounded dirty-fact feed for sonar.
- Consumes: canonical open/kelp/portal endpoint facts, not raw packet words.

- [ ] **Step 1: Test merging before implementing it.** Unknown edge filled by a report; duplicate ignored; direct observation wins; conflicting shared reports quarantined; same physical edge from opposite sides deduplicated; two opposite portal endpoints received in either order become connected. Also test a single decoded `PORTAL_PAIR`: both endpoints become available together, while a conflict at either endpoint rejects the pair without leaving a partial update.
- [ ] **Step 2: Separate observation provenance.** Keep authoritative direct static facts and accepted shared candidates distinguishable. A direct observation upgrades provenance even when its values equal an existing shared fact; the current same-value fast return must not skip that upgrade. `last_seen` continues to mean direct tile observation. Shared terrain must not cause remembered-pearl logic to believe a tile was visited.
- [ ] **Step 3: Validate portals as pairs of physical edges.** Reject duplicate endpoints, orientation mismatch, conflicting IDs for an endpoint, and a third distinct endpoint for the same ID. Two slots of one physical edge are one endpoint, not a complete portal.
- [ ] **Step 4: Repair affected topology atomically.** Before replacing/removing a shared endpoint, remove its old registry membership and unlink all affected partner slots, then rebuild from surviving direct/accepted facts. The existing `set_edge` fast path and `_register_portal` are not sufficient for this correction by themselves. Preserve direct endpoints if only a shared partner is invalidated.
- [ ] **Step 5: Expose changed facts without a whole-board scan each turn.** Update a dirty set on accepted changes; use an incremental bounded cursor for resending older facts. Clearing a queue entry must not forget map knowledge.
- [ ] **Step 6: Run map and pathfinding regressions, then commit.** Suggested message: `botv4-newsonar: merge shared terrain with provenance and portal repair`.

**Run:** `bots/ourbot/botv4_newsonar/run_tests.sh -k 'sonar_map or mapping or pathfinding'`

**Expected:** Shared facts improve static topology without changing dynamic arrays. Corrections leave no stale shortcuts or poisoned portal memberships.

---

### Task 4: Build bounded receive processing and persistent state

**Files:**
- Modify: `bots/ourbot/botv4_newsonar/sonar.py`
- Modify: `bots/ourbot/botv4_newsonar/hyperparameters.py`
- Create: `bots/ourbot/botv4_newsonar/tests/test_sonar_receive.py`

**Interfaces:**
- Produces: `Sonar.receive`, `ReceivedEvents`, per-process role/peer/fact state, reassembly, and bounded receive caches.

- [ ] **Step 1: Test empty, duplicate, hostile, stale, self-returned, and mixed inboxes.** Include valid messages after garbage, a truncated extended record, reordered/conflicting fragments, transfer reuse, and locally expired assemblies. Verify static duplicates are harmless without sender IDs, dynamic self-returns use coordinate/full-identity checks, and equal short IDs at different visible heads are not confused.
- [ ] **Step 2: Read once and apply in explicit stages.** Check the common code/kind; call the matching subcase decoder; resolve sender identity only for identity-bearing kinds; assemble complete static records; deduplicate facts; merge static knowledge; emit advisory dynamic events; evaluate assignment eligibility. Do not let a malformed word skip the rest of an otherwise valid receive batch.
- [ ] **Step 3: Set initial work limits.** Start with 64 raw words examined per turn, 256 recent-word/fact-cache entries, eight fragment assemblies, and 12-round reassembly expiry. Use a rotating selection offset for oversized inboxes so a persistent prefix cannot monopolize all work. Document that floods can still cause loss; safety must tolerate it.
- [ ] **Step 4: Avoid unbounded copies and sorting in bot code.** The helper already returns a copied inbox; cap decoding and additional allocation after that call. If the helper's own copy dominates measured cost, report it explicitly rather than claiming the entire input path is bounded by 64.
- [ ] **Step 5: Reset state correctly in tests and new processes.** A child starts without its parent's map, role, token counters, peer table, or acknowledgement set.
- [ ] **Step 6: Run targeted tests and commit.** Suggested message: `botv4-newsonar: process sonar inboxes with bounded persistent state`.

**Run:** `bots/ourbot/botv4_newsonar/run_tests.sh -k sonar_receive`

**Expected:** Partial/corrupt traffic has no side effects; accepted state and per-turn work stay within the configured limits.

---

### Task 5: Implement the four-direction scheduler

**Files:**
- Modify: `bots/ourbot/botv4_newsonar/sonar.py`
- Create: `bots/ourbot/botv4_newsonar/tests/test_sonar_scheduler.py`
- Modify: `bots/ourbot/botv4_newsonar/tests/test_no_raw_sends.py`

**Interfaces:**
- Produces: direction reservations, `communicate_with_ally`, `flush`, and `SendSummary`.
- Consumes: `body.last_action`, `body.predicted`, known current occupancy, and queued intents.

- [ ] **Step 1: Write scheduler conflict tests.** Child handoff beats map traffic; merge traffic beats background traffic; exactly one output per direction; empty queue sends nothing; stable tie-breaking; repeated calls do not emit twice.
- [ ] **Step 2: Resolve post-action geometry.** For moves, final heading is the last requested direction; for splits it is unchanged. Derive TIR from the final retained tail's outward edge using known topology/body facing, including portal connections, rather than subtracting Cartesian coordinates.
- [ ] **Step 3: Keep routing conservative.** Ray traversal is bounded by `w+h`. Portal direction remains consistent with the checked-in rules. The first known blocker owns the result; unknown terrain/body data makes the result uncertain, not a guaranteed ally hit. For a split, represent the new child as an additional body in the predicted route context.
- [ ] **Step 4: Encode at flush time.** Status uses the predicted head and length, never pre-move values. Abort targeted position-dependent messages if their final source/target assumptions fail. Static facts can still be broadcast opportunistically when the final head is unknown.
- [ ] **Step 5: Add the sole-sender guard.** Allow the existing `communication.py` sender temporarily through this task so the intermediate commit passes. Task 6 removes that exception together with the legacy call sites; after that, only `sonar.py` calls directed sonar output. Keep the movement-output guard for `actions.py` separate; inspect actual calls rather than flagging mentions in comments.
- [ ] **Step 6: Run tests and commit.** Suggested message: `botv4-newsonar: schedule sonar once per direction after actions`.

**Run:** `bots/ourbot/botv4_newsonar/run_tests.sh -k 'sonar_scheduler or no_raw_sends'`

**Expected:** Direction ownership is deterministic and post-action facts are correctly encoded. Helper success means output accepted, not delivered.

---

### Task 6: Integrate Use 0 — routine static-map sharing

**Files:**
- Modify: `bots/ourbot/botv4_newsonar/sonar.py`, `main.py`, `hyperparameters.py`
- Modify: `bots/ourbot/botv4_newsonar/communication.py`
- Modify: `bots/ourbot/botv4_newsonar/tests/test_main.py`, `test_communication.py`
- Modify: `bots/ourbot/botv4_newsonar/tests/test_sonar_integration.py`

**Interfaces:**
- Produces: `share_static_map`, one receive/flush loop, feature flags, and the active replacement for legacy broadcasts.

- [ ] **Step 1: Pin fact selection order.** Urgent completed portal discoveries; endpoints of completed portal pairs; one-sided portal endpoints; static edges near known portal entrances/exits; general kelp. General open terrain is not a background priority outside portal neighborhoods.
- [ ] **Step 2: Add bounded fairness.** Prefer one `PORTAL_PAIR` word for a completed pair whose ID fits 29 bits. Otherwise send its two endpoint facts on successive opportunities. Avoid repeatedly announcing one portal forever: rotate equal-priority facts and, after an initial new-fact burst, allow an aged lower-priority item after eight routine sends. Urgent role traffic has its own bounded lifetime.
- [ ] **Step 3: Define portal neighborhoods.** Start with wrapped Chebyshev radius 2 around both tiles adjacent to each known endpoint. Send known open/kelp edge facts there; a static description never claims the exit is free of dragons.
- [ ] **Step 4: Wire receive and flush into `main`.** Integrate the documented loop, invalidate pathfinding caches after shared topology changes, and ensure early planner returns still reach prediction/flush. Test ordinary moves, sprint, split, no-action death, and unknown prediction.
- [ ] **Step 5: Retire the old active communication path.** Remove calls to legacy `read`, `send_all`, `should_suicide`, and `send_status`, and remove the temporary legacy exception from the sole-sender test. Until Task 11 is complete, disable sonar-triggered voluntary merging explicitly; do not keep the old unsafe suicide rule as a compatibility fallback. Port useful tests, then remove unused legacy code or keep only an explicitly deprecated non-sending shim.
- [ ] **Step 6: Run the complete suite and commit.** Suggested message: `botv4-newsonar: share prioritized static facts through unified sonar`.

**Run:** `bots/ourbot/botv4_newsonar/run_tests.sh`

**Expected:** Map sharing works over lossy multi-turn exchanges. There is one active wire format and one sonar sender, and normal action selection remains covered.

---

### Task 7: Implement Use 1 — split-child handoff

**Files:**
- Modify: `bots/ourbot/botv4_newsonar/sonar.py`, `main.py`
- Create: `bots/ourbot/botv4_newsonar/tests/test_sonar_children.py`
- Modify: `bots/ourbot/botv4_newsonar/tests/test_sonar_integration.py`

**Interfaces:**
- Produces: `pass_memory_to_child`, pending split intents, and first-turn assignment acceptance.
- Consumes: legal split size, tail-first current body, final recorded action, role-specific goal.

- [ ] **Step 1: Test the split geometry.** For `B=[a,b,c,d,e,f]`, `k=2`, assert parent `[c,d,e,f]`, child `[b,a]`, child head `a`, and handoff from the new parent tail toward the child. Include k=2, k=L-2, bent bodies, wrap, portal boundaries, and unknown positions.
- [ ] **Step 2: Queue the core before requesting split.** Capture old tail/head context while it still exists. After prediction, flush only if `body.last_action == ('split', intended_k)`. A later overriding move or different split cancels the stale assignment.
- [ ] **Step 3: Cover every existing split branch.** Idle split, first-turn escape split, enemy-head avoidance split, and trapped split get a normal assignment where possible. A split needed for survival must not become illegal or be withheld solely because its message cannot be prepared.
- [ ] **Step 4: Protect the one guaranteed opportunity.** Reserve the rearward direction for the compact role/goal packet. Do not replace it with a fragment or static map packet. Map delivery in other directions is opportunistic; the child is not guaranteed to receive it.
- [ ] **Step 5: Accept before the child fallback.** Select the child-role decoder, then validate its role-specific context, round, target head, first-turn state, and available birth geometry. Conflicting assignments cause normal behavior, not last-message-wins role selection. No assignment means the existing autonomous child behavior.
- [ ] **Step 6: Run tests and commit.** Suggested message: `botv4-newsonar: hand compact roles to split children via TIR`.

**Run:** `bots/ourbot/botv4_newsonar/run_tests.sh -k 'sonar_children or sonar_integration or main'`

**Expected:** Legal, validated split handoffs reach the child's first decision in engine cases. Lost or unverifiable handoffs produce ordinary children, not deadlocks.

---

### Task 8: Add role dispatch and goal-specific information selection

**Files:**
- Modify: `bots/ourbot/botv4_newsonar/sonar.py`, `main.py`, `explorer.py`, `hyperparameters.py`
- Modify: `bots/ourbot/botv4_newsonar/tests/test_sonar_children.py`

**Interfaces:**
- Produces: persistent role state, `plan_role`, explicit expiry/completion transitions, and role-aware map selection.

- [ ] **Step 1: Test the role lifecycle.** `NORMAL`, `PORTAL_EXPLORER`, `PORTAL_COURIER`, and `ATTACKER` have entry, active, completed, expired, and aborted cases. Unsupported defender roles never activate.
- [ ] **Step 2: Keep safety above the mission.** An assigned mission may select a goal but cannot override illegal movement, an unaffordable sprint, or split constraints. A danger response can pause/abort the mission. Courier survival must be evaluated before the current general attack branch, which otherwise returns early with a suicidal sprint.
- [ ] **Step 3: Select useful follow-up facts.** Normal child: standard portal/map order. Portal explorer: target endpoint, known counterpart, nearby terrain. Courier: the discovered endpoint pair, then nearby terrain. Attacker: route terrain outside its initial visible window and current local target validation.
- [ ] **Step 4: Avoid redundant initial-window map data when targeting a child.** Compute its wrapped 7×7 tile window from the captured child head. Omit edges already exposed by that window, including border edges of visible tiles; do not omit unseen facts merely because they are near the parent. This optimization applies only when the intended receiver's window is known.
- [ ] **Step 5: Start with bounded missions.** Initial values: explorer mission 20 rounds, attack assignment 2 rounds, courier urgency 12 rounds. Expiration falls back to normal behavior; retained static facts remain available for ordinary sharing.
- [ ] **Step 6: Run tests and commit.** Suggested message: `botv4-newsonar: dispatch bounded child missions with safe fallback`.

**Run:** `bots/ourbot/botv4_newsonar/run_tests.sh -k 'sonar_children or explore or main'`

**Expected:** `main.py` supplies intent through a small API; message selection and role state remain centralized in `sonar.py`.

---

### Task 9: Implement portal explorers, couriers, and urgent dissemination

**Files:**
- Modify: `bots/ourbot/botv4_newsonar/sonar.py`, `explorer.py`, `main.py`, `hyperparameters.py`
- Create: `bots/ourbot/botv4_newsonar/tests/test_sonar_portal.py`

**Interfaces:**
- Produces: portal exploration state machine, urgent fact queue, retry accounting, and optional locally attributable acknowledgements.

- [ ] **Step 1: Write timeline tests before role logic.** Parent creates explorer in round r; explorer takes its own turn later in r and may enter the portal; if alive, it observes the exit on its following turn and can then split. Include intervening enemies, blocked entry, team at cap, insufficient length, and entry death.
- [ ] **Step 2: Preserve portal entry context.** Before crossing, remember the entry edge/ID/direction. After survival, reconcile the actual new head and visible exit edges with that context. Do not infer a complete link from a received echo or a failed prediction alone.
- [ ] **Step 3: Prefer a short, known entry maneuver for this experiment.** Avoid a multi-step sprint through unknown geometry. A length-4 explorer can split into 2+2 only if it still has length at least 4 and the unit limit permits it on the split turn.
- [ ] **Step 4: Assign courier only when knowledge can survive the handoff.** The courier subcase can put one endpoint in `goal13` and the counterpart in `context16`, with the presence flag set. Require that the child can obtain the pair's portal ID from its own first observation or an actually delivered fact; coordinates alone do not populate the ID-based map registry. If that information cannot be preserved, send a normal/explorer assignment and let the informed parent remain the courier. Do not claim full-map inheritance or invent a missing portal ID after parent death.
- [ ] **Step 5: Prioritize the pair and bound propagation.** Repeat an urgent complete-pair word when its ID fits; otherwise repeat both endpoint records over successive opportunities. Identical received urgent facts do not reset the local urgent lifetime. On expiry, keep them in ordinary static sharing; no forwarding storm or endless special role.
- [ ] **Step 6: Handle acknowledgements and echoes honestly.** Echoes are diagnostics for attempted reach only. Initial courier completion is either two distinct, locally attributable `FACT_ACK`s for its pair digest, or a 12-round urgency timeout after attempted dissemination. Timeout is “return to normal”, not “two allies informed”. An ack digest identifies a normalized complete pair; collisions/unknown heads do not count.
- [ ] **Step 7: Protect the courier's information before a sacrifice.** While urgent, suppress elective suicide trades. Permit emergency survival actions. A further split can transfer the duty only under the same information-availability check; never assume the grandchild inherited an in-memory queue.
- [ ] **Step 8: Run engine scenarios, suite, and commit.** Suggested message: `botv4-newsonar: explore portals and relay discoveries with bounded couriers`.

**Run:** `bots/ourbot/botv4_newsonar/run_tests.sh -k 'sonar_portal or sonar_children or explore'`

**Expected:** Portal discoveries survive only where the tested information path exists. The implementation makes no promise that entering a lethal portal, or an uninformed child, can report its exit.

---

### Task 10: Implement attacking-child assignments

**Files:**
- Modify: `bots/ourbot/botv4_newsonar/sonar.py`, `main.py`, `attacking.py`, `hyperparameters.py`
- Modify: `bots/ourbot/botv4_newsonar/tests/test_sonar_children.py`
- Modify: `bots/ourbot/botv4_newsonar/tests/test_attacking.py`

**Interfaces:**
- Produces: a proposed legal split/attack mission and child-side revalidation.
- Consumes: current enemy lower bound, enemy head position, exact proposed child body, and existing sprint simulation.

- [ ] **Step 1: Add decision tests.** Enemy known minimum below 7, unknown identity, target outside the child's initial vision, too-small parent, unavailable team slot, unknown child body, and unaffordable attack all reject special split creation. `7` is the idea's starting threshold; expose it as a tunable.
- [ ] **Step 2: Evaluate the actual reversed child.** Choose the smallest legal child whose simulated sprint is feasible, while retaining at least two parent segments and checking parent survival prospects. Do not use the parent's head, heading, or body as the child's attack state.
- [ ] **Step 3: Separate split preparation from immediate attack.** Parent body positioning takes its own safe actions over preceding turns, if needed. Re-evaluate each turn; never pretend a single split also moves the child into a better starting tile.
- [ ] **Step 4: Revalidate on the child's turn.** Other dragons may act between parent and child. Require a currently visible enemy head at/near the assigned goal, bind its current ID, require the trade to satisfy the existing value rule, and call `sprint_attack_viable` with the child's current body. Missing or changed target means ordinary safe behavior, not a blind sprint into the remembered tile.
- [ ] **Step 5: Test the fatal-action rule.** A successful head trade kills the attacker and sends no sonar. Required map/courier handoff must already have happened on a surviving earlier turn.
- [ ] **Step 6: Run tests and commit.** Suggested message: `botv4-newsonar: assign and revalidate attacking split children`.

**Run:** `bots/ourbot/botv4_newsonar/run_tests.sh -k 'sonar_children or attacking'`

**Expected:** The parent can propose a useful attack child, but only the child's fresh local state authorizes its attack.

---

### Task 11: Replace endgame suicide with local merge coordination

**Files:**
- Modify: `bots/ourbot/botv4_newsonar/sonar.py`, `main.py`, `hyperparameters.py`
- Create: `bots/ourbot/botv4_newsonar/tests/test_sonar_merge.py`
- Modify: `bots/ourbot/botv4_newsonar/tests/test_main.py`, `test_communication.py`

**Interfaces:**
- Produces: status → offer → ready → collection state machine, one peer reservation per dragon, and an explicit voluntary-death decision.

- [ ] **Step 1: Pin safety and liveness tests.** No messages, equal lengths, shorter collector, enemy nearby, blocked collection route, changed peer head/ID, stale token, lost ready, competing collectors, donor death, collector death, and restart all cancel or time out without a protocol-triggered sacrifice.
- [ ] **Step 2: Discover peers locally.** During the last `MERGE_ROUNDS` (currently 75), send post-action status with `sender_id8` when a slot is available. Resolve reported head coordinates to a visible ally head, check its full ID modulo 256 against the short ID, and bind the full ID in local state. Do not drop another ally just because its short ID equals ours. A sonar word alone is not a teammate identity. Strictly longer dragons may collect; equal lengths do not mutually volunteer to die.
- [ ] **Step 3: Use a local handshake.** A collector with a fresh visible smaller donor sends an offer. The donor validates it and responds ready. The collector reserves that donor, chooses a safe collection position, and renews the offer as its commitment. Only a donor that previously sent ready and receives that renewed matching commitment may consider sacrifice. A repeated raw word cannot advance two states in one receive pass.
- [ ] **Step 4: Bind identity, coordinates, and token carefully.** Offer and ready each use their own decoder: the collector is the sender of an offer; the donor is the sender of ready. Resolve that sender's short ID to its visible full ID. Validate the current head pair, token, and offer renewal flag against the local transaction. If either head changes, refresh from visible identity/status and restart the coordinate-bound exchange; stale coordinates never attach to a new occupant. This may make merges uncommon, which is preferable to claiming reliable delivery without a stable link.
- [ ] **Step 5: Recheck at the final decision.** Donor requires a strictly longer visible ally, a fresh renewed offer, no current enemy that can contest the planned drop region, and a locally verifiable collection opportunity. Check the donor's own known body, the actual every-second-segment pearl drops, route topology, collector reach, intervening turn order, and remaining rounds. Unknown relevant body/terrain means no voluntary merge.
- [ ] **Step 6: Give collection an actual planner.** A committed collector prioritizes the expected drop zone for a short bounded interval, using safe pearl paths after the donor's death becomes visible. Do not assume normal nearest-pearl search will always eat the intended donor. If donor remains alive or enemies contest, cancel and resume normal behavior.
- [ ] **Step 7: Make deliberate death explicit.** `execute_turn` may return without a movement/split command only for a validated `MERGE_SACRIFICE` decision or existing last-resort behavior. Record the reason in debug telemetry. A dying donor cannot send a final confirmation on the death turn.
- [ ] **Step 8: Run tests and commit.** Suggested message: `botv4-newsonar: coordinate local endgame collection before sacrifice`.

**Run:** `bots/ourbot/botv4_newsonar/run_tests.sh -k 'sonar_merge or communication or main'`

**Expected:** Merger throughput is opportunistic and may take several turns. No global rendezvous or two-round completion guarantee is assumed. Remaining hidden-enemy risk is measured in replays, not described as eliminated.

---

### Task 12: Validate the complete system and enable features in stages

**Files:**
- Create: `bots/ourbot/botv4_newsonar/tests/test_sonar_cost.py`
- Modify: `bots/ourbot/botv4_newsonar/tests/test_sonar_integration.py`
- Modify: `bots/ourbot/botv4_newsonar/hyperparameters.py`
- Create: specifically named arena result artifacts under `arena/results/`

**Interfaces:**
- Consumes: all completed core tasks.
- Produces: measured correctness, cost, gameplay results, and a documented feature configuration.

- [ ] **Step 1: Run the entire botv4_newsonar suite once the final integration changes land.** Include migration tests proving the old sender and automatic proximity suicide are gone. Test each feature disabled as well as enabled; flag combinations must not create duplicate outputs or orphaned roles.
- [ ] **Step 2: Measure bounded work.** Stress a 64×64 map, many known portals, repeated broadcasts, full fragment tables, a busy inbox, newborn initialization, unknown body segments, and conflicts. Track decodes, route steps, queue sizes, and map mutations; do not substitute these counts for sandbox CPU measurements.
- [ ] **Step 3: Preserve a baseline from the recorded starting revision.** Create an isolated baseline bot export with its manifest, outside the implementation directory. Keep comparison variants separate so result labels distinguish baseline, static-only, child/portal, attacker, and merge features. Do not overwrite the working bot while matches run.
- [ ] **Step 4: Run a small smoke tournament, then all maps in both colors.** The existing harness automatically runs both color orders. From the repository root (`unsw/git/`), the current workspace interpreter is `../.venv/bin/python`; use the environment resolved in Task 1 if it differs:

```bash
env -u PYTHONPATH ../.venv/bin/python arena/tournament.py bots/ourbot/botv4_newsonar /absolute/path/to/botv4_newsonar-baseline bots/starterbot --maps default_small,arena --repeats 1 --sandbox --replays --jobs 2 --tag sonar-smoke
env -u PYTHONPATH ../.venv/bin/python arena/tournament.py bots/ourbot/botv4_newsonar /absolute/path/to/botv4_newsonar-baseline bots/starterbot --maps all --repeats 2 --sandbox --replays --jobs 4 --tag sonar-core
```

Replace the baseline placeholder with the actual recorded export path. No seed option is assumed; record the harness/engine setup and actual repetitions for reproducibility. Use additional variants only where they resolve a feature's value or cost.

- [ ] **Step 5: Read quantitative and replay evidence.** Record win rate by map and color, longest surviving dragon, mean/max and computed p95 CPU points, over-limit events, invalid-action deaths, child assignment success, completed portal pairs learned, courier timeouts, and completed/failed merge collections. Add bounded test/debug instrumentation for metrics the harness does not already collect; never claim an unavailable metric was measured.
- [ ] **Step 6: Apply release gates.** Zero new protocol errors, zero new over-limit events, no unexpected invalid splits, no malformed-packet-triggered sacrifice, and no duplicate direction outputs. Investigate repeatable survival/win-rate regressions and keep the responsible optional feature disabled until resolved. Report measured communication cost rather than promising no increase over a bot that sends much less information.
- [ ] **Step 7: Stage feature rollout.** First static-map sharing; then ordinary child roles; then portal exploration/couriers; then attack children; then coordinated merge. Experimental enemy reports remain off. Enable each only after its own tests and arena evidence pass.
- [ ] **Step 8: Commit scoped code/config/results and report readiness.** Suggested message: `botv4-newsonar: validate sonar core and record arena results`. Review the exact staged paths; avoid broad staging of unrelated checkout changes. Merge through the authorized repository workflow.

**Expected:** The release configuration is supported by actual tests and match evidence, with failure modes and disabled experiments clearly recorded.

---

### Task 13: Optional experiment — enemy-body reports

**Status:** Deferred until the core is measured. Disabled by default. This task covers the difficult idea without presenting an unresolved estimator as safe to deploy.

**Files:**
- Modify: `bots/ourbot/botv4_newsonar/sonar.py`, `enemy_length.py`, `hyperparameters.py`
- Create: `bots/ourbot/botv4_newsonar/tests/test_sonar_enemy.py`

**Interfaces:**
- Proposed report: enemy identity, observation round, reporter context, observed segment count, boundary tile/direction pairs, and completeness/uncertainty flags.
- Output: separate advisory enemy evidence; no writes to the live occupancy map.

- [ ] **Step 1: Establish identifiability before encoding.** Build examples with disjoint views, overlapping views, multiple disconnected visible body intervals, coiled bodies, wrap, portals, growth, sprint shrinkage, and splits. Two boundary coordinates and a count do not generally establish the exact set of observed segments or prove no overlap.
- [ ] **Step 2: Define conservative combination.** For compatible same-state lower-bound reports, `max(local_bound, reported_bound)` is the default, never their sum. Account for enemy turns, sprint shrinkage, death, and split between observations before treating an older bound as current. Only a proved common snapshot and disjoint segment evidence can justify adding counts.
- [ ] **Step 3: Measure a feasible delivery format.** Budget the complete report against its own 56-bit case-specific layout, subtracting 8 bits only if reporter identity is needed and 9 bits for observation time. Enemy identity and boundary evidence also consume that payload; do not assume all of it fits. Multi-packet delivery to one receiver may take several turns and become stale before completion. Prototype a small advisory head/length report or a tightly bounded evidence transfer, then specify a new kind, exact widths, correlation identity, observation time, assembly expiry, and overflow behavior before implementing it.
- [ ] **Step 4: Require geometric feasibility.** Two allies on opposite sides of an enemy body may be unable to communicate at all. Test blocked rays and lost fragments; incomplete evidence must not upgrade a minimum to exact length or authorize a suicide attack.
- [ ] **Step 5: Implement only if evidence and cost support it.** Keep reported estimates separate from `EnemyLengths.table` until their freshness semantics are proven. Re-run attack/safety regressions and compare an isolated enabled variant in arena.
- [ ] **Step 6: Commit a successful bounded experiment, or record why it remains deferred.** Do not quietly enable it merely because packet space is reserved.

**Expected:** Either a measured conservative extension, or an explicit deferral with no effect on the released core.

---

## Completion Checklist

- [ ] A 4-bit team code plus 4-bit case/subcase selector; all remaining 56 bits follow the selected schema, with deterministic vectors and bounded decoding.
- [ ] Separate encoder/decoder functions for each kind and child role; identity/round fields are interpreted only where that subcase defines them.
- [ ] Eight-bit sender short IDs only in identity-sensitive cases, with visible full-ID collision resolution and correct self-return handling.
- [ ] The 4-bit code is documented as a candidate filter, not friendly authentication.
- [ ] A single four-direction scheduler and one post-action sonar flush.
- [ ] Portal-first static sharing with fair rotation and no dynamic-map pollution.
- [ ] Portal pairing survives duplicate/out-of-order facts and repairs incorrect shared links.
- [ ] Every relevant split branch can give a child a compact mission; no full-memory inheritance claim.
- [ ] Fresh children process assignments before ordinary first-turn planning.
- [ ] Portal entry/split/courier behavior matches actual turn order and information availability.
- [ ] Courier completion never counts aggregate echoes as distinct allies.
- [ ] Attack children revalidate targets and sprint feasibility locally.
- [ ] Endgame sacrifice requires a fresh local agreement and a verified collection opportunity.
- [ ] Legacy proximity-only sonar suicide and duplicate broadcast paths are retired.
- [ ] Defender loops, echo reconnaissance, and coordinated head/tail attacks remain outside this implementation.
- [ ] Core tests and sandbox arena measurements pass; enabled flags and remaining limitations are recorded.

## Decisions to Resolve with Evidence During Implementation

| Question | Default in this plan | Resolution point |
|---|---|---|
| Can a newborn receive the parent's full u64 before its first protocol reply? | Required for this handoff format; do not assume | Task 1 engine fixture |
| Does split TIR reach the child across bent/wrapped/portal bodies? | Required in supported special-child geometries | Tasks 1 and 7 |
| Can six/eight bits hold every full dragon ID? | No documented bound; use 8-bit short IDs only where needed and resolve them against visible full IDs | Tasks 1, 2, 4, 11 |
| Can four team-code bits prove a friendly sender? | No; matching words are candidates, and dangerous actions require local identity/safety checks | Tasks 2, 4, 11 |
| How much portal context can a courier know immediately at birth? | Only its assignment plus directly observed/actually received facts | Task 9 geometry fixtures |
| Is a two-distinct-ack courier quota practical? | Best effort, with finite urgency timeout | Task 9 arena telemetry |
| Do the extra role and merge features improve results? | Roll out independently; keep a regressing feature off | Task 12 comparisons |
| Can enemy reports improve estimates without overcounting or aging errors? | Deferred and disabled | Task 13 experiment |

These are implementation experiments with stated fallbacks. They do not require changing the idea's core architecture or pretending that unreliable sonar provides shared memory.
