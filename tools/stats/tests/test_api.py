"""api.py turns pull.py's import-time exit into KeyMissing and is retried after a failure."""
import pytest

from tools.stats import api


@pytest.mark.parametrize("body", ["import sys\nsys.exit('BC_API_KEY not set and not in .env')\n",
                                  "open('/nonexistent/.env')\n"])
def test_key_missing(tmp_path, monkeypatch, body):
    fake = tmp_path / "pull.py"
    fake.write_text(body)
    monkeypatch.setattr(api, "PULL", str(fake))
    monkeypatch.setattr(api, "_pull", None)
    with pytest.raises(api.KeyMissing):
        api.get_json("/submissions")
    assert api._pull is None  # not cached: the next sync tries again


def test_fetch_used(tmp_path, monkeypatch):
    fake = tmp_path / "pull.py"
    fake.write_text("API = 'X'\ndef fetch(url):\n    return b'{\"url\": \"' + url.encode() + b'\"}'\n")
    monkeypatch.setattr(api, "PULL", str(fake))
    monkeypatch.setattr(api, "_pull", None)
    assert api.get_json("/leaderboard") == {"url": "X/leaderboard"}


def test_fast_connect_skips_dead_address(monkeypatch):
    """A dead first address costs CONNECT_TIMEOUT, not the whole timeout; the live one is used."""
    import socket
    import time
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen()
    port = srv.getsockname()[1]
    real = socket.getaddrinfo
    dead = real("10.255.255.1", port, 0, socket.SOCK_STREAM)  # unroutable: connect hangs
    live = real("127.0.0.1", port, 0, socket.SOCK_STREAM)
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: dead + live)
    monkeypatch.setattr(api, "CONNECT_TIMEOUT", 0.5)
    t = time.monotonic()
    sock = api.fast_create_connection(("example.test", port), timeout=30)
    try:
        assert time.monotonic() - t < 3
        assert sock.getpeername()[1] == port
        assert sock.gettimeout() == 30  # read timeout restored
    finally:
        sock.close()
        srv.close()


def test_fast_connect_all_dead_raises(monkeypatch):
    import socket
    dead = socket.getaddrinfo("10.255.255.1", 9, 0, socket.SOCK_STREAM)
    monkeypatch.setattr(socket, "getaddrinfo", lambda *a, **k: dead)
    monkeypatch.setattr(api, "CONNECT_TIMEOUT", 0.2)
    with pytest.raises(OSError):
        api.fast_create_connection(("example.test", 9), timeout=30)
