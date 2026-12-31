import math
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import huo_halfslot_kernel as m


class HalfSlotKernelTest(unittest.TestCase):
    def test_phase_and_images(self):
        r=m.replay()
        self.assertEqual(len(r["rows"]),10)
        for q in r["rows"]:
            row=q["cases"]
            f=q["frequency_Hz"]
            self.assertAlmostEqual(q["conditional_phase_improvement_deg"],360*f*m.H/2)
            self.assertTrue(all(row["ideal_second_slot_advance"]["image_magnitudes"][i]<1e-12
                                for i in (1,3)))
            self.assertTrue(all(v["interval_integral_parity"]<1e-12 for v in row.values()))
            self.assertGreater(row["signed_counterexample"]["fundamental_phase_deg"],
                               q["nonnegative_normalized_phase_interval_deg"][1])
        self.assertFalse(r["current_source_pdf_bytes_verified"])
        self.assertFalse(r["actual_closed_loop_phase_inferred"])

    def test_domain_and_source_pin(self):
        for args in ((0,0,0), (10000,0,0), (1250,3,0), (1250,0,-m.H),
                     (math.nan,0,0)):
            with self.assertRaises(ValueError):
                m.kernel(*args,1,1)
        with patch.dict(m.PINS,{"examples/paper/huo_paper_binding.md":"0"*64}):
            with self.assertRaises(ValueError):
                m.replay()

    def test_atomic_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"out.json"
            args=["--output",str(p)]
            m.main(args)
            m.main([*args,"--verify-only"])
            with self.assertRaises(ValueError):
                m.main(args)
