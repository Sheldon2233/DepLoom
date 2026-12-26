"""A probability-only gate calibrated on development read counts.

See rate-protocol.md. The gate changes when the single candidate is bought.
Each branch, including a skip, still calls the same route action planner.
"""
import argparse
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import product
from compare import check_csv
from credit import load_camera
from fixtures import records
from joint import SPLITS
from route import DATA, XY, disturbances, min_gap
from rounds import Planner, attainable, run, COLS
from task_stats import compare,merge

SAMPLES={'dev':SPLITS['dev'],'repeat':(5112011,512),'shift':(6172013,512)}
GRID=tuple(range(0,151,5))


class Gate(Planner):
    def choose(self,key,n,r,w,b,name):
        if isinstance(name,int):
            score=self.score(key,n,r,w)
            chance=self.details[key,n,r,w][2]
            if b and chance>=name/1000:return score['unlock']
            return score['blind']
        return super().choose(key,n,r,w,b,name)


def block(arg):
    split,cam,ph,k=arg
    counts=defaultdict(Counter)
    p=Gate(load_camera(split,cam,ph))
    seed,runs=SAMPLES[split]
    methods=(*GRID,'limited') if split=='dev' else (k-5,k,k+5,'limited','screen','separate')
    for ap,m in product(range(2),repeat=2):
        a,s=disturbances(cam*4+ap*2+ph,m,seed,runs)
        for i,(arr,sgn) in enumerate(zip(a,s)):
            row,sign=arr.tolist(),int(sgn)
            checked=set()
            def check(t,side,h):
                if (t,side,h) in checked:return
                gap=min_gap(XY[arr[t:t+9]],side,h)
                if gap<=2:raise ValueError((split,cam,ph,ap,m,i,t,side,h,gap))
                checked.add((t,side,h))
            upper=attainable(row,sign)
            values={name:run(p,row,sign,ap,2,name,check) for name in methods}
            for name,v in values.items():
                assert v[0]<=upper and v[2]<=2
                c=counts[ap,m,name]
                c.update(dict(zip(COLS,v)))
                c.update(runs=1,known=upper,breaches=0)
                if split!='dev':
                    for j,u in values.items():
                        c['win_'+str(j)]+=int(v[0]>u[0])
                        c['loss_'+str(j)]+=int(v[0]<u[0])
    print(split,cam,ph,flush=True)
    return [dict(split=split,camera=cam,phase=ph,approach=ap,persistent=m,method=str(name),**v)
            for (ap,m,name),v in counts.items()]


def aggregate(rows,names):
    groups=defaultdict(lambda:defaultdict(Counter))
    seen=set()
    for x in rows:
        split=x['split']
        method=x['method']
        cam,ph,ap,m=[int(x[i]) for i in ('camera','phase','approach','persistent')]
        key=(cam,ph,ap,m,method)
        assert key not in seen
        seen.add(key)
        c=Counter({i:int(j) for i,j in x.items() if i not in
                   ('split','camera','phase','approach','persistent','method')})
        assert c['runs']==SAMPLES[split][1] and not c['breaches']
        assert c['done']<=c['known']<=c['runs'] and c['reads']<=2*c['runs']
        groups[method][cam].update(c)
    assert seen==set(product(range(12),range(2),range(2),range(2),map(str,names)))
    return groups


def calibrate(rows):
    dev=aggregate(rows,(*GRID,'limited'))
    ref=merge(dev['limited'])['reads']
    assert ref==2258
    reads={i:merge(dev[str(i)])['reads'] for i in GRID}
    assert (reads[0],reads[50],reads[100])==(3395,2295,1933)
    return min(GRID,key=lambda i:(abs(reads[i]-ref),i))


def evaluate(opt):
    def panel(split,k):
        f=DATA/f'rate_{split}.csv'
        if opt.summary:return list(records(f))
        args=[(split,cam,ph,k) for cam,ph in product(range(12),range(2))]
        with ProcessPoolExecutor(max_workers=opt.jobs) as pool:
            rows=sum(pool.map(block,args),[])
        check_csv(f,rows,opt.write)
        return rows
    k=calibrate(panel('dev',0))
    print('Read-rate threshold',k/1000,flush=True)
    if opt.calibrate:return
    results=[]
    for split in ('repeat','shift'):
        names=(str(k-5),str(k),str(k+5),'limited','screen','separate')
        g=aggregate(panel(split,k),names)
        for m in ('limited','screen'):
            for j in names:
                if m==j or j=='limited':continue
                z=compare(g[m],g[j],j)
                results.append(dict(split=split,gate=k,method=m,bits=merge(g[m])['visible_bits'],
                                    ref_bits=merge(g[j])['visible_bits'],**z))
                print(split,m,j,*[z[q] for q in ('done','ref_done','reads','ref_reads','wins','losses',
                                                'delta_pp','lo','hi')])
    check_csv(DATA/'rate_pairs.csv',results,opt.write)


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--jobs',type=int,default=1)
    a.add_argument('--summary',action='store_true')
    a.add_argument('--calibrate',action='store_true')
    a.add_argument('--write',action='store_true')
    evaluate(a.parse_args())
