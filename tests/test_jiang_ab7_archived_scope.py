import copy
import csv
import io
import json
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import jiang_ab7_archived_scope as subject


class TestJiangArchive(unittest.TestCase):
    def test_missing_and_exclusive(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "result.json"
            with self.assertRaises(ValueError):
                subject.open_archive(path)
            subject.write_exclusive(path, {"finite": 2.0})
            stored = path.read_bytes()
            with self.assertRaises(ValueError):
                subject.write_exclusive(path, {"finite": 3.0})
            self.assertEqual(path.read_bytes(), stored)
            self.assertEqual(json.loads(stored), {"finite": 2.0})

    @unittest.skipUnless(os.getenv("OEAL_JIANG_AB7_ARCHIVE"), "exact private archive not provided")
    def test_archive_and_wrong_epoch(self):
        path = Path(os.environ["OEAL_JIANG_AB7_ARCHIVE"]).resolve()
        result = subject.audit(path)
        self.assertEqual(result["total_rows"], 54070)
        self.assertEqual(len(result["cases"]), 14)
        self.assertEqual(sum(v["window"] is None for v in result["cases"].values()), 2)
        self.assertAlmostEqual(
            result["cases"]["f2000_printed"]["window"]["forecast_rms_a"], 1.01182342479,
        )
        self.assertAlmostEqual(
            result["cases"]["f1000_printed"]["window"]["current_q_a"], 9.69379406799,
        )
        self.assertEqual(result["cases"]["f1000_standard"]["clips"], 1)
        self.assertEqual(result["cases"]["f1000_standard"]["applied_clips"], 0)
        with subject.open_archive(path) as z:
            key = "replay/Jiang/f1000_standard.csv"
            raw = z.read(subject.PREFIX+key)
        rows = [{k:float(v) for k,v in r.items()}
                for r in csv.DictReader(io.StringIO(raw.decode()))]
        corrupted = copy.deepcopy(rows)
        corrupted[1]["loaded_from"] = 1
        with self.assertRaisesRegex(ValueError, "epoch"):
            subject.scored(corrupted, 1000, 13.3, "standard")
        corrupted = copy.deepcopy(rows)
        corrupted[1]["err_d_a"] *= -1
        with self.assertRaisesRegex(ValueError, "linkage"):
            subject.scored(corrupted, 1000, 13.3, "standard")
        with tempfile.TemporaryDirectory() as tmp:
            fake = Path(tmp)/"fake.zip"
            raw = bytearray(path.read_bytes())
            raw[-1] ^= 1
            fake.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "archive bytes"):
                subject.open_archive(fake)
            linked = Path(tmp)/"link.zip"
            linked.symlink_to(path)
            with self.assertRaisesRegex(ValueError, "unlinked"):
                subject.open_archive(linked)


if __name__ == "__main__":
    unittest.main()
