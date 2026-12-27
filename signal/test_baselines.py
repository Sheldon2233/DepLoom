"""Cross-check both centralized and distributed control bounds."""
from random import Random
from itertools import product
import unittest
from window import Edge, direct, decode
from sweep import code
from baselines import clipped, center, paths, refines
from winners import widths, bits


class TestControls(unittest.TestCase):
    def test_exact_sequence_sets(self):
        rng = Random(84853)
        for _ in range(1700):
            d = rng.randint(1,6)
            k = rng.randint(1,7)
            n = [rng.randint(1,3) for _ in range(d)]
            rank = list(range(d))
            rng.shuffle(rank)
            def expires(num):
                return tuple(rng.randrange(-1,k) for _ in range(num))
            e = [Edge(a,expires(n[i]),expires(n[i+1])) for i,a in enumerate(rank[:-1])]
            f = rank[-1]
            alt = [direct(n,e)]+[clipped(n,e,f,m) for m in ('feasible','guaranteed','local')]+[code(n,e,f)]
            for p,q in zip(alt,alt[1:]):
                self.assertTrue(refines(p,q))
            seq = {tuple(decode(e,f,x,t) for t in range(k))
                   for x in product(*(range(m) for m in n))}
            choice = paths(n,e,f)
            rec = {tuple(next((r for r,s in p if s >= t),f) for t in range(k))
                   for p in choice}
            self.assertEqual(seq,rec)
            self.assertEqual(len(seq),len(choice))
            self.assertEqual(center(n,e,f),bits(len(seq)))
            self.assertLessEqual(bits(len(seq)),sum(widths(alt[-1])))

    def test_disjunctive_blocker(self):
        # Each of the first two gaps can fail but never both.
        e = [Edge(0,(1,),(1,-1)),Edge(1,(-1,1),(1,)),Edge(2,(1,),(1,-1))]
        n = [1,2,1,2]
        self.assertEqual(clipped(n,e,3,"local")[-1], (0,1))
        self.assertEqual(code(n,e,3)[-1], (0,0))


if __name__ == "__main__":
    unittest.main()
