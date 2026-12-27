import unittest
from random import Random
from itertools import combinations, product
from before_preview import solve, conflicts, compile_fields
from winners import Route, labels, best


class TestBeforePreview(unittest.TestCase):
    def test_all_graphs(self):
        # Compare every undirected graph on five vertices to all partitions.
        edges = list(combinations(range(5), 2))
        for x in range(1 << len(edges)):
            g = [0]*5
            for i, (a,b) in enumerate(edges):
                if x & (1<<i):
                    g[a] |= 1<<b
                    g[b] |= 1<<a
            c, lb, attempts = solve(tuple(g))
            k = max(c)+1
            self.assertTrue(lb <= k)
            def good(colors):
                return all(not g[i] & (1<<j) or colors[i] != colors[j] for i,j in edges)
            self.assertTrue(good(c))
            if k > 1:
                self.assertFalse(any(good(a) for a in product(range(k-1),repeat=5)))

    def test_odd_cycle(self):
        # Realize a non-perfect confusion graph through side information.
        pairs = []
        marks = []
        for i in range(5):
            pairs += [(i,i),((i+1)%5,i)]
            marks += [0,1]
        c, lo, tries = solve(conflicts(pairs, marks, 5))
        self.assertEqual((max(c)+1, lo, tries), (3,2,1))

    def test_versus_contexts(self):
        rng = Random(8177423)
        for j in range(600):
            n = [3,3,3]
            pairs = [[(a,b) for a in range(m) for b in range(2)
                      if b == 0 or rng.randrange(2)] for m in n]
            counts = list(map(len, pairs))
            def flags(i):
                return tuple(rng.randrange(2) for _ in pairs[i])
            menus = [[(Route(i, flags(i), flags(i+1)),) for i in range(2)] for _ in range(2)]
            tags = labels(counts, menus, 3)
            fields = compile_fields(pairs, tags, n)
            expected = [set() for _ in n]
            cache = [{} for _ in n]
            for x in product(*(range(len(a)) for a in pairs)):
                acts = tuple(best(me,x,3) for me in menus)
                rep = []
                for i, s in enumerate(x):
                    z,q = pairs[i][s]
                    tab, inv = fields[i][:2]
                    rep.append(inv[q,tab[z]])
                    group = cache[i].setdefault((x[:i], q, x[i+1:]),{})
                    for w, prev in group.items():
                        if prev != acts:
                            expected[i].add(tuple(sorted((w,z))))
                    group[z] = acts
                self.assertEqual(acts,tuple(best(me,rep,3) for me in menus))
            for i in range(3):
                g = conflicts(pairs[i],tags[i],3)
                self.assertEqual({(a,b) for a,b in combinations(range(3),2) if g[a]&(1<<b)},expected[i])


if __name__ == "__main__":
    unittest.main()
