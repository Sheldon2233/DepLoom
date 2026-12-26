"""Checks for the two-gap identity, including stopped and forced purchases."""
from fractions import Fraction as Q
from itertools import product
import unittest


def gains(left,right,both,u,v):
    """Left and right are marginal pass probabilities of the pivot.
    u and v are conditional, nonnegative, net improvements over stopping
    after buying the pivot. Each includes the opposite tile and clock.
    """
    assert max(Q(0),left+right-1)<=both<=min(left,right)
    expected=(left-both)*u+(right-both)*v+both*max(u,v)
    fixed=max(left*u,right*v)
    gap=min(left*u,right*v)-both*min(u,v)
    return expected,fixed,gap


class ProofChecks(unittest.TestCase):
    def test_intersection_and_charge(self):
        grid=[Q(j,4) for j in range(5)]
        for l,r,b,u,v in product(grid,repeat=5):
            if b>min(l,r) or b<max(0,l+r-1):continue
            adaptive,fixed,gap=gains(l,r,b,u,v)
            self.assertEqual(adaptive-fixed,gap)
            self.assertLessEqual(gap,min(l*u,r*v))
            self.assertGreaterEqual(gap,0)
            # Zero if there is one optimal fixed continuation after
            # observing the pivot. Ties include the option of stopping.
            rows=[(l-b,u,0),(r-b,0,v),(b,u,v),(1-l-r+b,0,0)]
            best=[{i for i,p in enumerate([x,y]) if p==max(x,y)} for m,x,y in rows if m>0]
            self.assertEqual(bool(set.intersection(*best)),gap==0)
            self.assertLessEqual(gap,Q(1,2))
            for cost in grid:
                final=max(0,adaptive-cost)-max(0,fixed-cost)
                self.assertTrue(0<=final<=gap)

    def test_physical_witness(self):
        # Three 80 mm rails centered at -80, 0, +80. A 40 mm lateral
        # stroke takes 50 ms. Fast route time is 364, lift 520/532/544.
        # Due at 400 ms, no jitter. Two different old centers per rail.
        from scene import stroke, bits, track, code
        self.assertEqual(stroke(40),50)
        p=80
        grid=track(p)
        code_by_y=dict(zip(map(int,grid),code(bits(p,2,0))))
        self.assertNotEqual(code_by_y[-16],code_by_y[16])
        # The middle sign is equiprobable. Each outer crop passes with
        # probability 1-e, fails with probability e. Every crop is hidden
        # at the preview. All remaining current positions lie within 2 mm.
        for e in [Q(1,2),Q(1,10),Q(1,1000)]:
            ad,fx,gap=gains(Q(1,2),Q(1,2),Q(0),1-e,1-e)
            self.assertEqual(ad,2*fx)
            self.assertEqual(gap,(1-e)/2)
            # A hidden side can obstruct. A successful opposite endpoint
            # has at least 54 mm available at the decision (16-2 + 40).
            self.assertGreater(54,34.04+.04*(40+24+50))
            self.assertLess(26,34.04+.04*(40+24+50))
            self.assertLessEqual(40+24+200+2*stroke(40),400)
            self.assertGreater(40+280+200,400)

    def test_stopping_plateau(self):
        a,f,g=gains(Q(1,2),Q(1,2),Q(0),Q(1,3),Q(1,3))
        self.assertGreater(g,0)
        for c in (Q(1,3),Q(1,2)):
            self.assertEqual(max(0,a-c),max(0,f-c))


if __name__=='__main__':
    unittest.main()
