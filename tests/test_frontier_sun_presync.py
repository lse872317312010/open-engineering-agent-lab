import importlib.util
import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import frontier_sun_presync as s


class SunPresyncTests(unittest.TestCase):
    def test_component(self):
        r=s.component_checks(s.model())
        self.assertEqual(r["probes"],63)
        self.assertLess(r["max_error"],1e-12)
        self.assertTrue(r["antipodal_rejected"])
        self.assertTrue(r["literal_negative_upper_branch_rejected"])
        self.assertAlmostEqual(abs(r["wrap_vector_deg"]),180.)
        self.assertAlmostEqual(r["wrap_scalar_deg"],0.)
        self.assertLess(r["midpoint_cases"][0]["norm"],.009)
        self.assertLess(r["inside_edge_dW_per_rpm"],0.)
        self.assertEqual(r["outside_edge_dW_per_rpm"],0.)
        self.assertEqual(s.weight(-150.),s.weight(150.))
        self.assertEqual(s.weight(120.),1.)
        self.assertEqual(s.weight(180.),0.)
        self.assertEqual(r["one_tick_stale_demodulated_sign"],-1)

    def test_bad_domain(self):
        m=s.model()
        for v in (float("nan"),float("inf")):
            with self.assertRaises(ValueError):
                s.weight(v)
        with self.assertRaisesRegex(ValueError,"antipodal"):
            s.blend(m,150.,0.,math.pi)
        with self.assertRaises(ValueError):
            s.output(m,0j,0j,1.1,0.,0.,0.)

    def test_wrong_source(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"wrong exact Sun"):
                s.display(p)

    @unittest.skipUnless(importlib.util.find_spec("numpy"),"optional native numpy")
    def test_native_conditional(self):
        d=s.native(s.model())
        self.assertEqual(d["unique_native_holds"],1600)
        self.assertEqual(d["unique_native_substeps"],6400)
        self.assertFalse(d["source_hfi_estimator_reproduced"])
        self.assertFalse(d["source_pll_reproduced"])
        a=d["cases"]
        self.assertEqual(len(a),6)
        self.assertEqual(sum(x["local_fine_compare_count"] for x in a),120)
        self.assertTrue(all(x["accepted_holds"]==800 for x in a))
        self.assertTrue(all(not x["source_pi_units_confirmed"] for x in a))
        self.assertLess(max(x["native_port_reference_max"] for x in a),1e-12)
        self.assertLess(max(x["compiled_correction_reference_max"] for x in a),1e-12)
        self.assertLess(a[1]["fused_transition_max_deg"],a[0]["fused_transition_max_deg"])
        self.assertGreater(a[2]["fused_transition_max_deg"],130.)
        self.assertGreater(a[3]["fused_transition_max_deg"],2.9)
        self.assertAlmostEqual(a[4]["hfi_epoch_only_max_deg"],.54)
        self.assertGreater(a[5]["fused_transition_max_deg"],6.)
        self.assertLess(max(x["local_fine_max_Wb"] for x in a),4e-6)

    @unittest.skipUnless(os.getenv("OEAL_SUN_PRESYNC_PDF") and
                         importlib.util.find_spec("fitz") and importlib.util.find_spec("numpy"),
                         "exact operator-local Sun PDF")
    def test_exact_display(self):
        a=s.display(Path(os.environ["OEAL_SUN_PRESYNC_PDF"]))
        self.assertEqual([x["reported_deg"] for x in a["wrap_rows"]],[18.,3.])
        self.assertTrue(all(x["printed_overlap"] for x in a["wrap_rows"]))
        self.assertEqual([x["visible_hfi_observer_offset_px"] for x in a["wrap_rows"]],[64.,1.5])
        self.assertEqual([x["visible_10_90_width_px"] for x in a["weight_windows"]],[15,29])
        self.assertTrue(all(x["visible_10_90_ms"][1]<x["reported_full_region_ms"]
                            for x in a["weight_windows"]))
