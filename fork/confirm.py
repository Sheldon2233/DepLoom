"""Independent kinematic templates. See Section 5 of the preprint."""
from arm import clock,path,options,restriction,check_xml
from scene import track,cases,encode
from itertools import product
from aggregate import save,Contrast,CI,numeric
import numpy as np
import subprocess
import argparse
from pathlib import Path

SEED=21073169
TRIALS=21
RATES=(1,2,4)  # 0.01 mm/ms
ENV=('planar','free_z','common_due')
LAYOUT=list(product(range(2),range(6),(70,78,86,94,102),(18,30,46,58),(-72,-36,0,36,72)))


def generate():
    for b,(rand,w,p,s,u) in enumerate(LAYOUT):
        rng=np.random.default_rng([SEED,b,1])
        erase=(rng.choice(5,w,replace=False) if rand else np.arange(w)+rng.integers(6-w))
        for r,tr,ph in cases([SEED,b],1,TRIALS,(p,),(s,),shift=u,disabled=erase):
            yield (b,*r[1:]),track(p)[tr],ph


def scene(b,kind):
    _,_,p,s,u=LAYOUT[b]
    exterior,low=options(p,u,4,'outer')
    best=min(exterior,(40,0),key=lambda z:clock(*z))
    route=best if kind=='free_z' else exterior
    cost=clock(*(best if kind=='common_due' else route))
    return route,low,int(cost)


