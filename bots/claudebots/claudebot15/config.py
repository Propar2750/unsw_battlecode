"""Bot-wide switches.

DEBUG is true iff a debug.flag file exists in the running module's directory
or one of its next 3 ancestors. `unswbc run` executes the bot from a build
directory one level under the source dir (`bots/claudebots/claudebot15/.unswbc-build/`, built
from bot.toml's `include`, the bot's .py modules by name), so the flag placed in
`bots/claudebots/claudebot15/` (next to this source file) is found from the build dir one
level down. bot.toml packages those .py files only (no tests), so the flag itself never reaches the judge, and
no ancestor there has it, so DEBUG is False there by construction.
Locally: `touch bots/claudebots/claudebot15/debug.flag`. Every LOG line costs ~2.5M points on
the judge, so all logging sits behind DEBUG. The lookup costs at most four
path checks once, at import.
"""
import os


def _debug_enabled(start_dir: str) -> bool:
    d = start_dir
    for _ in range(4):                      # start_dir plus up to 3 parents
        if os.path.exists(os.path.join(d, "debug.flag")):
            return True
        parent = os.path.dirname(d)
        if parent == d:                     # reached the filesystem root
            break
        d = parent
    return False


DEBUG: bool = _debug_enabled(os.path.dirname(os.path.abspath(__file__)))
