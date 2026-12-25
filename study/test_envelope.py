"""Public regression tests. Run with python -m unittest discover -s study."""
import unittest
import numpy as np
from envelope import Graph,Tile,plan,hindsight
from fixtures import enumerate_paths, plane_model, plane
from compare import explicit


class TestEnvelope(unittest.TestCase):
    def test_empty_and_off_model(self):
        g=Graph.make([2,2], [([0,1],[0,1])])
        cut=np.array([[50],[80]])
        q=Tile.make(0,'A',[[0,0],[1,1]])
        p=plan(g,[q],[1,1],cut)
        self.assertEqual(p.verify(0,[1,1]).tolist(),[80])
        self.assertIsNone(p.verify(0,[1,0]))
        self.assertIsNone(p.verify(0,[1]))
        self.assertIsNone(p.verify(0,[-1,3]))
        p=plan(g,[q],[0,1],cut)
        self.assertIsNone(p.verify(0,[0,0]))
        self.assertEqual(p.choice['mean'],-1)
        self.assertEqual(plan(g,[],[1,1],cut).verify(-1,None).tolist(),[50])
        with self.assertRaises(ValueError):
            plan(g,[q],[0,0],cut)

    def test_missing_prefix_and_suffix(self):
        # At t=1, node 1 has no feasible prefix. Node 2 leads only to
        # incompatible current states. Both must be excluded from the sum.
        g=Graph.make([2,3,3], [([0,1,0],[0,0,2]),([0,1,2],[0,1,2])])
        q=Tile.make(1,'A',[[1],[1],[0]])
        p=plan(g,[q],[1,1,0],[[80],[40],[42]])
        self.assertEqual(p.mass,2)
        self.assertEqual(p.loss.tolist(),[0])
        self.assertIsNone(p.verify(0,[0]))
        self.assertEqual(p.verify(0,[1]).tolist(),[80])

    def test_conflicting_winners(self):
        # Same return of A for two paths on which the best alternative differs.
        g=Graph.make([3,3,3],[([0,1,2],[0,1,2])]*2)
        a=Tile.make(1,'A',[[0],[0],[1]])
        b=Tile.make(0,'B',[[0],[1],[0]])
        p=plan(g,[a,b],[1,1,1],[[40,40],[60,40],[75,40]])
        self.assertEqual(p.totals.tolist(),[35,20])
        self.assertEqual(p.loss.tolist(),[20,35])
        self.assertEqual(p.choice,dict(mean=0,balanced=0,minimax=0))

    def test_random_sparse_graphs(self):
        rng=np.random.default_rng(913)
        checked=0
        for _ in range(400):
            n=tuple(map(int,rng.integers(2,8,size=rng.integers(2,7))))
            edges=[np.where(rng.random((a,b)) < 0.42) for a,b in zip(n,n[1:])]
            if any(not len(a) for a,b in edges):
                continue
            graph=Graph.make(n,edges)
            current=rng.random(n[-1])<.65
            if not (current & (graph.prefix[-1]>0)).any():
                continue
            walks=enumerate_paths(graph)
            paths=walks[current[walks[:,-1]]]
            cut=rng.integers(40,82,size=(n[-1],rng.integers(1,5)))
            tiles=[Tile.make(t,str(i),rng.integers(2,size=(n[t],rng.integers(1,5))))
                   for i,t in enumerate(rng.integers(0,len(n)-1,size=rng.integers(1,10)))]
            p=plan(graph,tiles,current,cut)
            raw=explicit(p.tiles,paths,cut)[0]
            a=raw.sum(axis=2)
            np.testing.assert_equal(hindsight(graph,current,p),
                (int(a.max(axis=1).sum()),int(raw.max(axis=1).sum())))
            np.testing.assert_array_equal(a.sum(axis=0),p.totals)
            np.testing.assert_array_equal((a.max(axis=1,keepdims=True)-a).max(axis=0),p.loss)
            self.assertEqual(p.mass,len(paths))
            self.assertEqual(bool((p.loss==0).any()),
                             int(p.totals.max())==int(a.max(axis=1).sum()))
            # Check the optimizer against every point contamination at rho=.5.
            regret=a.max(axis=1,keepdims=True)-a
            mixed=(regret.mean(axis=0)+regret)*.5
            if a.any():
                j=p.choice['balanced']
                self.assertAlmostEqual(mixed[:,j].max(),mixed.max(axis=0).min())
            checked+=1
        self.assertGreater(checked,200)

    def test_displacement(self):
        xy,_,cut,walks=plane_model()
        self.assertEqual(len(walks),21262)
        t=np.arange(121)
        ramp=0.5-0.5*np.cos(t*np.pi/120)
        for i,sign in enumerate((-1,1)):
            dx=xy[0][:,0,None]-18*ramp
            dy=xy[0][:,1,None]-sign*22*ramp
            for h in range(40,81):
                d=(np.hypot(dx,dy)-(t+h)*.1).min(axis=1)
                np.testing.assert_array_equal(d>43,cut[:,i]>h)

    def test_permutation(self):
        scene=next(s for s in plane() if s.config=='0_24_0')
        x=scene.now==np.bincount(scene.now).argmax()
        a=plan(scene.graph,scene.tiles,x,scene.cut)
        b=plan(scene.graph,tuple(reversed(scene.tiles)),x,scene.cut)
        self.assertEqual(a.choice,b.choice)
        np.testing.assert_array_equal(a.totals,b.totals)
        np.testing.assert_array_equal(a.loss,b.loss)
        self.assertEqual(a.mass,7690)
        self.assertEqual(int(a.totals.max()),248286)

if __name__=='__main__':
    unittest.main()
