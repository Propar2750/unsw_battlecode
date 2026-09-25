"""Host-side CLI instrumentation; does not consume either bot's judge budget.

Totals/survivor counts come from the engine. Individual lengths are observations
at the START of the survivor's last turn, explicitly not exact final lengths.
"""
import json
import sys
from unswbc import cli
from unswbc.engine import EngineModule, DEBUG_ALL

original_run = EngineModule.run


def measured_run(self, map_bytes, bot_reply, on_death=None, bot_spawn=None,
                 on_notice=None, debug=DEBUG_ALL):
    teams, lengths, peaks, splits = {}, {}, {"A":0,"B":0}, {"A":0,"B":0}
    sprints = {"A":0,"B":0}
    parent_attack_setups = {"A":0,"B":0}
    coverage = {"A":set(),"B":set()}
    coverage_rounds = {"A":{},"B":{}}
    opening_splits, populations = {"A":0,"B":0}, {"A":{},"B":{}}
    def spawn(did, block):
        info = dict(line.split(maxsplit=1) for line in block.decode().splitlines())
        teams[did] = info["TEAM"]
        if bot_spawn:
            bot_spawn(did,block)
    def reply(did, block):
        head = dict(line.split(maxsplit=1) for line in block.decode().splitlines()[:4])
        lines = block.decode().splitlines()
        offset = 5 + int(lines[4].split()[1])
        coverage[teams[did]].update(tuple(map(int,line.split()[:2])) for line in lines[offset:offset+49])
        length = int(head["LENGTH"])
        rnd = int(head["ROUND"])
        if rnd in (0,10,25,50,100,250,499):
            coverage_rounds[teams[did]][rnd] = len(coverage[teams[did]])
            bucket = populations[teams[did]]
            bucket[rnd] = max(bucket.get(rnd,0),int(head["UNIT_COUNT"]))
        lengths[did] = length
        peaks[teams[did]] = max(peaks[teams[did]],length)
        action = bot_reply(did,block)
        split = any(line.startswith(b"SPLIT ") for line in action.splitlines())
        for line in action.splitlines():
            words=line.split()
            if len(words)==2 and words[0]==b'MOVE':
                sprints[teams[did]] += len(words[1])>1
            if len(words)==2 and words[0]==b'SPLIT':
                parent_attack_setups[teams[did]] += length>=8 and length-int(words[1])<=5
        splits[teams[did]] += split
        opening_splits[teams[did]] += split and rnd <= 50
        return action
    def death(did, rnd, reason):
        lengths.pop(did,None)
        if on_death:
            on_death(did,rnd,reason)
    result = original_run(self,map_bytes,reply,death,spawn,on_notice,debug)
    metrics = {}
    for team,total,alive in (("A",result.a_length,result.a_dragons),("B",result.b_length,result.b_dragons)):
        metrics[team] = dict(total=total, survivors=alive, peak_observed=peaks[team],
                             longest_at_start_of_last_turn=max((n for d,n in lengths.items() if teams[d]==team),default=0),
                             sprint_commands=sprints[team],
                             small_parent_splits=parent_attack_setups[team],
                             split_commands=splits[team], opening_split_commands=opening_splits[team],
                             observed_population_by_round=populations[team],
                             tiles_observed=len(coverage[team]), coverage_by_round=coverage_rounds[team])
    print("GPTBOT_METRICS "+json.dumps(metrics),flush=True)
    return result


if __name__ == "__main__":
    EngineModule.run = measured_run
    sys.exit(cli.main(sys.argv[1:]))
