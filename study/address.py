"""Exchange the tile selector inside a fixed acquisition and action policy.

All variants pay whenever the full policy would pay in their own state, then
choose from the same eligible list. See address-protocol.md for interpretation.
"""
from collections import Counter,defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import product
import argparse
import numpy as np

from belief import adj, mask, CLEAR
from compare import check_csv, relabel
from control import TOL
from coupled import W, indices, supported
from credit import load_camera
from direct import contingency, edges, objective
from fixtures import records
from forecast import priors
from joint import SPLITS
from policy import Controller
from rounds import legal, run, sides, attainable, COLS
from route import DATA, CUT, XY, disturbances
from task_stats import compare, merge

ALTS=('recent','ray','ties','count','prob','ec','direct','ec_prior','direct_prior')
NAMES=('limited',*ALTS)


def class_ids(c,key,targets):
    i,*layers=key
    ids=indices(layers[-1])
    ids=ids[np.logical_and.reduce([supported(g)[W[k,ids]] for k,g in enumerate(layers[:3])])]
    codes={k:tile.code[W[t,ids]] for k,(t,_,tile,_) in enumerate(c.live[i])}
    full=relabel(np.stack(list(codes.values()),axis=1))
    groups=np.zeros(int(full.max())+1,dtype=int)
    for a in targets:
        ok=np.ones(len(groups),bool)
        np.logical_and.at(ok,full,CUT[W[3,ids],a]>42)
        groups[ok]|=1<<a
    groups[groups==0]=4
    regions,labels=np.unique(groups[full],return_inverse=True)
    # The conditional mixture is proportional to an integer mass. Legal
    # degrees divide 60. Each of the three transitions also has denominator 5
    # in the persistent process. Use exact Python integers for edge products.
    scale=2*len(XY)*300**3
    mass=priors()[0][:,ids].sum(0)*scale
    weights=np.rint(mass).astype(np.int64)
    np.testing.assert_allclose(mass,weights,rtol=0,atol=1.e-6)
    return ids,codes,regions.tolist(),labels.ravel(),weights


def scores(c,key,targets,k,info):
    ids,codes,regions,labels,weights=info
    f,_,tile,_=c.live[key[0]][k]
    z=codes[k]
    table=contingency(z,labels,len(regions))
    prior=np.zeros_like(table)
    np.add.at(prior,(z,labels),weights)
    qty=prob=0
    hit=np.zeros(len(table),bool)
    for a in targets:
        ok=np.ones(len(table),bool)
        np.logical_and.at(ok,z,CUT[W[3,ids],a]>42)
        hit|=ok
    qty=int(hit[z].sum())
    prob=int(weights[hit[z]].sum())
    assert qty and prob
    good={a:0 for a in targets}
    for column in tile.bits.T:
        for b in (column,~column):
            v=mask(b)&key[f+1]
            for d in range(f+1,4):v=adj(v)&key[d+1]
            for a in targets:
                if not v&~CLEAR[a,42]:good[a]|=v
    ray=sum(x.bit_count() for x in good.values())
    rank=dict(recent=0,ray=ray,ties=(sum(bool(x) for x in good.values()),ray),count=qty,prob=prob)
    for suff,tab in (('',table),('_prior',prior)):
        rank['ec'+suff]=-sum(sum(row)*edges(row) for row in tab.tolist())
        rank['direct'+suff]=-objective(tab,regions)
    return rank


class Exchange(Controller):
    def __init__(self,cam):
        super().__init__(cam)
        self.basic={}
        self.front={}
        self.ranks={}
        self.log=Counter()

    def choices(self,key,n,r,w):
        free,positions,opts=self.partition(key)
        now=legal(key[-1],n,r,40)
        targets=tuple(a for a in sides(n,r) if a not in now)
        book={}
        vals={}
        for k,options in opts:
            if not any(set(legal(s[-1],n,r,42))&set(targets) for _,_,s,_ in options):continue
            plan={}
            value=0.
            for z,num,s,pr in options:
                u,plan[z]=self.utility(s,42,n,r,w,pr,positions)
                value+=u
            book[k]=(k,plan)
            vals[k]=value
        assert book
        tag=key,targets
        if tag not in self.ranks:
            info=class_ids(self.cam,key,targets)
            self.ranks[tag]={k:scores(self.cam,key,targets,k,info) for k in book}
        ranks=self.ranks[tag]
        assert set(book)==set(ranks)
        best={m:max(book,key=lambda k:ranks[k][m]) for m in ALTS}
        result={m:book[j] for m,j in best.items()}
        j=self.basic[key,n,r,w,True][0]
        assert j in book and max(vals.values())-vals[j]<=TOL
        assert book[j]==self.basic[key,n,r,w,True]
        tied=sum(abs(x-vals[j])<=TOL for x in vals.values())
        log=Counter(paid=1,multiple=int(len(book)>1),all_tie=int(tied==len(book)>1),
                    strict=int(len(book)>1 and tied==1))
        for m,h in best.items():
            log['different_'+m]=int(j!=h)
            log['lower_'+m]=int(vals[j]>vals[h]+TOL)
        return result,log

    def choose(self,key,n,r,w,b,name):
        tag=key,n,r,w,bool(b)
        if tag not in self.basic:self.basic[tag]=super().choose(key,n,r,w,b,'limited')
        result=self.basic[tag]
        if result[0]<0:return result
        if tag not in self.front:self.front[tag]=self.choices(key,n,r,w)
        answers,log=self.front[tag]
        if name=='limited':
            self.log.update(log)
            return result
        return answers[name]


