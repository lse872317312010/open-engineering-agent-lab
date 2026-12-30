import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import classic_briz_induction_fig20 as m


class BrizFig20(unittest.TestCase):
    def test_phasor_and_native(self):
        for kind in ("classical", "complex"):
            a, _ = m.phasor(kind, 160, 3, 160)
            self.assertAlmostEqual(a[0].real, 1)
            self.assertAlmostEqual(a[0].imag, 0)
            b, _ = m.phasor(kind, 160, 3, 160, True)
            self.assertGreater(abs(a[0] - b[0]), 0.1)
            c = m.native(kind, 160, 3, 400, 25e-6)
            self.assertLess(c["max_current_error"], 1e-7)
        a, _ = m.phasor("classical", 0, 3, 200)
        b, _ = m.phasor("complex", 0, 3, 200)
        self.assertEqual(a[0], b[0])

    def test_wrong_source_and_output(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "bad.pdf"
            p.write_bytes(b"wrong")
            fresh = Path(td) / "result.json"
            with self.assertRaises(ValueError):
                m.publish(p, fresh)
            self.assertFalse(fresh.exists())
            with self.assertRaises(FileExistsError):
                m.publish(p, p)
            alias = Path(td) / "alias.json"
            alias.symlink_to(p)
            with self.assertRaises(FileExistsError):
                m.publish(p, alias)
            self.assertEqual(p.read_bytes(), b"wrong")

    @unittest.skipUnless(
        os.getenv("OEAL_BRIZ_FIG20_PDF") and importlib.util.find_spec("PIL"),
        "exact local source and optional raster dependency absent",
    )
    def test_actual(self):
        r = m.report(Path(os.environ["OEAL_BRIZ_FIG20_PDF"]))
        self.assertEqual(len(r["source_graph"]), 32)
        for kind, wrong in (("classical", 22), ("complex", 47)):
            for slip in (0.0, 3.0, 6.0):
                b = [
                    x
                    for a in r["source_graph"]
                    if a["kind"] == kind
                    for x in a["branches"]
                    if x["assumed_slip_Hz"] == slip
                ]
                self.assertEqual(len(b), 48)
                self.assertEqual(sum(x["inside_union"] for x in b), 48)
                self.assertEqual(sum(x["wrong_inside_union"] for x in b), wrong)
        peak = r["classical_peak_local"]
        self.assertGreater(peak["uppermost_ink_box"][0], 1.24)
        self.assertFalse(any(a["source_top_box_overlap"] for a in peak["branches"]))
        self.assertEqual(len(r["periodic_initial_native"]), 54)
        self.assertEqual(len(r["zero_initial_native"]), 6)
        self.assertLess(
            max(a["fine"]["max_current_error"] for a in r["periodic_initial_native"]), 3e-8
        )
        self.assertGreater(
            max(a["fine"]["terminal_current_error"] for a in r["zero_initial_native"]), 0.0029
        )
        self.assertEqual(
            sum(
                a[q]["native_steps"]
                for key in ("periodic_initial_native", "zero_initial_native")
                for a in r[key]
                for q in ("coarse", "fine")
            ),
            244800,
        )
        self.assertIsNone(r["source_rated_slip_Hz"])
        self.assertFalse(r["hardware_acceptance"])
