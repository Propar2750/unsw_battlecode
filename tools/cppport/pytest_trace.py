"""pytest plugin: record golden cases from the bot's test suite (spec §7.1; Task 8).

> "switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++"
>
> "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)"

Usage (plugin autoload is off, so name it). The suite traced is v22's Python tests in lab/cppport/pyref
(tools/getbot.sh v22 lab/cppport/pyref; bots/ourbot is C++ since the cutover):

    rm -rf lab/cppport/cases lab/cppport/blobs
    env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest lab/cppport/pyref/tests -q -p tools.cppport.pytest_trace

  - configure (before collection, so test modules' `from X import f` get the wrappers): trace.install();
  - after collection: wrap the tests' FakeCt (conftest.py) output methods so each call also hands
    the real helper's protocol line to trace.capture_line (FakeCt keeps logs and sends in two lists,
    which loses their order);
  - each test: unit `pytest:<nodeid>` from its setup through its teardown (fixtures included), None
    between tests;
  - session end: <out>/cases/SUMMARY.tsv.
Output goes to $CPPPORT_OUT (default lab/cppport). Existing case files are appended to, so start
from an empty output.
"""
import functools
import sys
from pathlib import Path

import pytest

from tools.cppport import trace


def _sonar_line(d, word):
    """What helper.Controller.send_sonar(d, word) prints: nothing unless d is a Direction and word a uint64."""
    helper = sys.modules["helper"]
    if isinstance(d, helper.Direction) and helper._is_uint64(word):
        return f"SONAR {d.value} {word}"
    return None


# FakeCt method -> the line helper.Controller prints for the same call (helper.py:418-472)
_LINES = {
    "output_log": lambda *msg: " ".join(["LOG", *(str(x) for x in msg)]),
    "make_move": lambda d: f"MOVE {d.value}",
    "make_moves": lambda dirs: "MOVE " + "".join(d.value for d in dirs),
    "do_split": lambda k: f"SPLIT {k}",
    "send_sonar": _sonar_line,
}


def _hooked(orig, line_of, name):
    @functools.wraps(orig)
    def method(self, *a, **k):
        if name == "make_moves" and a and not isinstance(a[0], list):
            a = (list(a[0]),) + a[1:]         # a one-shot iterable: both the line and FakeCt read it
        if trace._captures:
            line = line_of(*a, **k)
            if line is not None:
                trace.capture_line(line)
        return orig(self, *a, **k)
    method._cppport_orig = orig
    return method


def wrap_fakect(cls):
    """Hook cls's output methods (idempotent)."""
    for name, line_of in _LINES.items():
        orig = cls.__dict__[name]
        if not hasattr(orig, "_cppport_orig"):
            setattr(cls, name, _hooked(orig, line_of, name))


def unwrap_fakect(cls):
    for name in _LINES:
        m = cls.__dict__[name]
        if hasattr(m, "_cppport_orig"):
            setattr(cls, name, m._cppport_orig)


def pytest_configure(config):
    trace.install()


@pytest.hookimpl(trylast=True)
def pytest_collection_finish(session):
    for mod in list(sys.modules.values()):
        f = getattr(mod, "__file__", None)
        if f and Path(f).name == "conftest.py" and isinstance(getattr(mod, "FakeCt", None), type):
            wrap_fakect(mod.FakeCt)


@pytest.hookimpl(tryfirst=True)
def pytest_runtest_setup(item):
    trace.set_unit("pytest:" + item.nodeid)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_teardown(item, nextitem):
    try:
        return (yield)
    finally:
        trace.set_unit(None)


def pytest_sessionfinish(session, exitstatus):
    trace.set_unit(None)
    trace.write_summary()


def pytest_terminal_summary(terminalreporter):
    rec = sum(st.recorded for st in trace._stats.values())
    funcs = sum(1 for st in trace._stats.values() if st.recorded)
    terminalreporter.write_line(f"cppport trace: {rec} cases, {funcs}/{len(trace._order)} functions -> {trace._out}")
