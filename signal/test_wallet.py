"""Direct dynamic programs, mixtures and information-access tests."""
from unittest import TestCase,main
import numpy as np
from itertools import combinations
from pathlib import Path
from wallet import table,decide
from project import integrate
from mix import envelope
from equal_law import hull
from replicate import indices,layouts
from fixtures import FRESH,confirm
from width import layouts as sample_c


def slow(px,n,bank,h,b,future,policy=None):
    # Independent recursion: at each credit level simply list every
    # feasible payoff, including both possible continuations after a read.
    T=np.zeros((h+1,b+1))
    for i in range(1,h+1):
        for j in range(b+1):
            u=T[i-1] if policy is None else policy[i-1]
            rewards=[]
            for k in ([h-i] if future else range(len(px))):
                actions=[(v+u[j-c],v+T[i-1,j-c]) for c,v in enumerate(px[k]) if c<=j]
                if j>=2:
                    for v,e in bank[k,:n[k],:2]:
                        actions.append((v+(1-e)*u[j-1]+e*u[j-2],
                                        v+(1-e)*T[i-1,j-1]+e*T[i-1,j-2]))
                rewards.append(max(actions,key=lambda t:t[0])[1])
            T[i,j]=np.mean(rewards)
    return T


def oracles(exe,project):
    rng=np.random.default_rng(8670)
    checks=0
    for h in (1,4,7):
        for _ in range(6):
            x=rng.uniform(size=(h,6))
            n=rng.integers(0,7,size=h)
            bank=rng.uniform(size=(h,6,3))
            bank[:,:,2]=bank[:,:,0]
            for mode in (False,True):
                v=table(exe,x,n,bank[:,:,:2],mode,h,13)[0]
                np.testing.assert_allclose(v,slow(x,n,bank,h,13,mode),atol=1.e-9,rtol=0)
                checks+=v.size
            policy=slow(x,n,bank,h,13,False)
            z=integrate(project,x,n,bank,policy)[0]
            v=slow(x,n,bank,h,13,True,policy)[h]
            np.testing.assert_allclose(z[:,0],v,atol=1.e-9,rtol=0)
            np.testing.assert_allclose(z[:,1],v,atol=1.e-9,rtol=0)
            checks+=2*len(v)
    print(checks,'budget and integration values checked')


class TestWallet(TestCase):
    def test_hull(self):
        rng=np.random.default_rng(751)
        for _ in range(100):
            first,second=sorted(rng.random(2))
            rows=rng.random((10,2))
            rows[:,0]=first+(second-first)*rows[:,0]
            x,y=hull(first,second,rows)
            points=[(0.,first),(1.,second)]+[(e,v) for v,e in rows]
            for q in np.arange(11)/10:
                best=max((b+(d-b)*(q-a)/(c-a)) for (a,b),(c,d) in
                         combinations(sorted(points),2) if a<=q<=c and c>a)
                self.assertAlmostEqual(np.interp(q,x,y),best)

    def test_envelope(self):
        rng=np.random.default_rng(806)
        x=rng.random((150,5))
        x[:,1]=np.maximum(x[:,1],x[:,0])
        y,gain=envelope(x)
        for r,val,d in zip(x,y,gain,strict=True):
            values=[(k,r[k]) for k in range(4)]
            cap=max(b for a,b in values if a<=2)
            for (a,b),(c,w) in combinations(values,2):
                if a<=2<=c:
                    cap=max(cap,b+(w-b)*(2-a)/(c-a))
            self.assertAlmostEqual(val,cap)
            self.assertAlmostEqual(d,max(0.,r[-1]-cap))

    def test_limits(self):
        rng=np.random.default_rng(622)
        v=rng.random((80,6))
        n=rng.integers(0,6,size=80)
        points=rng.random((80,6,2))
        t=np.sort(rng.random((80,9)),axis=1)
        b=rng.integers(0,9,size=80)
        k,j=decide(v,n,points,t,b)
        for i,c in enumerate(b):
            best=max(v[i,r]+t[i,c-r] for r in range(min(5,c)+1))
            if c>=2:
                for p,e in points[i,:n[i]]:
                    best=max(best,p+(1-e)*t[i,c-1]+e*t[i,c-2])
            if j[i]<0:
                self.assertLessEqual(k[i],c)
                got=v[i,k[i]]+t[i,c-k[i]]
            else:
                self.assertGreaterEqual(c,2)
                p,e=points[i,j[i]]
                got=p+(1-e)*t[i,c-1]+e*t[i,c-2]
            self.assertAlmostEqual(got,best)

    def test_replication(self):
        a=layouts()
        self.assertEqual(len(set(a)),1200)
        self.assertFalse((set(FRESH)|set(confirm.LAYOUT)|set(sample_c()))&set(a))
        z=indices()
        self.assertEqual(z.shape,(200,126,3))
        self.assertTrue(all(np.bincount(x[:,0]%6).tolist()==[21]*6 for x in z))
        self.assertEqual(len(np.unique(z[:,:,0]*21+z[:,:,2])),25200)


if __name__=='__main__':
    import sys
    if len(sys.argv)==3 and Path(sys.argv[1]).is_file():
        oracles(Path(sys.argv[1]),Path(sys.argv[2]))
    else:
        main()
