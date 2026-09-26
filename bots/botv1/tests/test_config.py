import os

import config


def test_debug_follows_marker_file(tmp_path):
    assert config._debug_enabled(str(tmp_path)) is False
    (tmp_path / "debug.flag").write_text("")
    assert config._debug_enabled(str(tmp_path)) is True


def test_debug_is_a_bool():
    assert config.DEBUG in (True, False)


def test_marker_is_not_packaged():
    """bot.toml includes *.py only, so debug.flag can never reach the judge."""
    bot_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(bot_dir, "bot.toml")) as f:
        toml = f.read()
    assert 'include = [ "*.py" ]' in toml
