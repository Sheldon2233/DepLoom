"""Cross-check image-window feasibility, fitting and feedback reductions."""
from itertools import combinations,product
import unittest
import numpy as np
from tracks import select,score,counts,endpoints,execute,LEVELS
from witness import partitions

class TestTracks(unittest.TestCase):
    def test_public_sparse_phase(self):
        rng=np.random.default_rng(140)
        for _ in range(8):
            a=rng.integers(500,5001,size=(20,240),dtype=np.uint16)
            a[rng.random(a.shape)<.95]=3500
            a[7,48+5]=0
            z=endpoints(a)
            for q,g,d in product(range(4),range(4),range(-8,9)):
                x=48*(g+1)+d-12
                patch=a[:,x:x+24]
                for k,s in enumerate([patch,patch[2::5,(1-x)%4::4]]):
                    l,r=z[q,g,k]
                    self.assertEqual(l<=d<=r,bool(np.all(s>LEVELS[q])))
    def test_exact_coverage(self):
        rng=np.random.default_rng(1161)
        for n in range(1,13):
            for _ in range(4):
                matrix=np.triu(rng.integers(0,15,size=(n,n)))
                for k in (1,2,3,4):
                    for required in (None,0,n//2,n-1):
                        opt=select(matrix,k,required)
                        allscores=[score(matrix,v) for v in combinations(range(n),min(n,k))
                                   if required is None or required in v]
                        self.assertEqual(score(matrix,opt),max(allscores))
    def test_sparse_clipping(self):
        x=np.array([-10,-2,0,4,2,1])
        y=np.array([-8,2,8,5,1,-1])
        for a in range(-8,6):
            for b in range(a,9):
                t=counts(x,y,a,b)
                for n in [1,2,3]:
                    chosen=select(t,n)
                    answer=tuple(a+v for v in chosen)
                    self.assertEqual(score(t,chosen),sum(execute(i,j,answer) for i,j in zip(x,y)))
    def test_feedback_capacity(self):
        # Enumerate raw sets, arbitrary first partitions, assignments to
        # feedback classes, then all admissible partitions at the second site.
        rng=np.random.default_rng(221)
        for n in range(1,5):
            pmf=rng.integers(1,40,(n+1,n+1))
            table=np.triu(pmf[:n,1:])
            for k,cap in ((2,2),(4,2),(3,3),(4,3),(4,4),(5,3),(5,4)):
                for b in (1,2,4):
                    value=0
                    xs=tuple(range(n+1))     # n blocks every track
                    ys=tuple(range(-1,n))   # -1 blocks every track
                    # Cache every first cell's value for each possible
                    # fixed second test. Only its largest x matters.
                    last=list(partitions(ys,cap))
                    def gain(cell,parts):
                        return sum(pmf[x,y+1] for w in parts if max(cell)<=min(w)
                                   for x in cell for y in w)
                    for part in partitions(xs,k):
                        h=[np.array([gain(cell,w) for w in last]) for cell in part]
                        for relay in partitions(tuple(range(len(part))),b):
                            v=sum(max(sum(h[i] for i in group)) for group in relay)
                            value=max(value,v)
                    self.assertEqual(value,score(table,select(table,min(k-1,b*(cap-1)))))
    def test_parallel(self):
        # Two 2-bit responses (no relay) can confirm three candidate points.
        for choices in ((0,1,2),(1,4,8),(-8,-3,4)):
            for x,y in product(range(-9,10),repeat=2):
                first=next((k for k,j in enumerate(choices) if j>=x),3)
                last=max([k for k,j in enumerate(choices) if j<=y]+[-1])
                self.assertEqual(first<=last,execute(x,y,choices))
if __name__=='__main__':
    unittest.main()
