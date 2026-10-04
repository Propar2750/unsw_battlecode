#!/usr/bin/env bash
# Builds and runs the working bot's C++ test suite (bots/ourbot/tests: hand tests plus the frozen
# v22 golden-case runner). Usage: bots/ourbot/run_tests.sh [test-name substring filter]
set -euo pipefail
cd "$(dirname "$0")/../.."
bots/ourbot/tests/build.sh
bots/ourbot/tests/run.sh "$@"
