#!/usr/bin/env bash
# Runs the claudebot test suite with a clean environment (the machine's ROS install
# pollutes PYTHONPATH). Usage: ./run_tests.sh [pytest args]   e.g. CB_BOT=claudebot2 ./run_tests.sh -k world
cd "$(dirname "$0")"
set -euo pipefail
if [[ -x .venv/bin/python ]]; then
  test_python=.venv/bin/python
else
  test_python=../.venv/bin/python
fi
env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 "$test_python" -m pytest tests -q "$@"
