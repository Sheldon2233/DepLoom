"""Repeated wait / authorize episodes. Finite state controller and moving disk.

At each decision the selector sees the current signature and historical masks.
If it waits, two fresh exposures enter a rolling four-frame buffer. The tool
stays at rest after the approach. Memory controls retain previous evidence.
Every selector sees the same motion, geometry and latency sequence for an
episode. We stop an episode at the first release or the horizon.
"""
import argparse
from collections import Counter, defaultdict
from types import SimpleNamespace
import numpy as np
from envelope import Tile, plan
from fixtures import DATA, plane_model, signature
from compare import check_csv, possible_sets, coverage_picks, explicit

ROUNDS = 6
PER_CONFIG = 128
KEY = 73103
RULES = ('now','recent','per_ray','joint','ec2','mean','matched','balanced','minimax','all',
         'remember','stream','memory_ray','memory_mean')
# A request arrives every 80 ms. New exposures every 40 ms. A dispatch made
# at the bound of 80 ms takes precedence over requesting the next decision.


def draw(seed):
    _, graph, cut, walks = plane_model()
    rng = np.random.default_rng(seed)
    first = walks[rng.integers(len(walks),size=PER_CONFIG)]
    u,v = graph.edges[0]
    degree = np.bincount(u)
    dest = v[u.argsort(kind='stable')]
    start = degree.cumsum()-degree
    frames = list(first.T)
    for _ in range(2*(ROUNDS-1)+6):
        row = frames[-1]
        nxt = dest[start[row]+rng.integers(degree[row])]
        frames.append(nxt)
    path = rng.integers(0,2,size=PER_CONFIG)
    # The profile is specified, independent of computation or the selected rule.
    delay = rng.integers(40,81,size=(PER_CONFIG,ROUNDS))
    return np.stack(frames,axis=1),path,delay


def masks_at(v,t):
    return v[np.minimum(np.arange(4)+2*t,3)]


def compile_view(masks, image):
    _, graph, cut, walks = plane_model()
    current = signature(image.reshape(len(cut),-1)[:,masks[-1].ravel()])
    tiles = []
    for t in range(3):
        for j,m in enumerate(masks[t]):
            if m.any():
                tiles.append(Tile.make(t,str(j),image[:,j,:][:,m]))
    tiles = tuple(sorted(tiles,key=Tile.order))
    return current,tiles,possible_sets(SimpleNamespace(cut=cut,graph=graph),tiles)


def solve_view(view,code,axis):
    _,graph,allcut,allwalks=plane_model()
    cut = allcut[:,[axis]]
    current,tiles,supports = view
    ids=np.flatnonzero(current==code)
    common = int(cut[ids].min())
    if common==cut[ids].max():
        return (common,None,None)
    decision=plan(graph,tiles,current==code,cut)
    choices=coverage_picks(ids,cut,supports)
    walks=allwalks[current[allwalks[:,-1]]==code]
    _, _, choices['ec2'] = explicit(tiles,walks,cut)
    choices['recent'] = 0 if tiles else -1
    choices.update(decision.choice)
    choices["matched"] = choices["mean"] if choices["per_ray"] >= 0 else -1
    return (common,choices,decision)


def apply(view,compiled,actual,axis):
    current,tiles,_=view
    _,graph,cut,walks=plane_model()
    common,choices,p=compiled
    if p is None:
        return {k:(common,0) for k in RULES}
    result={'now':(common,0)}
    for k,j in choices.items():
        if j<0:
            result[k]=(common,0)
        else:
            q=tiles[j]
            measured=q.bits[actual[q.frame]]
            post=p.verify(j,measured)
            if post is None:
                raise ValueError('Missing return')
            result[k]=(int(post[0]),1)
    # Filter every layer after all addresses have been fixed.
    ok=[np.ones(n,bool) for n in graph.sizes]
    ok[-1] = current==current[actual[-1]]
    for q in tiles:
        ok[q.frame] &= q.code==q.code[actual[q.frame]]
    for t,(a,b) in enumerate(graph.edges):
        ok[t+1] &= np.bincount(b[ok[t][a]],minlength=len(ok[t+1]))>0
    full = int(cut[ok[-1],axis].min())
    result['all']=(full,len(tiles))
    if any(not (common<=d<=full<=cut[actual[-1],axis]) for d,n in result.values()):
        raise AssertionError("A read excluded the true state")
    return result


