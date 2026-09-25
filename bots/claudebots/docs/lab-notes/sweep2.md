# lab/sweep2: voluntary-split sweep on top of claudebot8 (INCOMPLETE)

This is a copy of claudebot8 with the config left unchanged. None of the variants finished, so there is no winner to merge.

## Sweep (each variant vs claudebot8, `--mapdir arena/bench`, `--jobs 4`, 194 games planned)

| variant | overrides | result | file |
|---|---|---|---|
| s2_units32 | `split_max_units=32` | none: killed at the orchestrator's deadline after ~40 min | none |
| s2_fill6 | `trap_fill_margin=6` | none: killed at the orchestrator's deadline after ~40 min | none |

The partial W-L counts were lost. tournament.py prints progress with `print()` to a redirected
stdout, so the output is block-buffered, and after ~40 minutes neither log had flushed a single line.
Rerun with `env -u PYTHONPATH PYTHONUNBUFFERED=1 ...` (or `python -u`) so progress reaches the log as the run goes.
Each run at `--jobs 4` on the shared machine (load ~38 on 24 cores) takes well over 40 minutes.

## Why these were chosen first

- split_max_units 16 -> 32: emergency splits now push the team past 16 early, and from then on no
  voluntary split can happen. At an emergency cap of 8 this was neutral (sv_units32, 93-101).
- trap_fill_margin 8 -> 6: with an emergency split as the backstop, a smaller margin should mean fewer
  pearls given up for fear of a trap.

## Still untested

split_max_length 16/32, split_stop_round 350/450, split_child_length 3, split_min_length 6,
trap_fill_margin 10.
