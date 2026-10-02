#!/usr/bin/env bash
# Runs the botv6 test suite with a clean environment (the machine's ROS install
# pollutes PYTHONPATH). Usage: bots/ourbot/botv6/run_tests.sh [pytest args]
cd "$(dirname "$0")/../../.."
env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 .venv/bin/python -m pytest bots/ourbot/botv6/tests -q "$@"
