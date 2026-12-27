"""Rebuild the two histories in Figure 1. Optionally render the chosen
paths using the pinned FR3 XML and original OBJ files (see fork/visual.py).
"""
import argparse
import csv
import io
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import numpy as np
from query import generate,prepare,confirm,N
from fixtures import samples,arm,FORK
from aggregate import save

def extract(src,out,exe):
    cases={r[1]:(r,t) for r,t,_,_ in samples('original') if r[0]==542 and r[1] in (3,17)}
    with TemporaryDirectory() as folder:
        f=Path(folder)/'trace'
        buf=generate('original',543)
        prepare(f,buf,confirm.LAYOUT[:543],2,30.5)
        with f.open('rb') as stream:
            z=subprocess.check_output([str(exe.resolve())],stdin=stream).decode('ascii')
    q=list(csv.DictReader(io.StringIO(z)))
    assert len(q)==8
    out.mkdir(parents=True,exist_ok=True)
    rows=[]
    with np.load(src/'overlap-original-2.npz') as c,np.load(src/'control-original-2.npz') as a:
        for h,(row,tr) in cases.items():
            ix=(542,h,1)
            service=120+row[10]
            limit=confirm.scene(542,'planar')[2]+40+120+60*(h%7)-240
            assert limit==1902
            for policy,source,delay in [('concurrent',c,52),('route',a,64),('parallel',a,52)]:
                p,i,j,y,t,win=(source[policy+'_'+k][ix] for k in ['p','i','j','y','ms','win'])
                assert arm.clock(0,int(y))+delay==t and (t+service<=limit)==win
                rows.append([542,h,policy,p,int(i),int(j),int(tr[int(i),0]),int(tr[int(j),0]),
                             int(y),delay,int(t),service,int(t+service),limit,int(win)])
                if policy=='route':
                    for r in q:
                        if int(r['id'])!=h:continue
                        x=tr[int(r['tile']),0]
                        v=tr[int(r['peer']),0]
                        ok=int(r['local_min'])<=x<=int(r['local_max']) and int(r['peer_min'])<=v<=int(r['peer_max'])
                        assert ok==bool(int(r['observed']))
                        if ok:assert int(r['trajectory'])==y and int(r['finish'])==t
                    assert np.isclose(p,float(q[0]['expected']))
    save(out/'trace.csv','block id policy expected i j pivot_mm peer_mm crossing_mm dispatch arm_end service total due win',rows)
    save(out/'trace-map.csv',' '.join(q[0]),[list(row.values()) for row in q])
    return cases,rows

def render(xml,folder,cases,rows):
    import mujoco as mj
    import visual
    from PIL import Image
    folder.mkdir(exist_ok=True,parents=True)
    w,h=800,600
    m=visual.model(xml,w,h)
    d=mj.MjData(m)
    with mj.Renderer(m,height=h,width=w) as renderer:
        for _,i,name,_,_,_,_,_,y,t,arm_end,*_ in rows:
            if name!='route':continue
            _,q,_=arm.path(0,y)
            assert t+len(q)-1==arm_end
            p=dict(q=q,dispatch=t,track=cases[i][1])
            for cam,at,tag in [('plan',(arm_end+t)//2,'top'),
                                ('full',0,'start')]:
                if tag=='start' and i!=3:continue
                visual.place(m,d,p,at)
                renderer.update_scene(d,camera=cam)
                Image.fromarray(renderer.render()).save(folder/f'{cam}-{i}-{tag}.png')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('src',type=Path)
    p.add_argument('out',type=Path)
    p.add_argument('exe',type=Path)
    p.add_argument('--xml',type=Path)
    p.add_argument('--images',type=Path,default=FORK.parent/'figures'/'signal')
    a=p.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    cases,rows=extract(a.src,a.out,a.exe)
    if a.xml:render(a.xml,a.images,cases,rows)
