"""Replay v1.2 on shared routes. Privileged references only enter diagnostics."""
from collections import Counter,defaultdict
from itertools import product
import argparse
import numpy as np
import route as r
from fixtures import DATA,signature,records
from compare import check_csv
from envelope import plan

def timely(row,sign,deadline=r.TIME):
    # Equal slots and motion-independent disturbances. An earlier feasible
    # start can always idle to rejoin a later schedule on the same time grid.
    i=0
    times=[]
    for step in range(4):
        axis=(sign+step)%2
        while i+8<=deadline and r.CUT[row[i+3],axis]<=40:
            i+=2
        if i+8>deadline:
            break
        times.append(i)
        i+=8
    return times

def paths_result(v):
    return len(v)==4

def run():
    agg=defaultdict(Counter)
    totals=defaultdict(Counter)
    q=2
    _,rest,approach,excursion=r.geometry()
    with np.load(DATA/'route.npz',allow_pickle=False) as f:
        masks,images=f['masks'],f['images']
    for j,(cam,ap,phase) in enumerate(product(range(12),range(2),range(2))):
        vis=masks[cam,phase]
        img=images[phase]
        ctx={}
        plans={}
        def lookup(where,obs,side):
            key=vis[np.array(where[-4:])].tobytes()
            if key not in ctx:
                ctx[key]=r.view(vis[np.array(where[-4:])],img)
            view=ctx[key]
            sig,tiles,_=view
            label=sig[obs[-1]]
            key2=(key,label,side)
            if key2 not in plans:
                policies=r.compile_query(view,label,side,q)
                # An analyst may try all individual addresses on this one history.
                if policies['mean'][0]=='single':
                    p=plan(r.GRAPH,tiles,sig==label,(r.CUT[:,[side]]>42).astype(int))
                    options=[('single',42,l,d[:,0]) for l,d in enumerate(p.deadlines)]
                else:
                    options=[policies['mean']]
                plans[key2]=policies,options
            policies,options=plans[key2]
            ans={}
            for name in ('per_ray','matched','mean','packed'):
                ans[name]=r.execute(tiles,policies[name],obs)[:2]
            ans['any_tile']=max(r.execute(tiles,z,obs)[:2] for z in options)
            return ans
        def trace(row,sign,name,cn):
            t=0
            where=list(approach[ap])+[rest]
            times=[]
            log=[]
            while len(times)<4 and t+8<=r.TIME:
                side=(sign+len(times))%2
                opts=lookup(where,row[t:t+4],side)
                h,n=opts[name]
                if name=='per_ray':
                    cn.update(epochs=1,at_rest=int(opts['per_ray'][0]==40),
                              actual_ok=int(r.CUT[row[t+3],side]>40))
                    for label,(g,used) in opts.items():
                        cn[label+'_reads']+=used
                        cn[label+'_success']+=int(g>40)
                        cn[label+'_wins']+=int(g>0 and h<0)
                        cn[label+'_losses']+=int(h>0 and g<0)
                log.append((t,len(times),h,n))
                if h>0:
                    assert r.CUT[row[t+3],side]>h
                    times.append(t)
                    t+=8
                    where.extend(excursion[side,(h-40)//2])
                else:
                    t+=2
                    where.extend([rest,rest])
            return log,times
        for motion in (0,1):
            paths,signs=r.disturbances(j,motion)
            cn=agg[cam,motion]
            for row,sgn in zip(paths,signs):
                s=int(sgn)
                ceiling=timely(row,s)
                cn.update(n=1,oracle=int(paths_result(ceiling)),visits_bound=len(ceiling))
                traces={k:trace(row,s,k,cn) for k in ('per_ray','matched','mean')}
                for a,(log,v) in traces.items():
                    cn[a+'_finish']+=int(paths_result(v))
                    cn[a+'_visits']+=len(v)
                    assert len(v)<=len(ceiling)
                    assert all(i>=j for i,j in zip(v,ceiling))
                for u,w in [('mean','per_ray'),('matched','per_ray'),('mean','matched')]:
                    z=totals[cam,motion,u,w]
                    la,va=traces[u]
                    lb,vb=traces[w]
                    z['n']+=1
                    diff=next(((a,b) for a,b in zip(la,lb) if a[2]!=b[2]),None)
                    if diff is None:
                        assert va==vb
                        z['same_schedule']+=1
                        continue
                    (t,x,h1,r1),(s2,y,h2,r2)=diff
                    assert (t,x)==(s2,y)
                    side='first' if h1>0 else 'second'
                    z[side+'_advance']+=1
                    z[side+'_skip']+=int(r1!=r2)
                    z[side+'_visit'+str(x+1)]+=1
                    if len(va)==len(vb)==4:
                        z[side+'_both_done']+=1
                    elif len(va)<4 and len(vb)<4:
                        z[side+'_both_fail']+=1
                    else:
                        z[side+('_win' if len(va)==4 else '_lose')]+=1
                    z[side+'_rejoin']+=int(bool(set(enumerate(va)) & set(enumerate(vb)) -
                                              set(enumerate(va[:x]))))
                    z['extra_visits']+=len(va)-len(vb)
                    z['outside_bound']+=int(len(ceiling)<4)
            old=[d for d in records(DATA/'route.csv') if int(d['camera'])==cam and int(d['persistent'])==motion and int(d['tau_ms'])==q]
            if ap==phase==1:
                for d in old:
                    a=d['method']
                    if a in traces:
                        assert cn[a+'_finish']==int(d['complete']) and cn[a+'_visits']==int(d['visits'])
                    if a=='per_ray':
                        assert cn['epochs']==int(d['attempts']) and cn['per_ray_reads']==int(d['reads'])
        if ap==phase==1: print(cam,flush=True)
    return [dict(camera=c,persistent=k,**z) for (c,k),z in agg.items()],[
        dict(camera=c,persistent=k,a=u,b=w,**z) for (c,k,u,w),z in totals.items()]

def report(rows,keys):
    groups=defaultdict(Counter)
    for x in rows:groups[tuple(x[k] for k in keys)].update({k:int(v) for k,v in x.items() if k not in ('camera',*keys)})
    for k,v in groups.items(): print(k,dict(v))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true')
    a=p.parse_args()
    rows,pairs=run()
    check_csv(DATA/'bridge.csv',rows,a.write)
    check_csv(DATA/'divergence.csv',pairs,a.write)
    report(rows,['persistent'])
    report(pairs,['persistent','a','b'])
