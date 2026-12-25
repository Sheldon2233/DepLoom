"""Regression checks for the reference replay. Run python tools/test_verify.py."""

import unittest

import verify


class ReplayChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bowl = verify.bowl_results()
        cls.carton = verify.carton_results()

    def test_coverage_changes(self):
        checks = {
            "original": (366, 9, 53899, 22279413, 1.724707, 0.661968, 3.038053),
            "additional": (354, 5, 33233, 22262232, 1.182989, 0.226443, 2.441671),
            "equal_rays": (223, 15, 96366, 14746429, 3.046272, 1.455975, 4.934919),
        }
        for name, (groups, changes, reads, recovered, difference, low, high) in checks.items():
            with self.subTest(name=name):
                report = self.bowl[name]
                views = report["changes_vs_on_ties"]
                tie = report["methods"]["on_ties"]
                self.assertEqual(views["groups"], groups)
                self.assertEqual(views["changed"], changes)
                self.assertEqual(views["better"], changes)
                self.assertEqual(views["worse"], 0)
                self.assertEqual(views["changed_reads"], reads)
                self.assertEqual(tie["recovered"], recovered)
                self.assertAlmostEqual(tie["per_ray_minus_pp"], difference, places=6)
                self.assertAlmostEqual(tie["paired_95_pp"][0], low, places=6)
                self.assertAlmostEqual(tie["paired_95_pp"][1], high, places=6)

    def test_pairs_reuse_views(self):
        for key, expected in (("original", (57, 50, 1, 13)), ("additional", (41, 46, 0, 2)),
                              ("equal_rays", (109, 301, 5, 52))):
            pairs = self.bowl[key]["matched_pairs"]
            self.assertEqual(tuple(pairs[k] for k in ("matched_masks", "higher", "equal", "lower")),
                             expected)

    def test_joint_patterns_can_add_information(self):
        row = next(z for z in verify.table("visibility", False) if z["mask"] == "184")
        group = verify.current_groups(row)[6]
        self.assertEqual(len(group), 96)
        rays = next(v for (age, _, name), v in verify.headers(row).items() if (age, name) == (80, "B"))
        deadlines = verify.first_failures()
        score = verify.score(group, verify.earliest(group, deadlines), deadlines, 80, rays)
        self.assertEqual(score["per_ray"], 0)
        self.assertEqual(score["joint"], 93 * 41)

    def test_additional_masks_ec2_interval_crosses_zero(self):
        low, high = self.bowl["additional"]["methods"]["ec2"]["paired_95_pp"]
        self.assertAlmostEqual(low, -0.544249, places=6)
        self.assertAlmostEqual(high, 4.313490, places=6)

    def test_continuous_center_sensitivity(self):
        result = self.bowl["continuous_centers"]
        self.assertEqual(result["eligible"], 39214531)
        self.assertEqual(result["methods"]["per_ray"]["recovered"], 22849143)
        self.assertEqual(result["methods"]["ec2"]["recovered"], 21524883)

    def test_carton_targets(self):
        for name, values in (("window_pooled", (8374287, 7954732, 8052498)),
                             ("window_at_60", (202865, 200132, 191142)),
                             ("known_60", (202865, 199726, 201834)),
                             ("offset_sweep_at_60", (1803143, 1774086, 1688885))):
            block = self.carton[name]
            self.assertEqual((block["eligible"], block["methods"]["per_ray"]["recovered"],
                              block["methods"]["ec2"]["recovered"]), values)
        self.assertEqual(self.carton["window_at_60"]["methods"]["on_ties"]["recovered"], 183420)
        self.assertEqual(self.carton["window_pooled"]["methods"]["on_ties"]["recovered"], 7658202)
        counts = self.carton["counts"]
        self.assertEqual(counts["reads"], 1451277)
        self.assertEqual(counts["known_reads"], 1061505)
        self.assertEqual(counts["excess_waits_at_60"], 1562976)
        self.assertEqual(counts["switched"], 161028)


if __name__ == "__main__":
    unittest.main()
