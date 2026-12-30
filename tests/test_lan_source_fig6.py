import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import lan_source_fig6 as l


class LanSourceFig6Test(unittest.TestCase):
    def test_source_preflight(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "source.pdf"
            p.write_bytes(b"bad")
            with patch("builtins.__import__", side_effect=AssertionError("unexpected import")):
                with self.assertRaisesRegex(ValueError, "identity"):
                    l.extract(p)
            p.write_bytes(b"x" * l.PDF_BYTES)
            with patch("builtins.__import__", side_effect=AssertionError("unexpected import")):
                with self.assertRaisesRegex(ValueError, "hash"):
                    l.extract(p)

    def test_domain_guards(self):
        with self.assertRaises(ValueError):
            l.positive_interval_delta(2.0, 2.1, 0.1)
        with self.assertRaises(ValueError):
            l.ld_eq3(0.1, 1.0, 3.0)
        with self.assertRaises(ValueError):
            l.ld_eq3(0.1, 2.0, 1.0)
        with self.assertRaises(ValueError):
            l.positive_pulses(np.arange(3), np.array([0.0, 2.0, 0.0]), 1.0)
        with self.assertRaises(ValueError):
            l.points([])

    def test_visible_groups(self):
        a = np.array([0.0, 1.5, 0.0, 2.0, 0.0, 2.5, 0.0, 3.0, 0.0, 3.5, 0.0, 4.0, 0.0])
        self.assertEqual(
            l.positive_pulses(np.arange(len(a)), a, 1.0), [1.5, 2.0, 2.5, 3.0, 3.5, 4.0]
        )
        self.assertEqual(
            l.display_plateau(
                np.array([0.0, 0.1, 0.2, 1.0]), np.array([3.0, 3.0, 3.0, 3.0]), (0.2, 0.9)
            ),
            3.0,
        )

    @unittest.skipUnless(os.environ.get("OEAL_LAN_SOURCE_PDF"), "exact source absent")
    def test_actual_source_and_tamper(self):
        p = Path(os.environ["OEAL_LAN_SOURCE_PDF"])
        with tempfile.TemporaryDirectory() as temp:
            a, b = (Path(temp) / n for n in ("a", "b"))
            l.run(p, a)
            l.run(p, b)
            self.assertEqual((a / "result.json").read_bytes(), (b / "result.json").read_bytes())
            self.assertEqual((a / "receipt.json").read_bytes(), (b / "receipt.json").read_bytes())
            l.run(p, a, verify=True)
            (a / "extra.txt").write_text("tamper")
            with self.assertRaisesRegex(ValueError, "receipt inventory"):
                l.run(p, a, verify=True)
            (a / "extra.txt").unlink()
            r = json.loads((a / "result.json").read_text())
            self.assertTrue(all(m["reported_r_in_interval"] for m in r["motors"]))
            self.assertFalse(r["motors"][0]["reported_ld_in_interval"])
            self.assertTrue(r["motors"][1]["reported_ld_in_interval"])
            self.assertFalse(
                any(m["q_eq3_branches"][1]["reported_lq_in_interval"] for m in r["motors"])
            )
            self.assertLess(r["compiled_q_eq3_max_abs_h"], 1e-14)
            self.assertFalse(r["independent_hardware_validation"])
            (a / "result.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "replay mismatch"):
                l.run(p, a, verify=True)


if __name__ == "__main__":
    unittest.main()
