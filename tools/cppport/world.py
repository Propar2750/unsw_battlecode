"""The world codec, Python side (spec §7.1; Tasks 7a and 7b, task-7-addendum.md, task-7b-addendum.md).

> "switch to c++ make the entire ourbot into c++ ,make a proper spec and plan on how you should go about switching our entire bot to c++"
>
> "the portingn should work module by module helper function by helper function with reviews and specs in between at each level. making sure that there are no changes in any logic, it should work move to move identical (Later we will imrpove but after first port it shd behave exactly the same)"

The world is the bot's complete mutable, cross-call state: every hyperparameter plus a
fixed list of module globals. Golden cases encode it before and after each recorded
call; the C++ twin (bots/ourbot/tests/world.cp) must load and re-encode it byte for
byte. Text format: pyval (tools/cppport/pyval.py).

    encode_world(modules=None, args=None) -> str   the world, from sys.modules (or the given dict)
    encode_value(obj, modules=None, args=None) -> str
                                          an argument object (Map, SelfBody, Policy, Search, Route, ...)
    encode_controller(ct) -> str          a helper.Controller or the tests' FakeCt, public API only

Shape:

    @World{hp={"PEARL_RADIUS":5,...},config=@config{DEBUG=F},actions=@actions{_sent=N},
           communication=@communication{merge_target=@MergeTarget{best=N}},
           enemy_length=@enemy_length{enemies=@EnemyLengths{table={}}},
           intel=@intel{claimed={},board=@Intel{...}},pearls=@pearls{veto={},claimed=&intel.claimed},
           portalprobe=@portalprobe{probe=@Probe{...}},explorer=@explorer{ally_log=[]},
           pathfinding=@pathfinding{_cache={},_cache_m=N,_cache_now=N},
           routes=@routes{checks=0,escape_fails=0,no_pearl=F},
           safety=@safety{_safety_cache={},_safety_m=N,_safety_now=N,_enemy_cache={},_enemy_m=N,
                          _enemy_now=N,_friendly_cache={},_friendly_heads=[],_friendly_m=N,
                          _friendly_now=N,friendly_log=[]},
           normal_turn=@normal_turn{_first=T,_rest=F,pocket_left=0,unit_limit=0},
           queen_turn=@queen_turn{_first=T,_rest=F}}

Rules and edge cases:
  - a module missing from `modules` (not imported in this process) is written with its
    import-time values, hard-coded below; nothing is imported here;
  - hp values are read live from the module (tests patch them); a public name in
    hyperparameters.py that is not in HP, or a name in HP that the module lacks, raises
    ValueError;
  - every module is looked up by bare name; one whose __file__ is not under BOT_ROOTS
    (lab/cppport/pyref/: tag v22, tools/cppport/pyref.py) raises ValueError, so a same-named unrelated module is never encoded;
  - a singleton whose attributes differ from its declared field list (a test added one)
    raises ValueError: a field the C++ side can't hold must never be dropped silently;
  - pearls.claimed is written `&intel.claimed` while it is the same dict, inline otherwise;
  - Map._built (a bytearray) is written as a list of ints, a collections.deque (Search.queue)
    and a range (Map._build_row(y, range(n)) on the lazy-row path) as a list;
  - a Map held inside the value being encoded (Search.m, pathfinding._cache_m, safety._safety_m,
    _enemy_m, _friendly_m) is a reference: `&arg<i>` for the first i with `args[i] is` it (args:
    the recorded call's positional arguments), `N` otherwise. A cache whose Map is no argument
    fails its own `is` check, so N is behaviour-equivalent; its contents are still written. Only
    the encoded value itself is ever a Map written inline. C++: world::Args;
  - safety._safety_cache holds two key shapes in one dict, (tuple(final), room_tiles,
    cross_portals) -> (code, count) and ("escape", tuple, room_tiles, unseen_counts_as_room,
    cross_portals) -> bool, written in insertion order (C++: one PyDict, tagged key);
  - a Policy that `is` policy.QUEEN / policy.NORMAL is written `&QUEEN` / `&NORMAL`,
    any other Policy inline with its 16 fields. The singleton's values must still be its
    import-time values (POLICY_AT_IMPORT, the ones C++ builds at start-up), else ValueError:
    a test that mutated a field would otherwise record a silently wrong reference.

Not world (compile-time constants, never written by the bot; mirrored in world.cp). From a
scan of every top-level assignment (and `global` statement) in v22's bots/ourbot/*.py:
  - mapping._DX, _DY, _DIR_BY_TEXT, _TEAM_BY_TEXT, and _DIR_MAP, _TEAM_MAP, _EDGE_MAP,
    _DIR_LIST (lazily built lookup tables of the test-only helper-enum path)
  - communication._DIRS, portalprobe._DIRS, selfbody._DIR_INDEX, movement.DIRS, movement.DIR_INT
  - communication.TYPE_QUEEN_POS, TYPE_ENEMIES, TYPE_STATUS, TYPE_DISTRESS, TYPE_PEARL_CLAIM,
    TYPE_QUEEN_CLAIM, TYPE_PORTAL_PROBE, MAX_LENGTH, MAX_REPORTED, MAX_DISTRESS
  - pathfinding._SKIP, queen_turn._CODE_RANK, routes._NO_BODY, routes._NO_CLAIMS,
    defense.TRAP_NAMES, fallback.SPLIT
  - int codes: mapping.N/E/S/W, pathfinding.N/E/S/W, FOUND, UNREACHABLE, TOO_COSTLY,
    safety.ROOM, UNKNOWN_NO_PATH, NO_WAY_BACK, BLOCKED, routes.ROOM, POCKET
  - policy.NORMAL, policy.QUEEN (built from hp on import, never reassigned; encoded only as
    argument references &NORMAL / &QUEEN), and the aliases defense.POL, normal_turn.POL,
    queen_turn.POL (each `is` one of them)
  - the module references normal_turn / queen_turn._load_rest binds as globals (attacking,
    defendqueen, defense, explorer, fallback, patrol, pearls, routes, splitting): their state is
    world through those modules; whether they are bound is normal_turn._rest / queen_turn._rest
  - helper.py (the unswbc template: game, ct and its lookup tables are engine I/O) and main.py's
    ct, game, m, body: argument objects, encoded by encode_controller / encode_value
config.DEBUG IS world: tests patch it and it changes output.
"""
import sys
from collections import deque
from pathlib import Path

