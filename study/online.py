"""Time selection, access and verification together on the dense-depth cases.

Keep the motion graph, ray memberships, predicted codes and geometry in
memory. Repeat the pre-read decision for every timed query. The full-read
alternative skips selection. No lookup table keyed by the current observation
or by the realized history is used. Run on an otherwise idle CPU.
"""
import argparse
import csv
from statistics import median
from time import perf_counter_ns
import zlib

import numpy as np
import mujoco as mj

from fixtures import DATA,plane,records
from make_plane import XML,CAMS,sample
from storage import raster,scene_codebook,DEPTH,SEED,RUNS,BATCH
from compare import support_score,possible_sets
from speed import by_graph,by_index,make_index
from envelope import plan


def samples(scene,mask,cam):
    ref=scene_codebook(scene)
    if ref is None:
        return []
    p,walks,winner,all_lookup,one_lookup,known=ref
    assert all((prefix>0).all() for prefix in scene.graph.prefix)
    g,cut,tiles=scene.graph,scene.cut,p.tiles
    current=scene.now==scene.now[walks[0,-1]]
    ids=np.flatnonzero(current)
    saved=make_index(g,tiles)
    supports=possible_sets(scene,tiles)
    def rays():
        scores=[support_score(ids,cut[ids],s[0])[0] for s in supports]
        return int(np.argmax(scores)) if max(scores) else -1
    def mean():
        return int(by_graph(g,tiles,current,cut).argmax())
    def index():
        return int(by_index(saved,current,cut).argmax())
    assert mean()==index()==winner
    # Calibration, ray indices and detector model stay fixed across histories.
    eye=CAMS[cam]
    points=raster()
    norm=np.linalg.norm(points-eye,axis=1)*.001
    size=128*144
    spec=[]
    groups=[[] for _ in g.edges]
    for j,q in enumerate(tiles):
        col=int(q.name)
        idx=(np.arange(8)[:,None]*16*144+np.array([48,88])).ravel()[mask[q.frame,col]]
        spec.append((q.frame,col,idx,norm[col*size+idx]))
        groups[q.frame].append(j)
    match=[{k:q.bits[i] for i,k in enumerate(known[j])} for j,q in enumerate(tiles)]
    # A code identifies every modeled state consistent with a response.
    support=[]
    for j,q in enumerate(tiles):
        support.append({k:np.all(q.bits==bits,axis=1) for k,bits in match[j].items()})
    model=mj.MjModel.from_xml_string(XML)
    d=mj.MjData(model)
    out=[]
    for ix in np.random.default_rng(SEED+cam).choice(len(walks),RUNS,replace=False):
        trace=walks[ix]
        raw=[]
        for t in range(DEPTH):
            d.mocap_pos[0]=np.array([-24.,0,0])*((3-t)/3)**2*.001
            d.mocap_pos[1,:2]=scene.states[t][trace[t]]*.001
            mj.mj_forward(model,d)
            labels,diff=sample(model,d,eye,points,[1,1,1,0,0,0])
            assert (labels>=0).all()
            raw.append(np.ascontiguousarray(norm+diff,dtype='<f4').reshape(3,size))
        raw=np.stack(raw)
        payload=[[zlib.compress(b.tobytes(),level=1) for b in frame] for frame in raw]
        def extract(j,band):
            _,_,idx,target=spec[j]
            return np.packbits(abs(band[idx]-target)<1e-7).tobytes()
        def compressed(j):
            f,c,_,_=spec[j]
            return extract(j,np.frombuffer(zlib.decompress(payload[f][c]),dtype='<f4'))
        def dense(j):
            f,c,_,_=spec[j]
            return extract(j,raw[f,c])
        coded=[memoryview(dense(j)) for j in range(len(tiles))]
        def bits(j):
            return coded[j].tobytes()
        for j,q in enumerate(tiles):
            assert bits(j)==known[j][trace[q.frame]]==compressed(j)
        whole=all_lookup[b''.join(bits(j) for j in range(len(tiles)))]
        assert (whole>=one_lookup[bits(winner)]).all()

        def filter_after(get,j):
            # j=None reads the whole archive. j=-1 skips. All first-layer
            # states are possible. A single read may start in its own layer,
            # since every vertex in this fixture has a feasible prefix.
            if j==-1:
                return cut[ids].min(axis=0)
            start=0 if j is None else tiles[j].frame
            live=np.ones(g.sizes[start],bool)
            for t in range(start,len(g.edges)):
                for k in groups[t]:
                    if j is None or k==j:
                        key=get(k)
                        if key not in support[k]:
                            return None
                        live &= support[k][key]
                a,b=g.edges[t]
                live=np.bincount(b[live[a]],minlength=g.sizes[t+1])>0
            end=cut[live&current]
            return end.min(axis=0) if len(end) else None

        # The general graph pass also returns regret and posterior deadlines.
        def comprehensive(get):
            fresh=plan(g,tiles,current,cut)
            j=fresh.choice['mean']
            packet=get(j)
            row=np.unpackbits(np.frombuffer(packet,dtype=np.uint8))[:tiles[j].bits.shape[1]]
            return fresh.verify(j,row)
        def controller(kind,get):
            if kind=='regret':
                return comprehensive(get)
            return filter_after(get,choices[kind]())
        choices={'all':lambda:None,'ray':rays,'mean':mean,'index':index}
        access={'bands':compressed,'raw':dense,'bits':bits}
        keys=[(fmt,rule) for fmt in access for rule in (*choices,'regret')]
        expected={'all':whole,'mean':one_lookup[bits(winner)]}
        ray=rays()
        expected['ray']=p.base if ray==-1 else p.verify(ray,match[ray][bits(ray)])
        expected['index']=expected['regret']=expected['mean']
        for fmt,rule in keys:
            np.testing.assert_array_equal(controller(rule,access[fmt]),expected[rule])
        rng=np.random.default_rng(SEED+cam+int(ix)+936)
        timings={k:[] for k in keys}
        for repeat in range(BATCH):
            for k in rng.permutation(len(keys)):
                fmt,rule=keys[k]
                getter=access[fmt]
                start=perf_counter_ns()
                result=controller(rule,getter)
                timings[fmt,rule].append((perf_counter_ns()-start)/1000)
                np.testing.assert_array_equal(result,expected[rule])
        for (fmt,rule),vals in timings.items():
            j=None if rule=='all' else (ray if rule=='ray' else winner)
            n=len(tiles) if j is None else int(j>=0)
            end=expected[rule]
            out.append(dict(camera=cam,index=int(ix),storage=fmt,rule=rule,
                reads=n,base_a=p.base[0],base_b=p.base[1],end_a=end[0],end_b=end[1],
                median_us=median(vals),**{f'batch{k}_us':v for k,v in enumerate(vals)}))
    return out


