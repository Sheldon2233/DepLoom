"""Decompose the change from a pooled replay to known dispatch requests.

Cross two geometries and two deadline definitions on all four-frame walks.
Within each, vary the selection objective and the evaluated requests. Match
the per-ray trigger separately in each comparison. Evaluate acquired bits
by exact enumeration. No trajectories from the controller study are fitted.
"""
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import argparse
import numpy as np

from compare import check_csv, explicit, possible_sets
from fixtures import DATA, plane, plane_model, Scene, records, signature
from envelope import Tile
from route import CUT

OUTWARD=plane_model()[2]

STAGES=('window','fixed_replay','delay','direction','request','dispatch')


def route_scenes():
    from belief import APP,REST
    states,g,_,walks=plane_model()
    with np.load(DATA/'route.npz',allow_pickle=False) as f:
        masks,images=f['masks'],f['images']
    for cam,ap,ph in product(range(12),range(2),range(2)):
        hist=masks[cam,ph,list(APP[ap])+[REST]]
        tiles=tuple(Tile.make(t,str(j),images[ph,:,j,:][:,sel]) for t in range(3)
                    for j,sel in enumerate(hist[t]) if sel.any())
        z=signature(images[ph][:,hist[3]])
        yield Scene('route',str(cam),f'{cam}_{ap}_{ph}',g,states,z,CUT,tiles,walks)


def ray_deadline(ids,cut,flags):
    # For each address, center and direction, the largest deadline certified
    # by one possible visible bit. Sum its margin only at the chosen delays.
    base=cut.min(axis=0)
    out=[]
    for _,(support,_) in enumerate(flags):
        m=support[ids]
        low=np.where(m[:,:,None],cut[:,None,:],81).min(axis=0)
        out.append(np.where(m[:,:,None],low[None,:,:],base).max(axis=1))
    return np.stack(out,axis=1)


def counts(s):
    tags=tuple(sorted(s.tiles,key=Tile.order))
    acc=defaultdict(Counter)
    if not tags:return acc
    supports=possible_sets(s,tags)
    initial=OUTWARD
    labels=s.now[s.sessions[:,-1]]
    for z in np.unique(s.now):
        ids=np.flatnonzero(s.now==z)
        if len(ids)==1:continue
        paths=s.sessions[labels==z]
        for bound,deadline in [('outward',initial),('return',CUT)]:
            if (deadline[ids]==deadline[ids[0]]).all():continue
            base=deadline[ids].min(axis=0)
            gain,full,_=explicit(tags,paths,deadline)
            per=ray_deadline(ids,deadline[ids],supports)
            a=gain.sum(0)
            u=(per-base).sum(0)
            # At a specified delay only requests that fail before the read
            # may contribute to the numerator or denominator.
            blocked=base<=42
            fixed=((gain+base>42)&blocked).sum(0)
            ray=((per>42)&blocked).sum(0)
            archive=((full+base>42)&blocked).sum(0)
            def add(stage,proxy,value,evaluated,denom):
                j=int(proxy.argmax())
                k=int(value.argmax())
                c=acc[bound,stage]
                c['eligible']+=int(denom)
                if proxy[j]:
                    c['reads']+=len(paths)
                    c['ray']+=int(evaluated[j])
                    c['mean']+=int(evaluated[k])
                    c['changed']+=len(paths)*int(j!=k)
                if value[k]:
                    c['unrestricted']+=int(evaluated[k])
                    c['unrestricted_reads']+=len(paths)
            add('window',u.sum(1),a.sum(1),a.sum(1),full.sum())
            add('fixed_replay',u.sum(1),a.sum(1),fixed.sum(1),archive.sum())
            add('delay',ray.sum(1),fixed.sum(1),fixed.sum(1),archive.sum())
            for d in (0,1):
                add('direction',u[:,d],a[:,d],a[:,d],full[:,d].sum())
                add('request',ray[:,d],fixed[:,d],fixed[:,d],archive[d])
                if base[d]<=40:
                    add('dispatch',ray[:,d],fixed[:,d],fixed[:,d],archive[d])
    return acc


def batch(spec):
    family,camera=spec
    scenes=plane if family=='plane' else route_scenes
    result=defaultdict(Counter)
    for s in scenes():
        if int(s.block)!=camera:continue
        for k,v in counts(s).items():result[k].update(v)
    print(family,camera,flush=True)
    return [dict(family=family,camera=camera,bound=bound,selection=k,
                 **{i:result[bound,k][i] for i in
                    ('eligible','ray','mean','reads','changed','unrestricted','unrestricted_reads')})
            for bound,k in product(('outward','return'),STAGES)]


def audit(rows):
    agg=defaultdict(Counter)
    seen=set()
    for r in rows:
        key=(r['family'],r['bound'],r['selection'])
        f=key+(int(r['camera']),)
        assert f not in seen
        seen.add(f)
        v=Counter({k:int(x) for k,x in r.items() if k not in ('camera','family','bound','selection')})
        assert v['changed']<=v['reads'] and v['ray']<=v['eligible'] and v['mean']<=v['eligible']
        if key[2]!='fixed_replay':
            assert v['ray']<=v['mean']<=v['unrestricted']<=v['eligible']
        agg[key].update(v)
    assert len(seen)==432
    z=agg['plane','outward','window']
    assert z['ray']==14025326 and z['mean']==15648344 and z['reads']==2439467
    assert z['eligible']==18431921 and z['unrestricted']==15870540
    assert agg['plane','outward','direction']['unrestricted']==16073430
    for family,bound in product(('plane','route'),('outward','return')):
        by={k:agg[family,bound,k] for k in STAGES}
        assert by['window']['eligible']==by['direction']['eligible']
        assert by['window']['reads']==by['fixed_replay']['reads']
        assert by['fixed_replay']['eligible']==by['delay']['eligible']==by['request']['eligible']
        assert by['dispatch']['eligible']<=by['request']['eligible']
        for s,v in by.items():
            print(family,bound,s,v['eligible'],v['ray'],v['mean'],v['reads'],
                  'pp',round(100*(v['mean']-v['ray'])/v['eligible'],4))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--jobs',type=int,default=1)
    p.add_argument('--write',action='store_true')
    p.add_argument('--summary',action='store_true')
    o=p.parse_args()
    path=DATA/'factorial.csv'
    if o.summary:
        rows=list(records(path))
    else:
        tasks=[(name,i) for name,n in [('plane',24),('route',12)] for i in range(n)]
        with ProcessPoolExecutor(max_workers=o.jobs) as pool:
            rows=sum(pool.map(batch,tasks),[])
        check_csv(path,rows,o.write)
    audit(rows)