from tools.cppport import pyref
from tools.cppport.pyval import PyObj, Ref, _obj_fields, encode

# A module is encoded only if its __file__ is under one of these (the tracer of a pyref copy adds its own).
BOT_ROOTS = (pyref.PYREF.resolve(),)      # the v22 Python bot (bots/ourbot is C++ since the cutover)

# Every hyperparameter, in hyperparameters.py definition order, with its default.
HP = (
    ("PEARL_RADIUS", 5),                # hyperparameters.py:7
    ("MEMORY_PEARL_RADIUS", 12),        # hyperparameters.py:8
    ("MEMORY_PEARL_BUDGET", 25),        # hyperparameters.py:9
    ("PEARL_VETO_ROUNDS", 20),          # hyperparameters.py:10
    ("ROOM_TILES", 50),                 # hyperparameters.py:11
    ("QUEEN_ROOM_TILES", 75),           # hyperparameters.py:12
    ("QUEEN_UNSURE_EXTRA", 4),          # hyperparameters.py:13
    ("QUEEN_FOG_TILES", 25),            # hyperparameters.py:14
    ("QUEEN_SPRINT_RADIUS", 1),         # hyperparameters.py:15
    ("QUEEN_FALLBACK_SPLIT", 2),        # hyperparameters.py:16
    ("QUEEN_SPLIT_UNTIL_ROUND", 75),    # hyperparameters.py:17
    ("DEFENSE_MAX_STEPS", 4),           # hyperparameters.py:18
    ("DEFENSE_DIST_CAP", 20),           # hyperparameters.py:19
    ("DEFENSE_ROOM_CHECKS", 8),         # hyperparameters.py:20
    ("PATROL_RADIUS", 15),              # hyperparameters.py:21
    ("SPLIT_UNTIL_ROUND", 350),         # hyperparameters.py:24
    ("SPLIT_MIN_LEN", 4),               # hyperparameters.py:25
    ("SPLIT_CHILD_LEN", 2),             # hyperparameters.py:26
    ("EAT_FIRST_MARGIN", 1),            # hyperparameters.py:27
    ("PAST_FEW_ROUNDS", 3),             # hyperparameters.py:28
    ("EAT_FIRST_MAX_STEPS", 4),         # hyperparameters.py:29
    ("TRAIL_GAP", 1),                   # hyperparameters.py:30
    ("IDLE_SPLIT", True),               # hyperparameters.py:31
    ("SPLIT_BEFORE_ROUND", 350),        # hyperparameters.py:32
    ("SPLIT_MIN_LENGTH", 4),            # hyperparameters.py:33
    ("SPRINT_ATTACK_MAX_STEPS", 5),     # hyperparameters.py:36
    ("CHASE_RADIUS", 20),               # hyperparameters.py:37
    ("FRIENDLY_CHECK", True),           # hyperparameters.py:40
    ("SPRINT_MAX_CHECKS", 3),           # hyperparameters.py:44
    ("EXPLORE", True),                  # hyperparameters.py:46
    ("EXPLORE_RADIUS", 20),             # hyperparameters.py:47
    ("EXPLORE_TRIES", 7),               # hyperparameters.py:48
    ("EXPLORE_ALLY_PENALTY", 3),        # hyperparameters.py:49
    ("MERGE_ROUNDS", 75),               # hyperparameters.py:52
    ("MERGE_TARGET_MAX_AGE", 7),        # hyperparameters.py:53
    ("MERGE_WALK_MAX_NODES", 200),      # hyperparameters.py:54
    ("QUEEN_POS_MAX_AGE", 2),           # hyperparameters.py:57
    ("ENEMY_REPORT_MAX_AGE", 1),        # hyperparameters.py:58
    ("ENEMY_REPORT_RADIUS", 5),         # hyperparameters.py:59
    ("PEARL_CLAIMS", True),             # hyperparameters.py:62
    ("PEARL_CLAIM_ROUNDS", 2),          # hyperparameters.py:63
    ("PORTAL_PROBE", True),             # hyperparameters.py:66
    ("PORTAL_SMALL_LENGTH", 3),         # hyperparameters.py:67
    ("ROUTES", True),                   # hyperparameters.py:70
    ("ROUTE_MAX_PEARLS", 4),            # hyperparameters.py:71
    ("ROUTE_CANDIDATES", 5),            # hyperparameters.py:72
    ("ROUTE_CHECKS", 4),                # hyperparameters.py:73
    ("ROUTE_WALKS", 12),                # hyperparameters.py:74
    ("ROUTE_LEG_SLACK", 4),             # hyperparameters.py:75
    ("ROUTE_LEG_MAX_TILES", 40),        # hyperparameters.py:76
    ("POCKET_ROUTES", True),            # hyperparameters.py:77
    ("POCKET_MIN_PEARLS", 3),           # hyperparameters.py:78
    ("ESCAPE_FOG_TILES", 8),            # hyperparameters.py:79
    ("FIRST_TURN_ROWS", 5),             # hyperparameters.py:82
)

