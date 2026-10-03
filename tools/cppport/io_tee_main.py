"""main.py of the open-loop recording copy, lab/cppport/pyref_io (spec §7.2, Task 10).

> "switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++"
>
> "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)"

record_io.py copies this file over the copy's main.py (the bot's own main.py stays as ref_main.py). It tees the
raw stdin and stdout of this dragon process into $CPPPORT_IO_DIR/<os pid>.in and .out, then calls
ref_main.main(). Nothing else is traced, so the bot behaves as the plain v22 reference, timing aside.

Installed before `helper` is imported. helper.py reads only through `sys.stdin.readline` (init and update) and
writes only through print(), i.e. `sys.stdout.write` and `sys.stdout.flush` (end_turn flushes), so exactly
those methods are wrapped; every other attribute is forwarded to the real stream.

Flushing: both files are flushed on every stdout flush, i.e. at every ENDTURN, so a killed process leaves
complete turns behind. When the first turn has been read (spawn block of 4 lines, then the first non-blank
line `ROUND n`), one line `<pid> <dragon id> <first round>` is appended to $CPPPORT_IO_DIR/procs.tsv with
O_APPEND (one write per line, safe for concurrent processes). A process that never reads a first turn leaves
no procs.tsv line (replay still finds its .in).
"""
import os
import sys

SPAWN_LINES = 4          # ID, TEAM, MAP, UNIT_LIMIT (helper.init)


class _TeeIn:
    def __init__(self, real, fh, procs, pid):
        self._real, self._fh, self._procs, self._pid = real, fh, procs, pid
        self._n = 0
        self._id = "?"
        self._noted = False

    def readline(self, *args):
        line = self._real.readline(*args)
        self._fh.write(line)
        if not self._noted:
            if self._n == 0 and line.split()[1:2]:
                self._id = line.split()[1]
            if self._n >= SPAWN_LINES and line.strip():
                self._noted = True
                rnd = line.split()[1] if line.startswith("ROUND") and line.split()[1:2] else "?"
                fd = os.open(self._procs, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o644)
                try:
                    os.write(fd, f"{self._pid} {self._id} {rnd}\n".encode())
                finally:
                    os.close(fd)
            self._n += 1
        return line

    def __getattr__(self, name):
        return getattr(self._real, name)


class _TeeOut:
    def __init__(self, real, fh, other):
        self._real, self._fh, self._other = real, fh, other

    def write(self, s):
        self._fh.write(s)
        return self._real.write(s)

    def flush(self):
        self._fh.flush()
        self._other.flush()
        return self._real.flush()

    def __getattr__(self, name):
        return getattr(self._real, name)


def install(io_dir, pid=None):
    """Replace sys.stdin / sys.stdout by tees writing into io_dir. Returns the two file handles."""
    pid = os.getpid() if pid is None else pid
    fin = open(os.path.join(io_dir, f"{pid}.in"), "w", newline="")
    fout = open(os.path.join(io_dir, f"{pid}.out"), "w", newline="")
    sys.stdin = _TeeIn(sys.stdin, fin, os.path.join(io_dir, "procs.tsv"), pid)
    sys.stdout = _TeeOut(sys.stdout, fout, fin)
    return fin, fout


def run():
    install(os.environ["CPPPORT_IO_DIR"])
    import ref_main
    ref_main.main()


if __name__ == "__main__":
    run()
