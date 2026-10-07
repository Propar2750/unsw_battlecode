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