_HPD = dict(HP)
# policy.NORMAL / policy.QUEEN as built on import (policy.py:78-81) from the hp defaults, with
# helper Constants.VISION_RADIUS = 3: the values C++ builds at start-up (policy.cpp). A singleton is
# written &NORMAL / &QUEEN only while its values still equal these.
POLICY_AT_IMPORT = {
    "NORMAL": ("NORMAL", True, True, _HPD["ROOM_TILES"], True, True, 0, True, False, 0, False,
               3, True, False, True, _HPD["EXPLORE_ALLY_PENALTY"]),
    "QUEEN": ("QUEEN", True, False, _HPD["QUEEN_ROOM_TILES"], False, False, _HPD["QUEEN_FOG_TILES"], False, True,
              _HPD["QUEEN_UNSURE_EXTRA"], True, _HPD["QUEEN_SPRINT_RADIUS"], False, True, False, 0),
}

# Attribute lists of the world's object types, in Python attribute order (__slots__ or __init__ order).
FIELDS = {
    "MergeTarget": ("best",),                                             # communication.py:242-243
    "EnemyLengths": ("table",),                                           # enemy_length.py:61-63
    "Intel": ("merge_msgs", "probes", "queen", "reported", "distress",    # intel.py:112-121 (reset)
              "doomed", "claim", "last_claim"),
    "Probe": ("sent", "sent_from", "self_expected", "wall_dirs",          # portalprobe.py:49, 54-63 (reset)
              "avoid_dirs", "peers", "next_dir", "log"),
    "VirtualBody": ("tiles", "length", "seg", "known_prefix"),            # pathfinding.py:92
    "Search": ("m", "start", "now", "max_age", "body", "known_only",      # pathfinding.py:132-133
               "portals", "dist", "parent", "first", "order", "queue", "found", "unseen_skipped"),
    "Route": ("first_dir", "path", "targets", "kind", "pearls", "steps",  # routes.py:42
              "final", "score"),
}


