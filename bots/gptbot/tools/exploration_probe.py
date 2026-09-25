"""Deterministic movement-only probe: no food, opponents, or split decisions.

Uses generous native budgets, not a CPU benchmark. Can load an archived economy
module to isolate exploration changes from combat, growth and population effects.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from support import scene
from model import Snapshot, Budget
from search import ordinary
from tactics import Threats
import economy


def probe(choose, length, turns=160):
    path = list(range(1950,1919,-1))
    for row in range(31,64):
        columns = range(64) if row % 2 else range(63,-1,-1)
        path.extend(row*64+x for x in columns)
    body = tuple(path[:length])
    world, _, body = scene(body,w=64,h=64,visible=())
    if length>49:
        # Model retained map knowledge along the long body's earlier head path.
        for cell in body:
            x,y=world.xy(cell)
            for dy in range(-3,4):
                for dx in range(-3,4): world.last_seen[world.idx(x+dx,y+dy)]=0
    observed, heads, headings = set(), set(), [0]*4
    facing = 0
    for rnd in range(turns):
        hx, hy = world.xy(body[0])
        tiles = {world.idx(hx+dx,hy+dy):(False,-1)
                 for dy in range(-3,4) for dx in range(-3,4)}
        parts = {cell:(0,"A",i==0,facing) for i,cell in enumerate(body) if cell in tiles}
        snapshot = Snapshot(rnd,0,"A",64,64,64,length,64,body[0],facing,tiles,parts,[])
        world.update(snapshot)
        observed.update(tiles)
        heads.add(body[0])
        budget = Budget(time.perf_counter(),1,1000)
        candidate = choose(world,snapshot,body,ordinary(world,snapshot,body)[0],
                           Threats(world,snapshot,budget),{}, {},False,budget)
        if candidate is None:
            return dict(length=length,stopped_at=rnd,tiles=len(observed),head_tiles=len(heads))
        assert candidate.result.safe and not candidate.action.child
        body, facing = candidate.result.body,candidate.action.moves[0]
        headings[facing] += 1
    return dict(length=length,turns=turns,tiles=len(observed),head_tiles=len(heads),headings=headings)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--economy-file",type=Path)
    args = parser.parse_args()
    choose = economy.choose
    if args.economy_file:
        namespace = {}
        exec(compile(args.economy_file.read_text(),str(args.economy_file),"exec"),namespace)
        choose = namespace["choose"]
    print(json.dumps([probe(choose,length) for length in (3,12,24,80)],indent=2))
