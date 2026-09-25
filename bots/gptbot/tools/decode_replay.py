"""Decode local .replay files using the installed official viewer's schema.

Development-only Node adapter; no new dependencies and no bot/runtime imports.
The adapter fails explicitly if an updated viewer changes its entry points.
"""
import argparse
import json
import subprocess
import tempfile
import zipfile
from pathlib import Path
import unswbc


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('replay',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--log',type=Path)
    args=parser.parse_args()
    viewer=Path(unswbc.__file__).parent/'replay-viewer.vsix'
    with zipfile.ZipFile(viewer) as archive:
        script=archive.read('extension/dist/webview/webview.js').decode()
    assert 'function kf(e)' in script and 'var Af=V(' in script,'Viewer adapter requires updating'
    script=script[:script.index('var Af=V(')]+'globalThis.decodeReplay=kf;})();'
    with tempfile.TemporaryDirectory(prefix='gptbot-replay-') as directory:
        module=Path(directory)/'decoder.cjs'
        module.write_text(script)
        adapter='''const fs=require('fs'); require(process.argv[1]);
const r=decodeReplay(new Uint8Array(fs.readFileSync(process.argv[2])));
process.stdout.write(JSON.stringify({map:r.map,teams:r.teams,result:r.result,events:r.events}));'''
        run=subprocess.run(['node','-e',adapter,str(module),str(args.replay.resolve())],
                           capture_output=True,check=True,timeout=30)
    args.output.write_bytes(run.stdout)
    replay=json.loads(run.stdout)
    if args.log:
        teams={i:('A' if line.split()[1]=='0' else 'B') for i,line in enumerate(
            line for line in replay['map'].splitlines() if line.startswith('DRAGON '))}
        lines=[]
        rnd=0
        for event in replay['events']:
            if event['type']=='roundStart': rnd=event['round']
            if event['type']=='dragonSplit': teams[event['childId']]=event['team']
            if event['type']!='dragonAction': continue
            did,action=event['id'],event['action']
            lines.append(f'round {rnd}: bot {did} (team {teams[did]}) stdout:')
            if action['kind']=='move': lines.append('MOVE '+''.join(action['steps']))
            elif action['kind']=='split': lines.append('SPLIT '+str(action['childSegmentCount']))
            lines.append('')
        args.log.write_text('\n'.join(lines))
    print(json.dumps(replay['result'],indent=2))


if __name__=='__main__': main()
