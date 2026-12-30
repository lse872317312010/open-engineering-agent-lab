import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import kim_carrier_sequence as k


class KimCarrierTest(unittest.TestCase):
    def test_native_epochs_and_guard(self):
        a = k.sequence("pvi2", 1.0, "torque", True, "below", 1e-6, count=20)
        self.assertEqual(a["completed_periods"], 20)
        self.assertLess(a["max_local_reference_a"], 1e-10)
        self.assertLess(a["midpoint_a"]["peak"], 0.05)
        self.assertGreater(a["stale_a"]["peak"], 1.0)
        with self.assertRaisesRegex(ValueError, "ADC aperture"):
            k.carrier("pvi2", 0, 1.0, np.array([0.0, 1.0]), 0.0, True, "below", 7e-6)
        with self.assertRaisesRegex(ValueError, "sequence domain"):
            k.sequence("pvi2", 2.0, "torque", True, "below", 1e-6, count=20)

    def test_wrong_pdf(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError, "exact source"):
                k.pages(p)

    def test_exact_source_display(self):
        pdf = os.getenv("OEAL_KIM_CARRIER_PDF")
        pages = os.getenv("OEAL_KIM_CARRIER_PAGES")
        if not pdf:
            self.skipTest("operator exact source absent")
        r = k.source_display(k.pages(Path(pdf), Path(pages) if pages else None))
        self.assertEqual(tuple(r), ("pvi4", "pvi2", "rvi3"))
        self.assertEqual(sum(x is None for x in r["rvi3"]["detected_edges_x"]), 1)
        for a in r.values():
            self.assertTrue(all(v is None or v[0] <= 200 <= v[1] for v in a["spacing_us_bounds"]))
            self.assertTrue(
                all(
                    v is None or v[0] <= 200 * a["source_injection_periods"] <= v[1]
                    for v in a["repeat_cycle_us_bounds"]
                )
            )
        self.assertGreater(r["pvi4"]["displayed_error_peak_a_bounds"][0], 0.59)
        self.assertLessEqual(r["pvi2"]["displayed_error_peak_a_bounds"][1], 0.6)
