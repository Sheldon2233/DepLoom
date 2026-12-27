"""Replan the fixed and adaptive two-read policies using only message classes.

Each query returns the field for its own site. Costs and time are identical
to the archived two-read experiment. Use exact integer-weight comparisons
to order plans by expected success, number of reads, time and address.
"""
from pathlib import Path
from math import lcm
import argparse
from itertools import groupby
from time import perf_counter
import numpy as np
from fixtures import samples, RATES, SLOTS, N, make_edges, table, actual, motion
from window import code as full, direct, index_edges, decode
from partial import code, before
from before_preview import compile_fields
from winners import partition, widths, bits
from baselines import refines, clipped


def preparation(row,tr,ph,layout):
    _,_,p,s,u = layout
    cells = [table(p,s,q) for q in ph]
    zq = actual(tr,p,cells)
    inds = [c.by_now[q] for c,(_,q) in zip(cells,zq)]
    laws = [tuple(c.mass[k] for k in idx) for c,idx in zip(cells,inds)]
    domains = [tuple(c.x[k] for k in idx) for c,idx in zip(cells,inds)]
    observed = [idx.index(c.index[point]) for idx,c,point in zip(inds,cells,zq)]
    assert observed == list(row[11])
    return domains, laws, observed, zq, inds


def ahead(ph,layout,rate):
    _,_,p,s,u = layout
    cells = [table(p,s,q) for q in ph]
    domains = [c.x for c in cells]
    lengths = [len(c.x) for c in cells]
    edges,d,_ = make_edges(p,u,rate,domains)
    e = index_edges(edges,SLOTS)
    pairs = [c.pairs for c in cells]
    groups = [tuple(q for z,q in seq) for seq in pairs]
    tags = before(lengths,e,d,groups)
    fields = compile_fields(pairs,tags,[c.nold for c in cells])
    return fields,cells


def codes(sizes,raw,d):
    menu = index_edges(raw,SLOTS)
    anytime = code(sizes,menu,d)
    complete = full(sizes,menu,d)
    # State-dependent clocks. Taking a first reply at 52 allows at
    # most one reply. At 64 the other endpoint may also be present.
    one = code(sizes,index_edges(raw,[52]),d,1)
    two = code(sizes,index_edges(raw,[64]),d,2)
    known = tuple(partition(zip(x,y)) for x,y in zip(one,two))
    # Known uses both singleton and pair contexts at 64, plus
    # singleton contexts at 52. This is a sufficient code for the task.
    side = direct(sizes,index_edges(raw,[52,64]))
    assert refines(anytime,known) and refines(side,known)
    assert refines(clipped(sizes,menu,d,'local'),anytime)
    assert refines(anytime,complete)
    return (complete,anytime,known,side)


def compressed(classes,domains,laws,ids):
    bank = []
    for group,states,weights,z in zip(classes,domains,laws,ids,strict=True):
        reps = []
        counts = [0]*(max(group)+1)
        for tag,state,w in zip(group,states,weights,strict=True):
            if counts[tag]==0:
                reps.append(state)
            counts[tag] += int(w)
        # All IDs have been canonicalized in first-occurrence order.
        if len(reps)!=len(counts) or not min(counts):
            raise ValueError("codebook")
        bank.append((reps,counts,group[z]))
    return bank