def block(args):
    from route import min_gap
    split,cam,ph=args
    p=Exchange(load_camera('shift' if split=='newviews' else 'repeat',cam,ph))
    seed,runs=SPLITS[split]
    totals=defaultdict(Counter)
    for ap,m in product(range(2),range(2)):
        paths,signs=disturbances(cam*4+ap*2+ph,m,seed,runs)
        p.log.clear()
        for arr,sg in zip(paths,signs):
            row=arr.tolist()
            sign=int(sg)
            seen=set()
            def check(t,side,h):
                if (t,side,h) in seen:return
                assert min_gap(XY[arr[t:t+9]],side,h)>2
                seen.add((t,side,h))
            upper=attainable(row,sign)
            vals={k:run(p,row,sign,ap,2,k,check) for k in NAMES}
            for name,v in vals.items():
                assert v[0]<=upper and v[2]<=2
                c=totals[ap,m,name]
                c.update(dict(zip(COLS,v)))
                c.update(runs=1,known=upper,breaches=0)
                for j,x in vals.items():
                    c['win_'+j]+=int(v[0]>x[0])
                    c['loss_'+j]+=int(v[0]<x[0])
        assert p.log['paid']==totals[ap,m,'limited']['reads']
        totals[ap,m,'limited'].update(p.log)
    print(split,cam,ph,flush=True)
    return [dict(split=split,camera=cam,phase=ph,approach=ap,persistent=m,method=k,**r)
            for (ap,m,k),r in totals.items()]


def summary():
    output=[]
    for split in ('newpaths','newviews'):
        g=defaultdict(lambda:defaultdict(Counter))
        seen=set()
        def key(r):return tuple(int(r[i]) for i in ('camera','phase','approach','persistent'))
        main={key(r):r for r in records(DATA/f'pair_{split}.csv') if r['method']=='limited' and r['cap']=='2'}
        for r in records(DATA/f'address_{split}.csv'):
            name=r['method']
            u=key(r)
            assert (u,name) not in seen and r['split']==split
            seen.add((u,name))
            z=Counter({k:int(x) for k,x in r.items() if k not in
                       ('camera','phase','approach','persistent','method','split')})
            assert z['runs']==512 and not z['breaches'] and z['reads']<=2*z['runs']
            if name=='limited':
                assert all(r[f]==main[u][f] for f in (*COLS,'runs','known'))
                assert z['paid']==z['reads'] and z['multiple']<=z['paid']
            g[name][u[0]].update(z)
        assert len(seen)==96*len(NAMES)
        ref=merge(g['limited'])
        print(split,[ref[k] for k in ('paid','multiple','all_tie','strict')])
        for name in ALTS:
            v=compare(g['limited'],g[name],name)
            output.append(dict(split=split,method='limited',multiple=ref['multiple'],
                          all_tie=ref['all_tie'],strict=ref['strict'],
                          changed=ref['different_'+name],lower=ref['lower_'+name],**v))
            print(name,*[v[k] for k in ('ref_done','ref_reads','wins','losses','delta_pp','lo','hi')],
                  ref['different_'+name],ref['lower_'+name])
    return output


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs',type=int,default=1)
    parser.add_argument('--write',action='store_true')
    parser.add_argument('--summary',action='store_true')
    opt=parser.parse_args()
    if not opt.summary:
        for split in ('newpaths','newviews'):
            jobs=[(split,i,t) for i,t in product(range(12),range(2))]
            with ProcessPoolExecutor(max_workers=opt.jobs) as pool:
                results=sum(pool.map(block,jobs),[])
            check_csv(DATA/f'address_{split}.csv',results,opt.write)
    check_csv(DATA/'address_pairs.csv',summary(),opt.write)
