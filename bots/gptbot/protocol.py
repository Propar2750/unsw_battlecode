"""Direct official wire parser; helper.py remains a differential-test reference.

Emit each physical N/W edge once. Map.set_edge writes its other side, so building
four duplicate edge objects per tile would only consume judge points.
"""
from model import Snapshot


def read_init(read):
    line = read()
    if not line:
        return None
    did = int(line.split()[1])
    team = read().split()[1]
    _,w,h = read().split()
    limit = int(read().split()[1])
    return did,team,int(w),int(h),limit


def read_turn(info,read):
    line = read()
    while line and not line.strip():
        line = read()
    if not line or line.startswith("ENDGAME"):
        return None
    rnd = int(line.split()[1])
    facing = "NESW".index(read().split()[1])
    length = int(read().split()[1])
    units = int(read().split()[1])
    count = int(read().split()[1])
    messages = tuple(int(read()) for _ in range(count))
    did,team,w,h,limit = info
    tiles,cells,parts,edges = {},[],{},[]
    for _ in range(49):
        x,y,pearl,timer = map(int,read().split())
        cell = y*w+x
        cells.append(cell)
        tiles[cell] = bool(pearl),timer
    count = int(read().split()[1])
    for _ in range(count):
        t,i,x,y,d,head = read().split()
        parts[int(y)*w+int(x)] = int(i),t,head == "1","NESW".index(d)
    x0,y0 = cells[0]%w,cells[0]//w
    for row in range(8):
        y = (y0+row)%h
        for col,token in enumerate(read().split()):
            kind = 1 if token == "." else 2 if token == "w" else 3
            edges.append((y*w+(x0+col)%w,0,kind,int(token) if kind == 3 else -1))
    for row in range(7):
        y = (y0+row)%h
        for col,token in enumerate(read().split()):
            kind = 1 if token == "." else 2 if token == "w" else 3
            edges.append((y*w+(x0+col)%w,3,kind,int(token) if kind == 3 else -1))
    return Snapshot(rnd,did,team,w,h,limit,length,units,cells[24],facing,tiles,parts,edges,messages)
