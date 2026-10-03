#!/usr/bin/env bash
# Runs the claudebot test suite with a clean environment (the machine's ROS install
# pollutes PYTHONPATH). Usage: bots/claudebots/run_tests.sh [pytest args]
#   e.g. CB_BOT=claudebot13 bots/claudebots/run_tests.sh -k world
cd "$(dirname "$0")/../.."
env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest bots/claudebots/tests -q "$@"
