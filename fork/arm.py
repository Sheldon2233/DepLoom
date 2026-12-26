"""Seven-axis timing and clearance check. Offline kinematics only.

Lengths in mm. The tool center is 115 mm below the flange. Closed-form
planar inverse kinematics uses dimensions of the FR3. An independent FK
check can be run against the original Menagerie XML with check_xml().
"""
import argparse
import hashlib
import subprocess
import numpy as np
from functools import lru_cache
from pathlib import Path
from math import ceil
from geometry import emit,load
from scene import AGE,track
from panels import panel
from bypass import tape
from aggregate import Contrast, numeric, save, CI

# See Franka FCI, "Limits for Franka Research 3", rectangular q and dq
# suggestions. All quoted limits are for the kinematic simulation check.
LO=np.array([-2.3476,-1.5454,-2.4937,-2.7714,-2.5100,.7773,-2.7045])
HI=np.array([2.3476,1.5454,2.4937,-.4226,2.5100,4.2841,2.7045])
VEL=np.array([2,1,1.5,1.25,3,1.5,3])
ORIGIN=np.array([490.,0.,380.])
TOOL=115.
# Retiming diagnostic in retime.py runs in a fresh process.
MINIMUM_MS=0
TESTS=['primary','shifted','planar','planar2']
POLICIES=('free','single','gate','fixed','adaptive','always_fixed','always_adapt','neighbor','sides')


def ik(xyz):
    x,y,z=(xyz+ORIGIN).T
    phi=np.arctan2(y,x)
    h=z+TOOL+107-333
    r=np.hypot(x,y)-88
    a=np.hypot(316,82.5)
    b=np.hypot(384,82.5)
    c=np.hypot(r,h)
    ang=np.arctan2(h,r)
    alpha=np.arccos((a*a+c*c-b*b)/(2*a*c))+ang
    beta=ang-np.arccos((b*b+c*c-a*a)/(2*b*c))
    u=np.arctan2(316,82.5)-alpha
    v=beta-np.arctan2(82.5,384)
    zeros=np.zeros_like(u)
    return np.column_stack([phi,u,zeros,u+v-np.pi/2,zeros,np.pi/2-v,phi-np.pi/4])


def quintic(u):
    return u**3*(10+u*(-15+6*u))


def bounds(x,q,rate):
    if not (np.isfinite(q).all() and (q>LO).all() and (q<HI).all()):
        raise ValueError((x[0],x[-1],q.min(axis=0),q.max(axis=0)))
    def limits(y,d):
        y=np.pad(y,((3,3),(0,0)),mode='edge')
        v=np.diff(y,axis=0)*rate
        a=np.diff(v,axis=0)*rate
        j=np.diff(a,axis=0)*rate
        return [float(d(v)),float(d(a)),float(d(j))]
    def norm(v):return np.linalg.norm(v,axis=1).max()
    fv,fa,fj=limits(x*.001,norm)
    dv,da,dj=limits(q,lambda v:abs(v).max())
    frac=(abs(np.diff(q,axis=0))*rate/VEL).max()
    return np.array([frac,da,dj,fv,fa,fj,dv])


@lru_cache(None)
def segment(a,b):
    a,b=np.asarray(a,float),np.asarray(b,float)
    def sample(ms):return a[None,:]+quintic(np.linspace(0,1,ms+1))[:,None]*(b-a)[None,:]
    if np.array_equal(a,b):return a[None,:]
    x=sample(256)
    v,acc,j,cv,ca,cj,_=bounds(x,ik(x),256)
    seconds=max(v/.9,(acc/9)**.5,(j/4500)**(1/3),cv/2.7,(ca/8.1)**.5,(cj/4050)**(1/3))
    ms=2*ceil(seconds*500)+2
    return sample(max(MINIMUM_MS,ms))


@lru_cache(None)
def path(z,y):
    a,b,c,d=(-60,0,0),(-60,y,z),(60,y,z),(60,0,0)
    x=np.vstack([segment(a,b)[:-1],segment(b,c)[:-1],segment(c,d)])
    q=ik(x)
    met=bounds(x,q,1000)
    assert np.all(met[:6]<[.91,9.1,4550,2.71,8.11,4100]),met
    return x,q,met


def clock(z,y):
    return len(path(z,y)[0])-1


def outer(P,L,shift):
    w=(L+1)*P//2+16
    return min((-w-shift,w-shift),key=lambda a:clock(0,a))


@lru_cache(None)
def restriction(y,rate):
    x=path(0,y)[0][:,0]
    u=np.where(x[:-1]*x[1:]<=0,0,np.minimum(abs(x[:-1]),abs(x[1:])))
    k=np.flatnonzero(u<=30)
    d=100*np.sqrt(900-u[k]**2)+rate*(k+1)
    # rate is 1, 2 or 4 hundredths of a mm per ms.
    return ceil(d.max())


