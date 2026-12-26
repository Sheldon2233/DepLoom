"""MuJoCo sensor rebuild and independent check of purchased evidence and motions."""
from scene import *
from panels import SETS, FOLLOW, panel
import csv
import sys


def world(lanes,pitch):
    bodies=[]
    for i in range(lanes+1):
        bodies.append(f'<body name="slider{i}" mocap="true" pos="0 {(i-lanes/2)*pitch/1000} .012">'
                      '<geom type="cylinder" size=".014 .012" group="0" rgba=".25 .42 .60 1"/>'
                      '</body>')
    return '<mujoco><option gravity="0 0 0"/><worldbody>' + ''.join(bodies) + """
    <body name="load" mocap="true" pos="-.060 0 .012">
      <geom type="cylinder" size=".014 .012" group="1" rgba=".88 .49 .15 1"/>
    </body>
    <geom type="box" size=".10 .5 .002" pos="0 0 -.002" group="2"/>
    </worldbody></mujoco>"""


def sensor():
    import mujoco as mj
    rows=[]
    for pitch in range(64,101,4):
        steps=(2,12,16,20,32,36,48,52)
        r=np.concatenate([inside(pitch,s,int(phase)) for s in steps for phase in range(s)])
        rays0=np.unique(r)
        m=mj.MjModel.from_xml_string(world(4,pitch))
        d=mj.MjData(m)
        count=0
        for j,y in enumerate(track(pitch)):
            d.mocap_pos[2,1]=float(y)/1000
            d.mocap_pos[1,1]=(-pitch+track(pitch)[-1])*.001
            d.mocap_pos[3,1]=(pitch+track(pitch)[0])*.001
            mj.mj_forward(m,d)
            for a in rays0:
                obj=np.empty(1,np.int32)
                dist=mj.mj_ray(m,d,np.array([0.,a*.001,.3]),np.array([0.,0.,-1.]),
                               None,True,-1,obj)
                observed=abs(dist-.276)<1.e-9
                if observed!=(abs(a-y)<=14) or (observed and int(obj[0])!=int(m.body('slider2').geomadr[0])):
                    raise ValueError((pitch,j,a,dist,obj))
                count+=1
        rows.append((pitch,len(track(pitch)),len(rays0),count,0))
    return rows


def load(root,name):
    path=root/(name+'.out')
    with path.open('r',encoding='ascii') as f:
        labels=f.readline().strip().split(',')
    mat=np.loadtxt(path,delimiter=',',skiprows=1)
    d=dict(zip(labels,mat.T))
    cfg=np.loadtxt(root/(name+'.layout'),delimiter=',',skiprows=1,usecols=(0,1,2,3,4,5,6))
    d.update(dict(zip('b rep hood pos shift ppitch pstep'.split(),cfg[d['block'].astype(int)].T)))
    assert np.array_equal(d['block'],d['b']) and np.array_equal(d['pitch'],d['ppitch'])
    return d


