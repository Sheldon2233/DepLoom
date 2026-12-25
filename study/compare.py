"""Exact replay, comparison with explicit enumeration and attribution of losses."""
from collections import Counter, defaultdict
import argparse
import csv
import time
import numpy as np

from envelope import minimum, plan, hindsight
from fixtures import DATA, ROOT, bowl, cartons, plane, records

METHODS = ('recent','ties','per_ray','joint','ec2','mean','balanced','minimax')


def check_csv(path, rows, write=False):
    fields = list(dict.fromkeys(k for row in rows for k in row))
    cleaned = [{k:str(row.get(k,0)) for k in fields} for row in rows]
    if write:
        with path.open('w',encoding='utf8',newline='') as f:
            out = csv.DictWriter(f,fieldnames=fields,lineterminator='\n')
            out.writeheader()
            out.writerows(cleaned)
    if list(records(path)) != cleaned:
        raise AssertionError(f"Rows differ from {path.name}")


def relabel(matrix):
    # Encode a tuple of columns without assuming their product fits in int64.
    label = np.zeros(len(matrix),np.int64)
    for c in matrix.T:
        k = label*(int(c.max())+1)+c
        _, label = np.unique(k,return_inverse=True)
        label = label.ravel()
    return label


def support_score(compatible, cut, support):
    table = support[compatible]
    base = cut.min(axis=0)
    end = np.where(table[:,:,None],cut[:,None,:],cut.max()+1).min(axis=0)
    best = np.where(table[:,:,None],end[None,:,:],base).max(axis=1)
    return int((best-base).sum()),int((best.max(axis=0)-base).sum())


def possible_sets(scene,tiles):
    # Geometry-only relation from a historical state to each terminal state.
    reach = [np.eye(scene.graph.sizes[-1],dtype=bool)]
    for t in reversed(range(len(scene.graph.edges))):
        u, v = scene.graph.edges[t]
        mat = np.zeros((scene.graph.sizes[t],len(scene.cut)),bool)
        np.logical_or.at(mat,u,reach[-1][v])
        reach.append(mat)
    reach.reverse()
    pairs = []
    for q in tiles:
        b = q.bits
        cols = np.column_stack((b,~b))
        pat = q.code[:,None] == np.arange(q.patterns)
        # In the released fixtures every node is reachable from the first layer.
        r = reach[q.frame].T & (scene.graph.prefix[q.frame] > 0)[None,:]
        pairs.append((r @ cols,r @ pat))
    return pairs


def coverage_picks(ids, cut, supports):
    result = {'per_ray':-1,'ties':-1,'joint':-1}
    if supports:
        ray = [support_score(ids,cut[ids],s[0]) for s in supports]
        joint = [support_score(ids,cut[ids],s[1])[0] for s in supports]
        if any(p>0 for p,t in ray):
            result['per_ray'] = max(range(len(ray)),key=lambda j:ray[j][0])
            result['ties'] = max(range(len(ray)),key=lambda j:ray[j][::-1])
        if max(joint):
            result['joint'] = int(np.argmax(joint))
    return result


def explicit(tiles,walks,cut):
    """Direct hypothesis enumeration, independent of the graph solver."""
    columns = []
    terminal = cut[walks[:,-1]]
    base = terminal.min(axis=0)
    if not tiles:
        empty = np.zeros((len(walks),1,len(base)),int)
        return empty, empty[:,0], -1
    # Re-create every hypothetical bit vector. A second np.unique over bits
    # makes this check independent of the compact predicted code numbering.
    for q in tiles:
        bits = np.packbits(q.bits[walks[:,q.frame]],axis=1)
        columns.append(relabel(bits))
    complete = relabel(np.column_stack(columns))
    def after(key):
        return minimum(terminal,key,int(key.max())+1)[key] - base
    full = after(complete)
    gain = np.stack([after(key) for key in columns],axis=1)
    if np.any(gain<0) or np.any(gain>full[:,None,:]):
        raise AssertionError("Information nesting failed")
    classes = relabel(full)
    ec = -1
    if classes.max():
        bins = int(classes.max())+1
        def residual(x):
            counts = np.bincount(x*bins+classes,minlength=(x.max()+1)*bins).reshape(-1,bins)
            size = counts.sum(axis=1)
            return int(size@(size**2 - (counts**2).sum(axis=1)))
        ec = min(range(len(tiles)),key=lambda j:residual(columns[j]))
    return gain, full, ec


