"""Standalone seeded 2D arena layout experiment. No game assets or dependencies."""
import argparse
import collections
import html
import json
import math
import random
from pathlib import Path

W, H = 61, 41
CELL = 2
LANES = (9, 20, 31)
PROFILES = ('obstacle', 'trench', 'crater')

def mirror(p):
    return W-1-p[0], H-1-p[1]

def neighbors(p):
    x,y=p
    return ((x+1,y),(x-1,y),(x,y+1),(x,y-1))

def connected(start, allowed):
    if start not in allowed: return set()
    seen={start}; q=collections.deque([start])
    while q:
        for n in neighbors(q.popleft()):
            if n in allowed and n not in seen:
                seen.add(n); q.append(n)
    return seen

def line(a,b):
    # Conservative grid traversal: include both corner-adjacent cells on ties.
    x,y=a; X,Y=b; dx=X-x; dy=Y-y
    nx,ny=abs(dx),abs(dy); sx=1 if dx>0 else -1; sy=1 if dy>0 else -1
    ix=iy=0; yield x,y
    while ix<nx or iy<ny:
        lhs=(1+2*ix)*ny; rhs=(1+2*iy)*nx
        if lhs==rhs:
            yield x+sx,y; yield x,y+sy
            x+=sx; y+=sy; ix+=1; iy+=1
        elif lhs<rhs: x+=sx; ix+=1
        else: y+=sy; iy+=1
        yield x,y

def validate(m):
    wall={tuple(p) for p in m['walls']}; reserved={tuple(p) for p in m['reserved']}
    walk={(x,y) for x in range(W) for y in range(H)}-wall
    spawns=[tuple(p) for p in m['spawns']['blue']]; red=[tuple(p) for p in m['spawns']['red']]
    checks={}
    checks['boundary_closed']=all((x,y) in wall for x in range(W) for y in range(H) if x in (0,W-1) or y in (0,H-1))
    checks['rotational_symmetry']=all(mirror(p) in wall for p in wall) and all(m['height'][y][x]==m['height'][H-1-y][W-1-x] for y in range(H) for x in range(W)) and set(red)=={mirror(p) for p in spawns}
    checks['reserved_routes_clear']=reserved <= walk
    checks['all_walkable_connected']=connected(spawns[0],walk)==walk and set(spawns+red)<=walk
    bands=[(5,13),(16,24),(27,35)]
    checks['three_separate_lane_bands']=all((W-9,y) in connected((8,y),{p for p in walk if 8<=p[0]<=W-9 and lo<=p[1]<=hi}) for y,(lo,hi) in zip(LANES,bands))
    exits=[(8,y) for y in LANES]; other=[mirror(p) for p in exits]
    checks['three_fortress_exits_each']=all(p in walk and p in connected(spawns[0],walk) for p in exits+other)
    checks['spawn_exit_center_sightlines_blocked']=all(any(p in wall for p in line(a,b)) for ss,ee in ((spawns,exits),(red,other)) for a in ss for b in ee)
    checks['opposing_spawn_sightlines_blocked']=all(any(p in wall for p in line(a,b)) for a in spawns for b in red)
    checks['crosslinks_clear']=all((x,y) in walk for x in m['crosslinks'] for y in range(5,36)) and len(m['crosslinks'])>=2
    # Geometry budget proxy, not a rendering or balance benchmark.
    checks['cover_cell_budget']=len(m['cover'])<=int((W-18)*(H-2)*0.25)
    return checks