def _defaults():
    """A fresh copy of every module's import-time state (used for modules not imported)."""
    return {
        "config": {"DEBUG": False},                                       # config.py:29 (flag file; C++ default false)
        "actions": {"_sent": None},                                       # actions.py:14
        "communication": {"merge_target": PyObj("MergeTarget", {"best": None})},   # communication.py:267
        "enemy_length": {"enemies": PyObj("EnemyLengths", {"table": {}})},          # enemy_length.py:133
        "intel": {"claimed": {},                                          # intel.py:60
                  "board": PyObj("Intel", {"merge_msgs": [], "probes": [], "queen": None, "reported": [],
                                           "distress": [], "doomed": False, "claim": -1,
                                           "last_claim": -1})},           # intel.py:427
        "pearls": {"veto": {}, "claimed": Ref("intel.claimed")},          # pearls.py:17-18
        "portalprobe": {"probe": PyObj("Probe", {"sent": (), "sent_from": -1, "self_expected": 0,
                                                 "wall_dirs": set(), "avoid_dirs": set(), "peers": [],
                                                 "next_dir": -1, "log": []})},   # portalprobe.py:185
        "explorer": {"ally_log": []},                                     # explorer.py:26
        "pathfinding": {"_cache": {}, "_cache_m": None, "_cache_now": None},          # pathfinding.py:325-327
        "routes": {"checks": 0, "escape_fails": 0, "no_pearl": False},                # routes.py:34-36
        "safety": {"_safety_cache": {}, "_safety_m": None, "_safety_now": None,       # safety.py:47-49
                   "_enemy_cache": {}, "_enemy_m": None, "_enemy_now": None,          # safety.py:54-56
                   "_friendly_cache": {}, "_friendly_heads": [], "_friendly_m": None,  # safety.py:62-65
                   "_friendly_now": None, "friendly_log": []},                        # safety.py:69
        "normal_turn": {"_first": True, "_rest": False, "pocket_left": 0, "unit_limit": 0},   # normal_turn.py:106-109
        "queen_turn": {"_first": True, "_rest": False},                                       # queen_turn.py:78-79
    }


# module -> its world globals, in order
MODULES = (
    ("config", ("DEBUG",)),
    ("actions", ("_sent",)),
    ("communication", ("merge_target",)),
    ("enemy_length", ("enemies",)),
    ("intel", ("claimed", "board")),
    ("pearls", ("veto", "claimed")),
    ("portalprobe", ("probe",)),
    ("explorer", ("ally_log",)),
    ("pathfinding", ("_cache", "_cache_m", "_cache_now")),
    ("routes", ("checks", "escape_fails", "no_pearl")),
    ("safety", ("_safety_cache", "_safety_m", "_safety_now", "_enemy_cache", "_enemy_m", "_enemy_now",
                "_friendly_cache", "_friendly_heads", "_friendly_m", "_friendly_now", "friendly_log")),
    ("normal_turn", ("_first", "_rest", "pocket_left", "unit_limit")),
    ("queen_turn", ("_first", "_rest")),
)


def _check_fields(obj):
    """Raise ValueError if a world object's attributes differ from its declared field list."""
    name = type(obj).__name__
    want = FIELDS.get(name)
    if want is None:
        return
    got = tuple(k for k, _ in _obj_fields(obj))
    if got != want:
        raise ValueError(f"world: {name} fields {got} != declared {want}")


_UNDER_ROOTS = {}    # (__file__, BOT_ROOTS) -> bool: the tracer encodes twice per call, resolve each file once


def _module(modules, name):
    """modules[name], or None if absent; ValueError unless its __file__ is under BOT_ROOTS."""
    mod = modules.get(name)
    if mod is None:
        return None
    f = getattr(mod, "__file__", None)
    ok = _UNDER_ROOTS.get((f, BOT_ROOTS))
    if ok is None:
        ok = _UNDER_ROOTS[(f, BOT_ROOTS)] = f is not None and any(Path(f).resolve().is_relative_to(r)
                                                                  for r in BOT_ROOTS)
    if not ok:
        raise ValueError(f"world: module {name!r} ({f}) is not under {[str(r) for r in BOT_ROOTS]}")
    return mod


def _singleton(o, name):
    """&NAME for a policy singleton, after checking it still holds its import-time values."""
    if encode(o._values()) != encode(POLICY_AT_IMPORT[name]):
        raise ValueError(f"world: policy.{name} was changed after import: {o._values()}")
    return "&" + name


def _is_map(t):
    return t.__name__ == "Map" and t.__module__ == "mapping"


