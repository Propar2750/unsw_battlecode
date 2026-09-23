#!/usr/bin/env bash
# Runs the claudebot test suite with a clean environment (the machine's ROS install
# pollutes PYTHONPATH). Usage: ./run_tests.sh [pytest args]   e.g. CB_BOT=claudebot2 ./run_tests.sh -k world
cd "$(dirname "$0")"
env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest tests -q "$@"