def memory_setup(v,image):
    """For repeated decisions keep old observations, including earlier optional reads."""
    signatures = tuple(signature(image.reshape(len(image),-1)[:,m.ravel()]) for m in v)
    menu = []
    for t in range(3):
        vis=masks_at(v,t)
        candidates = []
        for frame in range(3):
            # Previous decision exposures (one step of 80 ms) are already known.
            if t>0 and frame==1:
                continue
            for j,m in enumerate(vis[frame]):
                if m.any():
                    candidates.append(Tile.make(frame,str(j),image[:,j,:][:,m]))
        menu.append(tuple(sorted(candidates,key=Tile.order)))
    return signatures,menu


def advance(row,vectors,mode):
    """Propagate the exact set of viable states, no retrospective queries."""
    _,graph,cut,_=plane_model()
    a,b=graph.edges[0]
    live=np.ones(len(cut),bool)
    result=[]
    for i,u in enumerate(row[:3+2*ROUNDS-1]):
        if i:
            live=np.bincount(b[live[a]],minlength=len(cut))>0
        decision=i>=3 and (i-3)%2==0
        if mode=='stream' or decision:
            code=vectors[min(i,3)]
            live &= code==code[u]
        if decision:
            result.append(cut[live].min(axis=0))
    return result


def memory_action(previous,key,t,axis,row,vectors,menu,mode,cache):
    """Condition a rolling four-frame query on all earlier acquired information.

    Keep the reachable set at the oldest layer plus constraints at the next
    three layers. Dropping an old layer resets positive prefix weights to one.
    This preserves exact support, with a uniform prior on surviving suffixes.
    """
    _,graph,cut,_=plane_model()
    a,b=graph.edges[0]
    n=len(cut)
    if previous is None:
        allowed=np.ones((4,n),bool)
        observed=set()
    else:
        old,read=previous
        allowed=np.ones((4,n),bool)
        live=old[0].copy()
        for i in (1,2):
            live=(np.bincount(b[live[a]],minlength=n)>0)&old[i]
        allowed[0]=live
        allowed[1]=old[3]
        observed={(i-2,name) for i,name in read if i>=2}
    u=row[2*t:2*t+4]
    now=vectors[3]
    allowed[3]=now==now[u[3]]
    live=allowed[0].copy()
    for i in range(1,4):
        live=(np.bincount(b[live[a]],minlength=n)>0)&allowed[i]
    lower=int(cut[live,axis].min())
    state=(allowed,observed)
    if lower==cut[live,axis].max():
        return lower,0,state
    idx=(key,mode,axis,min(t,2),frozenset(observed),np.packbits(allowed).tobytes())
    if idx not in cache:
        edges=[]
        for i in range(3):
            take=allowed[i][a]&allowed[i+1][b]
            edges.append((a[take],b[take]))
        sub=type(graph).make(graph.sizes,edges)
        choices=[q for q in menu[min(2,t)] if (q.frame,q.name) not in observed]
        narrow=cut[:,[axis]]
        p=plan(sub,choices,live,narrow)
        pick=p.choice['mean']
        if mode=='memory_ray':
            supports=possible_sets(SimpleNamespace(cut=cut,graph=sub),p.tiles)
            pick=coverage_picks(np.flatnonzero(live),narrow,supports)['per_ray']
        if pick<0:
            cache[idx]=None
        else:
            q=p.tiles[pick]
            cache[idx]=(q,p.deadlines[pick][:,0])
    answer=cache[idx]
    if answer is None:
        return lower,0,state
    q,post=answer
    pattern=q.code[u[q.frame]]
    allowed[q.frame] &= q.code==pattern
    observed.add((q.frame,q.name))
    end=int(post[pattern])
    assert lower<=end<=cut[u[-1],axis]
    return end,1,state


def min_distance(row,t,axis,h):
    """Distance over the 120 ms motion, disk center interpolated every ms."""
    xy=plane_model()[0][0]
    now=3+2*t
    samples=xy[row[now:now+6]]
    u=np.arange(121)
    clock=h+u
    track=np.stack([np.interp(clock,40*np.arange(6),col) for col in samples.T],axis=-1)
    move=(0.5-0.5*np.cos(np.pi*u/120))[:,None]*np.array([18,22*(2*axis-1)])
    return float(np.linalg.norm(move-track,axis=1).min()-41)


