"""Bot-wide switches.

DEBUG is true iff bots/botv1/debug.flag exists. bot.toml packages *.py only,
so the flag never reaches the judge and DEBUG is False there by construction.
Locally: `touch bots/botv1/debug.flag`. Every LOG line costs ~2.5M points on
the judge, so all logging sits behind DEBUG. The lookup costs ~40k points once.
"""
import os


def _debug_enabled(bot_dir: str) -> bool:
    return os.path.exists(os.path.join(bot_dir, "debug.flag"))


DEBUG: bool = _debug_enabled(os.path.dirname(os.path.abspath(__file__)))