def check_xml(xml,file):
    import mujoco as mj
    import xml.etree.ElementTree as et
    raw=Path(xml).read_bytes()
    if hashlib.sha1(b'blob %d\x00'%len(raw)+raw).hexdigest()!='b43d80a4550127e1cb022f45fb87ebce6ecb7b95':
        raise ValueError('Use the pinned fr3.xml in fork/README.md')
    model=et.fromstring(raw)
    for node in model.iter():
        for item in list(node):
            if item.tag in ('asset','geom','contact'):node.remove(item)
    m=mj.MjModel.from_xml_string(et.tostring(model,encoding='unicode'))
    d=mj.MjData(m)
    rows=[]
    for row in file:
        z,y=row[:2]
        x,q,_=path(z,y)
        err=tilt=0.
        for xyz,qs in zip(x,q):
            d.qpos[:]=qs
            mj.mj_kinematics(m,d)
            mat=d.xmat[-1].reshape(3,3)
            pos=1000*d.xpos[-1]+mat[:,2]*(TOOL+107)
            err=max(err,np.abs(pos-xyz-ORIGIN).max())
            tilt=max(tilt,np.abs(mat[:,2]+[0,0,1]).max())
        if err>1e-6 or tilt>1e-8:raise ValueError((z,y,err,tilt))
        rows.append((z,y,len(q),round(err,10),round(tilt,10)))
    return rows


def options(P,u,L,free):
    low=[int((j+.5-L/2)*P-u) for j in range(L)]
    z,y=(40,0) if free=='lift' else (0,outer(P,L,u))
    return (z,y),low


def setup(root,name,kind,rate):
    # Reuse model billing and response IDs. Only timing, deadline and
    # conservative clearance constants change.
    L=2 if name.startswith('planar') else 4
    layout=np.loadtxt(root/(name+'.layout'),skiprows=1,delimiter=',',usecols=(0,4,5)).astype(int)
    clockrows={}
    for b,u,p in layout:
        fallback,low=options(int(p),int(u),L,kind)
        t=clock(*fallback)
        vals=[t-480]
        for g in low:vals.extend([clock(0,g)-200,restriction(g,rate)])
        clockrows[b]=t,' '.join(map(str,vals))
    with (root/(name+'.in')).open() as src,(root/'temparm.in').open('w',newline='\n') as target:
        k=8+L
        n=k+(5 if L==2 else 0)
        for line in src:
            row=line.strip().split(' ',n)
            t,vals=clockrows[int(row[0])]
            row[6]=str(int(row[6])+t-480)
            assert int(row[4])==L
            target.write(' '.join(row[:8]+['0']*L+[vals,row[n]])+'\n')
    return clockrows


