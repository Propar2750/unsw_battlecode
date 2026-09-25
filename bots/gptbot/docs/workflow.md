# Development and turn workflow

## Turn lifecycle

1. Read a complete round; exit normally on EOF or ENDGAME.
2. Parse the wire directly once. Apply direct terrain and dynamic observations.
3. Reconcile the previous predicted body; reconstruct missing chain links from
   segment facing and observed portal transitions. Drop contradicted predictions.
4. Generate all immediately safe ordinary moves before optional planning.
5. Update recent IDs and roles, build all-head immediate threats and a bounded
   deeper reach estimate, then filter routine attack values before optional A*.
6. Default economy: ordinary space/continuation, gated joint splits, timed food
   shortlist, visibility gain, observed frontier waypoints and actual arrival-body escape. Compare a proven profitable attack
   if enabled. Otherwise yield cramped/all-threatened positions to rescue.
7. General rescue/scoring path: improve with resource fields, arrival-body goal checks, portal-pocket escape,
   short sprints, remaining splits, child-attack proposals and attack staging.
8. Choose a candidate using survival/phase guardrails and resource value.
9. Re-simulate the chosen action against the fresh snapshot. Replace an invalid
   choice with the validated fallback. Save only the predicted own body and goal.
10. Optionally add a bounded sonar hint, emit one action and ENDTURN, and flush once.

All optional loops stop at a deadline and have independent iteration limits.
Errors in optional strategy fall back to an ordinary move computed from fresh
vision. Exception recovery is logged compactly; it must not silently certify the
implementation as healthy in test results.

## Working commands

Run from the repository's parent workspace unless a command says otherwise:

```sh
.venv/bin/python -m unittest discover -s git/bots/gptbot/tests -v
.venv/bin/python git/bots/gptbot/tools/engine_checks.py
.venv/bin/python git/bots/gptbot/tools/invariant_matches.py
.venv/bin/python git/bots/gptbot/tools/sandbox_stress.py
.venv/bin/python git/bots/gptbot/tools/benchmark.py --sandbox --opponent git/bots/claudebots/claudebot9 --output git/bots/gptbot/results/claude9.json
.venv/bin/python git/bots/gptbot/tools/package.py
.venv/bin/unswbc run git/maps/arena.map git/bots/gptbot git/bots/starterbot -o git/bots/gptbot/results/arena.replay
.venv/bin/unswbc run --sandbox -v git/maps/arena.map git/bots/gptbot git/bots/starterbot -o git/bots/gptbot/results/sandbox.replay
```

Runtime files are explicitly listed in `bot.toml`; tests, tools, documents and
replays are not shipped. Keep the bot independent of the rest of the repository.
Package and test from a clean extracted directory before considering submission.
This project does not upload or activate a submission automatically.

## Evaluation rules

- Mechanics are assertions; heuristics are experiments. Never weaken collision
  or split legality to improve a short benchmark.
- Test wrap in both axes, both sides/orientations of portals, self-tail collisions,
  pearl-sensitive sprint affordability, child reversal/scheduling, EOF and partial
  body reconstruction before interpreting match results.
- Compare both team assignments on all bundled maps. Preserve raw summaries and
  inspect death reasons, longest living lengths, split count, fallback errors and
  sandbox point maxima. Total length alone is insufficient.
- Change a small parameter group at a time; retain fixed maps and opponent versions.
  A handful of deterministic matches is a smoke test, not a confidence interval.
- Add an adversarial regression when a replay exposes a mechanical bug. Extend
  search only if it improves outcomes within the measured CPU margin.
- Keep `validation.md` honest about untested features and approximation boundaries.

`benchmark.py` freezes both projects into a temporary directory before the first
game, so edits during a run cannot mix runtime versions. Its JSON records the
GPTBot source hash, frozen project/opponent hashes, map hashes and each match's
side, result, death reasons, point maximum,
memory maximum, errors, log and replay. Output filenames include the report name
to keep separate experiments from overwriting one another.

`match_metrics.py` adds host-side engine totals/survivor counts, observed peak
lengths, split-command counts and team-wide observed tile coverage at selected rounds.
Coverage is host instrumentation, not shared information available to the bot. Individual survivor lengths are labelled
`longest_at_start_of_last_turn`; they are not exact post-action final lengths.
Use `--mapdir git/arena/genmaps --maps ...` for held-out generated maps.
`--setting NAME=VALUE` changes only the frozen experimental copy. A configurable
1800-second host watchdog records host timeouts separately from judge failures.
Older reports used 600 seconds and may be incomplete; never treat those partial
runs as a completed battery.

`replay_meter.py` rebuilds a historical match through the real engine and meters
one dragon on its recorded inputs. `--bot git/bots/claudebots/claudebot9 --indicators` exposes
Claude's shadow choices; `--capture path.json` retains input fixtures. These are
diagnostic trajectories, not new match outcomes: the next input still follows
the recorded commands even when the shadow bot chooses differently.

## Exploration regression workflow

Run `tools/exploration_probe.py` for a movement-only 64×64 empty torus probe at
lengths 3, 12, 24 and 80. It uses generous native budgets and does not certify CPU.
Use `--economy-file` with an archived runtime module for a controlled before/after
comparison. Compare `big_empty` in both colours in the WASI sandbox, recording
coverage at rounds 10/25/50/100/250 and the outcome; coverage alone is not winning.
Tests explicitly check wrapped vision, spawn-free terrain, observed waypoints,
nearby-food priority and leaving a completed lane. Then run attack-enabled CPU
stress and package the exact selected runtime.

## Current layout and replay diagnosis

The project root is `git/bots/gptbot`. Tools derive it from their own resolved
file path; repository maps are two directories above that root. Bot packages
contain flat local imports, independent of their location in the repository.

`decode_replay.py` converts local replay files through the installed official
viewer decoder; `event_summary.py` reconstructs lengths and portal transit counts
from its events. `audit_replay.py` checks recorded commands against the engine.
`replay_meter.py --follow-history-until 323` can preserve the Schooltime fixture's
recorded decisions before evaluating the changed policy at round 324. Use each
tool's `--help` for its inputs. These are offline diagnosis tools; omniscient
replay data never enters the submitted bot.

Reject a benchmark if either participant reports an invalid action or runtime
failure. Check source/opponent hashes before comparing reports across moves.
Historical result files retain their original paths and hashes.

For the current attack comparison, run both settings from the workspace root:

```sh
.venv/bin/python git/bots/gptbot/tools/benchmark.py --sandbox --opponent git/bots/claudebots/claudebot9 --maps big_empty default queen_of_spades schooltime --setting ATTACKS_ENABLED=True --output git/bots/gptbot/results/mission-on.json
.venv/bin/python git/bots/gptbot/tools/benchmark.py --sandbox --opponent git/bots/claudebots/claudebot9 --maps big_empty default queen_of_spades schooltime --setting ATTACKS_ENABLED=False --output git/bots/gptbot/results/mission-off.json
```

Both sides retain ordinary defensive sprints and unavoidable head trades; the
setting toggles voluntary attacks, parent setup and retained attack missions.
Compare outcomes, surviving longest lengths and collision causes, not raw sprint
command counts alone. Do not edit runtime files until both frozen runs complete
unless a failure requires a new, separately labelled experiment.

The final-code rerun uses the same commands with `--maps big_empty default` and
outputs `mission-final-on.json` / `mission-final-off.json`. Saved source archives
are listed in `results/mission-final-artifacts.json`. The four-map reports above
are the preceding candidate, before the final-turn review.
