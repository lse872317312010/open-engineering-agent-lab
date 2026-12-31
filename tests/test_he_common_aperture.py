import tempfile
import unittest
from pathlib import Path

from benchmarks import he_common_aperture as m


class HeApertureTest(unittest.TestCase):
    def test_clock_and_causality(self):
        edges = [0.0, m.T, 2 * m.T]
        volt = [1 + 2j, 3 + 4j]
        for kind, total in (("first", m.H), ("second", m.H), ("full", m.T)):
            pieces = m.segments(0, kind, m.OFFSET, edges, volt)
            self.assertAlmostEqual(sum(x[1] for x in pieces), total)
            self.assertTrue(all(t < m.T if u == volt[0] else t >= m.T for t, dt, u in pieces))
            for t, dt, u in pieces:
                if u == volt[0]:
                    self.assertLessEqual(t + dt, m.T + 1e-15)
        for d in (-0.1, 1.0):
            with self.assertRaises(ValueError):
                m.segments(0, "second", d, edges, volt)

    def test_conditional_rank_and_bias(self):
        r = m.run()
        self.assertEqual(r["new_native_segments"], 600)
        self.assertFalse(r["source_pdf_reverified"])
        self.assertFalse(r["original_4800_holds_replayed"])
        for row in r["rows"]:
            self.assertLess(row["max_native_exact_error_a"], 1e-9)
            self.assertLess(row["max_analytic_fd_column_error_a"], 2e-8)
            dual = row["groups"]["dual"]
            full = row["groups"]["full"]
            self.assertEqual(dual["known_time"]["rank"], 3)
            self.assertEqual(dual["shared_offset_unknown"]["rank"], 4)
            self.assertGreater(dual["wrong_zero_offset"]["rms_a"], 0.001)
            if row["injection_a"] == 0:
                self.assertEqual(full["shared_offset_unknown"]["rank"], 2)
                self.assertTrue(dual["tangent_extrapolation_rejected"])
            else:
                self.assertEqual(full["shared_offset_unknown"]["rank"], 4)
                self.assertLess(
                    dual["shared_offset_unknown"]["relative_condition"],
                    full["shared_offset_unknown"]["relative_condition"],
                )

    def test_atomic_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "out.json"
            m.main(["--output", str(path)])
            before = path.read_bytes()
            m.main(["--output", str(path), "--verify-only"])
            self.assertEqual(path.read_bytes(), before)
            with self.assertRaises(ValueError):
                m.main(["--output", str(path)])
            with self.assertRaises(ValueError):
                m.main(["--output", str(m.ROOT / "reject-he-aperture.json")])
