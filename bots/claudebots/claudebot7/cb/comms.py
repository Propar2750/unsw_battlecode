"""Sonar encoding and decoding. Version 1 sends nothing and ignores what it hears."""


def outgoing(snap, world) -> int | None:
    """The uint32 to send along our facing after this turn's action, or None."""
    return None


def incoming(messages: list[int], world) -> None:
    """Applies received messages to the world map. No-op in version 1."""
    return None