def enumerate_group(s, ids, walks, policies, m):
    a, full, ec = explicit(m.tiles,walks,s.cut)
    policies['ec2'] = ec
    policies['recent'] = 0 if m.tiles else -1
    policies.update(m.choice)
    totals = a.sum(axis=2,dtype=np.int64)
    by_request = a.max(axis=1).sum(axis=1)
    # Re-rank for a known request with the history still hidden. For path i
    # the gain is a prefix of the unresolved times, so each threshold on
    # its length encodes a different request. Use a separate best q per
    # threshold, holding the current observation fixed throughout.
    known_path = int(a.sum(axis=0).max(axis=0).sum())
    known_both = 0
    for i in range(a.shape[2]):
        upto = int(a[:,:,i].max())
        if upto:
            hists = np.stack([np.bincount(g,minlength=upto+1) for g in a[:,:,i].T])
            known_both += int(np.max(hists[:,::-1].cumsum(axis=1)[:,:upto],axis=0).sum())
    by_history = totals.max(axis=1)
    top = totals.sum(axis=0)
    maxloss = (by_history[:,None]-totals).max(axis=0)
    mask=np.zeros(len(s.cut),bool)
    mask[ids]=True
    ceiling=hindsight(s.graph,mask,m)
    if ceiling!=(int(by_history.sum()),int(by_request.sum())):
        raise AssertionError("Threshold counts disagree with explicit hindsight")
    if m.mass != len(walks):
        raise AssertionError('Incorrect path counts')
    n = len(m.tiles)
    np.testing.assert_array_equal(top[:n],m.totals)
    np.testing.assert_array_equal(maxloss[:n],m.loss)
    for i,tile in enumerate(m.tiles):
        d = m.deadlines[i][tile.code[walks[:,tile.frame]]]
        if not np.array_equal(d-m.base,a[:,i]):
            raise AssertionError('Wrong posterior profile')
    if not (int(top.max()) <= known_path <= known_both <= int(by_request.sum())):
        raise AssertionError("Known-request ordering failed")
    if np.any(by_history>by_request) or np.any(by_request>full.sum(axis=1)):
        raise AssertionError('Inconsistent ceilings')
    stats = Counter(histories=len(walks),groups=1,addresses=n,
                    eligible=int(full.sum()),request_oracle=int(by_request.sum()),
                    history_oracle=int(by_history.sum()),known_path=known_path,known_both=known_both,
                    random_micro=round(int(top.sum())*1_000_000/len(top)))
    if top.max():
        stats.update(active=1,reads=len(walks),active_candidates=n,zero_loss=int(not maxloss.min()),
                     zero_loss_reads=len(walks)*int(not maxloss.min()))
        for k in METHODS:
            j = policies[k]
            loss = int(maxloss[j]) if j >= 0 else int(by_history.max())
            stats[k+'_regret_sum'] = loss
            stats[k+'_regret_weighted'] = len(walks)*loss
            stats[k+'_switch'] = int(j!=m.choice['mean'])
            stats[k+'_unique_best'] = int(j>=0 and top[j]==top.max() and (top==top[j]).sum()==1)
        for u in range(11):
            cost = u*len(walks)*maxloss - (10-u)*top
            j = min(range(n), key=lambda i:(cost[i],-top[i],i))
            stats[f'mix{u}_recovered'] = int(top[j])
            stats[f'mix{u}_regret_weighted'] = len(walks)*int(maxloss[j])
    # Charge the same gate to separate extra reads from better choices.
    if policies['per_ray'] >= 0:
        stats['mean_on_ray_gate'] = int(top.max())
        stats['joint_on_ray_gate'] = int(top[policies['joint']])
        stats['ec2_on_ray_gate'] = int(top[policies['ec2']]) if policies['ec2']>=0 else 0
    else:
        stats['eligible_on_ray_skip'] = int(full.sum())
    for k in METHODS:
        j = policies[k]
        stats[k] = int(top[j]) if j>=0 else 0
        stats[k+'_reads'] = len(walks) if j>=0 else 0
    if stats['mean']!=top.max() or stats['minimax_regret_sum']!=maxloss.min():
        raise AssertionError('Inconsistent optimizer')
    if stats['mean'] < stats['per_ray'] or stats['mean']>stats['history_oracle']:
        raise AssertionError('Inconsistent choice')
    # Motion reweighting conditional on the current observation group.
    # Use all histories, so verification sets are identical across priors.
    moves = np.diff(np.stack([xy[walks[:,i]] for i,xy in enumerate(s.states)],axis=1),axis=1)
    lateral = moves[:,:,-1].sum(axis=1)
    travel = abs(moves).sum(axis=(1,2))
    for name, profile in [('still',-travel),('negative',-lateral),('positive',lateral)]:
        # Each mm changes odds by a factor of 2. The group's total mass is fixed.
        w = np.exp2(profile.astype(float))
        w = w / w.sum() * len(w)
        val = np.rint((w[:,None]*totals).sum(axis=0)*1e6).astype(np.int64)
        stats[name+'_eligible'] = round(float(np.sum(w*full.sum(axis=1)))*1e6)
        stats[name+'_fit'] = int(val.max())
        for k in METHODS:
            stats[name+'_'+k] = int(val[policies[k]]) if policies[k]>=0 else 0
    return stats


