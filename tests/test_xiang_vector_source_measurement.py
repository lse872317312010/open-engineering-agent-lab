import math
import os
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import xiang_vector_source_measurement as bench


class XiangVectorSourceTests(unittest.TestCase):
    def test_compiled_terms_and_integration(self):
        model=bench.compiled_terms(10000)
        z=model.step({"i":2.,"c":0.,"s":1.})["outputs"]
        self.assertEqual(z["re"],0.)
        self.assertAlmostEqual(z["im"],-.0002)
        t=np.linspace(0,.1,10001)
        y=2*np.sin(20*math.tau*t)
        z=bench.piecewise_fourier(t,y,20)
        self.assertAlmostEqual(z.real,0.,places=8)
        self.assertAlmostEqual(z.imag,-1.,places=5)

    def test_wrong_pdf_link(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"wrong.pdf"
            p.write_bytes(b"wrong")
            with self.assertRaisesRegex(ValueError,"identity"):
                bench.checked_source(p)
            link=Path(d)/"link.pdf"
            link.symlink_to(p)
            with self.assertRaisesRegex(ValueError,"identity"):
                bench.checked_source(link)

    @unittest.skipUnless(os.getenv("OEAL_XIANG_VECTOR_PDF"),"authorized source absent")
    def test_actual_source_vector_measurement(self):
        result=bench.run(os.environ["OEAL_XIANG_VECTOR_PDF"])
        before,after=result["display_spectrum"]
        for row,ratio in ((before,9.281738965),(after,3.590505161)):
            self.assertEqual(row["vertex_count"],10000)
            self.assertAlmostEqual(row["harmonics"][2]["index_ratio_pct"],ratio,places=6)
            self.assertLess(abs(row["bar5_minus_fourth_a"]),4e-6)
            self.assertTrue(row["coordinate_guard_variants"][0]["fifth_lower_exceeds_bar5_upper"])
        self.assertTrue(before["coordinate_guard_variants"][1]["fifth_lower_exceeds_bar5_upper"])
        self.assertFalse(after["coordinate_guard_variants"][1]["fifth_lower_exceeds_bar5_upper"])
        self.assertAlmostEqual(after["bars"][1]["ratio_pct"],.300478966,places=6)
        self.assertEqual(after["source_text_5th_pct"],.03)
        self.assertTrue(all(r["reported_in_terminal_guard"]
                            for r in result["identification_display"]))
        self.assertEqual([r["top_clipped_group_count"] for r in result["position_display"]],[4,4])
        self.assertFalse(result["hardware_acceptance"])
        self.assertFalse(result["source_original_numerical_reproduction"])


if __name__=="__main__":
    unittest.main()
