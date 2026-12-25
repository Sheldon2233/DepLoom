"""Registration-offset stress. The self-occlusion mask stays calibrated.

The disk center may be shifted in the observation model by -2, 0 or +2 mm
along y at all four exposures. Actions and true centers stay in the robot
frame. Unknown-offset verification treats the offset as a constant latent
variable. It is never supplied the realized offset.
"""
import argparse
from collections import Counter, defaultdict
import numpy as np
from envelope import Graph, Tile, plan
from fixtures import DATA, plane_model, signature, enumerate_paths
from compare import check_csv

def lift(graph, k):
    edges = []
    for t,(a,b) in enumerate(graph.edges):
        edges.append(tuple(np.concatenate([v+off*graph.sizes[t+i] for off in range(k)])
                           for i,v in enumerate((a,b))))
    return Graph.make([n*k for n in graph.sizes], edges)


def codes(bits):
    # Pack fixed-width bit rows into opaque byte keys.
    return [row.tobytes() for row in np.packbits(bits,axis=1)]


def evaluate(masks, pred, choices, graph, cut, walks):
    k = len(choices)
    n = len(cut)
    now = masks[3].ravel()
    bitmaps = pred.reshape(3,n,-1)[:,:,now]
    label = [codes(a) for a in bitmaps]
    table = label[choices[0]][:] if k==1 else sum((label[i] for i in choices),[])
    groups = defaultdict(list)
    for idx, z in enumerate(table):
        groups[z].append(idx)
    states = np.tile(cut,(k,1))
    headers = []
    for t in range(3):
        for j, keep in enumerate(masks[t]):
            if keep.any():
                bits = np.vstack([pred[b,:,j,:][:,keep] for b in choices])
                headers.append(Tile.make(t,str(j),bits))
    # Initialize every unrecognized signature to wait.
    yes = np.full((3,len(walks),2),40,int)
    observe = np.zeros_like(yes)
    observe.fill(40)
    reads = np.zeros((3,len(walks)),bool)
    recognized = np.zeros_like(reads)
    for key, row in groups.items():
        current = np.zeros(len(states),bool)
        current[row] = True
        low = states[row].min(axis=0)
        addr = -1
        if (states[row]!=low).any():
            solution=plan(graph,headers,current,states)
            addr = solution.choice['mean']
        if addr>=0:
            q=solution.tiles[addr]
            keep=masks[q.frame,int(q.name)]
            # Construct the posterior lookup without reading a stored bit.
            lookup = {v:solution.deadlines[addr][qid] for v,qid in zip(codes(q.bits),q.code)}
        for b in range(3):
            dest = np.flatnonzero(np.array([z==key for z in label[b]])[walks[:,-1]])
            observe[b,dest] = low
            if addr < 0:
                yes[b,dest] = low
                recognized[b,dest] = True
            elif len(dest):
                reads[b,dest] = True
                patterns=codes(pred[b,:,int(q.name),:][:,keep])
                result = np.array([lookup.get(z,[40,40]) for z in patterns])
                outcome=result[walks[dest,q.frame]]
                live = ((outcome>=40)&(outcome<=81)).all(axis=1)
                valid_code = np.array([z in lookup for z in patterns])[walks[dest,q.frame]]
                recognized[b,dest] = live & valid_code
                yes[b,dest] = np.where((live&valid_code)[:,None],outcome,40)
    truth = cut[walks[:,-1]]
    for b in range(3):
        val = yes[b]
        true_pos = np.minimum(truth,val)-40
        bad = np.maximum(val-truth,0)
        if b in choices and bad.any():
            raise AssertionError("An in-model shift was excluded")
        yield dict(attempts=len(walks),requests=truth.size*41,
                   true_clear=int((truth-40).sum()),current_true=int((np.minimum(truth,observe[b])-40).sum()),
                   current_wrong=int(np.maximum(observe[b]-truth,0).sum()),
                   reads=int(reads[b].sum()),unknown=int((~recognized[b]).sum()),
                   allowed=int((val-40).sum()),correct=int(true_pos.sum()),wrong=int(bad.sum()))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    opt=parser.parse_args()
    _,graph,cut,walks=plane_model()
    wide=lift(graph,3)
    with np.load(DATA/'plane.npz',allow_pickle=False) as f:
        ids,masks,pred=(f[k] for k in ('ids','visibility','predicted'))
    results=defaultdict(Counter)
    cache={}
    for (cam,app,ph),v in zip(ids,masks):
        for variant,g,choices in [('nominal',graph,[1]),('union',wide,[0,1,2])]:
            key = (variant, ph, v.tobytes())
            if key not in cache:
                cache[key]=list(evaluate(v,pred[ph],choices,g,cut,walks))
            for err,r in zip([-2,0,2],cache[key]):
                results[variant,err,cam].update(r)
    rows=[]
    for (variant,err,cam),stats in results.items():
        rows.append(dict(model=variant,shift_mm=err,camera=cam,**stats))
    check_csv(DATA/'offsets.csv',rows,opt.write)
    for variant in ['nominal','union']:
        for err in [-2,0,2]:
            total=sum((v for (k,e,_),v in results.items() if k==variant and e==err),Counter())
            print(variant,err,dict(total), 'wrong/allowed',round(100*total['wrong']/total['allowed'],5),
                  'correct/clear',round(100*total['correct']/total['true_clear'],5))


if __name__=='__main__':
    main()