def batch(root):
    mask=np.empty((len(LAYOUT),5),int)
    hold=[]
    noise=[]
    spans=[]
    records=[]
    hid=[]
    for row,tr,ph in generate():
        if row[1]==0:mask[row[0]]=ph
        records.append(encode(row).split(' ',12))
        noise.append(row[10])
        hold.append(tr)
        fields=[]
        for (lo,hi,obs),index in zip(row[9],row[11]):
            a,b,_=obs[index]
            fields.append((lo,hi,a,b))
        spans.append(fields)
        hid.append(row[11])
    # Retain the common 50 ms step index tape and extend where needed.
    A=np.stack(hold)
    hist=[A[:,:,i] for i in range(A.shape[-1])]
    top=np.repeat([row[2]//2-16 for row in LAYOUT],TRIALS)[:,None]
    rng=np.random.default_rng([SEED,96])
    while len(hist)<50:
        lo=np.maximum(hist[-1]-2,-top)
        hi=np.minimum(hist[-1]+2,top)
        hist.append(lo+2*rng.integers(0,(hi-lo)//2+1))
    assert np.max(abs(np.diff(np.stack(hist),axis=0)))==2
    public=dict(layout=np.asarray(LAYOUT),phase=mask,noise=np.array(noise),replies=np.array(hid,dtype=np.int16))
    target=root/'confirm-inputs.npz'
    if target.exists():
        with np.load(target) as cached:
            for tag,value in public.items():np.testing.assert_array_equal(cached[tag],value)
    else:np.savez_compressed(target,**public)
    return records,np.stack(hist,axis=-1),np.asarray(noise),np.asarray(spans)


def encode_cases(root,records,kind,rate):
    grid=[scene(b,kind) for b in range(len(LAYOUT))]
    with (root/'trial.in').open('w',encoding='ascii',newline='\n') as g:
        for b,(fallback,low,cost) in enumerate(grid):
            extra=[clock(*fallback)-480]
            for u in low:extra.extend([clock(0,u)-200,restriction(u,rate)])
            suffix=' '.join(map(str,extra))
            for fields in records[b*TRIALS:(b+1)*TRIALS]:
                d=int(fields[6])+cost-480
                g.write(' '.join([*fields[:6],str(d),fields[7],'0 0 0 0',suffix,fields[12]])+'\n')
    return grid


def compile_cases(root,records,kind,rate,exe):
    grid=encode_cases(root,records,kind,rate)
    with (root/'trial.in').open('rb') as f,(root/'trial.out').open('wb') as g:
        subprocess.run([exe,str(rate)],stdin=f,stdout=g,check=True)
    return numeric(root/'trial.out'),grid


def verify(d,grid,hist,noise,spans,rate):
    block=d['block'].astype(int)
    idx=np.arange(len(block))
    assert np.array_equal(block,idx//TRIALS) and np.array_equal(d['id'],idx%TRIALS)
    masks,width,pitch,step,shift=np.asarray(LAYOUT)[block].T
    choices=[k[:-2] for k in d if k.endswith('_p')]
    assert len(choices)==16
    r=np.stack([d[k+'_r'] if k!='stream' else np.full(len(idx),5) for k in choices],axis=1).astype(int)
    def stack(field):
        return np.stack([d[k+'_'+field] for k in choices],axis=1).astype(int)
    lane,win,t=[stack(k) for k in ('g','win','t')]
    # A parallel pair costs one fee. A free stream pays zero and a
    # bulk purchase of all addresses pays one.
    k=r.copy()
    k[:,choices.index('stream')]=0
    for m in ['parallel','bulk','choose']:
        j=choices.index(m)
        use=np.ones(len(idx),bool) if m!='choose' else d['switch']>0
        k[use,j]=np.minimum(k[use,j],1)
    start=40+12*k
    goal=np.asarray([e[2] for e in grid])[block]+40+60*(idx%7)-240
    assert np.array_equal(win,t+noise[:,None]<=goal[:,None])
    low=np.asarray([x[1] for x in grid])[block]
    fall=np.asarray([x[0] for x in grid])[block]
    time_tab=np.asarray([[clock(*x[0])]+[clock(0,u) for u in x[1]] for x in grid])[block]
    bnd=np.asarray([[restriction(u,rate) for u in x[1]] for x in grid])[block]
    assert np.array_equal(t,time_tab[idx[:,None],lane+1]+start)
    # Re-apply the release test directly from the actually returned symbols.
    observed=[]
    for j,m in enumerate(choices):
        if m in ('bulk','stream'):
            observed.append(np.broadcast_to((r[:,j]==5)[:,None],(len(idx),5)))
            continue
        a,b=d[m+'_i'],d[m+'_j']
        assert np.array_equal(r[:,j],(a>=0).astype(int)+(b>=0))
        assert not ((a>=0)&(a==b)).any()
        observed.append((a[:,None]==np.arange(5))|(b[:,None]==np.arange(5)))
    sense=np.stack(observed,axis=1)
    spans=spans[:,None,:,:]
    lo=np.where(sense,spans[:,:,:,2],spans[:,:,:,0])
    hi=np.where(sense,spans[:,:,:,3],spans[:,:,:,1])
    ok=50*pitch[:,None,None]-100*np.maximum(hi[:,:,:-1],-lo[:,:,1:])>bnd[:,None,:]+start[:,:,None]*rate
    table=np.where(ok,time_tab[:,None,1:],5000)
    valid=np.concatenate([np.broadcast_to(time_tab[:,None,:1],table[:,:,:1].shape),table],axis=-1)
    assert np.array_equal(np.argmin(valid,axis=2)-1,lane)
    assert (d['choose_p']+1e-10>=np.maximum(d['adaptive_p'],d['parallel_p'])).all()
    y=np.where(lane>=0,low[idx[:,None],lane],fall[:,1:2])
    z=np.where(lane>=0,0,fall[:,:1])
    trips=np.unique(np.column_stack([y.ravel(),z.ravel(),start.ravel(),np.repeat(idx,len(choices))]),axis=0)
    partitions=np.flatnonzero(np.any(np.diff(trips[:,:3],axis=0),axis=1))+1
    step=200//rate
    closest=np.inf
    checks=0
    for a in np.split(trips,partitions):
        u,h,dispatch=a[0,:3]
        x=path(h,u)[0]
        live=np.flatnonzero(abs(x[:,0])<=32)
        if h:
            assert x[live,2].min()>=39.99
            continue
        perm=dispatch+live
        j=1+perm//step
        alpha=perm%step/step
        for start_ in range(0,len(a),512):
            b=a[start_:start_+512,3]
            for s in range(5):
                yc=hist[b,s,:]
                loc=yc[:,j]*(1-alpha)+yc[:,j+1]*alpha+((s-2)*pitch[b]-shift[b])[:,None]
                distance=x[live,0]**2+(x[live,1]-loc)**2
                closest=min(closest,float(np.sqrt(distance.min())))
                checks+=distance.size
    assert closest>30
    return choices,checks,round(closest,6),len(trips)


def analyze(rows,kind,methods,output,bank,group):
    hood=np.array([r[1] for r in LAYOUT])
    shape=np.array([r[0] for r in LAYOUT])
    ci=Contrast(hood)
    parts=[]
    for rate in [0,*RATES]:
        sub=rows if rate==0 else [rows[RATES.index(rate)]]
        def z(field):return np.concatenate([r[field] for r in sub])
        idx=z('block').astype(int)
        den=np.ones(len(idx))
        for m in methods:
            target='always_adapt' if m.startswith('always_') else 'adaptive'
            if m=='choose':target='choose'
            er=z(m+'_er').mean() if m+'_er' in sub[0] else None
            n_bought=int(z(m+'_r').sum()) if m!='stream' else len(idx)*5
            obs=z(m+'_win')
            p=z(m+'_p')
            diff=z(target+'_win')-obs
            delta=z(target+'_p')-p
            name=kind+'_'+str(rate)+'_'+m
            parts.append((name,(kind,rate*10,m,target,len(idx),len(np.unique(idx)),p.mean(),
                    int(obs.sum()),er,n_bought,int((diff>0).sum()),int((diff<0).sum()))))
            ci.add(name,idx,den,delta,diff)
            if rate:
                for key,val in [('p',p),('win',obs),('read',z(m+'_r') if m!='stream' else den*5)]:
                    bank[name+'_'+key]=np.bincount(idx,weights=val)
        for tag,cond in [
             ('contiguous',shape[idx]==0),('scattered',shape[idx]==1),
             ('partial',(hood[idx]>0)&(hood[idx]<5)),('intact',hood[idx]==0),('masked',hood[idx]==5),
             ('immediate_low',z('free_g')>=0),('viable',(z('free_p')>1e-9)&(z('free_p')<1-1e-9)),
             ('no_opener',z('openers')==0),('silent',z('silent')>0)]:
            if not cond.any():continue
            g=z('adaptive_p')-z('fixed_p')
            v=z('adaptive_win')-z('fixed_win')
            group.append((kind,rate*10,tag,int(cond.sum()),int(np.sum(v[cond]>0)),int(np.sum(v[cond]<0)),
                 z('fixed_p')[cond].mean(),z('adaptive_p')[cond].mean(),
                 100*g[cond].mean(),g[cond].sum()/g.sum() if g.sum()>1e-8 else None))
    vals=ci.reduce(None,'')
    for key,row in parts:
        output.append((*row,*vals[key]))
        if row[2]=='fixed':
            print(kind,row[1],round(row[6],5),round(vals[key][0],5),flush=True)


def run(root,exe,model=None):
    records,hist,noise,spans=batch(root)
    out=[]
    groups=[]
    bank={}
    checks=[]
    paths=set()
    for kind in ENV:
        rows=[]
        for rate in RATES:
            print('Geometry',kind,rate*10,flush=True)
            d,grid=compile_cases(root,records,kind,rate,exe)
            methods,tests,best,trips=verify(d,grid,hist,noise,spans,rate)
            checks.append((kind,rate*10,len(records),len(methods),trips,tests,best,0))
            for fallback,low,_ in grid:
                paths.add(fallback)
                for y in low:paths.add((0,y))
            rows.append(d)
            # Retain the routes, clocks and address changes for checking
            # the paired result and selecting illustrative examples.
            keys=['id','block','switch','openers','silent']
            for m in ('adaptive','fixed','sides','parallel','neighbor','gate','always_fixed','always_adapt'):
                keys.extend(m+'_'+t for t in ('i','j','g','r','t','win'))
            np.savez_compressed(root/f'job-{kind}-{rate}.npz',**{k:d[k].astype(np.int16) for k in keys})
        analyze(rows,kind,methods,out,bank,groups)
    header='job speed_mm_s policy ref n blocks p done er reads ref_wins ref_losses '+CI
    save(root/'confirm.csv',header,out)
    save(root/'confirm-check.csv','job speed_mm_s cases policies distinct checked min_center_mm violations',checks)
    save(root/'confirm-groups.csv','job speed_mm_s group cases wins losses fixed adaptive gain_pp share_of_gain',groups)
    np.savez_compressed(root/'confirm-blocks.npz',**bank)
    motion=[(z,y,clock(z,y),*path(z,y)[2]) for z,y in sorted(paths)]
    save(root/'confirm-paths.csv','lift side ms velocity_fraction acceleration jerk linear_v linear_acc linear_jerk max_joint_speed',motion)
    if model:
        fk=check_xml(model,motion)
        save(root/'confirm-fk.csv','lift side samples max_axis_error_mm max_z_axis_error',fk)


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('root',type=Path)
    a.add_argument('executable',type=Path)
    a.add_argument('--fr3',type=Path)
    opt=a.parse_args()
    run(opt.root,opt.executable.resolve(),opt.fr3)
