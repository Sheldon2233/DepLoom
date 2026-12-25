"""Measured access costs for a synthetic, densely sampled depth buffer.

Use MuJoCo first-return ranges on a calibrated plane, then sample only
the registered rays in each header. All policies use the same limited
locations, even if dense depth is available after a full decode.
"""
from time import perf_counter_ns
from statistics import median
import argparse
import csv
import platform
import zlib
import numpy as np
import mujoco as mj
from make_plane import CAMS,XML,sample
from fixtures import DATA,plane
from envelope import plan

DEPTH=3
RUNS=8
BATCH=11
SEED=791377
METHODS=('bands_one','bands_all','frame_one','frame_all','batch_all',
         'raw_one','raw_all','bits_one','bits_all')


def raster():
    x=32.25+.5*np.arange(144)
    y=-95.75+.5*np.arange(384)
    xx,yy=np.meshgrid(x,y)
    return np.stack((xx,yy,np.full_like(xx,50)),axis=-1).reshape(-1,3)


def scene_codebook(scene):
    labels=scene.now[scene.sessions[:,-1]]
    label=int(np.bincount(labels).argmax())
    current=scene.now==label
    walks=scene.sessions[labels==label]
    p=plan(scene.graph,scene.tiles,current,scene.cut)
    choice=p.choice['mean']
    if choice<0:
        return None
    keys,whole={},{}
    for j,q in enumerate(p.tiles):
        bits=np.packbits(q.bits,axis=1)
        keys[j]=[row.tobytes() for row in bits]
    for row in walks:
        key=b''.join(keys[j][row[q.frame]] for j,q in enumerate(p.tiles))
        d=scene.cut[row[-1]]
        whole[key]=np.minimum(whole.get(key,d),d)
    q=p.tiles[choice]
    single={key:p.deadlines[choice][z] for key,z in zip(keys[choice],q.code)}
    return p,walks,choice,whole,single,keys


