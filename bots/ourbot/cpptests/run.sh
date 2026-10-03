#!/usr/bin/env bash
# Runs the C++ port's tests; optional arg = substring filter on test names.
set -euo pipefail
root=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
cd "$root"                                  # tests read lab/cppport/... relative to the repo root
exec "$root/lab/cppport/bin/tests" "$@"
