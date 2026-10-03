"""The tracer and golden-case recorder, Python side (spec §7.1; Task 8, task-8-brief.md, task-8-addendum.md).

> "switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++"
>
> "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)"

install() wraps every inventory function (tools/cppport/inventory.py, 185 qualnames) in place. While a
unit is set (set_unit: a pytest node id or a game turn), each wrapped call may become one case,
appended to <out>/cases/<qualname>.cases:

    CASE <qualname> <source>               source = the unit: pytest:<nodeid> | game:<map>:<seed>:<pid>:<round>
    BEFORE <world-sha1>                    world.encode_world(args=ids) just before the call
    ARGS <args-sha1>                       ((positional...),{kw:v},[implicit maps...]) just before the call
    RESULT <pyval> | !raise <ExcName>      the return value (identity rules as ARGS)
    AFTER <world-sha1> <args-sha1>         the world and the same ARGS 3-tuple just after the call
    STDOUT <pyval list of str>             the protocol lines the call produced, in order

Blobs are the pyval text, gzipped (mtime 0), content-addressed by the sha1 of the text, at
<out>/blobs/<sha[:2]>/<sha>.gz. <out> is $CPPPORT_OUT, default lab/cppport.

Identity (Map references): ids = the positional args followed by the implicit maps, i.e. the `.m` of
every positional arg that is a pathfinding.Search (self included), in order, unless that Map already
is in the list. A Map held in the world or inside an argument is written &arg<i> for the first i with
ids[i] is it, N otherwise; each top-level positional / keyword / implicit value is written inline (a
Map arg is a full @Map). A Controller (helper.Controller, the tests' FakeCt: anything with get_tiles,
get_sonar_echoes and get_position) is world.encode_controller's canonical @Controller. A constructor's
self (qualname ending .__init__) is written @<Type>{} before the call (it has no fields yet).

A wrapped call records nothing, and runs the original unchanged, when (checked in this order, each
skip counted once in SUMMARY.tsv):
  - no unit is set, or the tracer itself is encoding (calls it makes, e.g. Policy._values);
  - skipped_cap: UNIT_CAP cases of this function in the current unit, or TOTAL_CAP in all (checked
    before any encoding; a call being recorded holds its slot, so recursion can't overshoot);
  - skipped_callable_arg: a positional or keyword argument is callable (function, lambda, bound
    method, class): its callers' cases cover the function;
  - skipped_patched: any wrapped location (module attribute, class attribute, re-bound `from X import Y`
    alias) is no longer our wrapper, or a module's class binding is no longer the class we wrapped
    (a monkeypatch);
  - skipped_encode_error: encoding the world or the args raised (e.g. a rebound policy.QUEEN, an extra
    attribute on intel.board); also counted when the AFTER encoding raises (the case is dropped);
  - skipped_dedup: this function already has a case with the same (BEFORE, ARGS) shas in this process.
A call that raises an Exception is recorded with RESULT `!raise <type name>` and the exception is
re-raised unchanged; a BaseException that is not an Exception (pytest.fail, KeyboardInterrupt,
SystemExit) is not recorded. Nested wrapped calls record too: every active recording gets every line.

STDOUT: real print output (helper.Controller prints its protocol lines) is captured with
contextlib.redirect_stdout into a tee that still writes everything to the previous sys.stdout; one tee
per recording, nested, so an outer recording sees its callees' lines. A final line without a newline
is kept. Test doubles that don't print (FakeCt) call capture_line(text) instead (pytest_trace wraps
FakeCt's output methods): the line goes to every active recording.

Caps, dedup and the blob cache are per process. Concurrent processes (games) append whole cases under
an flock and write blobs via rename, so files stay well-formed; TOTAL_CAP and dedup then hold per
process only, and a later pass may trim.
"""
import contextlib
import fcntl
import functools
import gc
import gzip
import hashlib
import importlib
import os
import sys
from pathlib import Path