def trials(scene,mask,cam,seed):
    # Header masks, choice, pixel indices and response tables are precomputed.
    program=scene_codebook(scene)
    if program is None:
        return []
    p,walks,j,whole,single,keys=program
    eye=CAMS[cam]
    pts=raster()
    model=mj.MjModel.from_xml_string(XML)
    d=mj.MjData(model)
    norm=np.linalg.norm(pts-eye,axis=1)*.001
    pattern=[]
    for q in p.tiles:
        col=int(q.name)
        # 16 samples at exactly the ray locations of the phase-zero study.
        kk=(np.arange(8)[:,None]*16*144+np.array([48,88])).ravel()
        idx=kk[mask[q.frame,col]]
        goal=norm[col*(128*144)+idx]
        pattern.append((q.frame,col,idx,goal))
    size=128*144
    rows=np.random.default_rng(seed).choice(len(walks),RUNS,replace=False)
    data=[]
    def decode(band,k):
        _,_,index,target=pattern[k]
        return np.packbits(abs(band[index]-target)<1e-7).tobytes()
    for i in rows:
        trace=walks[i]
        raw=[]
        for t in range(DEPTH):
            d.mocap_pos[0]=np.array([-24.,0,0])*((3-t)/3)**2*.001
            d.mocap_pos[1,:2]=scene.states[t][trace[t]]*.001
            mj.mj_forward(model,d)
            ids,diff=sample(model,d,eye,pts,[1,1,1,0,0,0])
            if (ids<0).any():
                raise AssertionError('Unexpected missing depth')
            raw.append(np.ascontiguousarray(norm+diff,dtype='<f4').reshape(3,size))
        raw=np.stack(raw)
        t,c,_,_=pattern[j]
        def raw_one():
            return single[decode(raw[t,c],j)]
        def raw_all():
            return whole[b''.join(decode(raw[f,b],k) for k,(f,b,_,_) in enumerate(pattern))]
        def z(x):
            return zlib.compress(x.tobytes(),level=1)
        bands=[[z(b) for b in frame] for frame in raw]
        frames=[z(frame) for frame in raw]
        batch=z(raw)
        def array(payload):
            return np.frombuffer(zlib.decompress(payload),dtype='<f4')
        def bands_one():
            return single[decode(array(bands[t][c]),j)]
        def bands_all():
            return whole[b''.join(decode(array(bands[f][b]),k) for k,(f,b,_,_) in enumerate(pattern))]
        def frame_one():
            return single[decode(array(frames[t]).reshape(3,size)[c],j)]
        def frame_all():
            contents=[array(f).reshape(3,size) for f in frames]
            return whole[b''.join(decode(contents[f][b],k) for k,(f,b,_,_) in enumerate(pattern))]
        def batch_all():
            contents=array(batch).reshape(3,3,size)
            return whole[b''.join(decode(contents[f,b],k) for k,(f,b,_,_) in enumerate(pattern))]
        # Store bytes separately and batched. Their extraction cost belongs
        # to ingestion and is outside the retrospective lookup benchmark.
        coded=[decode(raw[f,b],k) for k,(f,b,_,_) in enumerate(pattern)]
        assert all(coded[k]==keys[k][trace[q.frame]] for k,q in enumerate(p.tiles))
        a=memoryview(coded[j])
        b=memoryview(b''.join(coded))
        def bits_one():
            return single[a.tobytes()]
        def bits_all():
            return whole[b.tobytes()]
        functions=dict(bands_one=bands_one,bands_all=bands_all,frame_one=frame_one,
                       frame_all=frame_all,batch_all=batch_all,raw_one=raw_one,
                       raw_all=raw_all,bits_one=bits_one,bits_all=bits_all)
        costs=dict(bands_one=len(bands[t][c]),bands_all=sum(len(bands[f][k]) for f,k,_,_ in pattern),
                   frame_one=len(frames[t]),frame_all=sum(map(len,frames)),batch_all=len(batch),
                   raw_one=4*len(pattern[j][2]),raw_all=4*sum(len(v) for _,_,v,_ in pattern),
                   bits_one=len(a),bits_all=len(b))
        expected=(bits_one(),bits_all())
        assert np.all(expected[0]<=expected[1])
        for name,fn in functions.items():
            np.testing.assert_array_equal(fn(),expected[name.endswith('all')])
        # Bind a single trace per timing experiment. No closures escape this
        # iteration. The next trace uses newly simulated ranges.
        runs={key:[] for key in METHODS}
        rng=np.random.default_rng(int(i)+seed)
        loops={key:100 if key.startswith('bits') else (8 if key.startswith('raw') else 1) for key in METHODS}
        for _ in range(BATCH):
            for name in rng.permutation(METHODS):
                func=functions[name]
                n=loops[name]
                start=perf_counter_ns()
                for _ in range(n):
                    func()
                runs[name].append((perf_counter_ns()-start)/1000/n)
        for k,values in runs.items():
            data.append(dict(camera=cam,index=int(i),addresses=len(pattern),selected=j,
                             storage=k,payload_bytes=costs[k],loops=loops[k],
                             median_us=round(median(values),4),
                             **{f'batch{n}_us':round(x,4) for n,x in enumerate(values)}))
    return data


def report(data):
    print("Median and 95th percentile across per-trace medians (us), median encoded bytes")
    for k in METHODS:
        rows=[r for r in data if r['storage']==k]
        print(k,len(rows),np.percentile([float(r['median_us']) for r in rows],[50,95]),
              median(int(r['payload_bytes']) for r in rows))


def run():
    out=[]
    with np.load(DATA/'plane.npz',allow_pickle=False) as f:
        ids,masks=f['ids'],f['visibility']
    for i,s in enumerate(plane()):
        if not s.config.endswith('_0_0'):
            continue
        cam=int(s.block)
        np.testing.assert_array_equal(ids[i],[cam,0,0])
        vals=trials(s,masks[i],cam,SEED+cam)
        print('Camera',cam,len(vals)//len(METHODS),'matched histories',flush=True)
        out.extend(vals)
    return out


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--save',action='store_true')
    args=parser.parse_args()
    print('Python',platform.python_version(),'NumPy',np.__version__,'MuJoCo',mj.__version__,'zlib',zlib.ZLIB_RUNTIME_VERSION)
    rows=run()
    report(rows)
    if args.save:
        with (DATA/'storage.csv').open('w',newline='',encoding='utf8') as f:
            w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
            w.writeheader()
            w.writerows(rows)
