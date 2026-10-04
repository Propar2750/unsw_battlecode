"""Static function inventory and port order of the Python bot (spec §8).

Writes lab/cppport/inventory.tsv with columns qualname, module, line, callers, callees, stage.
A row is every module-level function and every method of a module-level class in
the v22 Python bot's *.py (lab/cppport/pyref, tools/cppport/pyref.py) except helper.py. Calls are resolved statically (see _Resolver); unresolved
calls are left out. Run: python tools/cppport/inventory.py
"""
import ast
import glob
import os

try:
    from tools.cppport import pyref
except ImportError:          # run as a script: python tools/cppport/inventory.py
    import pyref

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")
BOT = str(pyref.PYREF)       # the v22 Python bot; bots/ourbot is C++ since the cutover
OUT = os.path.join(ROOT, "lab", "cppport", "inventory.tsv")

STAGES = [
    ["policy", "config", "hyperparameters"], ["mapping"], ["pathfinding"], ["actions", "selfbody"],
    ["communication", "enemy_length"], ["intel"], ["portalprobe"], ["safety"], ["movement"],
    ["fallback", "explorer", "patrol", "splitting", "pearls"], ["routes"],
    ["attacking", "merge", "defense", "defendqueen"], ["normal_turn", "queen_turn"], ["main"],
]
# MODULE_STAGE is the index in STAGES: policy/config/hyperparameters = 0, mapping = 1, ..., main = 13.
MODULE_STAGE = {m: i for i, grp in enumerate(STAGES) for m in grp}
STAGE_OVERRIDE = {"merge.merging": 5}
SINGLETONS = {("intel", "board"): "intel.Intel", ("enemy_length", "enemies"): "enemy_length.EnemyLengths",
              ("portalprobe", "probe"): "portalprobe.Probe",
              ("communication", "merge_target"): "communication.MergeTarget"}


def _modules():
    pyref.require()
    return sorted(os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(BOT, "*.py"))
                  if os.path.basename(p) != "helper.py")


def _collect(mods):
    """qualname -> (module, class or None, name, line, node); plus the parsed trees."""
    funcs, trees = {}, {}
    for m in mods:
        with open(os.path.join(BOT, m + ".py")) as f:
            tree = ast.parse(f.read())
        trees[m] = tree
        for n in tree.body:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                funcs[f"{m}.{n.name}"] = (m, None, n.name, n.lineno, n)
            elif isinstance(n, ast.ClassDef):
                for k in n.body:
                    if isinstance(k, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        funcs[f"{m}.{n.name}.{k.name}"] = (m, n.name, k.name, k.lineno, k)
    return funcs, trees


def _imports(tree, mods):
    """alias -> set of modules for `import x [as y]` (one alias may bind several modules, e.g. main's
    `import queen_turn as planner` / `import normal_turn as planner`); name -> (module, name) for
    `from x import Y [as Z]`. Lazy imports inside functions count too."""
    mod_alias, from_names = {}, {}
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name in mods:
                    mod_alias.setdefault(a.asname or a.name, set()).add(a.name)
        elif isinstance(n, ast.ImportFrom) and n.module in mods:
            for a in n.names:
                from_names[a.asname or a.name] = (n.module, a.name)
    return mod_alias, from_names


def _resolve_target(funcs, mod, name):
    """module-level function `mod.name`, or a class constructor -> its __init__."""
    if f"{mod}.{name}" in funcs:
        return f"{mod}.{name}"
    if f"{mod}.{name}.__init__" in funcs:
        return f"{mod}.{name}.__init__"
    return None


def _callees(funcs, imports, qn):
    mod, cls, _, _, node = funcs[qn]
    mod_alias, from_names = imports[mod]
    out = []
    classes = {(m2, c2) for (m2, c2, *_r) in funcs.values() if c2}

    def method_of(clsq, meth):
        return f"{clsq}.{meth}" if f"{clsq}.{meth}" in funcs else None

    for c in ast.walk(node):
        if not isinstance(c, ast.Call):
            continue
        fn, t = c.func, None
        if isinstance(fn, ast.Name):
            if fn.id in from_names:
                t = _resolve_target(funcs, *from_names[fn.id])
            else:
                t = _resolve_target(funcs, mod, fn.id)
        elif isinstance(fn, ast.Attribute):
            base, attr = fn.value, fn.attr
            if isinstance(base, ast.Name):
                b = base.id
                if b == "self" and cls:
                    t = method_of(f"{mod}.{cls}", attr)
                elif b in mod_alias:
                    for am in sorted(mod_alias[b]):
                        extra = _resolve_target(funcs, am, attr)
                        if extra and extra != qn and extra not in out:
                            out.append(extra)
                elif (mod, b) in SINGLETONS:
                    t = method_of(SINGLETONS[(mod, b)], attr)
                elif b in from_names and from_names[b] in classes:
                    t = method_of(f"{from_names[b][0]}.{from_names[b][1]}", attr)  # Class.method(...)
                elif b in ("s", "search"):
                    t = method_of("pathfinding.Search", attr)
                elif b == "m" or b == "mp":
                    t = method_of("mapping.Map", attr)
            elif isinstance(base, ast.Attribute) and isinstance(base.value, ast.Name):
                m2 = next(iter(mod_alias.get(base.value.id, ())), None)
                if m2 and (m2, base.attr) in SINGLETONS:
                    t = method_of(SINGLETONS[(m2, base.attr)], attr)
                elif m2 and f"{m2}.{base.attr}.{attr}" in funcs:
                    t = f"{m2}.{base.attr}.{attr}"
        if t and t != qn and t not in out:
            out.append(t)
    return out


def build():
    mods = _modules()
    funcs, trees = _collect(mods)
    imports = {m: _imports(trees[m], set(mods)) for m in mods}
    callees = {qn: _callees(funcs, imports, qn) for qn in funcs}
    callers = {qn: [] for qn in funcs}
    for qn, cs in callees.items():
        for c in cs:
            callers[c].append(qn)
    rows = []
    for qn, (m, _c, _n, line, _node) in funcs.items():
        rows.append(dict(qualname=qn, module=m, line=line, callers=sorted(callers[qn]),
                         callees=sorted(callees[qn]), stage=STAGE_OVERRIDE.get(qn, MODULE_STAGE[m])))
    rows.sort(key=lambda r: (r["stage"], r["module"], r["line"]))
    return rows


def back_edges(rows):
    """(caller, callee) pairs where the callee's stage is greater than the caller's."""
    st = {r["qualname"]: r["stage"] for r in rows}
    return [(r["qualname"], c) for r in rows for c in r["callees"] if st[c] > r["stage"]]


def cycles(rows):
    """Module pairs that call each other (both directions have an edge)."""
    mod = {r["qualname"]: r["module"] for r in rows}
    es = {(mod[r["qualname"]], mod[c]) for r in rows for c in r["callees"] if mod[c] != mod[r["qualname"]]}
    return sorted({tuple(sorted(p)) for p in es if (p[1], p[0]) in es})


def write(rows, path=OUT):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write("qualname\tmodule\tline\tcallers\tcallees\tstage\n")
        for r in rows:
            f.write("\t".join([r["qualname"], r["module"], str(r["line"]), ",".join(r["callers"]),
                               ",".join(r["callees"]), str(r["stage"])]) + "\n")


if __name__ == "__main__":
    rs = build()
    write(rs)
    print(f"{len(rs)} rows -> {os.path.normpath(OUT)}")
    print("module cycles:", cycles(rs))
    be = back_edges(rs)
    print(f"back-edges ({len(be)}):")
    for a, b in be:
        print("  ", a, "->", b)
