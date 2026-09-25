"""Exercise the actual engine against two independent in-memory GPTBot instances.

Unlike CLI smoke tests, validates every safe-now prediction against the next real
observation and asserts no action certified safe causes its own collision death.
Offline instrumentation never shares state between the two Bot objects.
"""
import json
import argparse
from collections import Counter
from pathlib import Path
from engine_support import ROOT, parse
from policy import Bot
from unswbc.engine import EngineModule


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--maps",nargs="*")
    parser.add_argument("--attacks",action="store_true")
    parser.add_argument("--output",type=Path,default=ROOT/"results"/"invariants.json")
    args = parser.parse_args()
    if args.attacks:
        import policy
        policy.ATTACKS_ENABLED = True
    engine = EngineModule()
    reports = []
    for path in sorted((ROOT.parents[1] / "maps").glob("*.map")):
        if args.maps and path.stem not in args.maps:
            continue
        initial, bots, last_actions, lengths, teams = {}, {}, {}, {}, {}
        active = None
        turns, predictions, splits, gambles = 0, 0, 0, 0
        deaths = Counter()
        notices = []
        def spawn(did, block):
            initial[did], bots[did] = block, Bot()
            teams[did] = dict(line.split(maxsplit=1) for line in block.decode().splitlines())["TEAM"]
        def reply(did, block):
            nonlocal active, turns, predictions, splits, gambles
            active, turns = did, turns + 1
            snapshot = parse(initial[did], block)
            bot = bots[did]
            if bot.predicted:
                assert bot.predicted[0] == snapshot.head, (path.name, did, snapshot.round, "head")
                assert len(bot.predicted) == snapshot.length, (path.name, did, snapshot.round, "length")
                for cell in bot.predicted:
                    if cell >= 0 and cell in snapshot.tiles:
                        assert snapshot.parts.get(cell, (None,))[0] == did, (path.name, did, snapshot.round, "body", cell)
                predictions += 1
            action, sonar = bot.decide(snapshot)
            last_actions[did] = (action, bot.predicted, snapshot.round, bot.last_reason)
            lengths[did] = len(bot.predicted) if bot.predicted else snapshot.length
            splits += bool(action.child)
            gambles += action.intent == "unknown"
            command = action.wire() + "\n"
            if sonar is not None:
                command += f"SONAR {sonar}\n"
            return (command + "ENDTURN\n").encode()
        def died(did, rnd, reason):
            deaths[reason] += 1
            if did == active:
                action, predicted, when, note = last_actions[did]
                assert predicted is None, (path.name, did, rnd, reason, action.wire(), note)
            lengths.pop(did, None)
        result = engine.run(path.read_bytes(), reply, died, spawn, notices.append)
        maxima = {team: max((length for did,length in lengths.items() if teams[did] == team), default=0)
                  for team in ("A", "B")}
        record = dict(map=path.name, turns=turns, checked_predictions=predictions, splits=splits,
                      gambles=gambles, deaths=dict(deaths), winner=result.winner,
                      rounds=result.rounds+1, longest=maxima, total={"A": result.a_length, "B": result.b_length},
                      notices=notices)
        reports.append(record)
        print(json.dumps(record), flush=True)
    out = args.output
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(reports, indent=2) + "\n")


if __name__ == "__main__":
    main()
