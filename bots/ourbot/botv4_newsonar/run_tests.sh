#!/usr/bin/env bash
# Override BOT_PYTHON to select a different pytest environment.
set -euo pipefail
cd "$(dirname "$0")/../../.."
python="${BOT_PYTHON:-../.venv/bin/python}"
exec env -u PYTHONPATH PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 "$python" -m pytest bots/ourbot/botv4_newsonar/tests -q "$@"
