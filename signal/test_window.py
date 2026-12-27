"""Compare the horizon-free launch test with exhaustive contexts."""
from random import Random
from itertools import product, permutations
import unittest
from window import Edge, code, signature, snapshot, decode, index_edges
from winners import labels, brute
import sweep


class TestWindow(unittest.TestCase):
    def compare(self, n, e, d, k, exhaustive=False):
        menus = [snapshot(e, t) for t in range(k)]
        a = code(n, e, d)
        self.assertEqual(sweep.signature(n,e,d), signature(n,e,d))
        self.assertEqual(a, labels(n, menus, d))
        if not exhaustive:
            return
        self.assertEqual(a, brute(n, menus, d))
        sig = signature(n, e, d)
        target = [[[-1, -1] for _ in range(m)] for m in n]
        for symbols in product(*(range(m) for m in n)):
            for t in range(k):
                r = decode(e, d, symbols, t)
                if r == d:
                    continue
                g = [x.rank for x in e].index(r)
                for i in (g, g+1):
                    x = target[i][symbols[i]]
                    x[g+1-i] = max(x[g+1-i], t)
        self.assertEqual(sig, tuple(tuple(map(tuple, x)) for x in target))

    def test_two_slots_every_assignment(self):
        for a in product((-1, 0, 1), repeat=6):
            for r, s, d in permutations(range(3)):
                edges = [Edge(r, a[:1], a[1:3]), Edge(s, a[3:5], a[5:])]
                self.compare([1, 2, 1], edges, d, 2, True)

    def test_random(self):
        rng = Random(63975)
        for j in range(3000):
            ranks = list(range(2+j%7))
            rng.shuffle(ranks)
            n = [rng.randrange(1, 4) for _ in ranks]
            k = rng.randrange(1, 8)
            def times(m):
                return tuple(rng.randrange(-1, k) for _ in range(m))
            e = [Edge(r, times(n[i]), times(n[i+1])) for i, r in enumerate(ranks[:-1])]
            self.compare(n, e, ranks[-1], k, j % 5 == 0)

    def test_rare_middle_slot(self):
        # The second motion can win only at 52 ms. Testing only the
        # interval endpoints misses its dependence on the last device.
        raw = [Edge(0, (50,), (100,)), Edge(1, (60,), (60, 39))]
        n = (1, 1, 2)
        self.assertEqual(code(n, index_edges(raw, [40, 64]), 2)[2], (0, 0))
        a = index_edges(raw, [40, 52, 64])
        self.assertEqual(code(n, a, 2)[2], (0, 1))
        self.assertEqual([decode(a, 2, (0,0,0), t) for t in range(3)], [0,1,2])

    def test_noncontiguous_winning_times(self):
        # On edge 1, two right symbols give windows {0} and {2}.
        # With a fixed left symbol its possible wins have a hole at t=1.
        e = [Edge(1, (2,), (0,2)), Edge(0, (-1,1), (2,))]
        self.assertEqual(signature([1,2,1], e, 2)[0][0][1], 2)
        self.assertEqual([any(decode(e,2,(0,m,0),t)==1 for m in (0,1))
                          for t in range(3)], [True,False,True])
        self.compare([1,2,1], e,2,3,True)

    def test_bound_for_ordered_offsets(self):
        # With n ordered positions, each side's flag is a threshold.
        # Across k clocks each interior site has at most 2*k+1 classes.
        for k in [1, 2, 3, 6]:
            m = 2*k+1
            e = [Edge(0, (k-1,-1), tuple(min(k-1,i-1) for i in range(m))),
                 Edge(1, tuple(min(k-1,m-2-i) for i in range(m)), (k-1,))]
            self.assertEqual(len(set(code((2,m,1), e, 2)[1])), m)
            self.compare((2,m,1), e, 2, k, True)


if __name__ == "__main__":
    unittest.main()
