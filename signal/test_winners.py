"""Exhaustive truth-table checks independent of the two directional passes."""
from itertools import product
from random import Random
import unittest
from winners import Route, labels, brute, representative, best, pack, unpack


def all_pairs(k):
    return list(product((0, 1), repeat=k))


class TestWinner(unittest.TestCase):
    def compare(self, n, menus, d, packets=False):
        got = labels(n, menus, d)
        self.assertEqual(got, brute(n, menus, d))
        side = labels(n, menus, d, "side")
        for x, y in zip(side, got):
            for i in range(len(x)):
                for j in range(i):
                    if x[i] == x[j]:
                        self.assertEqual(y[i], y[j])
        if packets:
            for z in product(*(range(m) for m in n)):
                rep = unpack(got, pack(got, z))
                self.assertEqual(rep, tuple(t[y] for t, y in zip(representative(got), z)))
                for e in menus:
                    self.assertEqual(best(e, z, d), best(e, rep, d))

    def test_exhaustive(self):
        # All binary two-edge tests and all rank orders including fallback.
        from itertools import permutations
        for x, y, u, v in product(all_pairs(2), repeat=4):
            for r, t, d in permutations(range(3)):
                edges = [(Route(r, x, y),), (Route(t, u, v),)]
                self.compare((2, 2, 2), [edges], d, True)

    def test_random_menus(self):
        rng = Random(531057)
        for i in range(2500):
            n = [rng.randrange(1, 4) for _ in range(2+i % 5)]
            degree = [1 if i % 2 else rng.randrange(4) for _ in n[1:]]
            rank = list(range(sum(degree)+1))
            rng.shuffle(rank)
            def edge(j, start, count):
                def flag(a):
                    return tuple(rng.randrange(2) for _ in range(a))
                return tuple(Route(rank[k], flag(n[j]), flag(n[j+1]))
                             for k in range(start, start+count))
            menus = [[edge(j, sum(degree[:j]), q) for j, q in enumerate(degree)]
                     for _ in range(1+i % 3)]
            self.compare(n, menus, rank[-1], i % 37 == 0)

    def test_fast_alternative(self):
        # The first lane always beats the second when that lane is open.
        e = [(Route(0, (1,), (0, 1)),), (Route(1, (0, 1), (0, 1)),)]
        self.assertEqual(labels((1, 2, 2), [e], 2)[2], (0, 0))
        self.assertEqual(labels((1, 2, 2), [e], 2, "side")[2], (0, 1))
        late = [(Route(0, (0,), (0, 1)),), e[1]]
        self.assertEqual(labels((1, 2, 2), [e, late], 2)[2], (0, 1))

    def test_conjunction_is_needed(self):
        # The two row profiles of XOR give the same possible winners.
        # They disagree pointwise, illustrating the factorization assumption.
        self.assertEqual({x ^ 0 for x in [0, 1]}, {x ^ 1 for x in [0, 1]})
        self.assertNotEqual(0 ^ 0, 0 ^ 1)

    def test_product_domain_is_needed(self):
        # The only supported pairs are (0,0) and (1,1). With this promise
        # a single bit from either site communicates the AND exactly.
        e = [(Route(0, (0, 1), (0, 1)),)]
        c = labels((2, 2), [e], 1)
        self.assertEqual(c, ((0, 1), (0, 1)))
        self.assertEqual([best(e, (v, v), 1) for v in (0, 1)], [1, 0])

    def test_packet_errors(self):
        m = ((0, 1, 2), (0, 0))
        for invalid in [b"", b"\x03", b"\x80", b"\x01\x00"]:
            self.assertRaises(ValueError, unpack, m, invalid)
        self.assertEqual(unpack(((0, 0),), b""), (0,))

    def test_nonincident_outranks(self):
        e = [(Route(0, (1,), (1,)),), (), (Route(2, (0, 1), (0, 1)),)]
        self.compare((1, 1, 2, 2), [e], 3, True)
        self.assertEqual(labels((1, 1, 2, 2), [e], 3)[2:], ((0, 0), (0, 0)))

    def test_path_tie_rule(self):
        e = [(Route(0, (0, 1), (0, 1)),), (Route(1, (1, 1), (1, 1)),)]
        self.compare((2, 2, 2), [e], 2, True)
        self.assertRaises(ValueError, labels, (2,2,2), [e], 1)


if __name__ == "__main__":
    unittest.main()
