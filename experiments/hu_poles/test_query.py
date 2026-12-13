import unittest

from query import QUERY, recompute, run, sources


class LocalCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = sources()

    def test_adjacent_ns(self):
        for example in QUERY["expected"]:
            q = dict(example)
            expected = q.pop("status")
            self.assertEqual(run(self.src, **q)["status"], expected)

    def test_unregistered_and_edit(self):
        report = run(self.src, -710, 0.52, 0.53, 16555)
        self.assertEqual(recompute(self.src, report), report)
        altered = dict(report, request=dict(report["request"], hz=710))
        with self.assertRaises(ValueError):
            recompute(self.src, altered)

    def test_invalid_coordinates(self):
        for col, value in enumerate([float("nan"), 0.01, 2.41, 25001]):
            row = [125, 1.0, 0.4, 12000]
            row[col] = value
            with self.assertRaises(ValueError):
                run(self.src, *row)
        for age in (1.5, False):
            with self.assertRaises(ValueError):
                run(self.src, 0, 1, 0.4, age)

    def test_transport_last_digit_and_resealed_box(self):
        import copy

        from query import checksum

        report = run(self.src, -710, 0.52, 0.53, 16555)
        self.assertEqual(report["sha256"], checksum(report))
        broken = copy.deepcopy(report)
        broken["boxes"][1][4] -= 1
        self.assertNotEqual(checksum(broken), report["sha256"])
        with self.assertRaisesRegex(ValueError, "checksum"):
            recompute(self.src, broken)
        broken["sha256"] = checksum(broken)
        with self.assertRaisesRegex(ValueError, "inconsistent boxes"):
            recompute(self.src, broken)
        previous = report.copy()
        previous.pop("sha256")
        self.assertEqual(recompute(self.src, previous), report)
