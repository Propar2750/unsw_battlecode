import os

import pytest

import config


def test_debug_follows_marker_file(tmp_path):
    assert config._debug_enabled(str(tmp_path)) is False
    (tmp_path / "debug.flag").write_text("")
    assert config._debug_enabled(str(tmp_path)) is True


def test_debug_found_from_a_build_dir_up_to_three_parents(tmp_path):
    build_dir = tmp_path / "sub" / "build"
    build_dir.mkdir(parents=True)
    assert config._debug_enabled(str(build_dir)) is False
    (tmp_path / "debug.flag").write_text("")
    assert config._debug_enabled(str(build_dir)) is True


def test_debug_not_found_beyond_three_parents(tmp_path):
    deep_dir = tmp_path / "a" / "b" / "c" / "d" / "e"
    deep_dir.mkdir(parents=True)
    (tmp_path / "debug.flag").write_text("")
    assert config._debug_enabled(str(deep_dir)) is False


def test_debug_is_a_bool():
    assert config.DEBUG in (True, False)


_BOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


@pytest.mark.skipif(not os.path.exists(os.path.join(_BOT_DIR, "bot.toml")),
                    reason="botv8 has no bot.toml yet (removed in the from-scratch restart)")
def test_marker_is_not_packaged():
    """bot.toml includes *.py only, so debug.flag can never reach the judge."""
    bot_dir = _BOT_DIR
    with open(os.path.join(bot_dir, "bot.toml")) as f:
        toml = f.read()
    assert 'include = [ "*.py" ]' in toml
