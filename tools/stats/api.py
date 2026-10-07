"""Battlecode API access: a thin wrapper over .claude/skills/ladder-pull/pull.py `fetch` (rate limit, retries).

pull.py reads BC_API_KEY at import time (env, else <repo root>/.env) and calls sys.exit when it is missing,
so it is imported lazily here and that exit is turned into KeyMissing. The key is never logged.

game.battlecode.au resolves to two Cloudflare IPs and one of them (172.67.187.154) does not answer from the
campus network. Python's socket.create_connection waits the full timeout on each dead address before trying
the next one, so every request used to cost ~8 s (pull.py's timeout) before it even started. Loading pull.py
here installs fast_create_connection in its place (this process only): each address gets CONNECT_TIMEOUT s
to connect, then the socket gets the normal read timeout.
"""
import importlib.util
import json
import os
import socket
import threading

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PULL = os.path.join(ROOT, ".claude", "skills", "ladder-pull", "pull.py")

API_TIMEOUT = 45  # read timeout: /submissions and /battles can take 20-25 s to answer
CONNECT_TIMEOUT = 4  # per address; a reachable Cloudflare IP connects in ~0.2 s
_lock = threading.Lock()
_pull = None


def fast_create_connection(address, timeout=socket._GLOBAL_DEFAULT_TIMEOUT, source_address=None, **_):
    """socket.create_connection, but each resolved address gets at most CONNECT_TIMEOUT s to connect.

    Edge cases: the connected socket gets `timeout` back (None/default = blocking) for the reads; addresses are
    tried in getaddrinfo order; when every address fails the last OSError is raised; getaddrinfo errors
    (no DNS) propagate as they do from the stdlib; extra keyword arguments (all_errors) are ignored."""
    host, port = address
    blocking = timeout is None or timeout is socket._GLOBAL_DEFAULT_TIMEOUT
    err = OSError(f"no addresses for {host}")
    for family, kind, proto, _, addr in socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM):
        sock = socket.socket(family, kind, proto)
        try:
            sock.settimeout(CONNECT_TIMEOUT if blocking else min(timeout, CONNECT_TIMEOUT))
            if source_address:
                sock.bind(source_address)
            sock.connect(addr)
            sock.settimeout(None if blocking else timeout)
            return sock
        except OSError as e:
            err = e
            sock.close()
    raise err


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
        socket.create_connection = fast_create_connection
        _pull = mod
        return mod


def get_json(path):
    """GET <API><path> (e.g. '/submissions') and parse the JSON body.

    Edge cases: KeyMissing when there is no key; RuntimeError('<url>: <last error>') after pull.py's retries
    (429 cool-down shared by all threads, 4xx other than 429 not retried); ValueError on a non-JSON body."""
    mod = _load_pull()
    return json.loads(mod.fetch(mod.API + path))
