# Sonar implementation and release validation

## Scope and configuration

`communication.py` was deleted. Its encoder, broadcasts, `should_suicide`, `main.merging`, and `main.send_status` no longer exist. `main.play_turn` runs direct map observation, body reconciliation, one sonar receive, cache invalidation, local enemy estimates, planning, one body prediction, static-fact selection, and one sonar flush. Only `actions.py` sends movement/splits; only `sonar.py` sends sonar.

The implementation includes the nine specified packet kinds, role-specific child codecs, static provenance and portal repair, bounded fragment assembly, a four-direction scheduler, split handoffs, explorer/courier/attacker missions, and a local offer/ready/renewal collection handshake. No-message and rejected-message paths continue autonomous movement.

The release configuration enables `SONAR_STATIC`. `SONAR_CHILDREN`, `SONAR_PORTALS`, `SONAR_ATTACKERS`, and `SONAR_MERGE` remain disabled. They can be enabled independently through `hyperparameters.py`; portal and attack child missions additionally require `SONAR_CHILDREN`. The small-map feature comparison did not establish a benefit from enabling the optional planners. Enemy-body reports, defender loops, echo reconnaissance, and coordinated head/tail attacks remain deferred or excluded, as specified.

## Protocol and trust

The wire header is four team-code bits plus four kind bits. All remaining 56 bits belong to the selected schema. Coordinates have six bits per axis, dynamic rounds are absolute 0–500, and portal IDs support up to `2**64 - 1` through three-fragment records. There is no legacy-format negotiation and no authentication claim: a matching team code is only a candidate filter.

Identity-bearing packets resolve their eight-bit short ID against a currently visible friendly head and retain the full observed ID. Tests distinguish IDs 7, 263, and 519. Static reports never write occupancy, observation timestamps, pearl timers, or self-body data. Direct observations supersede shared facts; contradictory shared evidence is quarantined. Portal corrections unlink old partners before rebuilding the registry.

Receive work is capped at 64 examined words, reduced to eight on process startup, with rotating selection for oversized inboxes. The helper itself copies the complete inbox before this limit applies. Exact-word caches have 256 entries, fragment assemblies eight, assembly lifetime 12 rounds, and outgoing fact storage 256 entries. Flooding and loss can still discard information. Missing sonar is never interpreted as a dangerous portal exit or as delivery confirmation.

Each outgoing direction has a single owner. A verified child handoff reserves its ray ahead of merge traffic, acknowledgements, urgent facts, status, and routine facts. Static facts are retransmitted opportunistically; a four-word turn is not a full-map transfer. Extended-record transfer IDs are retired from their final transmitted chunk. Unknown predicted body geometry makes targeted routes uncertain.

## Engine findings and conservative behavior

Tests use the installed `unswbc` 1.1.0 WASM engine through `tests/sonar_world.py`, independently of the bot's ray predictor. They cover full-u64 delivery before the newborn's first reply, all split headings, same-direction last-write-wins, wrapped and portal-crossing split boundaries, fatal-action suppression, kelp blocking, and same-round versus next-round ID ordering.

A significant plan assumption did not hold universally: a bent body can send its TIR ray away from the split child. The implementation requires a known route before preparing a special handoff and checks the actual recorded split again at flush. Unsupported or unknown geometry falls back to an ordinary child. Observable parent-boundary geometry, the birth-round address, and conflicting-assignment checks constrain role adoption; the words-only protocol cannot authenticate a birth or its sender. Every mission still passes local action checks.

A portal explorer moves through an entrance on one turn and reconciles the actual exit on a later input before considering a courier split. A courier assignment supplies endpoint coordinates, but inserts no fabricated portal ID. A child must be able to obtain a real ID from its own observation or received facts. Couriers retain urgency for a bounded interval and suppress elective trades. Aggregate echoes never count as distinct acknowledgements.

Attack children use their actual reversed body in parent-side simulation and revalidate current enemy identity, local length evidence, value, and sprint feasibility on their own turn. Changed or missing targets abort the assignment.

Merge sacrifice requires a prior ready transmission and a fresh matching renewed commitment, a strictly longer locally observed collector, known donor body/drop geometry, a collection opportunity, and no visible contest. Coordinates changing cancels the exchange. Legal small splits can maintain stationary heads during a handshake; if they are unavailable, normal movement can cancel the attempt. A committed collector explicitly seeks the expected drop zone. Hidden enemies remain a risk; successful collections have not been demonstrated by the arena telemetry, so this feature stays disabled.

## CPU changes required by measurements

The original 335-test baseline had 334 passes and one failing map-cost fixture. That fixture mixed symmetry backfill into an edge-pass comparison and used a portal pair with inconsistent orientation. It was corrected independently. The test runner was also fixed: it previously tested `botv4` and used the wrong virtual-environment path.

