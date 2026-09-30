"""Existing tournament harness with extra observational metrics, unchanged CPU limit.

Run from the repo root with the same arguments as arena/tournament.py. Each record
adds sonar_audit and p95 CPU points. Received pair words do not imply learned pairs.
"""
import json
import math
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[5]))
from arena import tournament

tournament.UNSWBC_PY=Path(sys.executable)
tournament.LENGTHS_WRAPPER=Path(__file__).with_name('sonar_match.py')
original_fill=tournament._fill_from_parsed
original_points=tournament._points_stats


def fill(record,parsed,text):
    result=original_fill(record,parsed,text)
    audit=next((json.loads(line[len('SONAR_AUDIT '):]) for line in text.splitlines() if line.startswith('SONAR_AUDIT ')),{})
    result['sonar_audit']=audit
    return result


def points(values):
    result=original_points(values)
    ordered=sorted(values)
    result['p95']=ordered[max(0,math.ceil(len(ordered)*.95)-1)] if ordered else None
    return result


tournament._fill_from_parsed=fill
tournament._points_stats=points
if __name__=='__main__':
    raise SystemExit(tournament.main())
