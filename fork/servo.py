"""Independent MuJoCo-3.3.7 slide-joint simulation on the planned motions."""
from geometry import *
from functools import lru_cache
import mujoco as mj
from mujoco.rollout import rollout

MODES=('free','fixed','adaptive','neighbor','always_fixed','always_adapt')
FREQ=(100,200,400)
PAD=250
MASS=.25


def robot(freq,n=0):
    axes=('1 0 0','0 1 0','0 0 1')
    joints=''.join(f'<joint name="j{i}" type="slide" axis="{axis}"/>' for i,axis in enumerate(axes))
    gain=MASS*freq**2
    kv=2*MASS*freq
    motors=''.join(f'<position joint="j{i}" kp="{gain}" kv="{kv}" forcerange="-30 30"/>'
                   for i in range(3))
    blocks=''.join(f'<body name="m{i}" mocap="true" pos="0 {i} 0">'
                   '<geom type="cylinder" size=".014 .012"/></body>' for i in range(n))
    return mj.MjModel.from_xml_string(f"""
        <mujoco>
         <option timestep=".001" gravity="0 0 0" integrator="implicitfast"/>
         <worldbody>{blocks}<body name="load">{joints}
         <geom type="cylinder" size=".014 .012" mass="{MASS}"/>
         </body></worldbody>
         <actuator>{motors}</actuator>
        </mujoco>""")


def path_ref(side,high):
    d=UP if high else stroke(side)
    t=np.arange(2*d+T+PAD+1)
    def progress(start,dur):
        if not dur:return np.zeros_like(t,float)
        return .5-.5*np.cos(np.pi*np.clip((t-start)/dur,0,1))
    excursion=progress(0,d)-progress(d+T,d)
    return np.stack([2*X*progress(d,T)-X,side*excursion,H*excursion if high else t*0],axis=1)


@lru_cache(None)
def plant(freq):
    m=robot(freq)
    d=mj.MjData(m)
    assert mj.mj_stateSize(m,mj.mjtState.mjSTATE_FULLPHYSICS)==7
    return m,d


@lru_cache(None)
def simulate(freq,side,high):
    ref=path_ref(side,high)
    ctrl=ref[1:]*.001
    init=np.r_[0.,ref[0]*.001,np.zeros(3)]
    m,d=plant(freq)
    states,_=rollout(m,d,init,ctrl[None,:,:])
    position=np.vstack([ref[0],states[0,:,1:4]*1000])
    velocity=np.vstack([np.zeros(3),states[0,:,4:7]*1000])
    nominal=len(ref)-1-PAD
    bad=(np.linalg.norm(position-ref[-1],axis=1)>1)|(np.linalg.norm(velocity,axis=1)>10)
    last=np.flatnonzero(bad)
    settle=max(0,(last[-1]+1 if len(last) else 0)-nominal)
    peak=np.linalg.norm(position-ref,axis=1).max()
    return position,int(settle),float(peak)


def validate(freq,side,high,obstacles,x):
    """Full scene: prescribed slider center sequences, contact enabled."""
    m=robot(freq,obstacles.shape[1])
    d=mj.MjData(m)
    ref=path_ref(side,high)
    d.qpos[:]=ref[0]*.001
    worst=0.
    for j in range(len(ref)-1):
        d.ctrl[:]=ref[j+1]*.001
        d.mocap_pos[:,1]=obstacles[j]*.001
        mj.mj_step(m,d)
        if d.ncon:raise ValueError("contact in full-scene check")
        worst=max(worst,float(abs(x[j+1]-d.qpos*1000).max()))
    if worst>1.e-7:raise ValueError(worst)
    return worst


