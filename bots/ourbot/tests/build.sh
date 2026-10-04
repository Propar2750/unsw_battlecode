#!/usr/bin/env bash
# Builds the C++ port's tests (sanitizers on) into lab/cppport/bin/tests. Usage: [JOBS=n] build.sh
# Generates lab/cppport/setorder.txt if missing (python: $PYTHON, else .venv, else python3).
# zlib (-lz) reads the golden-case blobs (cases.cp).
set -euo pipefail
root=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
cd "$root"
mkdir -p lab/cppport/bin
# The CPython set-order oracle is too big to commit (2.6M lines, 65 MB); generate it when missing.
if [ ! -s lab/cppport/setorder.txt ]; then
    py=${PYTHON:-}
    if [ -z "$py" ]; then
        # worktrees have no .venv of their own: use the main checkout's
        main=$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")
        for c in "$root/.venv/bin/python" "$main/.venv/bin/python" python3; do
            if command -v "$c" >/dev/null 2>&1; then py=$c; break; fi
        done
    fi
    env -u PYTHONPATH "$py" tools/cppport/gen_setorder.py
fi
# Incremental: tests/Makefile compiles one object per source into lab/cppport/obj and relinks, so
# an edit rebuilds only the files it touches. JOBS caps parallel compiles (each sanitizer compile
# takes ~1 GB; this box has 30 GB and crashes when full), default 8.
make -s -j"${JOBS:-8}" -f bots/ourbot/tests/Makefile
