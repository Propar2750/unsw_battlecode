#!/usr/bin/env bash
# Runs the arena tests and the working bot's (bots/ourbot) tests with a clean environment
# (the machine's ROS install pollutes PYTHONPATH). Usage: ./run_tests.sh [pytest args]
# Claudebot tests: bots/claudebots/run_tests.sh. Older versions are git tags: tools/getbot.sh <tag>.
cd "$(dirname "$0")"
set -euo pipefail
env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest arena/tests -q "$@"
bots/ourbot/run_tests.sh "$@"
