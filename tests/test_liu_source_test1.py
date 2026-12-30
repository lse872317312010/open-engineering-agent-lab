import json
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import liu_source_test1 as l
from benchmarks.track_e import liu


class LiuSourceTest1Test(unittest.TestCase):
    def test_source_hash_preflight(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "source.pdf"
            p.write_bytes(b"bad")
            with self.assertRaisesRegex(ValueError, "identity"):
                l.verify_source(p)
            p.write_bytes(b"x" * l.PDF_BYTES)
            with self.assertRaisesRegex(ValueError, "hash"):
                l.verify_source(p)

    def test_reject_partial_native_history(self):
        r = liu._run((1, "modified", False, False, False))
        with self.assertRaisesRegex(ValueError, "not complete"):
            l.audit_saved(r)

    def test_selected_native_branches(self):
        self.assertEqual(len(l.JOBS), 4)
        for row in l.JOBS.values():
            self.assertEqual(row[0], 1)
            self.assertTrue(row[-1])
        self.assertTrue(l.JOBS["modified_fig2"][2])
        self.assertFalse(l.JOBS["modified"][2])

    @unittest.skipUnless(
        os.environ.get("OEAL_LIU_TEST1_PDF") and os.environ.get("OEAL_LIU_TEST1_RUN"),
        "exact source and completed full-history receipt absent",
    )
    def test_actual_complete_receipt(self):
        p = Path(os.environ["OEAL_LIU_TEST1_PDF"])
        run = Path(os.environ["OEAL_LIU_TEST1_RUN"])
        l.verify_only(p, run)
        r = json.loads((run / "receipt.json").read_text())
        self.assertFalse(r["original_numerical_reproduction"])
        self.assertFalse(r["independent_hardware_validation"])
        self.assertTrue(all(x["ticks"] == 2_000_000 for x in r["cases"].values()))
        with tempfile.TemporaryDirectory() as temp:
            t = Path(temp)
            for name in r["cases"]:
                (t / (name + ".json")).write_bytes((run / (name + ".json")).read_bytes())
            (t / "receipt.json").write_bytes((run / "receipt.json").read_bytes())
            n = next(iter(r["cases"]))
            z = json.loads((t / (n + ".json")).read_text())
            z["native"]["ticks"] = 1
            (t / (n + ".json")).write_text(json.dumps(z))
            with self.assertRaisesRegex(ValueError, "not complete"):
                l.verify_only(p, t)


if __name__ == "__main__":
    unittest.main()
