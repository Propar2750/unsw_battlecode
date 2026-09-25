"""Omniscient post-match statistics from official decoded replay events.

Full bodies are used only for this offline audit, never supplied to a bot.
"""
import argparse
import json
from collections import Counter
from pathlib import Path


def summarize(replay):
    teams,bodies={},{}
    for line in replay['map'].splitlines():
        if line.startswith('DRAGON '):
            v=list(map(int,line.split()[1:]));did=len(teams)
            teams[did]='AB'[v[0]]
            bodies[did]=list(zip(v[2::2],v[3::2]))
    counts={t:Counter() for t in 'AB'}
    losses={t:[] for t in 'AB'}
    kills={t:[] for t in 'AB'}
    rnd,active=0,None
    width,height=map(int,replay['map'].splitlines()[0].split()[1:])
    for e in replay['events']:
        kind=e['type']
        if kind=='roundStart': rnd=e['round']
        elif kind=='turnStart': active=e['id']
        elif kind=='dragonAction':
            did=e['id'];team=teams[did];a=e['action'];n=len(bodies[did])
            counts[team]['turns']+=1
            if a['kind']=='split': counts[team]['splits']+=1
            elif a['kind']=='move': counts[team]['sprints']+=len(a['steps'])>1
            counts[team]['peak_length']=max(counts[team]['peak_length'],n)
        elif kind=='dragonSplit':
            teams[e['childId']]=e['team']
            for did,key in ((e['parentId'],'parentBody'),(e['childId'],'childBody')):
                bodies[did]=[(p['x'],p['y']) for p in e[key]]
        elif kind=='dragonUpdate':
            did=e['id'];body=bodies[did]
            head=(e['head']['x'],e['head']['y']);tail=(e['tail']['x'],e['tail']['y'])
            if head!=body[0]:
                dx,dy=abs(head[0]-body[0][0]),abs(head[1]-body[0][1])
                counts[teams[did]]['portal_transits']+=min(dx,width-dx)+min(dy,height-dy)>1
                body.insert(0,head)
            while body[-1]!=tail: body.pop()
        elif kind=='tileChange' and not e['hasPearl'] and active is not None:
            counts[teams[active]]['pearls_eaten']+=1
        elif kind=='dragonDeath':
            did=e['id'];team=teams[did];n=len(bodies[did])
            counts[team]['deaths_'+e['reason']]+=1
            losses[team].append(dict(round=rnd,id=did,length=n,reason=e['reason']))
            if active is not None and teams[active]!=team and e['reason']=='H':
                kills[teams[active]].append(dict(round=rnd,attacker=active,victim=did,length=n))
            del bodies[did]
    for team in 'AB':
        actual=[len(b) for did,b in bodies.items() if teams[did]==team]
        expected=replay['result']['team'+team]
        assert sum(actual)==expected['totalLength'],(team,sum(actual),expected)
        assert max(actual,default=0)==expected['longestDragon']
    return dict(result=replay['result'],counts={t:dict(c) for t,c in counts.items()},
                largest_losses={t:sorted(v,key=lambda x:x['length'],reverse=True)[:10] for t,v in losses.items()},
                initiated_enemy_head_kills=kills)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('events',type=Path);p.add_argument('--output',type=Path,required=True)
    args=p.parse_args();report=summarize(json.loads(args.events.read_text()))
    args.output.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report['counts']))