from tools.cppport import inventory, world
from tools.cppport.pyval import encode

ROOT = Path(__file__).resolve().parents[2]
BOT = ROOT / "bots" / "ourbot"
UNIT_CAP = 20
TOTAL_CAP = 5000
_out = Path(os.environ.get("CPPPORT_OUT") or ROOT / "lab" / "cppport")

COLUMNS = ("qualname", "recorded", "skipped_cap", "skipped_dedup", "skipped_patched", "skipped_callable_arg",
           "skipped_encode_error", "first_error")


class Stats:
    __slots__ = COLUMNS[1:]

    def __init__(self):
        for c in COLUMNS[1:-1]:
            setattr(self, c, 0)
        self.first_error = ""


_order = []          # inventory qualnames, inventory order
_stats = {}          # qualname -> Stats
_wrapped = {}        # qualname -> (owner, name, original, wrapper)
_aliases = []        # (module, name, original, wrapper): re-bound `from X import Y` bindings
_checks = ()         # (namespace, name, expected object): the monkeypatch identity checks
_added_roots = ()    # what install() added to world.BOT_ROOTS
_unit = None
_unit_counts = {}    # qualname -> cases recorded (or in flight) in the current unit
_seen = set()        # (qualname, before sha, args sha)
_blobs = set()       # shas known to be on disk
_busy = False        # True while the tracer itself encodes
_captures = []       # the active recordings' line lists, outermost first


# --- installation ---------------------------------------------------------------------------------

def install(bot_root=None, skip_modules=()):
    """Import every bot module by its flat name and wrap every inventory function in place.

    bot_root: the bot directory (default bots/ourbot); it is put on sys.path and registered in
    world.BOT_ROOTS (lab/cppport/pyref_trace for games). skip_modules: module names neither imported
    nor wrapped (games skip "main": their main.py is the trace script). The qualnames come from the
    inventory of bots/ourbot (the reference; a pyref copy is the same code). `from X import Y`
    bindings of a wrapped function in another bot module are re-bound to the wrapper. gc's
    enabled state is restored after the imports (main.py disables gc on import).
    """
    global _checks, _added_roots
    if _wrapped:
        raise RuntimeError("trace: already installed")
    root = Path(bot_root or BOT).resolve()
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    _added_roots = () if root in world.BOT_ROOTS else (root,)
    world.BOT_ROOTS = world.BOT_ROOTS + _added_roots
    funcs, _ = inventory._collect(inventory._modules())
    names = [m for m in inventory._modules() if m not in skip_modules]
    gc_on = gc.isenabled()
    try:
        mods = {n: importlib.import_module(n) for n in names}
    finally:
        if gc_on:
            gc.enable()
    for n, mod in mods.items():
        if not Path(mod.__file__).resolve().is_relative_to(root):
            raise ValueError(f"trace: module {n} is {mod.__file__}, not under {root}")
    checks, originals = [], {}
    _order[:] = [r["qualname"] for r in inventory.build()]
    for qn in _order:
        mname, cname, name = funcs[qn][0], funcs[qn][1], funcs[qn][2]
        if mname in skip_modules:
            continue
        owner = mods[mname] if cname is None else vars(mods[mname])[cname]
        fn = vars(owner)[name]
        w = _wrapper(qn, fn)
        setattr(owner, name, w)
        _wrapped[qn] = (owner, name, fn, w)
        _stats.setdefault(qn, Stats())
        checks.append((vars(owner), name, w))
        if cname is not None:
            checks.append((vars(mods[mname]), cname, owner))
        originals[id(fn)] = (fn, w)
    for mod in mods.values():
        for k, v in list(vars(mod).items()):
            hit = originals.get(id(v))
            if hit is not None and hit[0] is v:
                setattr(mod, k, hit[1])
                _aliases.append((mod, k, v, hit[1]))
                checks.append((vars(mod), k, hit[1]))
    _checks = tuple(_dedup_checks(checks))


