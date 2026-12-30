import hashlib
import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import lan_source_bode as b

HAS_FITZ = importlib.util.find_spec("fitz") is not None
SOURCE = os.environ.get("OEAL_LAN_BODE_SOURCE")


class LanBodeTest(unittest.TestCase):
    def test_matched_model(self):
        x = b.matched(0.5, 100e-6, 100.32e-6)
        self.assertAlmostEqual(x["predicted_unity_hz"], 793.2363591103, places=7)
        self.assertAlmostEqual(x["predicted_half_power_hz"], 1780.4960692857, places=7)
        self.assertLess(x["independent_complex_max_magnitude_squared_residual"], 1e-12)
        self.assertNotAlmostEqual(x["predicted_unity_hz"], 1186.4, places=1)

    def test_missing_or_wrong_source(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "bad.pdf"
            p.write_bytes(b"not a pdf")
            with self.assertRaises(ValueError):
                b.extract(p)

    @unittest.skipUnless(HAS_FITZ and SOURCE, "exact PDF and optional PyMuPDF required")
    def test_actual_source_and_verified_replay(self):
        p = Path(SOURCE)
        before = hashlib.sha256(p.read_bytes()).hexdigest()
        self.assertEqual(before, b.PDF_SHA)
        result = b.analyze(p)
        rows = result["display_rows"]
        self.assertEqual(len(rows), 12)
        for k, w in enumerate((9, 11, 12)):
            for metric in ("marked", "exact"):
                self.assertEqual(
                    sum(q["bands"][k][metric]["contains_printed_rounding"] for q in rows), w
                )
        self.assertEqual(
            [q["figure"] for q in rows if not q["bands"][1]["marked"]["contains_printed_rounding"]],
            [15],
        )
        self.assertTrue(
            all(
                q["bands"][0]["marked"]["contains_printed_rounding"]
                for q in rows
                if q["kind"] == "open"
            )
        )
        implied = [x["implied_equivalent_design_delay_us"] for x in result["eq21_matched"]]
        self.assertTrue(implied[2][1] < implied[1][0] < implied[1][1] < implied[0][0])
        with tempfile.TemporaryDirectory() as d:
            output = Path(d) / "fresh"
            b.run(p, output)
            b.run(p, output, True)
            forged = output / "receipt.json"
            forged.write_bytes(forged.read_bytes() + b" ")
            with self.assertRaises(ValueError):
                b.run(p, output, True)
            # Mutation tests use only separate regular copy or symlink, never the original.
            q = Path(d) / "copy.pdf"
            raw = bytearray(p.read_bytes())
            raw[len(raw) // 2] ^= 1
            with q.open("xb") as f:
                f.write(raw)
            with self.assertRaises(ValueError):
                b.extract(q)
            q.unlink()
            q.symlink_to(p.absolute())
            with self.assertRaises(ValueError):
                b.extract(q)
            q.unlink()
        self.assertEqual(hashlib.sha256(p.read_bytes()).hexdigest(), before)