def replan(bank,prior,p,u,rate,deadline):
    """Use posterior mass of each message, never the hidden state within it."""
    domains = [[base]+reps for base,(reps,_,_) in zip(prior,bank)]
    edges,d,times = make_edges(p,u,rate,domains)
    totals = [sum(w) for _,w,_ in bank]
    den = lcm(*totals)
    laws = [[x*(den//n) for x in w] for (_,w,_),n in zip(bank,totals)]
    scores = [[max(0,min(241,deadline-t-tt+1)) for tt in times] for t in [40,52,64]]
    x = [0]*len(bank)
    w0 = decode(edges,d,x,40)
    stop = (scores[0][w0]*den**2,0,-(40+times[w0])*den**2)
    fix = adapt = stop
    fpath = apath = (-1,-1,w0)
    for i,law in enumerate(laws):
        fixed = [[0,0,0] for _ in bank]
        nexts = []
        value = [0,0,0]
        for a,prob in enumerate(law):
            x[i] = a+1
            w1 = decode(edges,d,x,52)
            halt = (scores[1][w1]*den,-den,-(52+times[w1])*den)
            best,move = halt,(-1,w1)
            for j,law2 in enumerate(laws):
                if i==j:
                    continue
                gain = dur = 0
                for b,q in enumerate(law2):
                    x[j] = b+1
                    win = decode(edges,d,x,64)
                    gain += scores[2][win]*q
                    dur += (64+times[win])*q
                    if b==bank[j][2]:
                        seen = win
                x[j] = 0
                buy = (gain,-2*den,-dur)
                choice = max(halt,buy)
                if a==bank[i][2]:
                    nexts.append((j,seen) if buy>halt else (-1,w1))
                if choice > best:
                    best,move = choice,(j,seen)
                for k in range(3):
                    fixed[j][k] += prob*choice[k]
            for k in range(3):
                value[k] += prob*best[k]
            if a==bank[i][2]:
                branch = move
        x[i] = 0
        if tuple(value)>adapt:
            adapt,apath = tuple(value),(i,*branch)
        for j in range(len(bank)):
            if j!=i and tuple(fixed[j])>fix:
                fix,fpath = tuple(fixed[j]),(i,*nexts[j-int(j>i)])
    return [(v[0]/(241*den**2),v[1]/(-den**2),act) for v,act in ((fix,fpath),(adapt,apath))]


def run(dest,limit=1200,cohort="original"):
    if not __debug__:
        raise ValueError("run with assertions enabled")
    start = perf_counter()
    archive = Path(__file__).resolve().parents[1]/"data"/"fork"/"retimed"
    dest.mkdir(parents=True,exist_ok=True)
    obs = []
    check = cohort=="original"
    if check:
        with np.load(archive/'confirm-blocks.npz') as original:
            audit = {k:original[k] for k in original.files}
        reference = {}
        for rate in RATES:
            with np.load(archive/f'job-planar-{rate}.npz') as stored:
                reference[rate] = {k:stored[k] for k in stored.files}
    for b,seq in groupby(samples(cohort),key=lambda t:t[0][0]):
        if b>=limit:
            break
        cases = list(seq)
        _,_,phase,layout = cases[0]
        _,width,p,s,u = layout
        jobs = [preparation(*q) for q in cases]
        for rate in RATES:
            first = len(obs)
            fields,cells = ahead(phase,layout,rate)
            for (row,_,_,_), (domains,laws,observed,zq,inds) in zip(cases,jobs,strict=True):
                runid = b*N+row[1]
                priors = [(a,c) for a,c,_ in row[9]]
                raw,d,times = make_edges(p,u,rate,domains)
                ranks = motion(p,u,rate)[0]
                sizes = tuple(map(len,domains))
                complete,anytime,known,side = codes(sizes,raw,d)
                early = tuple(partition(f[0][c.pairs[k][0]] for k in seq)
                              for f,c,seq in zip(fields,cells,inds))
                assert refines(early,anytime)
                hist = tuple(bits(k) for k in sizes)
                costs = [hist, widths(side), widths(known), widths(anytime),
                         tuple(f[2] for f in fields), widths(complete)]
                tlimit = 40+times[d]+120+60*(row[1]%7)-240
                bank = compressed(known,domains,laws,observed)
                plans = replan(bank,priors,p,u,rate,tlimit)
                result = dict(width=width,complete=sum(costs[-1]),anytime=sum(costs[3]),
                              known=sum(costs[2]),side=sum(costs[1]),ahead=sum(costs[4]),
                              fragile=int(not refines(complete,anytime)),
                              raw=sum(hist), peak=max(costs[3]))
                for pol,(val,er,(i,j,w)) in zip(('fixed','adaptive'),plans):
                    ask = [k for k in (i,j) if k>=0]
                    t = 40+12*len(ask)+times[w]
                    g = ranks.index(w)
                    g = g if g<4 else -1
                    win = int(t+120+row[10]<=tlimit)
                    if check:
                        ref = reference[rate]
                        got = (i,j,g,t,win)
                        expected = tuple(int(ref[pol+'_'+a][runid]) for a in ('i','j','g','t','win'))
                        assert got==expected,(b,row[1],rate,pol,got,expected)
                    for k,price in zip(('raw','side','known','anytime','ahead'),costs):
                        result[pol+'_'+k] = sum(price[a] for a in ask)
                    result.update({pol+'_value':val, pol+'_expected_reads':er,
                                   pol+'_success':win, pol+'_reads':len(ask),
                                   pol+'_i':i,pol+'_j':j,pol+'_route':g,pol+'_time':t})
                obs.append(result)
            if check:
                for pol in ('fixed','adaptive'):
                    for col,measure in [('p','value'),('win','success'),('read','reads')]:
                        target = float(audit[f'planar_{rate}_{pol}_{col}'][b])
                        total = sum(x[pol+'_'+measure] for x in obs[first:])
                        assert abs(target-total)<1e-8,(total,target,b,pol,measure)
        if b%100==0:
            print(cohort,b,round(perf_counter()-start,1),flush=True)
    keys = tuple(obs[0])
    a = np.array([list(entry.values()) for entry in obs]).reshape(limit,len(RATES),N,-1)
    np.savez_compressed(dest/('policy-'+cohort+'.npz'),values=a,fields=np.array(keys),rates=np.array(RATES))
    print(dict(zip(keys,map(float,a.mean(axis=(0,1,2))))))


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('dest',type=Path)
    parser.add_argument('--limit',type=int,default=1200)
    parser.add_argument('--panel',choices=['original','fresh'],default='original')
    arg = parser.parse_args()
    run(arg.dest,arg.limit,arg.panel)
