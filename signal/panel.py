"""Run a zero-disagreement experiment. Input/output units are separate fields."""
from pathlib import Path
import argparse
import csv
from itertools import groupby
from time import perf_counter
import numpy as np
from fixtures import (samples, table, actual, RATES, N, MENUS,
                      make_edges, oracle, timing)
from winners import widths, bits, joint_width, labels, pack, unpack
from before_preview import compile_fields
from window import index_edges, decode, direct, snapshot
from sweep import code
from baselines import clipped, center, early_cost, refines


def old_code(cells, raw, d, slots):
    """Encoders have access only to old local IDs and public configuration."""
    pairs = tuple(c.pairs for c in cells)
    size = tuple(len(s) for s in pairs)
    m = tuple(c.nold for c in cells)
    e = index_edges(raw, slots)
    tag = code(size,e,d)
    static = direct(size,e)
    fields = compile_fields(pairs,tag,m)
    side = compile_fields(pairs,static,m)
    plain = compile_fields(pairs,[tuple(z for z,q in a) for a in pairs],m)
    extra = tuple(compile_fields(pairs,clipped(size,e,d,meth),m)
                  for meth in ('feasible','guaranteed','local'))
    return fields, side, plain, *extra


def rx(fields, zq):
    """Map received words and subsequent local previews to representatives."""
    return tuple(inv[q,enc[z]] for (z,q),(enc,inv,*_) in zip(zq,fields,strict=True))


def volume(w):
    return sum(w), (sum(w)+7)//8, sum((x+7)//8 for x in w)


def build_one(block, name, rate, lift, inputs):
    _, _, ph, l = inputs[0]
    scatter, width, p, step, u = l
    cells = [table(p,step,x) for x in ph]
    spans = tuple(c.x for c in cells)
    aligned, d, times = make_edges(p,u,rate,spans,lift)
    slots = MENUS[name]
    enc = old_code(cells,aligned,d,slots)
    depths = [sum(x[2] for x in f) for f in enc]
    # If two contexts differ only at a fixed q, an ambiguity in W
    # requires an ambiguity in the raw symbol or a per-side predicate.
    assert depths[0] <= depths[1] <= depths[2] <= sum(bits(c.nold) for c in cells)
    for k, (field, side, old, feasible, guaranteed, local) in enumerate(zip(*enc)):
        assert (field[2] <= local[2] <= guaranteed[2] <= feasible[2] <=
                side[2] <= old[2] <= bits(cells[k].nold))
    blind = [x[2] for x in enc[0]]
    incid = [x[2] for x in enc[1]]
    res = dict(block=block, width=width, scatter=scatter, pitch=p, step=step, offset=u,
               rate=rate, menu=name, lift=lift, raw=sum(c.raw for c in cells),
               index=sum(bits(c.nold) for c in cells), old=depths[2], side_old=depths[1],
               win_old=depths[0], feasible_old=depths[3], guaranteed_old=depths[4],
               local_old=depths[5], local_packet=volume([x[2] for x in enc[5]])[1],
               local_bytes=volume([x[2] for x in enc[5]])[2],
               old_packet=volume(blind)[1], old_bytes=volume(blind)[2],
               side_packet=volume(incid)[1], side_bytes=volume(incid)[2],
               old_jumps=sum(x[4]>0 for x in enc[0]),
               clique=sum(x[3] == max(x[0])+1 for x in enc[0]),
               oldmax=max(blind), side_max=max(incid))
    rows = []
    for r, tr, phase, layout in inputs:
        assert l == layout and ph == phase
        zq = actual(tr,p,cells)
        ids = tuple(c.index[z] for c,z in zip(cells,zq))
        domains = [c.by_now[q] for c,(_,q) in zip(cells,zq)]
        local_ix = [f.index(x) for f,x in zip(domains,ids)]
        obs = [tuple(c.x[j] for j in a) for c,a in zip(cells,domains)]
        selected = [c.x[j] for c,j in zip(cells,ids)]
        assert all(local_ix[k]==r[11][k] and
                   selected[k]==r[9][k][2][r[11][k]][:2] for k in range(5))
        raw, df, _ = make_edges(p,u,rate,obs,lift)
        assert df==d
        dist = tuple(len(a) for a in obs)
        e = index_edges(raw, slots)
        label = code(dist,e,d)
        side = direct(dist,e)
        counts = widths(label)
        det = widths(side)
        pos = tuple(bits(h) for h in dist)
        assert all(x<=y<=z for x,y,z in zip(counts,det,pos))
        assert all(x<=y for x,y in zip(counts,blind))
        other = [clipped(dist,e,d,m) for m in ('feasible','guaranteed','local')]
        for fine,coarse in zip([side,*other], [*other,label]):
            assert refines(fine,coarse)
        feasible, guaranteed, cheap = map(widths,other)
        minimum = center(dist,e,d)
        assert minimum <= joint_width(label)
        if r[1]==0 or block%113==0:
            assert label == labels(dist, (snapshot(e,y) for y in range(len(slots))), d)
        packet = pack(label,local_ix)
        rep = unpack(label,packet)
        xp = tuple(rx(f,zq) for f in enc)
        # Raw oracle, interval representative and pre-preview fields.
        wins = early = 0
        true = []
        limit = 40+times[d]+120+60*(r[1]%7)-240
        service = 120+r[10]
        todo = list(slots)
        for t in todo:
            target = oracle(p,u,rate,selected,t,lift)
            out = decode(raw,d,rep,t)
            if out!=target or any(decode(aligned,d,decoded,t)!=target for decoded in xp):
                raise ArithmeticError((block,r[1],name,rate,t,label))
            wins += int(times[target]+service+t<=limit)
            early += timing(t,times,target,limit)
            true.append(target)
        # Delaying a launch can only demote a selected path.
        assert true==sorted(true)
        common = dict(n=len(slots), matches=len(slots), return_ids=sum(pos),
                      side=sum(det), win=sum(counts), fixed_packet=len(packet),
                      fixed_bytes=volume(counts)[2], mask_packet=volume(det)[1],
                      mask_bytes=volume(det)[2], mixed=joint_width(label),
                      old=depths[0], load=sum(x>0 for x in counts),
                      upper=max(counts), full=int(sum(counts)==0),
                      corners=int(len(set(true))>2), changed=int(true[0]!=true[-1]),
                      completion=early/len(slots), won=wins/len(slots),
                      direct=bits(len(times)), classes=sum(len(set(x)) for x in label),
                      fast=sum(t!=d for t in true)/len(slots))
        common.update(feasible=sum(feasible), guaranteed=sum(guaranteed), local=sum(cheap),
                      central=minimum, local_pack=volume(cheap)[1], local_load=volume(cheap)[2],
                      pre_feasible=depths[3], pre_guaranteed=depths[4], pre_local=depths[5],
                      pre_side=depths[1], pre_index=depths[2],
                      **early_cost(true,times,todo,limit,service,d))
        assert min(common['completion']-common[q] for q in ('stop','late')) >= -1e-10
        rows.append(common)
    for field in rows[0]:
        if field == 'old':
            continue
        res['avg_'+field] = sum(x[field] for x in rows)/len(rows)
    for k in ('win','side','return_ids','upper','changed','corners','full','fixed_packet','load'):
        res['max_'+k] = max(t[k] for t in rows)
        res['sum_'+k] = sum(t[k] for t in rows)
    return res, rows


