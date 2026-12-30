import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import frontier_wang_ssfm as w


class WangTests(unittest.TestCase):
    def test_source_free_math(self):
        out=w.run()
        self.assertTrue(out["fs_lt_fc"])
        self.assertLess(out["static_error"],1e-14)
        self.assertEqual(out["odd_error"],0)
        self.assertGreaterEqual(out["min_dissipation"],0)
        self.assertAlmostEqual(out["near_zero_derivative"],22.21348)
        self.assertFalse(out["full_publication_acceptance"])
        self.assertFalse(out["hardware_acceptance"])
        self.assertNotIn("source_display",out)
        self.assertNotIn("native_conditional",out)

    def test_filter(self):
        out=w.filter_probe(w.model())
        self.assertLess(out["max_independent_error"],1e-12)
        self.assertEqual(out["steps"],2000)
        self.assertEqual(out["step90_samples"],728)
        self.assertTrue(out["no_sample_clock"])
        self.assertAlmostEqual(out["steady_time_constant_samples"],316.227897778,places=8)

    def test_invalid_domain(self):
        m=w.model()
        for kwargs in (dict(p=(1.,.5,0.,1.)),dict(q=-1.),dict(r=0.),
                       dict(kt=0.),dict(cov=-1.),dict(z=float("nan"))):
            with self.assertRaises(ValueError):
                w.evaluate(m,0.,**kwargs)
        self.assertGreater(w.evaluate(m,.05)["torque"],0.)
        self.assertNotEqual(w.evaluate(m,.05)["torque"],
                            w.evaluate(m,.05,p=(w.P[1],w.P[0],*w.P[2:]))["torque"])

    def test_wrong_source_pre_decoder(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"wrong exact Wang PDF"):
                w.display(p)

    @unittest.skipUnless(importlib.util.find_spec("numpy"),"optional native numpy")
    def test_native_conditional(self):
        out=w.native_probe(w.model())
        self.assertEqual(out["holds"],1280)
        self.assertFalse(out["source_plant"])
        self.assertLess(out["cases"][0]["max_speed_change"],1e-12)
        self.assertGreater(out["cases"][2]["max_speed_change"],
                           out["cases"][1]["max_speed_change"])
        self.assertGreater(out["cases"][3]["max_speed_change"],.03)

    @unittest.skipUnless(os.environ.get("OEAL_WANG_SSFM_PDF") and
                         importlib.util.find_spec("fitz") and importlib.util.find_spec("numpy"),
                         "operator-local exact PDF and optional decoder")
    def test_exact_display(self):
        out=w.display(Path(os.environ["OEAL_WANG_SSFM_PDF"]))
        self.assertEqual(out["marker_count"],33)
        self.assertEqual(out["mirror_center_max"],0.)
        self.assertAlmostEqual(out["signed_display_r2"],.9977960953777099)
        self.assertLess(out["positive_display_fit"]["r2"],.9)
        self.assertEqual(out["literal_table"]["overlap_fit"],1)
        self.assertGreater(out["positive_relative_condition"],1e12)
        self.assertAlmostEqual(out["plot_tail_slope"],.1615012106537531)
        self.assertEqual(out["half_visc_conditional"]["overlap_fit"],10)
