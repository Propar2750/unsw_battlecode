"""main.py of the traced reference copy, lab/cppport/pyref_trace (spec §7.1; Tasks 8 and 9).

> "switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++"
>
> "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)"

Task 9 copies this file over the copy's main.py and keeps the bot's own main.py as ref_main.py.
It installs the tracer on the copy's modules (the copy's directory is registered in
world.BOT_ROOTS; module "main", this file, is skipped), then calls the original ref_main.main()
unwrapped, so main.main itself is never recorded in games.

Units: helper.update is wrapped; after it reads a round, the unit is
`game:<CPPPORT_MAP>:<CPPPORT_SEED>:<A|B>:<CPPPORT_OPP>:<dragon id>:<round>` (A|B is this dragon's team,
the id is ct.get_id(), never the OS pid, so sources are reproducible) when trace.sample_turn says so: this
process's first two turns and every round divisible by CPPPORT_EVERY (default 10), but only in a process that
trace.process_selected picks (queens, and ids divisible by CPPPORT_STRIDE, default 1: all). On every other
turn, and in every other process, the unit is None and the tracer is passive (one `is None` test per wrapped
call). CPPPORT_PROC_CAP (default: trace.TOTAL_CAP) caps the cases of one function in one process, CPPPORT_UNIT_CAP
(default: trace.UNIT_CAP, 20) in one recorded turn. The setup before the first
round (Map(), SelfBody(), policy.for_id) and helper.update itself run with no unit.

Environment: CPPPORT_OUT (default <repo>/lab/cppport; the blob store is <out>/blobs, shared), CPPPORT_REPO
(default three directories above this file, i.e. the repo when the copy sits at lab/cppport/pyref_trace),
CPPPORT_MAP, CPPPORT_SEED, CPPPORT_OPP, CPPPORT_EVERY, CPPPORT_RAW. With CPPPORT_RAW this process writes its
case files and SUMMARY.tsv into <CPPPORT_RAW>/<dragon id>-<os pid>/ (its own folder, so two processes never
append to one file; created at the first round, when the id is known). Without it, cases go to
<out>/cases and the summary to <out>/cases/SUMMARY.game.<pid>.tsv. Caps and dedup are per process
(see trace.py); the global cap is applied by merge_game_cases.py.
"""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = Path(os.environ.get("CPPPORT_REPO") or HERE.parents[2])
if str(REPO) not in sys.path:
    sys.path.append(str(REPO))          # for tools.cppport; appended, so the bot's own modules win


def run():
    from tools.cppport import trace
    trace.install(bot_root=HERE, skip_modules=("main",))
    import helper
    import ref_main
    where, seed = os.environ.get("CPPPORT_MAP", "unknown"), os.environ.get("CPPPORT_SEED", "0")
    opp = os.environ.get("CPPPORT_OPP", "unknown")
    every = max(1, int(os.environ.get("CPPPORT_EVERY", "10")))
    raw = os.environ.get("CPPPORT_RAW")
    folder = None
    stride = max(1, int(os.environ.get("CPPPORT_STRIDE", "1")))
    if os.environ.get("CPPPORT_UNIT_CAP"):
        trace.UNIT_CAP = int(os.environ["CPPPORT_UNIT_CAP"])
    if os.environ.get("CPPPORT_PROC_CAP"):
        trace.TOTAL_CAP = int(os.environ["CPPPORT_PROC_CAP"])
    real_update = helper.update
    turns = 0

    def update(ct, game):
        nonlocal turns, folder
        trace.set_unit(None)
        more = real_update(ct, game)
        if more:
            turns += 1
            rnd = game.get_round_num()
            if not trace.process_selected(ct.get_id(), stride):
                return more
            if raw and folder is None:
                folder = Path(raw) / f"{ct.get_id()}-{os.getpid()}"
                trace.set_cases_dir(folder)
            if trace.sample_turn(turns, rnd, every):
                trace.set_unit(f"game:{where}:{seed}:{ct.get_team().value}:{opp}:{ct.get_id()}:{rnd}")
        return more

    helper.update = update
    try:
        ref_main.main()
    finally:
        trace.set_unit(None)
        if folder is not None:
            trace.write_summary(folder / "SUMMARY.tsv")
        elif not raw:
            trace.write_summary(trace._out / "cases" / f"SUMMARY.game.{os.getpid()}.tsv")


if __name__ == "__main__":
    run()