def run(panel,dest,limit=1200,menus=('one','six','all'),lift=False):
    if not __debug__:
        raise ValueError("enable assertions")
    start = perf_counter()
    grouped = groupby(samples(panel),key=lambda r:r[0][0])
    dest.mkdir(exist_ok=True,parents=True)
    raw = []
    stem = panel + ('-lift' if lift else '')
    writer = None
    with (dest/(stem+'-layouts.csv')).open('w',encoding='ascii',newline='') as f:
        for b, inputs in grouped:
            if b >= limit:
                break
            jobs = list(inputs)
            assert len(jobs) == N
            for name in menus:
                for rate in RATES:
                    rec, rows = build_one(b,name,rate,int(lift),jobs)
                    if writer is None:
                        writer = csv.DictWriter(f,fieldnames=tuple(rec),lineterminator='\n')
                        writer.writeheader()
                    writer.writerow(rec)
                    keys = list(rows[0])
                    raw.append([[x[k] for k in keys] for x in rows])
            if b%50==0:
                f.flush()
                print(stem,b,round(perf_counter()-start,1),flush=True)
    value = np.asarray(raw).reshape(limit,len(menus),len(RATES),N,-1)
    np.savez_compressed(dest/(stem+'-traces.npz'),fields=np.array(keys),values=value,
                        menus=np.array(menus),rates=np.array(RATES))
    for m, tag in enumerate(menus):
        mu = value[:,m].mean(axis=(0,1,2))
        print(stem,tag,', '.join(f'{k} {v:.4f}' for k,v in zip(keys,mu)))


if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument('panel',choices=['original','fresh'])
    a.add_argument('dest',type=Path)
    a.add_argument('--limit',type=int,default=1200)
    a.add_argument('--menus',nargs='+',choices=MENUS,default=list(MENUS))
    a.add_argument('--lift',action='store_true')
    x = a.parse_args()
    run(x.panel,x.dest,x.limit,x.menus,x.lift)