def check(root,name,calibrated=False):
    data=load(root,name)
    n=len(data['id'])
    slider=np.empty((n,5,STEPS+1),int)
    shock=np.empty(n,int)
    deadline=np.empty(n,int)
    for i,(row,path,_,ctx) in enumerate(panel(name)):
        slider[i]=track(row[2])[path]+np.arange(-2,3)[:,None]*row[2]-ctx[-1]
        shock[i]=row[10]
        deadline[i]=row[6]
    lane=np.stack([data[k+'_g'].astype(int) for k in MODES],axis=1)
    reads=np.stack([data[k+'_r'].astype(int) for k in MODES],axis=1)
    nominal=np.stack([data[k+'_t'].astype(int) for k in MODES],axis=1)
    side=np.where(lane==-1,0,(lane-1.5)*data['pitch'][:,None]-data['shift'][:,None]).astype(int)
    tag=np.stack([np.repeat(np.arange(n),len(MODES)),side.ravel(),(lane<0).ravel(),reads.ravel()],axis=1)
    cases,ix=np.unique(tag,axis=0,return_inverse=True)
    ix=ix.reshape(lane.shape)
    order=np.lexsort((cases[:,3],cases[:,2],cases[:,1]))
    div=np.flatnonzero(np.any(np.diff(cases[order,1:],axis=0),axis=1))+1
    blocks=np.split(order,div)
    rows=[]
    scene=[]
    for freq in FREQ:
        if calibrated:
            r=root/f'{name}-{freq}.out'
            mat=np.loadtxt(r,delimiter=',',skiprows=1)
            data2=dict(zip(r.open().readline().strip().split(','),mat.T))
            assert all(np.array_equal(data2[k],data[k]) for k in ('block','id','pitch','off','step'))
            lane=np.stack([data2[k+'_g'].astype(int) for k in MODES],axis=1)
            reads=np.stack([data2[k+'_r'].astype(int) for k in MODES],axis=1)
            nominal=np.stack([data2[k+'_t'].astype(int) for k in MODES],axis=1)
            side=np.where(lane==-1,0,(lane-1.5)*data['pitch'][:,None]-data['shift'][:,None]).astype(int)
            tag=np.stack([np.repeat(np.arange(n),len(MODES)),side.ravel(),(lane<0).ravel(),reads.ravel()],axis=1)
            cases,ix=np.unique(tag,axis=0,return_inverse=True)
            ix=ix.reshape(lane.shape)
            order=np.lexsort((cases[:,3],cases[:,2],cases[:,1]))
            div=np.flatnonzero(np.any(np.diff(cases[order,1:],axis=0),axis=1))+1
            blocks=np.split(order,div)
        out=np.empty((len(cases),4),float)
        checked=set()
        for block in blocks:
            s,high,b=map(int,cases[block[0],1:])
            x,delay,peak=simulate(freq,s,high)
            end=len(x)-1-PAD
            middle=np.flatnonzero((abs(x[:,0])<=32)&(abs(x[:,2])<=24))
            old=LEAD+12*b
            # In |x|>32 the planar distance alone is above both limits.
            # Check all five tracks through the entire possible contact zone.
            values=np.full(len(block),np.inf)
            for start in range(0,len(block),512):
                idx=cases[block[start:start+512],0]
                if len(middle):
                    j=old+middle
                    k=j//AGE+1
                    a=j%AGE/AGE
                    y=slider[idx,:,k[0]:k[-1]+2]
                    ys=y[:,:,k-k[0]]*(1-a)+y[:,:,k-k[0]+1]*a
                    dist=np.sqrt((ys-x[middle,1])**2+x[middle,0]**2)
                    values[start:start+len(idx)]=np.min(dist,axis=(1,2))
            out[block,0]=delay
            out[block,1]=peak
            out[block,2]=values
            out[block,3]=end+old
            # One case per geometry class at each gain. Interpolate rails
            # for the replay and hold them after the last exposure if needed.
            category='lift' if high else ('center' if s==0 else 'side')
            if (category,b) not in checked:
                checked.add((category,b))
                z=cases[block[0],0]
                axis=old+np.arange(len(x))
                rails=np.stack([np.interp(axis,AGE*(np.arange(STEPS+1)-1),y) for y in slider[z]],axis=1)
                err=validate(freq,s,high,rails,x)
                scene.append((name,freq,category,b,z,s,round(err,10)))
        delay,peak,dist,arrival=out[ix].transpose(2,0,1)
        assert np.array_equal(arrival+(delay if calibrated else 0),nominal)
        done=(arrival+delay+shock[:,None]<=deadline[:,None])&(delay<=PAD)&(dist>28)
        if calibrated:
            assert np.array_equal(done,np.stack([data2[k+'_win'] for k in MODES],axis=1))
        for b in range(int(data['block'].max())+1):
            mask=data['block']==b
            for j,mode in enumerate(MODES):
                keep=done[mask,j]
                alt=done[mask,2 if j<4 else 5]
                rows.append((name,freq,b,int(data['hood'][mask][0]),mode,len(keep),int(keep.sum()),
                             int((alt&~keep).sum()),int((~alt&keep).sum()),int(delay[mask,j].sum()),
                             int((delay[mask,j]>PAD).sum()),int((dist[mask,j]<=28).sum()),
                             int((dist[mask,j]<=30).sum()),round(float(peak[mask,j].max()),6)))
    return rows,scene


if __name__=='__main__':
    root=Path(sys.argv[1])
    checks=[]
    for panel_name in ('primary','shifted'):
        vals,c=check(root,panel_name)
        checks+=c
        emit(root/(panel_name+'-servo.csv'),
             'panel omega block hood method tasks done wins losses extra_ms unsettled contact reserve peak_mm',vals)
        print(panel_name,len(vals),len(c),flush=True)
    emit(root/'servo_check.csv','panel omega type reads case side_mm max_difference_mm',checks)
