"""Check subset sufficiency, exact minima and the full-delivery failure."""
import unittest
from random import Random
from itertools import product
from window import Edge, snapshot
from winners import brute, labels, widths, partition
from partial import code, absent, before, select
from sweep import code as full
from baselines import clipped, refines


class TestPartial(unittest.TestCase):
    def test_subsets(self):
        rng = Random(51870)
        for j in range(950):
            m = rng.randint(1, 6)
            n = [rng.randint(1,3) for _ in range(m)]
            k = rng.randint(1,5)
            order = list(range(m))
            rng.shuffle(order)
            def expiry(num):
                return tuple(rng.randrange(-1,k) for _ in range(num))
            edges = [Edge(r,expiry(n[i]),expiry(n[i+1])) for i,r in enumerate(order[:-1])]
            f = order[-1]
            q = [[0]*num for num in n]
            priors = absent(edges,q)
            all_codes = []
            for cap in [1,2,m]:
                masks = [select(edges,priors,a) for a in range(1<<m) if a.bit_count() <= cap]
                menus = [snapshot(e,t) for e in masks for t in range(k)]
                c = code(n,edges,f,cap)
                self.assertEqual(c,labels(n,menus,f))
                if j%25 == 0:
                    self.assertEqual(c,brute(n,menus,f))
                all_codes.append(c)
            self.assertEqual(all_codes[1], all_codes[-1])
            self.assertTrue(refines(all_codes[-1],full(n,edges,f)))
            self.assertTrue(refines(clipped(n,edges,f,"local"),all_codes[-1]))
            self.assertEqual(all_codes[-1],before(n,edges,f,q))
            # With preview as decoder side information only, compare the
            # conflict relation on supported pairs sharing the same q.
            q = [[rng.randrange(2) for _ in range(num)] for num in n]
            priors = absent(edges,q)
            menus = [snapshot(select(edges,priors,a),t)
                     for a in range(1<<m) for t in range(k)]
            a = labels(n,menus,f)
            b = before(n,edges,f,q)
            for preview,x,y in zip(q,a,b):
                self.assertEqual(partition(zip(preview,x)), partition(zip(preview,y)))

    def test_hidden_collective(self):
        # The first slider either clears gap 0 or gap 1. Without its
        # reply neither is certified. A third option then matters.
        e = [Edge(0,(0,),(0,-1)), Edge(1,(-1,0),(0,)), Edge(2,(0,),(0,-1))]
        n = (1,2,1,2)
        self.assertEqual(widths(full(n,e,3)), (0,1,0,0))
        self.assertEqual(widths(code(n,e,3,1)), (0,1,0,1))


if __name__ == '__main__':
    unittest.main()
