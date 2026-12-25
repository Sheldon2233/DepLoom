"""Regression checks for the two traces. Run python tools/test_explain.py."""

import io
import unittest
from contextlib import redirect_stdout

import explain
import verify as v


class TraceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.deadlines = v.first_failures()

    def test_ranking_and_recovery(self):
        ys, tiles, scores, full, tie = explain.select(68, 16, self.deadlines)
        self.assertEqual(len(ys), 80)
        self.assertEqual((full, tie), ((40, 10, "A"), (80, 12, "C")))
        self.assertEqual(scores[full]["per_ray"], scores[80, 18, "A"]["per_ray"])
        self.assertEqual([(scores[q]["path_time"], scores[q]["per_ray"]) for q in (full, tie)],
                         [(41, 2091), (82, 1052)])
        n, eligible, gain, _, _ = explain.replay(ys, tiles, self.deadlines, tiles)
        self.assertEqual((n, eligible), (6330, 245133))
        self.assertEqual((gain[full], gain[tie]), (153486, 56640))
        self.assertEqual(gain[80, 18, "A"], 157563)
        other = v.replay_view(ys, tiles, self.deadlines)
        for method, expected in (("reads", n), ("eligible", eligible), ("per_ray", gain[full]),
                                 ("on_ties", gain[tie]), ("best", max(gain.values()))):
            self.assertEqual(other[method], expected)

    def test_opposite_examples_share_the_current_view(self):
        ys, tiles, _, full, tie = explain.select(68, 16, self.deadlines)
        _, _, _, supports, _ = explain.replay(ys, tiles, self.deadlines, [full, tie])
        for axis, order in ((1, (full, tie)), (0, (tie, full))):
            y, reads = explain.stationary_example(ys, tiles, supports, self.deadlines, order, axis, 60)
            self.assertIn(y, ys)
            self.assertEqual([r[2] for r in reads], [True, False])
            self.assertLessEqual(v.earliest(ys, self.deadlines)[axis], 60)
            for q, (bits, count, clear) in zip(order, reads):
                # Rebuild each measurement from the disk equation and invert it.
                def pattern(z):
                    return "".join(str(int((r-z)**2 + 45.25**2 <= 46**2)) for r in tiles[q])
                self.assertEqual(bits, pattern(y))
                possible = {x for x in ys if any(pattern(z) == bits for z in v.near(x, q[0]//10))}
                self.assertEqual(len(possible), count)
                self.assertEqual(all(self.deadlines[x][axis] > 60 for x in possible), clear)

    def test_joint_counterexample(self):
        ys, tiles, scores, full, _ = explain.select(184, 6, self.deadlines)
        candidate = (80, 6, "B")
        self.assertNotEqual(candidate, full)
        self.assertEqual((scores[candidate]["per_ray"], scores[candidate]["joint"]), (0, 3813))
        n, _, gains, groups, counts = explain.replay(ys, tiles, self.deadlines, [candidate])
        self.assertEqual((n, counts[candidate, 0], len(groups[candidate][0])), (7626, 7383, 93))
        self.assertEqual(gains[candidate], 7383 * 41)
        for y in (-9, -8, -7):
            old = v.near(y, 8)
            for ray in tiles[candidate]:
                self.assertTrue(any(abs(z-ray) > 8 for z in old))
            self.assertFalse(any(abs(z+10) > 8 and abs(z+6) > 8 for z in old))
        with redirect_stdout(io.StringIO()) as output:
            explain.joint_example(self.deadlines)
        self.assertIn("-10 and -6 mm", output.getvalue())


if __name__ == "__main__":
    unittest.main()
