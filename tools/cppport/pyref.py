"""Where the Python reference bot is, for the Python-side port tools.

> "switch-over and kill leftover shells and agents" (user, 2026-10-04, verbatim)

Since the cutover bots/ourbot is the C++ bot. The tools that import or read the Python bot (the
tracer, the world codec, the inventory, pytest_trace, gen_cases_fixture, gen_*_table and their tests)
read tag v22 instead, unpacked into the git-ignored folder below:

    tools/getbot.sh v22 lab/cppport/pyref

PYREF is that folder (relative to this checkout). require() returns it, or raises FileNotFoundError
naming the command above when it holds no main.py. The pytest files skip instead (they need lab data).
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PYREF = ROOT / "lab" / "cppport" / "pyref"
HOW = "tools/getbot.sh v22 lab/cppport/pyref"
MISSING = f"the Python reference bot (tag v22) is not unpacked at {PYREF}: run {HOW}"


def present() -> bool:
    """True when PYREF holds an unpacked bot (its main.py)."""
    return (PYREF / "main.py").is_file()


def require() -> Path:
    """PYREF, or FileNotFoundError(MISSING) when it is not unpacked."""
    if not present():
        raise FileNotFoundError(MISSING)
    return PYREF
