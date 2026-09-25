"""UNSW Battlecode entry point: one independent instance per dragon."""
import sys
import time
import gc

_import_started = time.perf_counter()
# Runtime turn state is acyclic and reclaimed by reference counting. Avoid an
# unpredictable cyclic-GC scan during a metered turn; module globals live for
# the process lifetime. Re-audit this if adding parent/back references to states.
gc.disable()


def _load_compiled():
    # Same ordinary modules, loaded from trusted locally compiled bytecode.
    # Avoid repeated importlib filesystem searches in the metered WASI runtime.
    if sys.platform != "wasi":
        return
    import marshal
    root = __file__.rpartition("/")[0] or "."
    for name in ("config","model","mapping","body","physics","search","navigation",
                 "tactics","population","comms","combat","routes","pockets","forage",
                 "economy","protocol","policy"):
        if name in sys.modules:
            continue
        path = root+"/"+name+".pyc"
        try:
            with open(path,"rb") as source:
                data = source.read()
        except OSError:
            return
        module = type(sys)(name)
        module.__file__,module.__package__ = path,""
        sys.modules[name] = module
        try:
            exec(marshal.loads(memoryview(data)[16:]),module.__dict__)
        except BaseException:
            del sys.modules[name]
            raise


_load_compiled()
from protocol import read_init, read_turn
from policy import Bot
from config import DEBUG


def main():
    # Ensure one write/flush per turn even when launched on a terminal.
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(line_buffering=False, write_through=False)
    try:
        info = read_init(sys.stdin.readline)
    except (EOFError, IndexError, ValueError):
        return
    if info is None:
        return
    bot = Bot()
    first = True
    while True:
        # Input parsing is metered too: include it in every turn's work deadline.
        started = _import_started if first and sys.platform == "wasi" else time.perf_counter()
        try:
            snapshot = read_turn(info,sys.stdin.readline)
            if snapshot is None:
                break
        except EOFError:
            break  # official helper raises instead of returning false on EOF
        first = False
        error = None
        try:
            action, sonar = bot.decide(snapshot, started)
        except Exception as exc:
            # Local tests treat this marker as a failure, never as a healthy match.
            error = type(exc).__name__
            action, sonar = bot.fallback, None
            bot.predicted, bot.previous_goal, bot.pending_unknown = None, None, None
            bot.previous_enemy = None
        lines = [action.wire()]
        if sonar is not None:
            lines.append("SONAR " + str(sonar))
        if error:
            lines.append("LOG GPTBOT_ERROR " + error)
        elif DEBUG:
            lines.append("INDICATOR " + bot.last_reason + " " + repr(bot.last_stats))
        lines.append("ENDTURN")
        sys.stdout.write("\n".join(lines) + "\n")
        sys.stdout.flush()


if __name__ == "__main__":
    main()
