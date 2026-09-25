"""Recreate a historical trajectory and meter one dragon's real inputs.

Replays recorded commands through the real engine, then runs the current bot on
that dragon's saved observations. Its decisions may differ: the next observation
is still the historical one, so normal reconciliation must handle deviations.
Useful for focused CPU regressions; not a new match result.
"""
import argparse
import json
import re
import shutil
import tempfile
from pathlib import Path
from unswbc.engine import EngineModule
from unswbc.project import Project
from unswbc.sandbox import SandboxPool, SandboxBot

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--log",type=Path,required=True)
    parser.add_argument("--map",type=Path,required=True)
    parser.add_argument("--dragon",type=int,required=True)
    parser.add_argument("--through",type=int,required=True)
    parser.add_argument("--profile",action="store_true")
    parser.add_argument("--bot",type=Path,default=ROOT)
    parser.add_argument("--indicators",action="store_true")
    parser.add_argument("--capture",type=Path,
                        help="save the selected historical protocol inputs for regression tests")
    parser.add_argument("--output",type=Path,default=ROOT/"results"/"replay-meter.json")
    parser.add_argument("--follow-history-until",type=int,help="force recorded GPTBot actions before metering a later fresh decision")
    args = parser.parse_args()
    commands,active = {},None
    for line in args.log.read_text().splitlines():
        match = re.match(r"round (\d+): bot (\d+) \(team [AB]\) stdout:",line)
        if match:
            active = (int(match[1]),int(match[2]))
            commands[active] = []
        elif line.startswith(("round ","running round","team ")):
            active = None
        elif active is not None and line.startswith(("MOVE ","SPLIT ","SONAR ")):
            commands[active].append(line)
    initial,turns = {},[]
    def spawn(did,block):
        initial[did] = block
    def reply(did,block):
        rnd = int(block.splitlines()[0].split()[1])
        if did == args.dragon and rnd <= args.through:
            turns.append((rnd,block))
        return ("\n".join(commands.get((rnd,did),()))+"\n").encode()
    EngineModule().run(args.map.read_bytes(),reply,bot_spawn=spawn,on_notice=lambda _:None)
    assert turns, "Selected dragon was not found in the replayed trajectory"
    if args.capture:
        args.capture.parent.mkdir(parents=True,exist_ok=True)
        args.capture.write_text(json.dumps(dict(initial=initial[args.dragon].decode(),
                               turns=[block.decode() for _,block in turns]),indent=2)+"\n")
    temporary = tempfile.TemporaryDirectory(prefix="gptbot-meter-")
    stage = Path(temporary.name)
    project = Project.from_dir(args.bot)
    project.collect_sources()
    for name in ["bot.toml",*project.sources]:
        (stage/name).parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(args.bot/name,stage/name)
    if args.indicators:
        if (stage/"cb"/"config.py").exists():
            with (stage/"cb"/"config.py").open("a") as config:
                config.write("\nConfig.indicator = True\nConfig.debug_log = True\n")
        else:
            with (stage/"config.py").open("a") as config:
                config.write("\nDEBUG = True\n")
    if args.profile:
        path = stage/"main.py"
        code = path.read_text()
        marker = "        error = None\n"
        injected = '''        profile = []
        if snapshot.round == PROFILE_ROUND:
            import policy
            def instrument(owner, name):
                original = getattr(owner,name)
                def wrapped(*args,**kwargs):
                    before = time.perf_counter()
                    answer = original(*args,**kwargs)
                    profile.append((name,int((time.perf_counter()-before)*1e9)))
                    return answer
                setattr(owner,name,wrapped)
            for name in ("reconcile","ordinary","local_goal_field","immediate_attacks",
                         "Threats","releases","basic_score","continuation","space",
                         "proposals","goal_field","score_routes","evaluate_pockets",
                         "sprints","split_attacks","approach_scores","preflight"):
                instrument(policy,name)
            instrument(policy.Map,"update")
            instrument(policy.Map,"update_symmetry")
        error = None
'''.replace("PROFILE_ROUND",str(args.through))
        code = code.replace(marker,injected)
        code = code.replace('        lines.append("ENDTURN")',
                            '        if profile:\n            lines.append("LOG PROFILE " + repr(profile))\n        lines.append("ENDTURN")')
        path.write_text(code)
    if args.follow_history_until is not None:
        assert args.bot.resolve()==ROOT.resolve(), 'history adapter is GPTBot-specific'
        history={rnd:next((line for line in reversed(commands.get((rnd,args.dragon),[]))
                          if line.startswith(('MOVE ','SPLIT '))),None)
                 for rnd,_ in turns if rnd<=args.follow_history_until}
        assert all(history.values()), 'missing historical action'
        path=stage/'main.py';code=path.read_text()
        replacement='''            if snapshot.round <= HISTORY_UNTIL:
                from mapping import Map
                from body import reconcile
                from model import Action
                from search import Candidate
                from physics import preflight
                if bot.world is None:
                    bot.world=Map(snapshot.w,snapshot.h)
                bot.world.update(snapshot)
                prediction=bot.predicted
                if bot.pending_unknown is not None:
                    _,old=bot.pending_unknown
                    prediction=((snapshot.head,)+old)[:snapshot.length]
                    bot.pending_unknown=None
                body=reconcile(snapshot,bot.world,prediction)
                bot.current_body=body
                if snapshot.length>=12 and snapshot.round>50:bot.grower=True
                if snapshot.length<8:bot.grower=False
                verb,arg=HISTORICAL_ACTIONS[snapshot.round].split()
                action=(Action(child=int(arg)) if verb=='SPLIT' else
                        Action(tuple('NESW'.index(d) for d in arg)))
                checked=preflight(bot.world,snapshot,body,action)
                if checked.status=='unknown':action.intent='unknown'
                if checked.status=='trade':action.intent='trade'
                action,sonar=bot.commit(snapshot,body,Candidate(action,checked),'historical action')
            else:
                action, sonar = bot.decide(snapshot, started)'''.replace('HISTORY_UNTIL',str(args.follow_history_until))
        assert '            action, sonar = bot.decide(snapshot, started)' in code
        code=code.replace('            action, sonar = bot.decide(snapshot, started)',replacement)
        code='HISTORICAL_ACTIONS = '+repr(history)+'\n'+code
        path.write_text(code)
    built = Project.from_dir(stage).compile()
    pool = SandboxPool([],cwd=str(built),team="a")
    rows = []
    try:
        bot = SandboxBot(pool,initial[args.dragon],str(args.dragon))
        for rnd,block in turns:
            answer = bot.ask(block)
            row = dict(round=rnd,points=bot.live[0],memory=bot.live[1],error=bot.error,
                       reply=answer.decode().strip(),historical=commands.get((rnd,args.dragon),[]),
                       length=int(block.splitlines()[2].split()[1]),
                       units=int(block.splitlines()[3].split()[1]))
            rows.append(row)
            print(json.dumps(row),flush=True)
            assert answer and not bot.error and "GPTBOT_ERROR" not in row["reply"],row
            assert row["points"] < 100_000_000,row
        bot.stop()
    finally:
        pool.close()
        temporary.cleanup()
    args.output.write_text(json.dumps(rows,indent=2)+"\n")


if __name__ == "__main__":
    main()
