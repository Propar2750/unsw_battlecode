"""Arena-only audit of hidden restarts and wire delivery; never packaged with the bot."""
import json
import sys
from collections import defaultdict
from unswbc import cli, turn

stats=defaultdict(lambda:dict(restarts=0,assignments_sent=0,assignments_received=0,pair_packets_received=0,duplicate_directions=0,longest=0,turns=0,max_memory=0))
original_fresh=turn.TurnBot._fresh
original_ask=turn.TurnBot.ask


def team(bot):
    return next((line.split()[1] for line in bot._init.decode().splitlines() if line.startswith('TEAM ')),'?')


def fresh(bot):
    if getattr(bot,'_audit_started',False):
        stats[team(bot)]['restarts']+=1
    bot._audit_started=True
    return original_fresh(bot)


def ask(bot,block):
    record=stats[team(bot)]
    lines=block.decode().splitlines()
    record['turns']+=1
    record['longest']=max(record['longest'],next((int(line.split()[1]) for line in lines if line.startswith('LENGTH ')),0))
    start=next((i for i,line in enumerate(lines) if line.startswith('NUM_MSGS ')),None)
    if start is not None:
        n=int(lines[start].split()[1])
        for value in set(lines[start+1:start+1+n]):
            word=int(value)
            if word>>60==10:
                kind=(word>>56)&15
                if kind==2:record['assignments_received']+=1
                if kind==8:record['pair_packets_received']+=1
    out=original_ask(bot,block)
    record["max_memory"]=max(record["max_memory"],getattr(bot,"live",(0,0))[1])
    directions=[]
    for line in out.decode().splitlines():
        if line.startswith('SONAR '):
            _,direction,value=line.split()
            directions.append(direction)
            if int(value)>>60==10 and (int(value)>>56)&15==2:record['assignments_sent']+=1
    record['duplicate_directions']+=len(directions)-len(set(directions))
    return out


turn.TurnBot._fresh=fresh
turn.TurnBot.ask=ask
try:
    code=cli.main(sys.argv[1:])
finally:
    print('SONAR_AUDIT '+json.dumps(dict(stats),sort_keys=True))
raise SystemExit(code)
