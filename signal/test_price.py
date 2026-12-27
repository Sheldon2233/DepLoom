"""Independently evaluate the dual at all intersections on small menus."""
import unittest
import numpy as np
from itertools import combinations
from triple import price


def exhaustive(x,b):
    m=x.shape[1]
    rate=[0.]
    for row in x:
        for i,j in combinations(range(m),2):
            if row[j]>row[i]:rate.append((row[j]-row[i])/(j-i))
    v=np.array(rate)
    return (b*v+(x[None,:,:]-v[:,None,None]*np.arange(m)).max(axis=2).mean(axis=1)).min()


class TestPooledAllowance(unittest.TestCase):
    def test_against_dual(self):
        rng=np.random.default_rng(921903)
        for k in (3,4):
            for n in (1,2,7,23):
                for _ in range(20):
                    x=rng.integers(0,10,(n,k))/9.
                    x[:,1]=np.maximum(x[:,0],x[:,1])
                    for b in [0,.5,1.,1.25,1.5,2.,k-1,rng.uniform(0,k-1)]:
                        a,w,p=price(x,b)
                        self.assertAlmostEqual(a,exhaustive(x,b),places=10)
                        self.assertGreaterEqual(p,0.)
                        self.assertLessEqual(w,b+1.e-10)
                        self.assertAlmostEqual((w-b)*p,0.,places=10)

    def test_degenerate(self):
        self.assertEqual(price(np.zeros((4,4)),0.),(0.,0.,0.))
        with self.assertRaises(ValueError):price(np.zeros((5,3)),2.01)


if __name__=='__main__':unittest.main()
