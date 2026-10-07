"""Battlecode API access: a thin wrapper over .claude/skills/ladder-pull/pull.py `fetch` (rate limit, retries).

pull.py reads BC_API_KEY at import time (env, else <repo root>/.env) and calls sys.exit when it is missing,
so it is imported lazily here and that exit is turned into KeyMissing. The key is never logged.
"""
import importlib.util
import json
import os
import threading

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PULL = os.path.join(ROOT, ".claude", "skills", "ladder-pull", "pull.py")

API_TIMEOUT = 45
_lock = threading.Lock()
_pull = None


class KeyMissing(RuntimeError):
    """BC_API_KEY is neither in the environment nor in <repo root>/.env."""


def _load_pull():
    """The imported pull.py module (cached after the first successful import).

    Edge cases: a missing key (pull.py's sys.exit, or no .env file at all) raises KeyMissing and is not
    cached, so a later call retries (e.g. after .env is created); a missing pull.py raises RuntimeError."""
    global _pull
    with _lock:
        if _pull is not None:
            return _pull
        if not os.path.exists(PULL):
            raise RuntimeError(f"{PULL} not found")
        spec = importlib.util.spec_from_file_location("ladder_pull", PULL)
        mod = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(mod)
        except (SystemExit, FileNotFoundError):
            raise KeyMissing(f"BC_API_KEY not set (env or {os.path.join(ROOT, '.env')})") from None
        # The API sometimes takes 20-25 s on /submissions and /battles; pull.py's 8 s would time out every try.
        mod.API_TIMEOUT = API_TIMEOUT
        _pull = mod
        return mod


def get_json(path):
    """GET <API><path> (e.g. '/submissions') and parse the JSON body.

    Edge cases: KeyMissing when there is no key; RuntimeError('<url>: <last error>') after pull.py's retries
    (429 cool-down shared by all threads, 4xx other than 429 not retried); ValueError on a non-JSON body."""
    mod = _load_pull()
    return json.loads(mod.fetch(mod.API + path))