def candidate(seed,profile,attempt=0):
    rng=random.Random(f'v1:{seed}:{profile}:{attempt}')
    walls={(x,y) for x in range(W) for y in range(H) if x in (0,W-1) or y in (0,H-1)}
    fort={(x,y) for x in range(1,9) for y in range(5,36) if x in (1,8) or y in (5,35)}
    for y in LANES:
        fort -= {(8,y+d) for d in (-1,0,1)}
    fort |= {(5,y) for y in range(14,27)}
    walls |= fort | {mirror(p) for p in fort}
    reserved=set(); lane_core=set()
    for center in LANES:
        y=center
        for x in range(9,31):
            target=center if x>=27 else max(center-2,min(center+2,y+rng.choice((-1,0,0,1))))
            for yy in range(min(y,target),max(y,target)+1):
                lane_core.add((x,yy))
            y=target
    lane_core |= {mirror(p) for p in lane_core}
    for x,y in lane_core:
        reserved.update((x,y+d) for d in (-1,0,1))
    for y in LANES:
        reserved.update((x,y+d) for x in (8,W-9) for d in (-1,0,1))
    x=rng.randint(15,23); crosslinks=sorted({x,W-1-x})
    reserved.update((x,y) for x in crosslinks for y in range(5,36))
    cover=set(); budget={'obstacle':160,'trench':85,'crater':70}[profile]
    for _ in range(500):
        if len(cover)>=budget: break
        x,y=rng.randint(10,29),rng.randint(2,H-4)
        piece={(x+i,y+j) for i in range(rng.randint(1,3)) for j in range(rng.randint(1,2))}
        piece |= {mirror(p) for p in piece}
        if not piece & (reserved|walls|cover) and len(cover|piece)<=budget:
            cover|=piece
    walls|=cover
    height=[[0]*W for _ in range(H)]
    if profile=='trench':
        for x,y in reserved:
            if 9<=x<=W-10: height[y][x]=-2
    if profile=='crater':
        for _ in range(9):
            cx,cy,r=rng.randint(12,28),rng.randint(5,H-6),rng.randint(3,6)
            for x in range(9,W-9):
                for y in range(1,H-1):
                    d=math.hypot(x-cx,y-cy)
                    if d<r:
                        z=-max(1,round(3*(1-d/r)))
                        for xx,yy in ((x,y),mirror((x,y))): height[yy][xx]=min(height[yy][xx],z)
    blue=[(3,y) for y in (19,20,21)]
    return {'version':1,'seed':seed,'attempt':attempt,'profile':profile,'width':W,'height_cells':H,'cell_m':CELL,'walls':sorted(walls),'cover':sorted(cover),'reserved':sorted(reserved),'crosslinks':crosslinks,'spawns':{'blue':blue,'red':[mirror(p) for p in blue]},'height':height}

def generate(seed,profile):
    if profile not in PROFILES: raise ValueError('unsupported profile')
    for attempt in range(50):
        m=candidate(seed,profile,attempt); m['checks']=validate(m)
        if all(m['checks'].values()): return m
    raise RuntimeError(f'no passing layout for seed {seed}: {m["checks"]}')

def svg(m):
    wall=set(map(tuple,m['walls'])); cover=set(map(tuple,m['cover'])); reserved=set(map(tuple,m['reserved']))
    out=[f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W*10} {H*10}" role="img" aria-label="{html.escape(m["profile"])} layout">']
    for y in range(H):
        for x in range(W):
            p=(x,y); h=m['height'][y][x]
            c=('#343a40' if p in wall else '#9ea88a' if p in reserved else '#c5c7b4')
            if h<0 and p not in wall: c={-1:'#a59878',-2:'#817759',-3:'#635941'}[h]
            if p in cover: c='#68717a'
            if 1<=x<=8 and 5<=y<=35 and p not in wall: c='#a4c7e6'
            if W-9<=x<=W-2 and 5<=y<=35 and p not in wall: c='#e7aaa6'
            out.append(f'<rect x="{x*10}" y="{y*10}" width="10" height="10" fill="{c}"/>')
    for team,c in (('blue','#175aab'),('red','#aa302b')):
        for x,y in m['spawns'][team]: out.append(f'<circle cx="{x*10+5}" cy="{y*10+5}" r="4" fill="{c}"/>')
    return ''.join(out)+'</svg>'

def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--seed',type=int,default=42); p.add_argument('--profile',choices=PROFILES,default='obstacle'); p.add_argument('--out',type=Path,default=Path('output')); args=p.parse_args()
    m=generate(args.seed,args.profile); args.out.mkdir(parents=True,exist_ok=True)
    stem=args.out/f'{args.profile}-{args.seed}'; stem.with_suffix('.json').write_text(json.dumps(m,indent=2),encoding='utf-8'); stem.with_suffix('.svg').write_text(svg(m),encoding='utf-8')
    print(json.dumps({'seed':args.seed,'profile':args.profile,'attempt':m['attempt'],'checks':m['checks'],'output':str(stem)},indent=2))
if __name__=='__main__': main()
