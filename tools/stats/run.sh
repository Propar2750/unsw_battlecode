#!/usr/bin/env bash
# Start the stats site server with the repo's venv python and PYTHONPATH unset.
# Extra args pass through, e.g. tools/stats/run.sh --port 8788 --no-sync
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
cd "$root"
exec env -u PYTHONPATH "$root/.venv/bin/python" -m tools.stats.server "$@"
