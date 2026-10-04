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
every positional, then keyword, arg that is a pathfinding.Search (self included), in order, unless
that Map already is in the list. A Map held in the world or inside an argument is written &arg<i> for
the first i with ids[i] is it, N otherwise; each top-level positional / keyword / implicit value is
written inline (a Map arg is a full @Map, a range a list), except that a top-level positional or keyword
argument that `is` a mutable world entry (world.MODULES: intel.board, intel.claimed, pearls.veto,
enemy_length.enemies, portalprobe.probe, communication.merge_target, explorer.ally_log,
safety.friendly_log, the safety / pathfinding cache dicts, safety._friendly_heads; first name wins, so
pearls.claimed is &intel.claimed) is the ref &<module>.<name>, in ARGS before and after; a fresh
object of the same type stays inline. A Controller (helper.Controller, the tests' FakeCt) is
world.encode_controller's canonical @Controller. A constructor's self (qualname ending .__init__) is
written @<Type>{} before the call (it has no fields yet).

A wrapped call records nothing, and runs the original unchanged, when (checked in this order, each
skip counted once in SUMMARY.tsv):
  - no unit is set, or the tracer itself is encoding (calls it makes, e.g. Policy._values);
  - skipped_nondeterministic: the function is in NONDETERMINISTIC (Policy.__hash__: its result
    depends on PYTHONHASHSEED);
  - skipped_cap: UNIT_CAP cases of this function in the current unit, or TOTAL_CAP in all (checked
    before any encoding; a call being recorded holds its slot, so recursion can't overshoot);
  - skipped_callable_arg: a positional or keyword argument is callable (function, lambda, bound
    method, class): its callers' cases cover the function;
  - skipped_patched: any wrapped location (module attribute, class attribute, re-bound `from X import Y`
    alias) is no longer our wrapper, or a module's class binding is no longer the class we wrapped
    (a monkeypatch);
  - skipped_test_double: an argument holds (at any depth) an object whose type C++ can't decode: not a
    builtin scalar or container, a bot class, a helper enum or Position, helper.Controller or FakeCt
    (e.g. a test's SonarCt or Body); also counted when the AFTER args hold one (the case is dropped);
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
from collections import deque
from pathlib import Path

from tools.cppport import inventory, pyref, world
from tools.cppport.pyval import encode

ROOT = Path(__file__).resolve().parents[2]
BOT = pyref.PYREF        # the v22 Python bot (tools/getbot.sh v22 lab/cppport/pyref)
UNIT_CAP = 20
TOTAL_CAP = 5000
_out = Path(os.environ.get("CPPPORT_OUT") or ROOT / "lab" / "cppport")

COLUMNS = ("qualname", "recorded", "skipped_cap", "skipped_dedup", "skipped_patched", "skipped_callable_arg",
           "skipped_encode_error", "skipped_nondeterministic", "skipped_test_double", "first_error")
# Never recorded: the result depends on PYTHONHASHSEED (Policy.__hash__ hashes a tuple holding a str), so no
# recording is reproducible and C++ can't match it; C++'s hash only has to agree with __eq__.
NONDETERMINISTIC = frozenset({"policy.Policy.__hash__"})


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
_cases_dir = None    # where case files go (None: <out>/cases); blobs always go to <out>/blobs
_unit_counts = {}    # qualname -> cases recorded (or in flight) in the current unit
_seen = set()        # (qualname, before sha, args sha)
_blobs = set()       # shas known to be on disk
_busy = False        # True while the tracer itself encodes
_captures = []       # the active recordings' line lists, outermost first


# --- installation ---------------------------------------------------------------------------------

def install(bot_root=None, skip_modules=()):
    """Import every bot module by its flat name and wrap every inventory function in place.

    bot_root: the bot directory (default lab/cppport/pyref, the v22 Python bot: FileNotFoundError
    naming tools/getbot.sh when it is missing); it is put on sys.path and registered in
    world.BOT_ROOTS (lab/cppport/pyref_trace for games). skip_modules: module names neither imported
    nor wrapped (games skip "main": their main.py is the trace script). The qualnames come from the
    inventory of lab/cppport/pyref (the reference; a pyref_trace copy is the same code). `from X import Y`
    bindings of a wrapped function in another bot module are re-bound to the wrapper. gc's
    enabled state is restored after the imports (main.py disables gc on import).
    """
    global _checks, _added_roots
    if _wrapped:
        raise RuntimeError("trace: already installed")
    root = Path(bot_root or pyref.require()).resolve()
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
    _set_types(mods)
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


def _set_types(mods):
    """The argument types C++ can decode: every class defined in a bot module, helper's enums and Position
    (plus builtin scalars and containers, and the Controller codec's helper.Controller / FakeCt)."""
    global _ok_types, _controller
    import enum
    helper = sys.modules["helper"]
    ok = {v for mod in mods.values() for v in vars(mod).values()
          if isinstance(v, type) and v.__module__ == mod.__name__}
    ok |= {v for v in vars(helper).values() if isinstance(v, type) and v.__module__ == helper.__name__
           and (issubclass(v, enum.Enum) or v.__name__ == "Position")}
    _ok_types = frozenset(ok)
    _controller = helper.Controller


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


def set_cases_dir(path):
    """Write case files into path (None: back to <out>/cases). Blobs stay in the shared <out>/blobs."""
    global _cases_dir
    _cases_dir = Path(path) if path is not None else None


def sample_turn(turn_no, rnd, every=10):
    """The game sampling switch: record a process's first two turns (turn_no 1 and 2: lazy map rows, and a
    split child's first turns, whatever round they fall in) and every round divisible by `every`. All other
    turns stay passive: the caller leaves the unit None and the wrappers only test `_unit is None`."""
    return turn_no <= 2 or rnd % every == 0


def process_selected(dragon_id, stride):
    """Process thinning for big maps: record the queens (ids 0 and 1) and every dragon whose id is a multiple of
    `stride`. Encoding a case costs time proportional to the map area, so a big map records fewer processes."""
    return dragon_id <= 1 or dragon_id % stride == 0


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


class _TestDouble(Exception):
    """An argument holds an object of a type the C++ side can't decode (a test's stand-in)."""


_SCALARS = frozenset({type(None), bool, int, float, str})
_CONTAINERS = frozenset({list, tuple, dict, set, frozenset, deque, bytearray, range})
_ok_types = frozenset()     # bot classes, helper enums and Position (set by install)
_controller = None          # helper.Controller (set by install)


def _is_controller_type(t):
    return t is _controller or t.__name__ == "FakeCt"


def _arg_hook(top, ids):
    """world's hook for one top-level value, plus: a Controller/FakeCt -> @Controller; any object whose type
    C++ can't decode -> _TestDouble."""
    whook = world._hook(sys.modules, top=top, args=ids)

    def hook(o):
        t = type(o)
        if t in _SCALARS or t in _CONTAINERS or t in _ok_types:
            return whook(o)
        if _is_controller_type(t):
            return world.encode_controller(o)
        raise _TestDouble(t.__name__)
    return hook


def _world_refs():
    """id -> (object, "module.name") for every mutable world entry (world.MODULES order, first name wins:
    pearls.claimed is intel.claimed). Maps (written &arg<i>) and immutable values are not candidates."""
    out = {}
    for name, globs in world.MODULES:
        mod = world._module(sys.modules, name)
        if mod is None:
            continue
        for g in globs:
            v = getattr(mod, g)
            t = type(v)
            if t in _SCALARS or t is tuple or world._is_map(t):
                continue
            out.setdefault(id(v), (v, f"{name}.{g}"))
    return out


def _value(o, ids, init_self=None, refs=None):
    if init_self is not None and o is init_self:
        return "@" + type(o).__name__ + "{}"
    if refs:
        r = refs.get(id(o))
        if r is not None and r[0] is o:
            return "&" + r[1]
    return encode(o, hook=_arg_hook(o, ids))


def _encode_args(args, kwargs, implicit, ids, init_self=None):
    refs = _world_refs()

    def hook(o):
        return _value(o.obj, ids, init_self, refs) if type(o) is _Top else None
    return encode((tuple(_Top(a) for a in args), {k: _Top(v) for k, v in kwargs.items()},
                   [_Top(m) for m in implicit]), hook=hook)


def _identity(args, kwargs):
    """(ids, implicit): the positional args plus the implicit maps (the .m of a positional, then keyword,
    Search argument, when not already in ids)."""
    ids, implicit = list(args), []
    for a in (*args, *kwargs.values()):
        t = type(a)
        if t.__name__ == "Search" and t.__module__ == "pathfinding":
            m = getattr(a, "m", None)
            if m is not None and world._is_map(type(m)) and not any(m is x for x in ids):
                ids.append(m)
                implicit.append(m)
    return ids, implicit


def _error_text(e):
    return " ".join(f"{type(e).__name__}: {e}".split())[:300]


def _skip_error(st, e):
    if isinstance(e, _TestDouble):
        st.skipped_test_double += 1
        return
    st.skipped_encode_error += 1
    if not st.first_error:
        st.first_error = _error_text(e)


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
    if qn in NONDETERMINISTIC:
        st.skipped_nondeterministic += 1
        return fn(*args, **kwargs)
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
        ids, implicit = _identity(args, kwargs)
        init_self = args[0] if args and qn.endswith(".__init__") else None
        before = _put(world.encode_world(args=ids))
        args_sha = _put(_encode_args(args, kwargs, implicit, ids, init_self))
    except Exception as e:      # noqa: BLE001 - never let the tracer change an outcome
        err = e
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
        _append((_cases_dir or _out / "cases") / f"{qn}.cases", text)
    except Exception as e:      # noqa: BLE001
        _release(qn, st, key)
        _skip_error(st, e)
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
    with open(path, "a", encoding="utf-8") as f:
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
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