def _hook(modules, top=None, args=()):
    """The world's pyval hook. top: the value being encoded (written inline even if it is a Map);
    args: the call's positional arguments, for Map references (&arg<i>)."""
    pol = _module(modules, "policy")

    def hook(o):
        t = type(o)
        if t is bytearray:                         # Map._built
            return "[" + ",".join(str(b) for b in o) + "]"
        if t is deque or t is range:               # Search.queue; a range argument (Map._build_row's ids)
            return encode(list(o), hook=hook)
        if o is not top and _is_map(t):            # a Map reference held in state
            for i, a in enumerate(args):
                if a is o:
                    return f"&arg{i}"
            return "N"
        if pol is not None and t is pol.Policy:
            if o is pol.QUEEN:
                return _singleton(o, "QUEEN")
            if o is pol.NORMAL:
                return _singleton(o, "NORMAL")
        if t.__name__ in FIELDS:
            _check_fields(o)
        return None
    return hook


def encode_value(obj, modules=None, args=None) -> str:
    """An argument object (Map, SelfBody, Policy, ...) in pyval, with the world's identity rules."""
    return encode(obj, hook=_hook(sys.modules if modules is None else modules, top=obj, args=args or ()))


def _hp(mod):
    if mod is None:
        return dict(HP)
    names = [n for n, _ in HP]
    have = vars(mod)
    missing = [n for n in names if n not in have]
    if missing:
        raise ValueError(f"world: world.HP names {missing} are missing from hyperparameters")
    extra = sorted(set(k for k in have if not k.startswith("_")) - set(names))
    if extra:
        raise ValueError(f"world: hyperparameters {extra} are not in world.HP")
    return {n: have[n] for n in names}


def encode_world(modules=None, args=None) -> str:
    """The whole world. modules: name -> module (default sys.modules); a missing name gets its defaults.
    args: the recorded call's positional arguments (Map references become &arg<i>); None = none."""
    modules = sys.modules if modules is None else modules
    defaults = _defaults()
    out = {"hp": _hp(_module(modules, "hyperparameters"))}
    for name, globs in MODULES:
        mod = _module(modules, name)
        if mod is None:
            vals = defaults[name]
        else:
            vals = {g: getattr(mod, g) for g in globs}
            if name == "pearls":
                intel = _module(modules, "intel")
                if intel is not None and vals["claimed"] is intel.claimed:
                    vals["claimed"] = Ref("intel.claimed")
        out[name] = PyObj(name, vals)
    return encode(PyObj("World", out), hook=_hook(modules, args=args or ()))


def encode_controller(ct) -> str:
    """The controller through its public API only, so helper.Controller and FakeCt give the same text.

    Fields: id, team, length, unit_count, position (x, y), dir, tiles (get_tiles() order; each
    (x, y, has_pearl, pearl_time, part, edges), part N or (dragon_id, team, dir, is_head), edges
    the N, E, S, W (edge_type, portal_id) via tile.get_edge), sonar (get_sonar_messages()),
    echoes (kelp, ally, ally_head, enemy, enemy_head), unit_limit (ct.unit_limit, N if absent).
    Outputs (logs, moves, sonar sent) are not part of it.
    """
    helper = _module(sys.modules, "helper")
    if helper is None:
        raise ValueError("world: helper not imported (encode_controller reads helper.Direction)")
    D = helper.Direction
    dirs = (D.NORTH, D.EAST, D.SOUTH, D.WEST)
    tiles = []
    for t in ct.get_tiles():
        p = t.get_position()
        part = t.get_dragon()
        pv = None if part is None else (part.get_id(), part.get_team(), part.get_dir(), part.is_head())
        edges = tuple((e.get_edge_type(), e.get_portal_id()) for e in (t.get_edge(d) for d in dirs))
        tiles.append((p.x, p.y, t.has_pearl(), t.get_pearl_time(), pv, edges))
    pos = ct.get_position()
    e = ct.get_sonar_echoes()
    return encode(PyObj("Controller", {
        "id": ct.get_id(), "team": ct.get_team(), "length": ct.get_length(),
        "unit_count": ct.get_unit_count(), "position": (pos.x, pos.y), "dir": ct.get_dir(),
        "tiles": tiles, "sonar": list(ct.get_sonar_messages()),
        "echoes": (e.kelp, e.ally, e.ally_head, e.enemy, e.enemy_head),
        "unit_limit": getattr(ct, "unit_limit", None),
    }))