def _dedup_checks(checks):
    out, seen = [], set()
    for d, n, o in checks:
        if (id(d), n) not in seen:
            seen.add((id(d), n))
            out.append((d, n, o))
    return out


def uninstall():
    """Put every original back (aliases, methods, functions) and unregister the bot root."""
    global _checks, _added_roots
    for mod, k, fn, _w in reversed(_aliases):
        setattr(mod, k, fn)
    for owner, name, fn, _w in reversed(list(_wrapped.values())):
        setattr(owner, name, fn)
    _aliases.clear()
    _wrapped.clear()
    _checks = ()
    world.BOT_ROOTS = tuple(r for r in world.BOT_ROOTS if r not in _added_roots)
    _added_roots = ()


def reset():
    """Forget every count, the dedup set and the blob cache (for a fresh output)."""
    global _unit
    _unit = None
    _unit_counts.clear()
    _stats.clear()
    _seen.clear()
    _blobs.clear()
    _captures.clear()


def set_unit(unit):
    """Start a unit (str: the source written on its cases) and reset the per-unit counts; None: record nothing."""
    global _unit
    _unit = unit
    _unit_counts.clear()


def capture_line(line):
    """A protocol line printed by a test double: every active recording gets it."""
    for lines in _captures:
        lines.append(line)


# --- the wrapper ----------------------------------------------------------------------------------

def _wrapper(qn, fn):
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        if _unit is None or _busy:
            return fn(*args, **kwargs)
        return _record(qn, fn, args, kwargs)
    return wrapper


def _patched():
    for d, n, o in _checks:
        if d.get(n) is not o:
            return True
    return False


class _Top:
    """A top-level value of the ARGS 3-tuple: written inline (a Map too)."""
    __slots__ = ("obj",)

    def __init__(self, obj):
        self.obj = obj


def _is_controller(o):
    t = type(o)
    return hasattr(t, "get_tiles") and hasattr(t, "get_sonar_echoes") and hasattr(t, "get_position")


def _value(o, ids, init_self=None):
    if init_self is not None and o is init_self:
        return "@" + type(o).__name__ + "{}"
    if _is_controller(o):
        return world.encode_controller(o)
    return world.encode_value(o, args=ids)


def _encode_args(args, kwargs, implicit, ids, init_self=None):
    def hook(o):
        return _value(o.obj, ids, init_self) if type(o) is _Top else None
    return encode((tuple(_Top(a) for a in args), {k: _Top(v) for k, v in kwargs.items()},
                   [_Top(m) for m in implicit]), hook=hook)


def _identity(args):
    """(ids, implicit): the positional args plus the implicit maps (a Search arg's .m not already in ids)."""
    ids, implicit = list(args), []
    for a in args:
        t = type(a)
        if t.__name__ == "Search" and t.__module__ == "pathfinding":
            m = getattr(a, "m", None)
            if m is not None and world._is_map(type(m)) and not any(m is x for x in ids):
                ids.append(m)
                implicit.append(m)
    return ids, implicit


def _error_text(e):
    return " ".join(f"{type(e).__name__}: {e}".split())[:300]


def _skip_error(st, text):
    st.skipped_encode_error += 1
    if not st.first_error:
        st.first_error = text


class _Tee:
    """sys.stdout during a recording: everything goes on to `out`; complete lines are also kept."""

    def __init__(self, out, lines):
        self._out, self._lines, self._buf = out, lines, ""

    def write(self, s):
        self._out.write(s)
        self._buf += s
        if "\n" in self._buf:
            *done, self._buf = self._buf.split("\n")
            self._lines.extend(done)
        return len(s)

    def flush(self):
        self._out.flush()

    def end(self):
        if self._buf:
            self._lines.append(self._buf)
            self._buf = ""

    def __getattr__(self, name):
        return getattr(self._out, name)