Early sonar builds exceeded the judge budget. The first all-map audit won many matches but failed the release gate because it had 1,869 reported CPU-limit events and 2,189 process restarts. Those results are retained as [failed development evidence](../../../../../arena/results/20260930-024749-sonar-release-audit.json), not presented as a released build.

The fixes are:

- Cheap first-turn action selection, with assignments still considered before fallback; routine static broadcasts wait until the second process turn.
- Plain lightweight records instead of runtime-generated named tuples, and one encoding reused across broadcast directions.
- No eager board-sized symmetry permutation tables. Startup symmetry evidence and resolved-map backfill are processed in bounded batches; direct observations remain immediate.
- Cyclic GC is disabled for this process's acyclic map, body, and queue state. Ordinary reference counts reclaim temporary objects; the sandbox audit also records peak memory.
- A cooperative reserve uses the judge's documented virtual monotonic clock, one nanosecond per CPU point. Searches pause at 60M points, routine sharing stops starting at 72M, and inbox processing stops at 80M. The reserve is inactive under a native wall clock. Paused safety searches return unknown, not proof of a trap or proof of room. Action prediction and the final flush keep their reserved budget.

## Reproduction

Run the complete suite from the repository root:

```sh
bots/ourbot/botv4_newsonar/run_tests.sh
```

`BOT_PYTHON` overrides the runner's default `../.venv/bin/python`. No network or third-party bot dependency was added, and vendored `helper.py` is unchanged.

The arena audit wrapper preserves the existing harness and 100M-point limit, adds hidden-restart and duplicate-direction counts, and records per-match p95 CPU cost and peak sandbox memory:

```sh
env -u PYTHONPATH ../.venv/bin/python bots/ourbot/botv4_newsonar/tests/tools/sonar_arena.py BOT_A BOT_B --maps all --repeats 1 --sandbox --replays --jobs 4 --tag sonar-audit
```

The baseline is the complete starting `botv4_newsonar` directory, committed at `d3a7468`; it was exported to `/tmp/botv4-newsonar-baseline` before changes. The surrounding repository started at `38f00836635fe0e150e099efa8ce1eeef3d49f1d`. Comparisons use isolated exports and private match copies. The final source hashes are recorded in `arena/results/sonar-final-manifest.json`.

## Evidence and rollout limits

The final audit completed **84 games** across all **14 maps**, both colors, one repetition, using three bots. The sonar bot played **56 games**, won **44**, and drew **1**. Its measured results were:

| Metric | Final sonar bot |
|---|---:|
| Unit/integration tests | 449 passed |
| Reported CPU-limit events | 0 |
| Hidden process restarts | 0 |
| Duplicate outgoing directions | 0 |
| Other engine notices for this bot | 0 |
| Peak CPU points per turn | 86,475,616 / 100,000,000 |
| Mean CPU points per sampled turn | 34,796,806.8 |
| Highest per-match p95 CPU points | 82,122,610 |
| Sampled turns | 136,149 |
| Peak sandbox memory | 23,134,208 bytes / 48 MiB |
| Complete-pair packet deliveries observed | 56,132 |
| Longest observed dragon | 51 |

The final sweep used one repetition after the earlier 168-game, two-repetition sweep exposed CPU regressions; it did not repeat that failed build unchanged. Results and per-map/color details: [`sonar-final-summary.json`](../../../../../arena/results/sonar-final-summary.json), [20260930-175633-sonar-final-audit.md](../../../../../arena/results/20260930-175633-sonar-final-audit.md), and [20260930-175633-sonar-final-audit.json](../../../../../arena/results/20260930-175633-sonar-final-audit.json). The final production-file hashes match the immutable `/tmp/sonar-final` export used by these matches. The baseline's own CPU failures are retained in the records and excluded from the sonar bot's zero-failure counts. Received assignment/pair counts measure wire delivery, not role adoption or successful map integration. Distinct successful courier deliveries, completed merge collections, and global CPU p95 are not inferred from unavailable telemetry; CPU p95 is measured per match.

The [optional-feature development tournament](../../../../../arena/results/20260930-024452-sonar-feature-audit.json) ran 24 sandbox games on `default_small` and `arena`, both colors. Every variant had zero reported CPU errors, zero hidden restarts, and zero duplicate outgoing directions. Child/portal, attacker, and merge variants respectively sent/received 135/135, 93/93, and 158/158 assignment packets. None of these two maps exercised portal-pair delivery. Static-only won 6/12 games; child/portal 5/12, attacker 3/12, and merge 5/12. These small samples do not establish an improvement, and do not validate optional behavior on every map. The optional features therefore remain off.
