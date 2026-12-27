"""Small direct finite-horizon oracles and a no-lookahead check."""
from itertools import product
import numpy as np
from functools import lru_cache
from pathlib import Path
from unittest import TestCase,main
from stream import offline,online,indices,restrict,replay,prices,H


def exact(x,h,b):
    @lru_cache(None)
    def value(t,j):
        if t==0:return 0.
        return sum(max(row[k]+value(t-1,j-k) for k in range(min(len(row),j+1)))
                   for row in x)/len(x)
    return np.array([[value(t,j) for j in range(b+1)] for t in range(h+1)])


def oracle(exe):
    rng=np.random.default_rng(9182)
    checks=0
    for n in (1,4,9,21,50):
        x=rng.integers(0,21,(n,5))/20.
        x[:,1]=np.maximum(x[:,0],x[:,1])
        q=prices(exe,x,6,18)
        for k in range(4):
            np.testing.assert_allclose(q[k],exact(restrict(x,k),6,18),atol=1.e-10,rtol=0.)
            checks+=q[k].size
    print(checks,'continuation values checked')


class TestStream(TestCase):
    def test_indices(self):
        z=indices()
        self.assertEqual(z.shape,(200,H,3))
        self.assertEqual(np.unique(z[:,:,0]*21+z[:,:,2]).size,25200)
        self.assertTrue(all(np.bincount(a[:,1]).tolist()==[42,42,42] for a in z))

    def test_all_spending_paths(self):
        rng=np.random.default_rng(1490)
        for k in (3,4):
            for _ in range(10):
                x=rng.integers(0,10,(3,5,k))/9.
                decide=offline(x,8)
                possibilities=np.array(list(product(range(k),repeat=5)))
                total=x[:,np.arange(5),possibilities].sum(2)
                for b in range(9):
                    top=total[:,possibilities.sum(1)<=b].max(1)
                    actual=np.take_along_axis(x,decide(b)[:,:,None],axis=2)[:,:,0]
                    np.testing.assert_allclose(actual.sum(1),top)

    def test_online(self):
        rng=np.random.default_rng(51729)
        x=rng.uniform(size=(17,5))
        x[:,1]=np.maximum(x[:,0],x[:,1])
        y=rng.integers(0,2,(17,5))
        for k in range(4):
            z=restrict(x,k)
            table=exact(z,6,12)
            ix=rng.integers(0,len(x),(40,6))
            a=online(z[ix],table,5)
            for t in range(1,6):
                b=ix.copy()
                b[:,t:]=rng.integers(0,len(x),b[:,t:].shape)
                alt=online(z[b],table,5)
                np.testing.assert_array_equal(a[:,:t],alt[:,:t])
            p,t,n,u=replay(x[ix],y[ix],k,a)
            p2,t2,n2,u2=replay(x[ix],1-y[ix],k,a)
            np.testing.assert_array_equal(p,p2)
            np.testing.assert_array_equal(n,n2)
            np.testing.assert_array_equal(u,u2)
            np.testing.assert_array_equal(t,1-t2)
            self.assertTrue(np.all(n<=5))


if __name__=='__main__':
    import sys
    if len(sys.argv)==2 and Path(sys.argv[1]).is_file():oracle(Path(sys.argv[1]))
    else:main()
