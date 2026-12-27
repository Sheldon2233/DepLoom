"""Small enumerations independent of the lookup and the interval search."""
from itertools import combinations,product
from functools import lru_cache
import numpy as np
import unittest
from capacity import joint, action, orient


def costs(total):
    # Two readers, prefix-free partition of first symbols and either one
    # fixed address or a prefix control field. Terminal lengths fixed by
    # the control word. One first null, both opposite extrema can fail.
    out=set()
    # A reader using all remaining reply bits with no control field.
    for b in range(1,total):
        out.add((min(2**(total-b)-1,2**b-1),))
    # One fixed control bit, two terminal codebooks of arbitrary widths.
    for l,r in product(range(1,total-1),repeat=2):
        x=total-l-1
        y=total-r-1
        for s in range(1,min(2**l,2**x)):
            for t in range(1,min(2**r,2**y)):
                # Spend remaining Kraft mass on the null at the cheaper
                # of the two existing leaves.
                if s*2**l+t*2**r+2**min(l,r)<=2**(total-1):
                    out.add((s,t))
    return out


class TestCapacity(unittest.TestCase):
    def test_resources(self):
        self.assertEqual(max(map(sum,costs(3))),1)
        self.assertEqual(max(map(sum,costs(4))),3)
        self.assertEqual(max(map(sum,costs(5))),4)
        self.assertEqual({x for x in costs(5) if sum(x)==4},{(1,3),(3,1)})
        self.assertNotIn((2,2),costs(5))

    def test_reverse(self):
        for n in range(1,10):
            for x,y in product(range(-5,n+3),repeat=2):
                for flag in [True,False]:
                    a,b=orient(np.array([x,y]),1,n,flag)
                    for j in range(n):
                        self.assertEqual(a<=j<=b,x<=1+(n-j-1 if flag else j)<=y)

    def test_solutions(self):
        rng=np.random.default_rng(55201)
        for n,m in product(range(1,8),range(1,6)):
            x=rng.integers(0,n+1,16)
            y=rng.integers(-1,n,16)
            z=rng.integers(0,m+1,16)
            v=rng.integers(-1,m,16)
            plan=joint(np.stack((x,y),-1),np.stack((z,v),-1),n,m)
            mass=4/((n+1)*(m+1))
            @lru_cache(None)
            def gain(i,j,a,b):
                group=(x==i)&(z==j)
                primary=int(np.sum((y>=a)&group))+mass*(n-a)/(n+1) if a>=i else 0
                secondary=int(np.sum((v>=b)&group))+mass*(m-b)/(m+1) if b>=j else 0
                return primary,secondary
            best=0
            for k in range(1,min(3,n)+1):
                for points,b in product(combinations(range(n),k),range(m)):
                    val=0
                    for i,j in product(range(n+1),range(m+1)):
                        p=max(max(gain(i,j,a,b)) for a in points)
                        val+=p
                    best=max(best,val)
            self.assertAlmostEqual(plan[0],best)
            actual=0
            for i,j in product(range(n+1),range(m+1)):
                _,side,k=action(plan,(i,n-1),(j,m-1),n,m)
                if k<0:continue
                self.assertTrue(k>=(j if side else i))
                actual+=gain(i,j,k,k)[side]
            self.assertAlmostEqual(plan[0],actual)


if __name__=='__main__':unittest.main()
