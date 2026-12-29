"""Han TD archived numerical identity and exact local-source CLI gate."""

import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import classic_han_td_reachability as b


class TestHanTdReachability(unittest.TestCase):
    def test_fhan_observers_and_reachability(self):
        n, seq = b.optimal(2.5)
        self.assertEqual(n, 4)
        self.assertEqual(seq, [0.625, 0.625, -0.625, -0.625])
        for name in ("printed", "dimensional"):
            x = v = 0.0
            for k in range(5):
                u = b.fhan(x - 2.5, v, 1.0, 1.0, name)
                x, v = x + v, v + u
                if k == 3:
                    self.assertGreater(x, 2.5)
            self.assertAlmostEqual(x, 2.5)
            self.assertAlmostEqual(v, 0.0)

    def test_wrong_source_no_output(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fake = root / "fake.pdf"
            fake.write_bytes(b"not the source")
            with self.assertRaisesRegex(ValueError, "source PDF SHA-256"):
                b.run(fake, root / "new")
            self.assertFalse((root / "new").exists())

    def test_extra_missing_or_modified_output(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td)
            with self.assertRaisesRegex(ValueError, "Missing or unexpected"):
                b.verify_output(p)
            for name in b.FILES:
                (p / name).write_text("fake")
            with self.assertRaisesRegex(ValueError, "Historical sealed"):
                b.verify_output(p)
            (p / "manifest.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "Missing or unexpected"):
                b.verify_output(p)

    @unittest.skipUnless(os.environ.get("OEAL_HAN_PDF"), "exact local PDF supplied explicitly")
    def test_exact_source_replay(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "new"
            pdf = Path(os.environ["OEAL_HAN_PDF"])
            b.run(pdf, root)
            before = {p.name: (b._sha(p), p.stat().st_mtime_ns) for p in root.iterdir()}
            b.run(pdf, root, verify_only=True)
            self.assertEqual(
                before, {p.name: (b._sha(p), p.stat().st_mtime_ns) for p in root.iterdir()}
            )
            with self.assertRaises(FileExistsError):
                b.run(pdf, root)
            (root / "result.json").write_text("{}")
            with self.assertRaisesRegex(ValueError, "Historical sealed"):
                b.run(pdf, root, verify_only=True)