def evaluate(scene):
    variable = []
    count = Counter(configurations=1,all_histories=len(scene.sessions))
    for label in np.unique(scene.now):
        ids = np.flatnonzero(scene.now==label)
        if (scene.cut[ids]==scene.cut[ids[0]]).all():
            continue
        variable.append((ids,label))
    if not variable:
        return count
    ordered = tuple(sorted(scene.tiles,key=lambda q:q.order()))
    supports = possible_sets(scene,ordered)
    code = scene.now[scene.sessions[:,-1]]
    for ids, label in variable:
        m = plan(scene.graph,ordered,scene.now==label,scene.cut)
        policies = coverage_picks(ids,scene.cut,supports)
        # The explicit baseline predicts all hypothetical stored returns. No
        # realized reading is passed back to the graph or coverage selectors.
        walks = scene.sessions[code==label]
        count.update(enumerate_group(scene,ids,walks,policies,m))
    return count


def report(name,s):
    d = s['eligible']
    print(name, {k:s[k] for k in ['configurations','groups','addresses','reads','active','zero_loss',
                                'zero_loss_reads','eligible','request_oracle','history_oracle','per_ray','mean']})
    print('Recovery (%)', {k:round(100*s[k]/d,4) for k in METHODS},
          'random',round(s['random_micro']/(10000*d),4))
    print('Mean worst losses', {k:round(s[k+'_regret_weighted']/s['reads'],4) for k in METHODS})
    print('Choice changes vs mean', {k:s[k+'_switch'] for k in METHODS})
    for mode in ('still','negative','positive'):
        print(mode,{k:round(100*s[mode+'_'+k]/s[mode+'_eligible'],3)
                    for k in ('per_ray','joint','ec2','mean','balanced','minimax','fit')})
    print('Gap in pp',np.round(-np.diff([s[k]*100/d for k in
          ['eligible','request_oracle','history_oracle','mean','per_ray']]),4),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true')
    p.add_argument('--case',choices=['bowl','cartons','plane','all'],default='all')
    opts=p.parse_args()
    ref={r['mask']: r for r in records(ROOT/'data/bowl_reference.csv')}
    carton={r['phase']: r for r in records(ROOT/'data/carton_phases.csv')}
    clock=time.perf_counter()
    for case,fn in [('bowl',bowl),('cartons',cartons),('plane',plane)]:
        if opts.case not in (case,'all'):
            continue
        totals=defaultdict(Counter)
        phase=defaultdict(Counter)
        blocks=defaultdict(Counter)
        for s in fn():
            a=evaluate(s)
            if case=='bowl':
                for k,src in [('eligible','eligible'),('per_ray','per_ray'),('joint','joint'),
                              ('ec2','ec2'),('mean','best'),('per_ray_reads','reads')]:
                    if a[k]!=int(ref[s.config][src]):
                        raise AssertionError((s.config,k,a[k],ref[s.config][src]))
            if a['mix0_recovered']!=a['mean'] or a['mix10_recovered']!=a['minimax']:
                raise AssertionError("Endpoint disagreement")
            if case=='cartons':
                phase[s.config.split('_')[0]].update(a)
            totals[s.family].update(a)
            blocks[s.family,s.block].update(a)
        if case=='cartons':
            for phase_id,u in phase.items():
                for k,src in [('eligible','eligible'),('per_ray','per_ray'),('ec2','ec2'),
                              ('per_ray_reads','reads'),('ties','tie_pool')]:
                    assert u[k]==int(carton[phase_id][src]),(phase_id,k)
        for name,t in totals.items():
            report(name,t)
        table=[dict(scene=f,block=b,**vals) for (f,b),vals in blocks.items()]
        check_csv(DATA/(case+'_blocks.csv'),table,opts.write)
        print('Elapsed',round(time.perf_counter()-clock,1),'s',flush=True)


if __name__=='__main__':
    main()
