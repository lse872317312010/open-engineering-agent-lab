import importlib.util
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

from benchmarks import zwerger_hil_source_plateaus as z

SOURCE = os.environ.get("OEAL_ZWERGER_SOURCE_PDF")


class ZwergerSourcePlateauTests(unittest.TestCase):
    def test_operation_arithmetic(self):
        c = z.printed_counts()
        self.assertEqual(c["decoupled_single"]["sum_formula"], [48, 34])
        self.assertEqual(c["decoupled_single"]["sum_printed_cells"], [48, 41])
        self.assertEqual(c["full"]["sum_formula"], [340, 288])
        self.assertEqual(c["full"]["sum_printed_cells"], [336, 288])
        self.assertEqual(c["full"]["total"], [144, 288])

    def test_axis_and_wrong_source(self):
        low, high = z.axis_bounds(25, (0, 100), (50, 0))
        self.assertLess(low, 50)
        self.assertGreater(high, 50)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"source.pdf"
            p.write_bytes(b"wrong source")
            with self.assertRaisesRegex(ValueError, "identity"):
                z.source_images(p)

    @unittest.skipUnless(SOURCE and importlib.util.find_spec("PIL") and shutil.which("pdftoppm"),
                         "local exact source and optional raster tools required")
    def test_actual_hil_display(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)/"source"
            z.run(Path(SOURCE), out)
            r = json.loads((out/"result.json").read_text())
            rows = r["source_visible_plateaus"]
            self.assertEqual(len(rows), 4)
            self.assertTrue(all(p["Ld"]["visible_gap_guard_h"] > 0 for p in rows))
            self.assertEqual(rows[-1]["Ld"]["wider_visible_gap_guard_h"], 0)
            self.assertGreater(rows[0]["Lq"]["visible_gap_guard_h"], 25e-6)
            self.assertEqual(rows[-1]["Lq"]["visible_gap_guard_h"], 0)
            self.assertTrue(rows[-1]["torque"]["red"]["any_boundary_touched"])
            self.assertTrue(all(p["proxy_visible_envelopes_overlap"]
                                for p in r["conditional_native_eq7_proxy"]))
            self.assertFalse(r["independent_hardware_validation"])
            with self.assertRaisesRegex(ValueError, "fresh output"):
                z.run(Path(SOURCE), out)


if __name__ == "__main__":
    unittest.main()
