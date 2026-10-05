"""Builds a submitted bot (a git tag / ref) natively, in three flavours, under lab/matchdebug/bots/<ref>/.

- ``bot``       ``-std=c++20 -O2``: the flags ``unswbc`` uses (toolchain.py), so it plays like the ladder build.
                (Native and wasm32 builds of this bot were shown move-identical by tools/cppport/lockstep.)
- ``bot-trace`` ``-O1 -finstrument-functions-after-inlining`` + trace_rt.cpp: writes the per-turn call tree.
                Functions the compiler inlines are folded into their caller.
- ``bot-debug`` ``-O0 -g``: for lldb.

The source is unpacked with tools/getbot.sh (only committed files of that ref; the tag message's ``path:``
says where the bot is). Objects are compiled in parallel and a flavour is rebuilt only when missing.

Edge cases: a ref without a C++ bot (the Python-era tags, before v23) is refused with a message; a compile
error stops with the compiler's output.
"""

from __future__ import annotations

import os
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
LAB = ROOT / "lab" / "matchdebug"
HERE = Path(__file__).resolve().parent

FLAVOURS = {
    "bot": ["-std=c++20", "-O2"],
    "bot-trace": ["-std=c++20", "-O1", "-g", "-finstrument-functions-after-inlining"],
    "bot-debug": ["-std=c++20", "-O0", "-g"],
}


def bot_dir(ref: str) -> Path:
    return LAB / "bots" / ref.replace("/", "-")


def unpack(ref: str) -> Path:
    d = bot_dir(ref)
    src = d / "src"
    if not (src / "bot.toml").exists():
        rel = src.relative_to(ROOT)
        subprocess.run([str(ROOT / "tools" / "getbot.sh"), ref, str(rel)], cwd=ROOT, check=True,
                       stdout=subprocess.DEVNULL)
    if not list(src.glob("*.cpp")):
        raise SystemExit(f"{ref}: not a C++ bot (matchdebug needs v23 or later)")
    return src


def build(ref: str, flavour: str = "bot") -> Path:
    src = unpack(ref)
    d = bot_dir(ref)
    out = d / flavour
    if out.exists():
        return out
    flags = FLAVOURS[flavour]
    objdir = d / f"obj-{flavour}"
    objdir.mkdir(parents=True, exist_ok=True)
    sources = sorted(src.glob("*.cpp"))
    if flavour == "bot-trace":
        sources.append(HERE / "trace_rt.cpp")

    def compile_one(f: Path) -> Path:
        o = objdir / (f.stem + ".o")
        cmd = ["clang++", *flags, "-c", str(f), "-o", str(o)]
        if f.name == "trace_rt.cpp":                                    # the tracer itself is not instrumented
            cmd = ["clang++", "-std=c++20", "-O2", "-c", str(f), "-o", str(o)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            raise SystemExit(f"compile failed: {' '.join(cmd)}\n{r.stderr}")
        return o

    with ThreadPoolExecutor(max_workers=os.cpu_count() or 4) as ex:
        objs = list(ex.map(compile_one, sources))
    r = subprocess.run(["clang++", *flags, *map(str, objs), "-o", str(out)], capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(f"link failed:\n{r.stderr}")
    return out


def symbols(binary: Path) -> tuple[dict[int, str], int]:
    """(offset from the image header -> demangled function name, main's offset), from ``nm -n -C``."""
    r = subprocess.run(["nm", "-n", "-C", str(binary)], capture_output=True, text=True, check=True)
    rows = []
    base = None
    for line in r.stdout.splitlines():
        parts = line.split(" ", 2)
        if len(parts) < 3 or not parts[0].strip():
            continue
        addr, kind, name = int(parts[0], 16), parts[1], parts[2]
        if name == "__mh_execute_header":
            base = addr
        if kind in ("T", "t"):
            rows.append((addr, name))
    base = base or 0x100000000
    names = {a - base: n for a, n in rows}
    main = next((a for a, n in names.items() if n in ("main", "_main")), -1)
    return names, main
