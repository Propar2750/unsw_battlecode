#!/usr/bin/env bash
# Builds the C++ port's tests (sanitizers on) into lab/cppport/bin/tests. Usage: build.sh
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
# The bot is bots/ourbot/*.cpp minus main.cpp (the tests have their own main); the tests are
# bots/ourbot/tests/*.cp (.cp, not .cpp/.cc, so neither unswbc's include nor --sandbox builds them
# into the bot). g++ reads .cp as C++ by its extension, so no -x is needed.
srcs=$(ls bots/ourbot/*.cpp | grep -v '/main.cpp$' || true)
g++ -std=c++20 -O1 -g -Wall -Wextra -Werror -fsanitize=address,undefined -fno-sanitize-recover=undefined \
    -Ibots/ourbot -Ibots/ourbot/tests $srcs bots/ourbot/tests/*.cp -o lab/cppport/bin/tests -lz
