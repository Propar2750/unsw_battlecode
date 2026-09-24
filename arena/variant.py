"""Make a config variant of a bot for sweeps: a copy of SRC at DST whose cb/config.py
ends with `Config.<key> = <value>` for every override.

    .venv/bin/python arena/variant.py lab/hunt lab/v_len6 trade_max_length=6 trade_min_gain=0

Values are Python literals (6, 0.5, True, "x"). Unknown keys are an error. DST is
replaced if it exists. The copy leaves out `.unswbc-build/` and `__pycache__/`.
Variants are scratch: put them under lab/ (git-ignored).
"""
from __future__ import annotations

import ast
import shutil
import sys
from pathlib import Path


def make_variant(src: Path, dst: Path, overrides: dict[str, object]) -> None:
    text = (src / "cb" / "config.py").read_text()
    for key in overrides:
        if f"    {key}:" not in text:
            raise SystemExit(f"{src}/cb/config.py has no field {key!r}")
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns(".unswbc-build", "__pycache__"))
    lines = [f"Config.{k} = {v!r}" for k, v in overrides.items()]
    with open(dst / "cb" / "config.py", "a") as fh:
        fh.write("\n\n# variant overrides (arena/variant.py)\n" + "\n".join(lines) + "\n")


def main(argv: list[str]) -> int:
    if len(argv) < 2:
        print(__doc__)
        return 2
    overrides = {}
    for item in argv[2:]:
        key, _, raw = item.partition("=")
        overrides[key] = ast.literal_eval(raw)
    make_variant(Path(argv[0]), Path(argv[1]), overrides)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
