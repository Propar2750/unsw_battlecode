"""Replay recorded commands and audit our collision decisions from fresh inputs.

This does not ask either policy to choose new actions. The real engine supplies
each historical snapshot; our state model labels the command and alternatives.
"""
import argparse
import json
import re
import time
from collections import Counter
from pathlib import Path
from engine_support import parse
from mapping import Map, PORTAL
from model import Budget
from combat import immediate_attacks
from tactics import Threats
from body import reconcile
from physics import move,split
from search import ordinary
from unswbc.engine import EngineModule


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--log',type=Path,required=True)
    parser.add_argument('--map',type=Path,required=True)
    parser.add_argument('--side',choices=('A','B'),required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--scan-attacks',action='store_true')
    args = parser.parse_args()
    commands,active = {},None
    for line in args.log.read_text().splitlines():
        match = re.match(r'round (\d+): bot (\d+) \(team [AB]\) stdout:',line)
        if match:
            active = int(match[1]),int(match[2])
            commands[active] = []
        elif line.startswith(('round ','running round','team ')):
            active = None
        elif active is not None and line.startswith(('MOVE ','SPLIT ','SONAR ')):
            commands[active].append(line)
    initial,worlds,predictions,history,last = {},{},{},{},{}
    deaths,counts = [],Counter()
    missed = []
    def spawn(did,block):
        initial[did] = block
    def reply(did,block):
        s = parse(initial[did],block)
        action = commands.get((s.round,did),[])
        if s.team == args.side:
            counts['turns'] += 1
            if did not in worlds:
                worlds[did] = Map(s.w,s.h)
            world = worlds[did]
            world.update(s)
            body = reconcile(s,world,predictions.get(did))
            safe,unknown,trades = ordinary(world,s,body)
            command = next((line for line in reversed(action) if line.startswith(('MOVE ','SPLIT '))),None)
            result = None
            if command:
                verb,arg = command.split()
                result = (split(s,body,int(arg)) if verb == 'SPLIT' else
                          move(world,s,body,tuple('NESW'.index(d) for d in arg),allow_trade=True))
            if command and verb=='MOVE':
                counts['sprint_commands'] += len(arg)>1
                counts['portal_commands'] += world.edge[s.head*4+'NESW'.index(arg[0])]==PORTAL
            enemy_bounds=Counter(p[0] for p in s.parts.values() if p[1]!=s.team)
            heads={p[0] for p in s.parts.values() if p[1]!=s.team and p[2]}
            larger={enemy_id for enemy_id in heads if enemy_bounds[enemy_id]>s.length}
            counts['visible_larger_head_turns'] += bool(larger)
            if (args.scan_attacks and larger and counts['attack_scans']<200
                    and -1 not in body and s.units>1 and result and result.status!='trade'):
                counts['attack_scans'] += 1
                budget=Budget(time.perf_counter(),1,1000)
                threats=Threats(world,s,budget)
                attacks=immediate_attacks(world,s,body,False,budget,eligible=larger)
                profitable=[a for a in attacks if threats.trade_value(s,a.attack_target)>19]
                if profitable:
                    counts['sampled_missed_profitable_routes'] += 1
                    if len(missed)<20:
                        a=profitable[0]
                        missed.append(dict(round=s.round,id=did,own_length=s.length,
                                           enemy_bound=enemy_bounds[a.attack_target],
                                           played=command,available=a.action.wire()))
            status = result.status if result else 'missing'
            counts[status] += 1
            predictions[did] = result.body if result and result.safe else None
            row = dict(round=s.round,id=did,length=s.length,units=s.units,head=s.head,
                       command=command,status=status,known_body=-1 not in body,
                       ordinary_escapes=[c.action.wire() for c in safe],
                       enemy_head_options=[c.action.wire() for c in trades])
            past = history.setdefault(did,[])
            past.append(row)
            del past[:-4]
            last[did] = row
        return ('\n'.join(action)+'\n').encode()
    def death(did,rnd,reason):
        if did in last and reason == 'S':
            assert last[did]['status'] != 'safe',last[did]
            deaths.append(dict(reason=reason,history=list(history[did])))
    outcome = EngineModule().run(args.map.read_bytes(),reply,death,spawn,lambda _:None)
    report = dict(map=args.map.name,side=args.side,winner=outcome.winner,
                  counts=dict(counts),self_deaths=deaths,missed_attack_samples=missed,
                  final_totals={"A":outcome.a_length,"B":outcome.b_length})
    args.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(dict(counts=dict(counts),self_deaths=len(deaths),
                         self_deaths_with_ordinary_escape=sum(bool(d['history'][-1]['ordinary_escapes']) for d in deaths))))


if __name__ == '__main__':
    main()
