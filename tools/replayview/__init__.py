"""replayview: read ``.replay`` files and render them as plain text for agents.

``decode.decode(bytes) -> model.Match`` is the entry point; see ``FORMAT.md`` for the file format.
"""

from .decode import ReplayError, decode, to_json

__all__ = ["ReplayError", "decode", "to_json"]
