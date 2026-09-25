"""Synthetic protocol stress turns in the real judge meter (not match win tests)."""
import json
import sys
import argparse
import tempfile
import shutil
from io import StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from support import scene, wire
from physics import move
from protocol import read_init,read_turn
from mapping import Map, PORTAL
from body import reconcile
from unswbc.project import Project
from unswbc.sandbox import SandboxPool, SandboxBot


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--attacks',action='store_true',help='meter an attack-enabled frozen copy too')
    parser.add_argument('--output',type=Path,default=ROOT/'results'/'stress.json')
    args = parser.parse_args()
    temporary = None
    source = ROOT
    if args.attacks:
        temporary = tempfile.TemporaryDirectory(prefix='gptbot-stress-')
        source = Path(temporary.name)
        project = Project.from_dir(ROOT)
        project.collect_sources()
        for name in ['bot.toml',*project.sources]:
            shutil.copyfile(ROOT/name,source/name)
        with (source/'config.py').open('a') as config:
            config.write('\nATTACKS_ENABLED = True\n')
    built = Project.from_dir(source).compile()
    pool = SandboxPool([], cwd=str(built), team="a")
    results = []
    try:
        for length in (2, 3, 64, 512, 2000, 4000):
            body = tuple(y * 64 + x for y in range(64)
                         for x in (range(64) if y % 2 == 0 else range(63, -1, -1)))[:length]
            bot = None
            for round_num in range(100, 103):
                world, snapshot, _ = scene(body, w=64, h=64, round_num=round_num)
                # Limit this snapshot exactly as the engine would.
                snapshot.tiles = {c: v for c, v in snapshot.tiles.items() if world.in_vision(body[0], c)}
                snapshot.parts = {c: p for c, p in snapshot.parts.items() if c in snapshot.tiles}
                block = wire(snapshot, world).splitlines(keepends=True)
                initial, turn = "".join(block[:4]).encode(), "".join(block[4:]).encode()
                if bot is None:
                    bot = SandboxBot(pool, initial, str(length))
                reply = bot.ask(turn)
                record = dict(length=length, round=round_num, points=bot.live[0], memory=bot.live[1],
                              error=bot.error, reply=reply.decode().strip())
                results.append(record)
                print(json.dumps(record), flush=True)
                assert not record["error"] and "GPTBOT_ERROR" not in record["reply"] and reply, record
                command = reply.decode().splitlines()[0].split()
                assert command[0] == "MOVE", command
                outcome = move(world, snapshot, body, tuple("NESW".index(d) for d in command[1]))
                assert outcome.safe, outcome.status
                body = outcome.body
            bot.stop()
        # Historical arena observations where duplicated food planning used to
        # exhaust the target-selection reserve and wander away from a spawn.
        fixture = json.loads((ROOT/'tests'/'fixtures'/'early-food-inputs.json').read_text())
        info = read_init(StringIO(fixture['initial']).readline)
        world,predicted = Map(info[2],info[3]),None
        bot = SandboxBot(pool,fixture['initial'].encode(),'food-regression')
        for block in fixture['turns']:
            snapshot = read_turn(info,StringIO(block).readline)
            world.update(snapshot)
            body = reconcile(snapshot,world,predicted)
            reply = bot.ask(block.encode())
            record = dict(case='historical-food',length=snapshot.length,round=snapshot.round,
                          points=bot.live[0],memory=bot.live[1],error=bot.error,reply=reply.decode().strip())
            results.append(record)
            assert reply and not bot.error and 'GPTBOT_ERROR' not in record['reply'],record
            command = reply.decode().splitlines()[0].split()
            assert command[0] == 'MOVE',command
            result = move(world,snapshot,body,tuple('NESW'.index(d) for d in command[1]))
            assert result.safe,result.status
            predicted = result.body
            if snapshot.round == 5:
                assert command[1] == 'N',record
            print(json.dumps(record),flush=True)
        bot.stop()
        if args.attacks:
            enemy = (63,74,85,96,95,94,93)
            others = {c:(1,'B',i == 0,0 if i < 4 else 1) for i,c in enumerate(enemy)}
            world,snapshot,body = scene((60,59),pearls=(61,62),others=others,
                                         units=3,round_num=100)
            snapshot.tiles = {c:v for c,v in snapshot.tiles.items() if world.in_vision(60,c)}
            snapshot.parts = {c:p for c,p in snapshot.parts.items() if c in snapshot.tiles}
            block = wire(snapshot,world).splitlines(keepends=True)
            bot = SandboxBot(pool,''.join(block[:4]).encode(),'pearl-funded-attack')
            reply = bot.ask(''.join(block[4:]).encode())
            record = dict(case='pearl-funded-attack',length=2,round=100,points=bot.live[0],
                          memory=bot.live[1],error=bot.error,reply=reply.decode().strip())
            results.append(record)
            assert reply and not bot.error and 'GPTBOT_ERROR' not in record['reply'],record
            command = reply.decode().splitlines()[0].split()
            assert command == ['MOVE','EEE'],record
            result = move(world,snapshot,body,(1,1,1),allow_trade=True)
            assert result.status == 'trade' and result.victim == 1,result.status
            assert result.eaten == frozenset((61,62)),result.eaten
            print(json.dumps(record),flush=True)
            bot.stop()
        if args.attacks:
            own=(60,59,58,57,46,35,24,25,26,27,38,39)
            enemy=(62,73,84,95,96,85,74,63,52,51)
            others={c:(1,'B',i==0,0) for i,c in enumerate(enemy)}
            world,snapshot,body=scene(own,others=others,units=2,round_num=100)
            block=wire(snapshot,world).splitlines(keepends=True)
            bot=SandboxBot(pool,''.join(block[:4]).encode(),'head-split-attack')
            reply=bot.ask(''.join(block[4:]).encode())
            record=dict(case='head-split-attack',points=bot.live[0],memory=bot.live[1],
                        error=bot.error,reply=reply.decode().strip())
            results.append(record)
            print(json.dumps(record),flush=True)
            assert reply and not bot.error and reply.decode().splitlines()[0]=='SPLIT 9',record
            # Same live parent process must retain its mission after the split.
            child=(40,39,38,27,26,25,24,35,46)
            enemy=(61,)+enemy[:-1]
            others={c:(1,'B',i==0,0) for i,c in enumerate(enemy)}
            others.update({c:(2,'A',i==0,1) for i,c in enumerate(child)})
            world,snapshot,body=scene(own[:3],others=others,units=3,round_num=101,pearls=(49,))
            block=wire(snapshot,world).splitlines(keepends=True)
            reply=bot.ask(''.join(block[4:]).encode())
            record=dict(case='retained-parent-mission',points=bot.live[0],memory=bot.live[1],
                        error=bot.error,reply=reply.decode().strip())
            results.append(record)
            print(json.dumps(record),flush=True)
            assert reply and not bot.error and reply.decode().splitlines()[0]=='MOVE E',record
            bot.stop()
        world,snapshot,body=scene((60,59,58),units=3,round_num=21)
        world.set_edge(60,0,PORTAL,1)
        block=wire(snapshot,world).splitlines(keepends=True)
        bot=SandboxBot(pool,''.join(block[:4]).encode(),'portal-scout')
        reply=bot.ask(''.join(block[4:]).encode())
        record=dict(case='portal-scout',points=bot.live[0],memory=bot.live[1],
                    error=bot.error,reply=reply.decode().strip())
        results.append(record)
        print(json.dumps(record),flush=True)
        assert reply and not bot.error and reply.decode().splitlines()[0]=='MOVE N',record
        bot.stop()
        assert max(row['points'] for row in results) < 90_000_000, 'CPU reserve regression'
    finally:
        pool.close()
        if temporary:
            temporary.cleanup()
    args.output.write_text(json.dumps(results, indent=2) + "\n")


if __name__ == "__main__":
    main()
