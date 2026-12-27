"""Follow-up to the width sweep. Change one geometric bound at a time.

In the matched intervention, the historical motion occupies the same inner
part of every rail. Only the permitted post-preview excursion changes.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
import argparse
import numpy as np
from width import layouts, records, prepare, batches, numeric, RATES, N, SIZE, weights, save

INSETS=(16,18,20)
FINE=(13,14,15)
MATCH=tuple(range(10,17))


def history(grid,paired):
    if not paired:return records(grid)
    # The optical cell now has nominal pitch P-8. Its center is unchanged.
    # This puts the prior inside the tightest rail (half-pitch - 20).
    data=records([(a,b,p-8,s,u) for a,b,p,s,u in grid])
    for idx,row in enumerate(data):
        assert int(row[2])==grid[idx//N][2]-8
        row[2]=str(grid[idx//N][2])
    return data


def run(exe,src,workers):
    grid=layouts()
    src.mkdir(exist_ok=True,parents=True)
    with TemporaryDirectory() as folder:
        t=Path(folder)
        for name,caps,insets in [('fine',FINE,(16,)),('matched',MATCH,INSETS)]:
            buf=history(grid,name=='matched')
            for r in RATES:
                f=t/'base'
                prepare(f,buf,grid,r,30.5)
                header,rest=f.read_bytes().split(b'\n',1)
                for s in insets:
                    source=t/'in'
                    extra=f' {s}'.encode('ascii') if name=='matched' else b''
                    source.write_bytes(header+extra+b'\n'+rest)
                    batches(exe,src,f'{name}-{s}',r,(1<<len(caps))-1,source,t/'out',workers)
                    d=numeric(t/'out')
                    idx=np.arange(SIZE*N*len(caps))
                    assert np.array_equal(d['id'],idx//len(caps)%N)
                    assert np.array_equal(d['block'],idx//(N*len(caps)))
                    assert np.array_equal(d['cap'],np.array(caps)[idx%len(caps)])
                    np.savez_compressed(src/f'{name}-{s}-{r}.npz',
                                        **{k:v.reshape(SIZE,N,len(caps)) for k,v in d.items()})


def report(src,out):
    out.mkdir(parents=True,exist_ok=True)
    grid=np.asarray(layouts())
    z=weights(tuple(grid[:,1])).astype(float)
    rows=[];changes=[];export={'layouts':grid}
    def summary(x):
        g=x.mean(axis=0)
        rep=z@x/SIZE
        lo,hi=np.percentile(rep,[2.5,97.5],axis=0)
        return g,lo,hi
    for name,caps,insets in [('fine',FINE,(16,)),('matched',MATCH,INSETS)]:
        same=None
        for s in insets:
            v={}
            for r in RATES:
                with np.load(src/f'{name}-{s}-{r}.npz') as a:
                    for k in a.files:v.setdefault(k,[]).append(a[k])
            v={k:np.stack(g,axis=1) for k,g in v.items()}
            sel=v['route']>v['fixed']+1e-11
            v['choice']=np.where(sel,v['route'],v['fixed'])
            v['cwin']=np.where(sel,v['rwin'],v['fwin'])
            v['lossless']=np.maximum(v['raw'],v['skip'])
            v['extra']=np.maximum(v['route'],v['lossless'])
            if same is not None:
                for key in ('fixed','route','raw','skip'):
                    assert np.min(v[key]-same[key])>-1e-9
                    # Before the first stop-assisted path, both problems are identical.
                    active=np.asarray(caps)+s<=30
                    assert np.max(abs(v[key][...,active]-same[key][...,active]))<1e-9
            same=v
            for x in ('choice','fixed','route','cwin','fwin','lossless','extra'):
                export[f'{name}_{s}_{x}']=v[x].sum((1,2))
            for a,b in [('choice','fixed'),('cwin','fwin'),('extra','lossless')]:
                gain=(v[a]-v[b]).mean((1,2))*100
                g,lo,hi=summary(gain)
                diff=np.diff(gain,axis=1)
                m,low,high=summary(diff)
                band=np.percentile(np.max(abs(z@diff/SIZE-m[None]),axis=1),95)
                for k,cap in enumerate(caps):
                    rows.append((name,s,31-s,a,b,cap,SIZE*len(RATES)*N,
                        v[a][...,k].mean(),v[b][...,k].mean(),g[k],lo[k],hi[k]))
                    if k:
                        i=k-1
                        changes.append((name,s,31-s,a,b,caps[i],cap,m[i],low[i],high[i],m[i]-band,m[i]+band))
    np.savez_compressed(out/'rail.npz',**export)
    save(out/'rail.csv','sample inset threshold x y mm n mean_x mean_y gain_pp low high',rows)
    save(out/'rail-diff.csv','sample inset threshold x y from_mm to_mm delta_pp low high simultaneous_low simultaneous_high',changes)


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    for k in ('exe','src','out'):a.add_argument(k,type=Path)
    a.add_argument('--workers',type=int,default=4)
    a.add_argument('--report',action='store_true')
    args=a.parse_args()
    if not __debug__:raise ValueError('enable assertions')
    if not args.report:run(args.exe,args.src,args.workers)
    report(args.src,args.out)
