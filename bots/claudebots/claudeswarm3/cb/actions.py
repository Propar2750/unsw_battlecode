"""Action value types and their protocol text. The only place protocol strings are built."""
from .geometry import DIR_LETTERS


class Action:
    __slots__ = ()

    def to_line(self) -> str:
        raise NotImplementedError


class Move(Action):
    """One or more steps this turn. n steps cost n - 1 segments (see movement.sprint_affordable)."""
    __slots__ = ("dirs",)

    def __init__(self, dirs):
        dirs = list(dirs)
        if not dirs:
            raise ValueError("Move needs at least one direction")
        for d in dirs:
            if d not in (0, 1, 2, 3):
                raise ValueError(f"bad direction {d}")
        self.dirs = dirs

    def to_line(self) -> str:
        return "MOVE " + "".join(DIR_LETTERS[d] for d in self.dirs)

    def __repr__(self) -> str:
        return f"Move({''.join(DIR_LETTERS[d] for d in self.dirs)})"


class Split(Action):
    __slots__ = ("count",)

    def __init__(self, count: int):
        if count < 2:
            raise ValueError("a child needs at least 2 segments")
        self.count = count

    def to_line(self) -> str:
        return f"SPLIT {self.count}"

    def __repr__(self) -> str:
        return f"Split({self.count})"