def verify(root,name):
    """At |x|=60 both transverse/vertical legs are clear, the upper leg
    clears by 16 mm, and nonincident rails are >=pitch+16 mm away.
    Interpolate the two incident tracks every ms of every low crossing.
    """
    d=load(root,name)
    lanes=FOLLOW.get(name,{}).get("lanes",4)
    fee=FOLLOW.get(name,{}).get("fee",12)
    jitter=FOLLOW.get(name,{}).get("jitter",120)
    methods=[s[:-2] for s in d if s.endswith('_r')]
    n=len(d['id'])
    grid=np.empty((n,lanes+1,STEPS+1),dtype=np.int16)
    dur=np.empty((n,lanes),int)
    cols=len(methods)
    chosen=np.stack([d[key+'_g'] for key in methods],axis=1).astype(int)
    reads=np.stack([d[key+'_r'] for key in methods],axis=1).astype(int)
    buy=np.stack([d[key+'_i'] for key in methods],axis=1).astype(int)
    buy2=np.stack([d[key+'_j'] for key in methods],axis=1).astype(int)
    paid=reads*fee
    assert (np.array_equal(reads,(buy>=0).astype(int)+(buy2>=0)) and
            not ((buy==buy2)&(buy>=0)).any() and not ((buy<0)&(buy2>=0)).any())
    assert (reads<=2).all() and (buy<=lanes).all() and (buy2<=lanes).all()
    q=np.arange(n)
    lo=np.empty((n,2,lanes+1),int)
    hi=np.empty_like(lo)
    shocks=np.empty(n,int)
    t0=np.empty(n,int)
    for idx,(row,path,ph,ctx) in enumerate(panel(name)):
        b,j,pitch,step,L,unit,deadline,spread,strokes,obs,shock,hist=row
        assert (d['id'][idx],d['b'][idx],lanes,fee,jitter)==(j,b,L,unit,spread)
        grid[idx]=track(pitch)[path]
        shocks[idx]=shock
        t0[idx]=deadline
        dur[idx]=strokes
        for x,((a0,a1,law),z) in enumerate(zip(obs,hist)):
            b0,b1,_=law[z]
            assert a0<=b0<=grid[idx,x,1]<=b1<=a1
            lo[idx,:,x]=a0,b0
            hi[idx,:,x]=a1,b1
    assert n==idx+1 and abs(np.diff(grid,axis=2)).max()<=2
    width=d['pitch'][:,None]/2
    time=np.full((n,cols),2*UP,int)
    route=np.full((n,cols),-1,int)
    full=np.full(n,2*UP,int)
    for g in range(lanes):
        t=dur[:,g,None]
        threshold=3404+4*(LEAD+paid+t)
        a=hi[q[:,None],((buy==g)|(buy2==g)).astype(int),g]
        b=lo[q[:,None],((buy==g+1)|(buy2==g+1)).astype(int),g+1]
        clear=100*np.minimum(width-a,width+b)>threshold
        use=clear&(2*t<time)
        time=np.where(use,2*t,time)
        route=np.where(use,g,route)
        ok=100*np.minimum(width[:,0]-hi[:,1,g],width[:,0]+lo[:,1,g+1])>3404+4*(LEAD+t[:,0])
        full=np.where(ok,np.minimum(full,2*t[:,0]),full)
    assert np.array_equal(chosen,route)
    assert np.array_equal(full+LEAD+T+shocks<=t0,d['stream_win'])
    end=time+paid+LEAD+T
    actual=np.stack([d[x+'_t'] for x in methods],axis=1)
    wins=np.stack([d[x+'_win'] for x in methods],axis=1)
    assert np.array_equal(end,actual)
    assert np.array_equal(end+shocks[:,None]<=t0[:,None],wins)
    idx,m=np.nonzero(chosen>=0)
    trips=np.unique(np.stack([idx,chosen[idx,m],reads[idx,m]],axis=1),axis=0)
    u=np.arange(T+1)
    x2=(X*np.cos(np.pi*u/T))**2
    closest=np.inf
    bad=0
    for k in range(0,len(trips),1024):
        b,g,r=trips[k:k+1024].T
        elapsed=(LEAD+r*fee+dur[b,g])[:,None]+u
        j=elapsed//AGE+1
        tau=(elapsed%AGE)/AGE
        assert (j+1<=STEPS).all()
        for sign in (0,1):
            data=grid[b,g+sign]
            y0=np.take_along_axis(data,j,1)
            y1=np.take_along_axis(data,j+1,1)
            y=width[b]+(2*sign-1)*(y0+tau*(y1-y0))
            gap=np.sqrt(x2+y*y).min(axis=1)
            closest=min(closest,float(gap.min()))
            bad+=int((gap<=R).sum())
    if bad:raise ValueError((name,bad))
    return (name,n,cols,int((chosen<0).sum()),len(idx),len(trips),len(trips)*(T+1)*2,
            round(closest,6),bad)


def emit(file,header,rows):
    with file.open('w',encoding='utf8',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(header.split())
        w.writerows(rows)


if __name__=='__main__':
    root=Path(sys.argv[1])
    if 'sensor' in sys.argv:
        rows=sensor()
        emit(root/'rays.csv','pitch centers distinct_rays checked mismatches',rows)
        print("MuJoCo vertical rays",sum(x[3] for x in rows))
    for name in sys.argv[2:]:
        if name=='sensor':continue
        row=verify(root,name)
        print(row,flush=True)
        emit(root/(name+'.geometry'),'panel cases methods high low distinct_low positions min_low_center_mm violations',[row])
