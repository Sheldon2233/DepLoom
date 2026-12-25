"""Checks independent of the paper's aggregate scores."""
import unittest
import numpy as np
from compare import explicit
from envelope import Graph,Tile,plan
from fixtures import enumerate_paths
from interval import partition
from budget import group,check_oracle
from direct import verify
from stability import challenges,radius
from two import solve
from route import XY,CUT,pose


class Controls(unittest.TestCase):
    def test_bounded_read(self):
        from itertools import product
        from bit_errors import codebook,guaranteed,verify_bounded
        from envelope import INF
        rng=np.random.default_rng(185)
        for n in range(1,7):
            q=Tile.make(0,'A',rng.integers(2,size=(14,n)))
            words,dist=codebook(q)
            post=rng.integers(40,82,(len(words),2))
            post[0]=INF
            readings=np.array(list(product((0,1),repeat=n)))
            for b in range(3):
                bound=guaranteed(dist,post,b)
                self.assertIsNone(verify_bounded(words,post,[3]*n,b))
                for j,w in enumerate(words):
                    if post[j,0]==INF:
                        continue
                    lines=[verify_bounded(words,post,y,b) for y in readings
                           if np.count_nonzero(w!=y)<=b]
                    np.testing.assert_array_equal(np.min(lines,axis=0),bound[j])

    def test_direct(self):
        verify()

    def test_budget(self):
        rng=np.random.default_rng(371)
        for _ in range(8):
            check_oracle(rng.integers(0,3,(5,17)),np.r_[40,rng.integers(40,82,16)])

    def test_equal_output_competitors(self):
        from speed import by_graph, by_index, by_list, make_index
        from timing import case
        rng=np.random.default_rng(91384)
        for depth in (1,2,3):
            g,make,_,cut=case(depth)
            tiles=make()
            paths=enumerate_paths(g)
            saved=make_index(g,tiles)
            for _ in range(5):
                current=rng.random(g.sizes[-1])<.3
                current[0]=True
                age=paths[current[paths[:,-1]]]
                answer=plan(g,tiles,current,cut).totals
                labels=[q.code[age[:,q.frame]] for q in tiles]
                n=[q.patterns for q in tiles]
                np.testing.assert_array_equal(by_list(age[:,-1],labels,n,cut),answer)
                np.testing.assert_array_equal(by_graph(g,tiles,current,cut),answer)
                np.testing.assert_array_equal(by_index(saved,current,cut),answer)

    def test_lateral(self):
        for phase in range(4):
            b,data,_=partition(phase)
            y=np.arange(-96,96,8)+2*phase+.25
            x=np.array([56.25,76.25])
            for t in np.linspace(-2,2,131):
                center=XY-[0,t]
                dist=(center[:,0,None,None]-x)**2+(center[:,1,None,None]-y[:,None])**2
                obs=(dist<=22**2).reshape(-1,3,16)
                np.testing.assert_array_equal(obs,data[np.searchsorted(b[1:-1],t)])

    def test_route_clearance(self):
        # Independent geometry. Project the center onto the reachable ball.
        # If x would fall below 56, take the closest point on its vertical
        # chord. Compare with the inverse distance-to-clearance-set formula.
        u=np.arange(241)
        for axis in (0,1):
            p=pose(axis,u)
            dx,dy=(XY[:,None]-p).transpose(2,0,1)
            length=np.hypot(dx,dy)
            for h in range(40,81):
                r=.1*(h+u)
                x=XY[:,0,None]-r*dx/length
                chord=np.sqrt(np.maximum(0,r**2-(XY[:,0,None]-56)**2))
                from_edge=np.hypot(56-p[:,0],np.maximum(0,np.abs(dy)-chord))
                dist=np.where(x<56,from_edge,np.maximum(length-r,0))
                np.testing.assert_array_equal(dist.min(axis=1)>43,CUT[:,axis]>h)

    def test_stability_and_tree(self):
        rng=np.random.default_rng(5504)
        done=0
        for _ in range(110):
            sizes=(4,5,4,5)
            e=[np.where(rng.random((a,b))<.55) for a,b in zip(sizes,sizes[1:])]
            if min(len(a) for a,b in e)==0:
                continue
            g=Graph.make(sizes,e)
            paths=enumerate_paths(g)
            current=rng.random(5)<.8
            paths=paths[current[paths[:,-1]]]
            if not len(paths):
                continue
            d=rng.integers(40,50,size=5)
            d[paths[0,-1]]=40
            tiles=[Tile.make(t,str(i),rng.integers(0,2,(sizes[t],2))) for i,t in enumerate([1,0,1,2])]
            p=plan(g,tiles,current,d[:,None])
            a=explicit(p.tiles,paths,d[:,None])[0][:,:,0]
            w=p.choice['mean']
            if w>=0:
                adv=challenges(g,current,p)
                np.testing.assert_array_equal(adv,(a-a[:,[w]]).max(axis=0))
                level,j=radius(p,adv)
                self.assertEqual(level==1,p.loss[w]==0)
            t=solve(g,p.tiles,current,d,42,44)
            codes=np.array([q.code[paths[:,q.frame]] for q in p.tiles])
            ref=group(codes,d[paths[:,-1]])
            self.assertEqual(t.released,ref['adaptive'][2])
            self.assertEqual(t.reads,ref['adaptive_tiles'][2])
            self.assertFalse(t.execute(lambda i:None)[0])
            scores=[t.execute(lambda i:p.tiles[i].bits[path[p.tiles[i].frame]]) for path in paths]
            self.assertEqual(sum(s for s,k in scores),t.released)
            self.assertEqual(sum(k for s,k in scores),t.reads)
            done+=1
        self.assertGreater(done,80)


if __name__=='__main__':
    unittest.main()
