"""`unswbc` with a length report: the harness runs matches through this wrapper.

Run it with the Python that has `unswbc` installed (the uv tool environment):

    ~/.local/share/uv/tools/unswbc/bin/python arena/unswbc_lengths.py run -v MAP A B --no-replay

It behaves exactly like `unswbc ...` and, after the match, prints one line per team:

    LENGTHS team=A longest=51 total=352 alive=15 peak=75

from the `LENGTH` line of the last round block each dragon received: `longest`,
`total` and `alive` count the dragons that took a turn in the last round played,
`peak` is the longest length any dragon of the team had at any round. The length is
the one at the start of the dragon's last turn (a pearl eaten on that turn is not in it).
"""
from __future__ import annotations

import sys

from unswbc import cli, turn

_last: dict[tuple[str, str], tuple[int, int]] = {}
_peak: dict[str, int] = {}
_orig_ask = turn.TurnBot.ask


def _team_of(bot) -> str:
    team = getattr(bot, "_lb_team", None)
    if team is None:
        team = "A"
        for line in (bot._init or b"").decode(errors="replace").splitlines():
            if line.startswith("TEAM"):
                team = line.split()[1]
                break
        bot._lb_team = team
    return team


def _ask(self, block: bytes) -> bytes:
    rnd = length = None
    for line in block.split(b"\n", 8)[:8]:
        if line.startswith(b"ROUND "):
            rnd = int(line[6:])
        elif line.startswith(b"LENGTH "):
            length = int(line[7:])
    if rnd is not None and length is not None:
        team = _team_of(self)
        _last[(team, self._name)] = (rnd, length)
        if length > _peak.get(team, 0):
            _peak[team] = length
    return _orig_ask(self, block)


def _report() -> None:
    if not _last:
        return
    final = max(r for r, _ in _last.values())
    for team in ("A", "B"):
        alive = [ln for (t, _), (r, ln) in _last.items() if t == team and r == final]
        print(f"LENGTHS team={team} longest={max(alive, default=0)} total={sum(alive)} "
              f"alive={len(alive)} peak={_peak.get(team, 0)}", flush=True)


def main(argv: list[str]) -> int:
    turn.TurnBot.ask = _ask
    try:
        return cli.main(argv)
    finally:
        _report()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