def run():
    with np.load(DATA/'plane.npz',allow_pickle=False) as f:
        ids,masks,pred=(f[k] for k in ('ids','visibility','predicted'))
    counts=defaultdict(Counter)
    views={}
    answers={}
    memory={}
    setup={}
    for j,((cam,offset,phase),v) in enumerate(zip(ids,masks)):
        if j%48==0:
            print("Configuration",j,flush=True)
        motion,path,delay=draw(KEY+j)
        mesh=(phase,v.tobytes())
        if mesh not in setup:
            setup[mesh]=memory_setup(v,pred[phase,1])
        vectors,menu=setup[mesh]
        for n,row in enumerate(motion):
            axis=path[n]
            active=set(RULES)
            rounds=Counter()
            reads=Counter()
            finish={}
            hit={}
            saved=defaultdict(lambda:None)
            streaming={k:advance(row,vectors,k) for k in ("remember","stream")}
            for t in range(ROUNDS):
                vis=masks_at(v,t)
                key=(phase,vis.tobytes())
                if key not in views:
                    views[key]=compile_view(vis,pred[phase,1])
                view=views[key]
                actual=row[2*t:2*t+4]
                code=int(view[0][actual[-1]])
                query=(key,code,axis)
                if query not in answers:
                    answers[query]=solve_view(view,code,axis)
                status=apply(view,answers[query],actual,axis)
                for rule in ('remember','stream'):
                    status[rule]=(int(streaming[rule][t][axis]),0)
                for rule in ('memory_ray','memory_mean'):
                    if rule in active:
                        expiry,reads_now,saved[rule]=memory_action(
                            saved[rule],mesh,t,axis,row,vectors,menu,rule,memory)
                        status[rule]=(expiry,reads_now)
                # Counterfactual order relations must hold on synchronized
                # rollouts. At each step a complete stream has every bit
                # any remaining selector could have requested.
                if any(status[rule][0] > status["stream"][0] for rule in active):
                    raise AssertionError("Streaming lost a compatible observation")
                for rule in ('memory_ray','memory_mean'):
                    if rule in active and status[rule][0]<status["remember"][0]:
                        raise AssertionError("Forgetting an earlier decision observation")
                h=int(delay[n,t])
                clearance=None
                for k in list(active):
                    bound,cost=status[k]
                    reads[k]+=cost
                    rounds[k]+=1
                    if h<bound:
                        finish[k]=80*t+h
                        if clearance is None:
                            clearance=min_distance(row,t,axis,h)
                        hit[k]=int(clearance<=2)
                        active.remove(k)
                if not active:
                    break
            for k in RULES:
                deadline=80*ROUNDS
                result=int(k in finish)
                u=counts[cam,k]
                u.update(episodes=1,first=int(rounds[k]==1 and result),released=result,
                         attempts=rounds[k],reads=reads[k],breaches=hit.get(k,0),
                         extra_exposures=rounds[k]+2 if k=="stream" else 0,
                         capped_ms=finish.get(k,deadline),
                         paired_better=int(finish.get(k,deadline)<finish.get('per_ray',deadline)),
                         paired_worse=int(finish.get(k,deadline)>finish.get('per_ray',deadline)),
                         extra_vs_memory_ray=int(k in finish and 'memory_ray' not in finish),
                         missed_vs_memory_ray=int('memory_ray' in finish and k not in finish),
                         extra_release=int(k in finish and 'per_ray' not in finish),
                         missed_release=int('per_ray' in finish and k not in finish))
    return [dict(camera=cam,method=k,**a) for (cam,k),a in counts.items()]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write',action='store_true')
    args=p.parse_args()
    rows=run()
    check_csv(DATA/'episodes.csv',rows,args.write)
    for k in RULES:
        summary = Counter()
        for r in rows:
            if r['method']==k:
                summary.update({x:v for x,v in r.items() if x not in ('camera','method')})
        print(k,dict(summary),'release %',round(100*summary['released']/summary['episodes'],3),
              'capped ms',round(summary['capped_ms']/summary['episodes'],3),flush=True)
        assert summary['breaches']==0


if __name__=='__main__':
    main()
