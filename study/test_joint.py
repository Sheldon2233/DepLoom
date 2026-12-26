"""Independent path sums, timing and state-access checks for v1.3."""
import unittest
from collections import defaultdict
from functools import lru_cache
from itertools import product
import numpy as np
from belief import Camera, adj, reach, mask, BITS, CLEAR, REST, N, members
from fixtures import DATA
from route import CUT, XY, WALKS, UV, disturbances
from forecast import Forecast, motion, priors
from rounds import Planner, run, attainable, sides
from dispatch import effort
from bridge import timely

NEAR=[np.flatnonzero(np.linalg.norm(XY-x,axis=1)<=4).tolist() for x in XY]


def moves(u,v,mode):
    cand=NEAR[v]
    straight=np.flatnonzero(np.all(XY==2*XY[v]-XY[u],axis=-1))
    rep=.8 if mode and u!=v and len(straight) else 0.
    for k in cand:
        yield k,(1-rep)/len(cand)+rep*int(len(straight)>0 and straight[0]==k)


@lru_cache(None)
def move_law(u,v,mode):
    return tuple(moves(u,v,mode))


def brute(cam,g,u,v,mode,n,r,w,stop=0,paired=True):
    """Tail after skipping. Time in whole 80 ms waits, direct physical transitions."""
    @lru_cache(None)
    def after(s,i,j,left,q,t,steps):
        if left==stop:return 1.
        if t<0:return 0.
        if steps:
            y=frozenset(k for c in s for k in NEAR[c])
            return sum(p*after(y,j,k,left,q,t,steps-1) for k,p in move_law(i,j,mode))
        s2=frozenset(k for k in s if cam.sig[k]==cam.sig[j])
        for a in ((q,1-q) if paired and left%2==0 else (q,)):
            if all(CUT[k,a]>40 for k in s2):
                return after(s2,i,j,left-1,1-a,t,8)
        return after(s2,i,j,left,q,t-1,2)
    return after(frozenset(members(g)),u,v,n,r,w-1,2)


class PairedTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with np.load(DATA/'route.npz',allow_pickle=False) as f:
            cls.cam=Camera(f['masks'][0,0],f['images'][0])
        cls.p=Planner(cls.cam)

    def test_hindsight_terminal(self):
        # Independent path enumeration for the final slot, including blocks
        # whose response leaves the support unchanged.
        from ceiling import minimum, INF
        c=self.cam
        p=Forecast(c)
        paths,signs=disturbances(0,1,56782,120)
        totals=defaultdict(int)
        for row,side in zip(paths,signs):
            side=int(side)
            key=p.start(c.initial[side],int(c.sig[row[3]]))
            walks=WALKS[c.sig[WALKS[:,3]]==c.sig[row[3]]]
            expected=0 if np.all(CUT[walks[:,3],side]>40) else INF
            if expected:
                for f,_,tile,_ in c.live[key[0]]:
                    same=tile.code[walks[:,f]]==tile.code[row[f]]
                    if np.all(CUT[walks[same,3],side]>42):
                        expected=1
                        break
            for voluntary in (True,False):
                got=minimum(p,row.tolist(),side,key,voluntary,1,0)
                self.assertEqual(expected,got)
            totals[expected]+=1
        self.assertEqual(set(totals),{0,1,INF})

    def test_motion(self):
        u,v,idx,jump,p0,p1=motion()
        for a in range(N):
            self.assertEqual(set(members(adj(BITS[a]))),set(NEAR[a]))
        for i,(a,b) in enumerate(zip(u,v)):
            for m,p in enumerate((p0,p1)):
                expected=dict(moves(a,b,m))
                for j,prob in zip(jump[i],p[i]):
                    if prob:
                        self.assertEqual(u[j],b)
                        self.assertAlmostEqual(expected.pop(v[j]),prob)
                self.assertFalse(expected)
        weights,edge=priors()
        for i in range(0,len(WALKS),41):
            s=WALKS[i]
            for m in [0,1]:
                ref=.5/N
                for t in range(3):
                    ref*=dict(moves(s[max(0,t-1)],s[t],m))[s[t+1]]
                self.assertAlmostEqual(weights[m,i],ref,places=13)

    def test_all_branches(self):
        c=self.cam
        attempts=0
        for i,g in enumerate(c.groups):
            if g.bit_count()<2:continue
            key=self.p.start(c.initial[i%2],i)
            prob,pos,opts=self.p.partition(key)
            paths=WALKS[np.isin(WALKS[:,-1],list(members(g)))]
            self.assertAlmostEqual(prob.sum(),1.)
            for j,branches in opts:
                t,strip,tile,_=c.live[key[0]][j]
                np.testing.assert_allclose(sum(q for z,k,s,q in branches),prob,atol=1e-13)
                for z,k,s,q in branches:
                    found=paths[tile.code[paths[:,t]]==z]
                    self.assertEqual(k,len(found))
                    self.assertEqual(s,tuple(sum(BITS[a] for a in np.unique(d)) for d in found.T))
                    attempts+=1
        self.assertGreater(attempts,100)

    def test_wait_conversion(self):
        # Find a case where one 80 ms wait can change the last release.
        c=self.cam
        idx=motion()[2]
        checks=0
        for j,g in enumerate(c.groups):
            if not g&~CLEAR[0,40]:continue
            for v in members(g):
                if not any(not u&~CLEAR[0,40] for z,u in c.possible(reach(g,2))):continue
                if not reach(BITS[v],2)&CLEAR[0,40]:continue
                for mode in [0,1]:
                    mass=np.zeros((2,1))
                    mass[mode,0]=1.
                    pos=np.array([idx[v,v]])
                    for w in (0,1,2):
                        expected=brute(c,g,v,v,mode,1,0,w)
                        got=self.p.branch(1,0,w,g,40,mass,pos)[1][0]
                        self.assertAlmostEqual(got,expected)
                        checks+=int(w==1 and expected>0)
                if checks>=6:return
        self.fail('No revealing one-wait case')

    def test_return(self):
        c=self.cam
        for s in (0,1):
            v=next(v for v in range(N) if CUT[v,s]>40 and CUT[v,1-s]<=40)
            x=BITS[v]
            for mode in (0,1):
                u=NEAR[v][-1]
                col=motion()[2][u,v]
                # Use the same direct expansion after an eight-frame return.
                def expand(a,b,steps):
                    if steps==0:
                        y=reach(x,8)&c.groups[c.sig[b]]
                        return float(all(CUT[k,1-s]>40 for k in members(y)))
                    return sum(p*steps_left(b,k,steps-1) for k,p in move_law(a,b,mode))
                steps_left=lru_cache(None)(expand)
                expected=steps_left(u,v,8)
                self.assertAlmostEqual(self.p.tail.gain(x,2,s,0)[mode,col],expected)
                steps_left.cache_clear()

    def test_last_opportunity(self):
        c=self.cam
        f=Forecast(c)
        for j,g in enumerate(c.groups):
            for s in [0,1]:
                key=f.start(c.initial[0],j)
                pred=f.decide(key,s,1,0,1,'weighted')
                self.assertEqual(f.decide(key,s,1,0,1,'route'),pred)
                self.assertEqual(self.p.choose(key,1,s,0,0,'limited')[0],-1)
                if not g&~CLEAR[s,40]:
                    self.assertEqual(self.p.choose(key,1,s,0,1,'limited')[0],-1)

    def test_upper_and_accounting(self):
        rows,signs=disturbances(0,1,runs=12)
        f=Forecast(self.cam)
        for row,s in zip(rows,signs):
            row=row.tolist()
            s=int(s)
            fixed=int(len(timely(row,s))==4)
            upper=attainable(row,s)
            self.assertGreaterEqual(upper,fixed)
            for cap in (0,2):
                x=run(self.p,row,s,0,cap,'limited',lambda *a:None)
                self.assertLessEqual(x[0],upper)
                self.assertLessEqual(x[2],cap)
                self.assertEqual(x[0],int(x[1]==4))
                self.assertEqual(x[-1],x[1]*320+(x[3]-x[1])*80 if x[0] else 1920)
                if not x[0]:self.assertEqual(x[3]-x[1],9)
                if not cap:
                    self.assertEqual(x,run(self.p,row,s,0,cap,'blind',lambda *a:None))
                y=effort(f,row,s,0,cap,'conserve',lambda *a:None)
                self.assertLessEqual(y[0],fixed)
                self.assertLessEqual(y[2],cap)

    def test_same_prefix(self):
        # Two futures of one observed history give the very same first action.
        rows,signs=disturbances(0,1,runs=4)
        for row,s in zip(rows,signs):
            row=row.tolist()
            alt=row[:4]+[row[3]]*(len(row)-4)
            for name in ['limited','weighted','joint']:
                x=[run(self.p,a,int(s),0,2,name,lambda *args:None,True)[0]
                   for a in (row,alt)]
                self.assertEqual(*x)


if __name__=='__main__':unittest.main()
