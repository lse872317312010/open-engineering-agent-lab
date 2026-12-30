import importlib.util
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks import hu_fig13_source_holdout as hu

SOURCE = os.environ.get("OEAL_HU_SOURCE_PDF")


class HuSourceHoldoutTests(unittest.TestCase):
    def test_axis_guard_and_empty_ink(self):
        low, high = hu.axis_interval([30], 40, 0, 1)
        self.assertLess(low, 2)
        self.assertGreater(high, 2)
        image = np.zeros((2860, 2210, 3), dtype=np.int16)
        self.assertEqual(hu.extract_aperture(image, 1, 0, "q", 50, 0)["status"],
                         "unresolved_ink")
        with self.assertRaisesRegex(ValueError, "all Hu"):
            hu.read_samples(image)

    def test_reject_wrong_source(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"source.pdf"
            p.write_bytes(b"wrong source")
            with self.assertRaisesRegex(ValueError, "identity"):
                hu.source_image(p)

    @unittest.skipUnless(SOURCE and importlib.util.find_spec("PIL") and shutil.which("pdftoppm"),
                         "exact local source/Pillow optional research")
    def test_actual_source_native_holdout(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)/"result"
            hu.run(Path(SOURCE), out)
            r = json.loads((out/"result.json").read_text())
            source = r["source_samples"]
            self.assertTrue(source["4"]["m_equals_n_zero_increment_within_guard"])
            self.assertEqual(sum(s[a]["unresolved_variants"] for case in source.values()
                                 for s in case["samples"] for a in ("d", "q")), 1)
            self.assertEqual(sum(s[a]["any_ambiguous_group"] for case in source.values()
                                 for s in case["samples"] for a in ("d", "q")), 4)
            for m in (1, 2, 3):
                case = source[str(m)]
                a, b = case["first_increment_common_axis_guard_a"]
                self.assertTrue(a <= case["printed_first_increment_a"] <= b)
            branches = r["native_branches"]
            self.assertEqual(len(branches), 8)
            self.assertEqual(sum(len(b["actual_native_samples"]) for b in branches), 344)
            for variant, expected in (("nominal", 48), ("printed_beta", 43)):
                count = sum(b["counts_in_guard"]["q"]["wide"] for b in branches
                            if b["variant"] == variant)
                self.assertEqual(count, expected)
            self.assertFalse(r["original_numerical_reproduction"])
            with self.assertRaisesRegex(ValueError, "fresh output"):
                hu.run(Path(SOURCE), out)


if __name__ == "__main__":
    unittest.main()
