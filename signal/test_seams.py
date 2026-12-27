"""An independent enumeration of every branch's experiment and prior."""
import unittest
import numpy as np
from itertools import product
from seams import compile_pair, choose, prepare, play


class SeamChoice(unittest.TestCase):
    def test_optimum_on_small_rectangles(self):
        rng=np.random.default_rng(196)
        for n,m in product(range(1,7),repeat=2):
            x=rng.integers(-3,n+4,size=16)
            h=rng.integers(-3,n+4,size=16)
            z=rng.integers(-3,m+4,size=16)
            y=rng.integers(-3,m+4,size=16)
            scheme=compile_pair((x,h),(z,y),n,m)
            best=0
            received=0
            total=(n+1)**2*(m+1)**2
            for a,b in product(range(n),range(m)):
                value=0
                for i,j in product(range(-1,n),range(m+1)):
                    # Compute the two successful event counts directly.
                    counts=[0,0]
                    for u,v,t,w in zip(x,h,z,y):
                        if (i,j)!=(max(-1,min(v,n-1)),max(0,min(m,t))):continue
                        if u<=a<=v:counts[0]+=1
                        if t<=b<=w:counts[1]+=1
                    for u,w in product(range(n+1),range(-1,m)):
                        if u<=a<=i:counts[0]+=4/total
                        if j<=b<=w:counts[1]+=4/total
                    value+=max(counts)
                    if (a,b)==scheme[1:3]:
                        label=choose(scheme,i,j)
                        self.assertTrue(label<0 or (label==0 and i>=a) or (label==1 and j<=b))
                        if label>=0:received+=counts[label]
                best=max(best,value)
            self.assertAlmostEqual(best,scheme[0])
            self.assertAlmostEqual(received,best)

    def test_invisible_and_null(self):
        n=np.zeros((16,4,2),int)
        full=np.array([[-2,2]]*4)
        impossible=np.array([[1,-1]]*4)
        v=prepare(n,impossible,2)
        self.assertEqual(sum(play(v,impossible,2)),0)
        w=prepare(n,full,2)
        self.assertEqual(play(w,full,2)[7],1)
        self.assertEqual(play(w,impossible,2)[7],0)


if __name__=='__main__':unittest.main()
