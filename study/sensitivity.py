"""Control sensitivity to transaction time and predicted motion law."""
import argparse
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import product

from compare import check_csv
from control import TOL
from credit import load_camera
from fixtures import records
from joint import SPLITS
from rounds import Planner, run, COLS, attainable, legal, sides
from route import DATA, XY, disturbances, min_gap
from task_stats import compare

MODES=tuple((t,'mix') for t in (0,2,4,20,40))+((2,'uniform'),(2,'persistent'))
NAMES=('weighted','order','blind','separate','prob055','screen','limited')


class Sweep(Planner):
    """Share physical predictions. Change the mixture at decision time only."""
    def reset(self,tau,prior):
        self.h=40+tau
        self.prior=prior
        self.cached={}

    def menu_at(self,key,n,r,w):
        total,pos,opts=self.partition(key)
        if self.prior=='mix':
            def condition(p):return p
        else:
            idx=int(self.prior=='persistent')
            z=float(total[idx].sum())
            assert z>0
            def condition(p):
                q=p.copy()
                q[1-idx]=0.
                q[idx]/=z
                return q
        now=legal(key[-1],n,r,40)
        always,best=self.branch(n,r,w,key[-1],40,condition(total),pos)
        def action(a,g,h):return (h if a is not None else 0,g,a)
        def skip(a):return -1,{None:action(a,key[1:],40)}
        free=skip(best[1])
        order=skip(always[1])
        instant=skip(now[0] if now else None)
        no=dict(weighted=instant,order=order,blind=free,separate=free,
                prob055=free,screen=free,limited=free)
        yes=no.copy()
        mx=0.
        value=best[0]
        if len(now)==len(sides(n,r)):return no,yes
        for k,branches in opts:
            u=0.
            for z0,count,s,p in branches:
                if set(legal(s[-1],n,r,self.h))-set(now):
                    u+=float(condition(p).sum())
            if u<=TOL:continue
            reactive,go,plan={},{},{}
            v=0.
            for z0,count,s,p in branches:
                allowed=legal(s[-1],n,r,self.h)
                a,b=self.branch(n,r,w,s[-1],self.h,condition(p),pos)
                go[z0]=action(a[1],s,self.h)
                plan[z0]=action(b[1],s,self.h)
                reactive[z0]=action(allowed[0] if allowed else None,s,self.h)
                v+=b[0]
            if u>mx+TOL:
                mx=u
                if not now:
                    yes.update(weighted=(k,reactive),order=(k,go),separate=(k,plan))
                yes['prob055']=(k,plan) if u>=.055 else free
                yes['screen']=(k,plan) if v>best[0]+.01+TOL else free
            if v>value+TOL:
                value=v
                yes['limited']=(k,plan)
        if value<=best[0]+.01+TOL:yes['limited']=free
        return no,yes

    def choose(self,key,n,r,w,b,name):
        tag=key,n,r,w
        if tag not in self.cached:self.cached[tag]=self.menu_at(*tag)
        return self.cached[tag][int(b>0)][name]


def block(args):
    split,cam,ph=args
    p=Sweep(load_camera('shift' if split=='newviews' else 'repeat',cam,ph))
    seed,runs=SPLITS[split]
    totals=defaultdict(Counter)
    rows=[]
    for ap,m in product(range(2),repeat=2):
        paths,signs=disturbances(cam*4+ap*2+ph,m,seed,runs)
        for row,sign in zip(paths,signs):
            x=row.tolist()
            rows.append((x,int(sign),ap,m,attainable(x,int(sign)),XY[row],set()))
    for t,prior in MODES:
        p.reset(t,prior)
        for row,sign,ap,m,upper,positions,verified in rows:
            def check(at,side,h):
                z=at,side,h
                if z not in verified:
                    assert min_gap(positions[at:at+9],side,h)>2
                    verified.add(z)
            vals={k:run(p,row,sign,ap,2,k,check) for k in NAMES}
            for k,v in vals.items():
                assert v[0]<=upper and v[2]<=2
                c=totals[t,prior,ap,m,k]
                c.update(dict(zip(COLS,v)))
                c.update(runs=1,known=upper,breaches=0)
                for j,u in vals.items():
                    c['win_'+j]+=int(v[0]>u[0])
                    c['loss_'+j]+=int(v[0]<u[0])
    print(*args,flush=True)
    return [dict(split=split,camera=cam,phase=ph,approach=ap,persistent=m,
                 tau=t,prior=prior,method=k,**v) for (t,prior,ap,m,k),v in totals.items()]


def summary():
    results=[]
    for split in ('newpaths','newviews'):
        g=defaultdict(lambda:defaultdict(Counter))
        def key(r):
            return int(r['camera']),int(r['phase']),int(r['approach']),int(r['persistent']),r['method']
        base={key(r):r for r in records(DATA/f'pair_{split}.csv') if r['cap']=='2'}
        seen=set()
        for r in records(DATA/f'sensitivity_{split}.csv'):
            cam,ph,ap,m,k=key(r)
            mode=int(r['tau']),r['prior']
            uid=mode,key(r)
            assert uid not in seen and mode in MODES and k in NAMES and r['split']==split
            seen.add(uid)
            if (mode==(2,'mix') and k!='prob055') or (k=='blind' and mode[1]=='mix'):
                assert all(r[i]==base[key(r)][i] for i in (*COLS,'known','runs')),(uid,k)
            z={i:int(v) for i,v in r.items() if i not in ('split','method','prior','camera','phase','approach','persistent','tau')}
            assert z['runs']==512 and not z['breaches'] and z['reads']<=2*z['runs']
            for group in ('both',str(m)):g[mode,group,k][cam].update(z)
        assert len(seen)==96*len(MODES)*len(NAMES)
        for mode in MODES:
            for group in ('both','0','1'):
                a=g[mode,group,'limited']
                for j in NAMES[:-1]:
                    v=compare(a,g[mode,group,j],j)
                    results.append(dict(split=split,tau=mode[0],prior=mode[1],pop=group,method='limited',**v))
                    if group=='both' and j in ('weighted','separate','prob055'):
                        print(split,*mode,j,*[v[i] for i in ('done','ref_done','reads','ref_reads','delta_pp','lo','hi')])
    return results


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--jobs',type=int,default=1)
    a.add_argument('--write',action='store_true')
    a.add_argument('--summary',action='store_true')
    opt=a.parse_args()
    if not opt.summary:
        for split in ('newpaths','newviews'):
            tasks=[(split,i,j) for i,j in product(range(12),range(2))]
            with ProcessPoolExecutor(max_workers=opt.jobs) as pool:
                rows=sum(pool.map(block,tasks),[])
            check_csv(DATA/f'sensitivity_{split}.csv',rows,opt.write)
    check_csv(DATA/'sensitivity_pairs.csv',summary(),opt.write)