def report(data):
    ref=list(records(DATA/'storage.csv'))
    paired={(r['camera'],r['index']) for r in ref}
    for fmt in ('bands','raw','bits'):
        full=None
        for rule in ('all','ray','mean','index','regret'):
            a=[r for r in data if r['storage']==fmt and r['rule']==rule]
            b={(str(r['camera']),str(r['index'])):r for r in a}
            assert set(b)==paired and len(b)==len(a)==184
            if full is None:
                full=b
            times=[float(r['median_us']) for r in a]
            faster=sum(float(b[k]['median_us'])<float(full[k]['median_us']) for k in paired)
            recovered=sum(int(r['end_'+i])-int(r['base_'+i]) for r in a for i in ('a','b'))
            print(fmt,rule,*np.percentile(times,[50,95]).round(3),faster,'faster',
                  recovered,'additional requests before charging time',flush=True)


def run():
    rows=[]
    with np.load(DATA/'plane.npz',allow_pickle=False) as f:
        ids,masks=f['ids'],f['visibility']
    for i,s in enumerate(plane()):
        if s.config.endswith('_0_0'):
            cam=int(s.block)
            np.testing.assert_array_equal(ids[i],[cam,0,0])
            rows.extend(samples(s,masks[i],cam))
            print('camera',cam,flush=True)
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--save',action='store_true',help='Replace online.csv with new local timings')
    p.add_argument('--report',action='store_true',help='Check the existing measurements instead')
    args=p.parse_args()
    if args.report and args.save:
        p.error('Choose a report or a new run.')
    file=DATA/'online.csv'
    rows=list(records(file)) if args.report else run()
    report(rows)
    if args.save:
        with file.open('w',encoding='utf8',newline='') as h:
            w=csv.DictWriter(h,list(rows[0]),lineterminator='\n')
            w.writeheader()
            w.writerows(rows)
