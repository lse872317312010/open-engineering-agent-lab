import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import bach_delay_current_compensation as bench


class BachDelayTests(unittest.TestCase):
    def test_compiler_clock_and_singular(self):
        ts = 50e-6
        model = bench.compile_ratio(ts)
        status, td, correction = bench.ratio(model, ts, 1., 2., 3., 0., 1.)
        self.assertEqual(status, "valid")
        self.assertAlmostEqual(td/ts, .25)
        self.assertAlmostEqual(correction, .5)
        self.assertEqual(bench.ratio(model, ts, 1., 2., -1., 0., 1.),
                         ("singular", None, None))
        self.assertEqual(bench.ratio(model, ts, -1., 2., 3., 0., 1.)[0], "outside_clock")
        self.assertEqual(bench.ratio(model, ts, 5., 2., 3., 0., 1.)[0], "outside_clock")
        with self.assertRaises((ValueError, ZeroDivisionError)):
            model.step(dict(m0=1., m1=2., m2=-1., p0=0., p1=1.))

    def test_wrong_pdf_and_link(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"source.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "identity"):
                bench.checked_pdf(p)
            linked = Path(d)/"linked.pdf"
            linked.symlink_to(p)
            with self.assertRaisesRegex(ValueError, "identity"):
                bench.checked_pdf(linked)

    def test_native_condition_and_failures(self):
        rows = [bench.run_case(50e-6, .5, branch, 140) for branch in (
            "ss_baseline", "source_guarded", "oracle_apply_state")]
        for row in rows:
            self.assertEqual(sum(row["status_counts"].values()), 140)
            self.assertLess(row["native_independent_hold_max_error"], 1e-6)
        self.assertGreater(rows[1]["status_counts"]["outside_clock"], 0)
        self.assertEqual(rows[2]["initial_state_vs_actual_apply_vector_rmse_a"], 0.)

    @unittest.skipUnless(os.getenv("OEAL_BACH_SOURCE_PDF"), "authorized local source absent")
    def test_exact_source_identity_and_full_run(self):
        result = bench.run(os.environ["OEAL_BACH_SOURCE_PDF"])
        self.assertFalse(result["original_numerical_reproduction"])
        self.assertFalse(result["source_sampling_period_known"])
        self.assertFalse(result["hardware_acceptance"])
        rows = result["native_cases"]
        self.assertEqual(len(rows), 12)
        self.assertEqual(sum(x["ticks"] for x in rows), 7200)
        self.assertEqual([r["status_counts"]["outside_clock"] for r in rows
                          if r["branch"] == "source_guarded"], [112,96,84,69])
        self.assertTrue(all(x["min_time_ignore_load_s"] > x["source_zoom_end_s_if_ms"]
                            for x in result["source_startup_conditional_time_bound"]))


if __name__ == "__main__":
    unittest.main()
