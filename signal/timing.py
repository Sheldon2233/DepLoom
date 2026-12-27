"""Compare public-table compilation times, separately from service time."""
import argparse
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from random import Random
import numpy as np
from query import generate, prepare, FRESH, KINDS
from aggregate import save, numeric
from window import Edge, snapshot, code
from sweep import code as quick
from winners import labels


def planning(inputs,out,exe,repeat=3):
    rows=[]
    d=[np.load(inputs/f'{x}-fresh-2{end}.npz') for x,end in
       [('bits','-12'),('open','-12'),('prefix','')]]
    keys=('b21','free21','prefix')
    trials=[]
    with TemporaryDirectory() as tmp:
        src=Path(tmp)/'timing.in';dest=Path(tmp)/'scores.csv'
        prepare(src,generate('fresh',1200),FRESH,2,30.5)
        for rep in range(repeat):
            with src.open('rb') as f,dest.open('wb') as g:
                subprocess.run([str(exe.resolve()),'2'],stdin=f,stdout=g,check=True)
            z=numeric(dest)
            assert len(z['block'])==1200*4*3
            speed=np.empty((4,3,2,1200))
            for k,menu in enumerate(KINDS):
                for m,tag in enumerate(keys):
                    pick=(z['kind']==k)&(z['method']==m)
                    idx=np.nonzero(pick)[0]
                    assert np.array_equal(z['block'][idx],np.arange(1200))
                    assert np.array_equal(z['id'][idx],np.arange(1200)%21)
                    for x,y in [('p','expected'),('er','reads')]:
                        v=d[m][tag+'_'+x][np.arange(1200),np.arange(1200)%21,k]
                        np.testing.assert_allclose(v,z[y][idx],atol=1.e-8,rtol=0)
                    speed[k,m]=np.array([z['setup_us'][idx],z['solve_us'][idx]])
            trials.append(speed)
    med=np.median(trials,axis=0)/1000
    for k,menu in enumerate(KINDS):
        for m,tag in enumerate(keys):
            a,b=med[k,m]
            rows.append([menu,tag,1200,repeat,np.median(a),np.median(b),
                         *np.percentile(a+b,[50,90,95,99,100]),int(np.sum(a+b>40))])
    save(out/'timing.csv','menu method n repetitions setup_ms solve_ms p50_ms p90_ms p95_ms p99_ms max_ms over40',rows)


def sweep(out):
    rows=[]
    for num in (4,16,64):
        for clocks in (6,61,601):
            rng=Random(832+num)
            n=[32]*(num+1)
            def side():
                return tuple(int(rng.random()*(clocks+1))-1 for z in range(32))
            ranks=rng.sample(range(num),num)
            e=tuple(Edge(x,side(),side()) for x in ranks)
            def each():
                return labels(n,(snapshot(e,t) for t in range(clocks)),num)
            def regular():
                return code(n,e,num)
            def once():
                return quick(n,e,num)
            assert each()==regular()==once()
            for name,method in [('by_slot',each),('per_route',regular),('sweep',once)]:
                elapsed=[]
                for t in range(5):
                    start=perf_counter_ns()
                    method()
                    elapsed.append((perf_counter_ns()-start)/1.e6)
                rows.append((num,32,clocks,name,np.median(elapsed)))
    save(out/'sweep.csv','gaps symbols clocks method median_ms',rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('inputs',type=Path)
    parser.add_argument('out',type=Path)
    parser.add_argument('exe',type=Path)
    args=parser.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    planning(args.inputs,args.out,args.exe)
    sweep(args.out)