def verify(root,name,law,rate,table,initial):
    # Extend exogenous trajectories from their last Markov state. Keep all
    # original hidden IDs and service draws, independent of planner actions.
    L=2 if name.startswith('planar') else 4
    scale=200//rate
    data=numeric(root/'temparm.out')
    x0,errors=initial
    assert np.array_equal(data['block'],np.arange(len(x0))//42)
    settings=np.loadtxt(root/(name+'.layout'),skiprows=1,delimiter=',',usecols=(0,2,4,5)).astype(int)
    b=data['block'].astype(int)
    hood=settings[:,1]
    shift=settings[b,2]
    pitch=settings[b,3]
    assert np.array_equal(pitch,data['pitch'])
    fields=['r','g','t','win']
    reads,lane,t,w=[np.column_stack([data[m+'_'+k].astype(int) for m in POLICIES]) for k in fields]
    dd=np.array([table[j][0] for j in b])
    assert np.array_equal(w,t+errors[:,None]<=40+dd[:,None]+(np.arange(len(b))%7*60-240)[:,None])
    assert np.allclose(data['off'],dd-480+(np.arange(len(b))%7*60-240))
    assert (data['adaptive_p']>=data['fixed_p']-1e-9).all()
    assert (reads<=2).all() and (lane<L).all()
    actual=t-40-12*reads
    edge=np.array([outer(int(p),L,int(u)) if law=='outer' else 0 for p,u in zip(pitch,shift)])
    y=np.where(lane<0,edge[:,None],(lane+.5-L/2)*pitch[:,None]-shift[:,None]).astype(int)
    z=np.where((lane<0)&(law=='lift'),40,0)
    assert np.array_equal(actual,np.array([[clock(a,h) for a,h in zip(r,k)] for r,k in zip(z,y)]))
    rng=np.random.default_rng(431901 if name in ('primary','planar') else 431902)
    history=[x0[:,:,i] for i in range(x0.shape[-1])]
    while (len(history)-2)*scale<t.max()+scale:
        v=history[-1]
        top=(pitch//2-16)[:,None]
        lo=np.maximum(v-2,-top)
        hi=np.minimum(v+2,top)
        history.append(lo+2*rng.integers(0,(hi-lo)//2+1))
    data_y=np.stack(history,axis=-1)
    assert abs(np.diff(data_y,axis=-1)).max()<=2
    # Compare the actual centers at every millisecond within 32 mm of
    # the crossing. The travel outside this interval clears by x alone.
    trips=np.unique(np.column_stack([y.ravel(),z.ravel(),reads.ravel(),np.repeat(np.arange(len(b)),len(POLICIES))]),axis=0)
    partitions=np.flatnonzero(np.any(np.diff(trips[:,:3],axis=0),axis=1))+1
    minimum=np.inf
    checked=0
    for runs in np.split(trips,partitions):
        u,h,k=runs[0,:3]
        x=path(h,u)[0]
        if h:
            assert x[np.abs(x[:,0])<=32,2].min()>=39.99
            continue
        live=np.flatnonzero(abs(x[:,0])<=32)
        idx=40+12*k+live
        j=idx//scale+1
        tau=(idx%scale)/scale
        for start in range(0,len(runs),512):
            a=runs[start:start+512,3]
            for i in range(L+1):
                yc=data_y[a,i,:]
                offset=(i-L/2)*pitch[a]-shift[a]
                loc=yc[:,j]*(1-tau)+yc[:,j+1]*tau+offset[:,None]
                diff=x[live,1]-loc
                dist=(x[live,0]**2+diff*diff)
                minimum=min(minimum,float(np.sqrt(dist.min())))
                checked+=dist.size
    if minimum<=30:raise ValueError((law,name,rate,minimum))
    return data,hood,checked,minimum


def experiment(root,exe,model=None):
    summary=[]
    arms=[]
    blocks=[]
    for name in TESTS:
        print('Arm',name,flush=True)
        small=name.startswith('planar')
        yy=[]
        errors=[]
        actions=set()
        for row,tr,ph,ctx in tape(name) if small else panel(name):
            yy.append(track(row[2])[tr])
            errors.append(row[10])
            if row[1]==0:
                f,g=options(row[2],ctx[-1],row[4],'outer')
                actions.add(f)
                for u in g:actions.add((0,u))
        if not small:actions.add((40,0))
        initial=np.stack(yy),np.array(errors)
        arms.extend(actions)
        for law in (['outer'] if small else ['lift','outer']):
            for rate in [4,1]:
                table=setup(root,name,law,rate)
                with (root/'temparm.in').open('rb') as f,(root/'temparm.out').open('wb') as g:
                    cmd=[exe,'sensitivity','.025','calibrated']
                    if rate==1:cmd.append('quarter')
                    subprocess.run(cmd,check=True,stdin=f,stdout=g)
                data,hood,checked,minimum=verify(root,name,law,rate,table,initial)
                idx=data['block'].astype(int)
                ci=Contrast(hood)
                lines=[]
                for pol in POLICIES:
                    ref='always_adapt' if pol.startswith('always_') else 'adaptive'
                    win=data[pol+'_win']
                    p=data[pol+'_p']
                    diff=data[ref+'_win']-win
                    gain=data[ref+'_p']-p
                    ci.add(pol,idx,np.ones(len(idx)),gain,diff)
                    cnt=np.bincount(idx)
                    matrices=[np.bincount(idx,weights=v) for v in (p,gain,win,diff>0,diff<0,data[pol+'_r'])]
                    for k,a in enumerate(zip(cnt,*matrices)):
                        blocks.append((name,law,10*rate,k,hood[k],pol,*a))
                    lines.append((name,law,10*rate,200//rate,pol,ref,len(idx),
                         p.mean(),int(win.sum()),data[pol+'_er'].mean(),int(data[pol+'_r'].sum()),
                         int((diff>0).sum()),int((diff<0).sum()),checked,round(minimum,6) if checked else None))
                vals=ci.reduce(root,'')
                summary.extend((*r,*vals[r[4]]) for r in lines)
                print(name,law,10*rate,round(vals['fixed'][0],4),round(minimum,4),flush=True)
    paths=[(z,y,clock(z,y),*path(z,y)[2]) for z,y in sorted(set(arms))]
    save(root/'arm-paths.csv','lift side ms velocity_fraction acceleration jerk linear_v linear_acc linear_jerk max_joint_speed',paths)
    save(root/'arm.csv','panel fallback speed_mm_s age_ms policy ref n p done er reads ref_wins ref_losses panel_checks panel_min_mm '+CI,summary)
    np.savez_compressed(root/'arm-blocks.npz',**{k:np.array([row[i] for row in blocks]) for i,k in enumerate(
        'panel fallback speed block width method n p_sum gain_sum done ref_wins ref_losses reads'.split())})
    if model:
        rows=check_xml(model,paths)
        save(root/'arm-fk.csv','lift side samples max_axis_error_mm max_z_axis_error',rows)


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('root',type=Path)
    a.add_argument('executable',type=Path)
    a.add_argument('--fr3',type=Path)
    opts=a.parse_args()
    experiment(opts.root,opts.executable.resolve(),opts.fr3)
