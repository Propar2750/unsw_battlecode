"""main.py of the traced reference copy, lab/cppport/pyref_trace (spec §7.1; Tasks 8 and 9).

> "switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++"
>
> "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)"

Task 9 copies this file over the copy's main.py and keeps the bot's own main.py as ref_main.py.
It installs the tracer on the copy's modules (the copy's directory is registered in
world.BOT_ROOTS; module "main", this file, is skipped), then calls the original ref_main.main()
unwrapped, so main.main itself is never recorded in games.

Units: helper.update is wrapped; after it reads a round, the unit is
`game:<CPPPORT_MAP>:<CPPPORT_SEED>:<os pid>:<round>` on every CPPPORT_EVERY-th turn of this process
(1st, 1+EVERY-th, ...; default every turn) and None (nothing recorded) otherwise. The setup before the
first round (Map(), SelfBody(), policy.for_id) and helper.update itself run with no unit.

Environment: CPPPORT_OUT (default <repo>/lab/cppport), CPPPORT_REPO (default three directories above
this file, i.e. the repo when the copy sits at lab/cppport/pyref_trace), CPPPORT_MAP, CPPPORT_SEED,
CPPPORT_EVERY. At exit the process writes <out>/cases/SUMMARY.game.<pid>.tsv. Caps and dedup are per
process (see trace.py).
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
    every = max(1, int(os.environ.get("CPPPORT_EVERY", "1")))
    real_update = helper.update
    turns = 0

    def update(ct, game):
        nonlocal turns
        trace.set_unit(None)
        more = real_update(ct, game)
        if more:
            turns += 1
            if (turns - 1) % every == 0:
                trace.set_unit(f"game:{where}:{seed}:{os.getpid()}:{game.get_round_num()}")
        return more

    helper.update = update
    try:
        ref_main.main()
    finally:
        trace.set_unit(None)
        trace.write_summary(trace._out / "cases" / f"SUMMARY.game.{os.getpid()}.tsv")


if __name__ == "__main__":
    run()