def _record(qn, fn, args, kwargs):
    global _busy
    st = _stats[qn]
    if _unit_counts.get(qn, 0) >= UNIT_CAP or st.recorded >= TOTAL_CAP:
        st.skipped_cap += 1
        return fn(*args, **kwargs)
    if any(callable(a) for a in args) or any(callable(v) for v in kwargs.values()):
        st.skipped_callable_arg += 1
        return fn(*args, **kwargs)
    if _patched():
        st.skipped_patched += 1
        return fn(*args, **kwargs)
    unit = _unit
    err = None
    _busy = True
    try:
        ids, implicit = _identity(args)
        init_self = args[0] if args and qn.endswith(".__init__") else None
        before = _put(world.encode_world(args=ids))
        args_sha = _put(_encode_args(args, kwargs, implicit, ids, init_self))
    except Exception as e:      # noqa: BLE001 - never let the tracer change an outcome
        err = _error_text(e)
    finally:
        _busy = False
    if err is not None:
        _skip_error(st, err)
        return fn(*args, **kwargs)
    key = (qn, before, args_sha)
    if key in _seen:
        st.skipped_dedup += 1
        return fn(*args, **kwargs)
    _seen.add(key)                                   # hold the slot while the call runs
    st.recorded += 1
    _unit_counts[qn] = _unit_counts.get(qn, 0) + 1
    lines = []
    tee = _Tee(sys.stdout, lines)
    _captures.append(lines)
    try:
        with contextlib.redirect_stdout(tee):
            result = fn(*args, **kwargs)
    except Exception as e:
        _captures.pop()
        tee.end()
        _finish(qn, st, unit, key, args, kwargs, implicit, ids, None, "!raise " + type(e).__name__, lines)
        raise
    except BaseException:
        _captures.pop()
        _release(qn, st, key)
        raise
    _captures.pop()
    tee.end()
    _finish(qn, st, unit, key, args, kwargs, implicit, ids, result, None, lines)
    return result


def _release(qn, st, key):
    _seen.discard(key)
    st.recorded -= 1
    if _unit_counts.get(qn, 0) > 0:
        _unit_counts[qn] -= 1


def _finish(qn, st, unit, key, args, kwargs, implicit, ids, result, raised, lines):
    global _busy
    _busy = True
    try:
        res = raised if raised is not None else _value(result, ids)
        after = _put(world.encode_world(args=ids))
        after_args = _put(_encode_args(args, kwargs, implicit, ids))
        text = (f"CASE {qn} {unit}\nBEFORE {key[1]}\nARGS {key[2]}\nRESULT {res}\n"
                f"AFTER {after} {after_args}\nSTDOUT {encode(lines)}\n")
        _append(_out / "cases" / f"{qn}.cases", text)
    except Exception as e:      # noqa: BLE001
        _release(qn, st, key)
        _skip_error(st, _error_text(e))
    finally:
        _busy = False


# --- output ---------------------------------------------------------------------------------------

def _put(text):
    """Store text as a blob; returns its sha1."""
    data = text.encode()
    sha = hashlib.sha1(data).hexdigest()
    if sha not in _blobs:
        p = _out / "blobs" / sha[:2] / f"{sha}.gz"
        if not p.exists():
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_name(f"{sha}.{os.getpid()}.tmp")
            tmp.write_bytes(gzip.compress(data, compresslevel=6, mtime=0))
            os.replace(tmp, p)
        _blobs.add(sha)
    return sha


def _append(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            f.write(text)
            f.flush()
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def write_summary(path=None):
    """<out>/cases/SUMMARY.tsv (or path): one row per inventory function, inventory order."""
    path = Path(path) if path is not None else _out / "cases" / "SUMMARY.tsv"
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = ["\t".join(COLUMNS)]
    for qn in _order:
        st = _stats.get(qn) or Stats()
        rows.append("\t".join([qn] + [str(getattr(st, c)) for c in COLUMNS[1:]]))
    path.write_text("\n".join(rows) + "\n")
