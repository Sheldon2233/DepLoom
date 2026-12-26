"""Positive and negative illustrative trajectories from the development panel."""
import argparse
from collections import defaultdict
import numpy as np
from credit import Reserve,load_camera
from rounds import run, legal
from route import DATA, disturbances, XY, min_gap
from compare import check_csv

CASES=[('gain',0,1,0,0,0),('loss',3,1,1,1,45)]


class Explain(Reserve):
    def choose(self,key,n,r,w,b,name):
        k,book=super().choose(key,n,r,w,b,name)
        self.observed.append((key,k,book))
        return k,book


def generate():
    rows=[]
    for case,cam,phase,ap,m,ix in CASES:
        p=Explain(load_camera('repeat',cam,phase))
        paths,sign=disturbances(cam*4+2*ap+phase,m)
        a=paths[ix]
        def check(t,side,h):
            assert min_gap(XY[a[t:t+9]],side,h)>2
        for name in ('limited','pend','save_all'):
            p.observed=[]
            trace=run(p,a.tolist(),int(sign[ix]),ap,2,name,check,True)
            assert len(trace)==len(p.observed)
            assert (sum(z[8]>0 for z in trace)==4)==((case=='gain')==(name!='pend'))
            for state,z in zip(p.observed,trace):
                t,n,r,w,b,ready,k,code,h,act,before,after,(skip,read,_) = z
                key,j,book=state
                assert k==j
                seen=book[code][1][-1]
                def contain(g):
                    return ' '.join(str(i) for i in range(len(XY)) if g&(1<<i))
                def allowed(u):
                    return ''.join('AB'[x] for x in u) or '-'
                ts=strip=bits=''
                if k>=0:
                    frame,strip,tile,_=p.cam.live[key[0]][k]
                    ts=40*(t+frame-3)
                    bits=''.join(str(int(x)) for x in tile.bits[a[t+frame]])
                rows.append(dict(case=case,cam=cam,phase=phase,approach=ap,persistent=m,index=ix,method=name,
                                 t_ms=t*40,visits_left=n,waits_left=w,reads_left=b,ready=allowed(ready),
                                 frame_ms=ts,strip=strip,bits=bits,after=allowed(legal(seen,n,r,42 if k>=0 else 40)),
                                 action='wait' if not h else 'AB'[act],dispatch_ms=h,
                                 before_count=before,after_count=after,before_states=contain(key[-1]),
                                 after_states=contain(seen),free_value=f'{skip:.8f}',
                                 best_eligible_or_free=f'{read:.8f}'))
        expected=.003738258096 if case=='gain' else .013395513944
        assert len(p.saving)==1 and abs(next(iter(p.saving.values()))-expected)<1.e-8
    return rows


if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('--write',action='store_true')
    opt=a.parse_args()
    rows=generate()
    check_csv(DATA/'task_examples.csv',rows,opt.write)
    print('Example decision rows',len(rows))
