import fnmatch
import os
import tomllib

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


def _packaged(bot_dir):
    """Files bot.toml ships, matched the way unswbc does (project.py _matches): each
    include pattern against the path relative to the bot dir, and against the name."""
    with open(os.path.join(bot_dir, "bot.toml"), "rb") as f:
        includes = tomllib.load(f)["project"]["include"]
    out = set()
    for root, dirs, files in os.walk(bot_dir):
        dirs[:] = [d for d in dirs if d not in (".unswbc-build", "__pycache__")]   # build output, not sources
        for name in files:
            rel = os.path.relpath(os.path.join(root, name), bot_dir).replace(os.sep, "/")
            if any(fnmatch.fnmatchcase(rel, p) or fnmatch.fnmatchcase(name, p) for p in includes):
                out.add(rel)
    return out


def test_marker_is_not_packaged():
    """bot.toml ships the bot's own modules only: every top-level .py, no tests, no debug.flag."""
    bot_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    shipped = _packaged(bot_dir)
    modules = {f for f in os.listdir(bot_dir) if f.endswith(".py")}
    assert shipped == modules
    assert not any(f.startswith("tests/") for f in shipped)
    assert "debug.flag" not in shipped
