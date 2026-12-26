"""Partition the main matched routes by the first acquisition disagreement.

Records describe complete runs, including subsequent replanning. The two
controllers retain their own observations after the first divergence.
"""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from itertools import product

from compare import check_csv
from credit import load_camera
from fixtures import DATA, records
from joint import SPLITS
from rounds import Planner, run, attainable
from route import disturbances, min_gap, XY
from task_stats import bounds, fmt

PANELS=('newpaths','newviews')
KINDS=('same','read_while_clear','skip_while_blocked','different_address')
FIELDS=('runs','wins','losses','both_done','both_miss','joint_reads','separate_reads',
        'different_action','different_dispatch','opens','take_new','wait_instead',
        'same_action_wins','same_action_losses','take_new_wins','take_new_losses')


def compare_traces(x,y):
    """x is Joint and y is Separate. Each trace contains only realized branches."""
    u=sum(z[8]>0 for z in x)
    v=sum(z[8]>0 for z in y)
    w=int(u==4 and v<4)
    l=int(u<4 and v==4)
    result=Counter(dict.fromkeys(FIELDS,0))
    result.update(runs=1,wins=w,losses=l,both_done=int(u==v==4),both_miss=int(max(u,v)<4),
                  joint_reads=sum(z[6]>=0 for z in x),separate_reads=sum(z[6]>=0 for z in y))
    for a,b in zip(x,y):
        # Time, remaining visits, side, slack, credits and freely available sides.
        assert a[:6]==b[:6] and a[10]==b[10]
        if a[6]==b[6]:
            assert a[7:]==b[7:]
            continue
        before=a[5]
        if a[6]<0:
            assert not before and b[6]>=0 and a[9] is None
            kind='skip_while_blocked'
        elif b[6]<0:
            assert before and len(before)==1 and a[1]%2==0
            kind='read_while_clear'
        else:
            assert not before
            kind='different_address'
        change=a[9]!=b[9]
        new=bool(before) and a[9] is not None and a[9] not in before
        result.update(different_action=int(change),different_dispatch=int(a[8:10]!=b[8:10]),
                      take_new=int(new),wait_instead=int(a[9] is None and b[9] is not None),
                      same_action_wins=w*int(not change),same_action_losses=l*int(not change),
                      take_new_wins=w*int(new),take_new_losses=l*int(new))
        return kind,result
    assert x==y and w+l==0
    return 'same',result


class Observer(Planner):
    def choose(self,key,n,r,w,b,name):
        k,book=super().choose(key,n,r,w,b,name)
        self.actions.append((key,book))
        return k,book


def block(args):
    split,i,phase=args
    p=Observer(load_camera('shift' if split=='newviews' else 'repeat',i,phase))
    seed,runs=SPLITS[split]
    rows=[]
    for ap,m in product(range(2),repeat=2):
        paths,signs=disturbances(4*i+2*ap+phase,m,seed,runs)
        c={k:Counter(dict.fromkeys(FIELDS,0)) for k in KINDS}
        for arr,s in zip(paths,signs):
            row=arr.tolist()
            sign=int(s)
            upper=attainable(row,sign)
            checked=set()
            def check(t,a,h):
                if (t,a,h) not in checked:
                    assert min_gap(XY[arr[t:t+9]],a,h)>2
                    checked.add((t,a,h))
            def trace(k):
                p.actions=[]
                logs=run(p,row,sign,ap,2,k,check,True)
                assert int(sum(z[8]>0 for z in logs)==4)<=upper
                assert len(logs)==len(p.actions)
                return logs,p.actions
            x,px=trace('limited')
            y,py=trace('separate')
            kind,v=compare_traces(x,y)
            for j,(a,b) in enumerate(zip(x,y)):
                assert px[j][0]==py[j][0]
                if a[6]==b[6]:continue
                if kind=='read_while_clear':
                    from rounds import legal
                    post=px[j][1][a[7]][1]
                    v['opens']=int(bool(set(legal(post[-1],a[1],a[2],42))-set(a[5])))
                    assert v['take_new']<=v['opens']
                break
            c[kind].update(v)
        for k in KINDS:
            rows.append(dict(split=split,camera=i,phase=phase,approach=ap,persistent=m,
                             first=k,**c[k]))
    print(*args,flush=True)
    return rows


def summary():
    results=[]
    for split in PANELS:
        seen=set()
        by=defaultdict(Counter)
        cams=defaultdict(lambda:defaultdict(Counter))
        for r in records(DATA/f'first_{split}.csv'):
            k=r['first']
            g=tuple(r[s] for s in ('camera','phase','approach','persistent'))
            assert (g,k) not in seen and k in KINDS and r['split']==split
            seen.add((g,k))
            z=Counter({f:int(r[f]) for f in FIELDS})
            assert z['runs']==sum(z[t] for t in ('both_done','both_miss','wins','losses'))
            assert 0<=z['take_new']<=z['opens']<=z['runs']
            assert z['different_action']<=z['different_dispatch']<=z['runs']
            if k=='same':assert z['wins']==z['losses']==z['different_dispatch']==0
            by[g].update(z)
            cams[k][int(g[0])].update(z)
        assert len(seen)==96*len(KINDS)
        for r in records(DATA/f'pair_{split}.csv'):
            if r['method'] not in ('limited','separate') or r['cap']!='2':continue
            g=tuple(r[s] for s in ('camera','phase','approach','persistent'))
            z=by[g]
            joint=r['method']=='limited'
            assert int(r['runs'])==z['runs']==512
            assert int(r['done'])==z['both_done']+z['wins' if joint else 'losses']
            assert int(r['reads'])==z['joint_reads' if joint else 'separate_reads']
            if joint:
                assert int(r['win_separate'])==z['wins']
                assert int(r['loss_separate'])==z['losses']
        for k in KINDS:
            z=Counter()
            d=[]
            for i in range(12):
                a=cams[k][i]
                d.append(a['wins']-a['losses'])
                z.update(a)
            lo,hi=bounds(d,100/49152)
            results.append(dict(split=split,first=k,**z,net=sum(d),pp=fmt(100*sum(d)/49152),
                                lo=fmt(lo),hi=fmt(hi)))
            print(split,k,z['runs'],z['wins'],z['losses'],sum(d),z['take_new'],fmt(lo),fmt(hi))
    return results


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--jobs',type=int,default=1)
    p.add_argument('--summary',action='store_true')
    p.add_argument('--write',action='store_true')
    args=p.parse_args()
    if not args.summary:
        for split in PANELS:
            work=product((split,),range(12),range(2))
            with ProcessPoolExecutor(max_workers=args.jobs) as pool:
                rows=sum(pool.map(block,work),[])
            check_csv(DATA/f'first_{split}.csv',rows,args.write)
    check_csv(DATA/'first_summary.csv',summary(),args.write)
