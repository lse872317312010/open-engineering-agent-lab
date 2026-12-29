"""Small frozen-scope checks; no private article or SciPy required for collection."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

from benchmarks.cd_sun_conditional import run, run_case


class TestSunConditional(unittest.TestCase):
    def test_wrong_source_rejected_before_output(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "wrong.pdf"
            source.write_bytes(b"not the reviewed paper")
            out = Path(folder) / "out"
            with self.assertRaisesRegex(ValueError, "source byte identity"):
                run(out, source)
            self.assertFalse(out.exists())

    def test_invalid_case_inputs_rejected(self):
        for args in (
            (401, "actual", "steady", "zero"),
            (400, "unknown", "steady", "zero"),
            (400, "ideal", "unknown", "zero"),
            (400, "ideal", "steady", "unknown"),
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                run_case(*args)

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "optional research dependency")
    def test_repeatable_positive_and_negative(self):
        for initial, expected in (
            ("zero", "conditional_current_guard_40A"),
            ("causal_one", "completed"),
        ):
            with self.subTest(initial=initial):
                a, stop, _, pre = run_case(400, "ideal", "steady", initial)
                b, exact_stop, _, exact_pre = run_case(400, "ideal", "steady", initial, True)
                self.assertEqual(stop, expected)
                self.assertEqual(stop, exact_stop)
                self.assertEqual(a.shape, b.shape)
                self.assertEqual(len(pre), 4)
                self.assertEqual(len(exact_pre), 4)
                self.assertLess(abs(a[:, 2:4]-b[:, 2:4]).max(), 1e-3)


if __name__ == "__main__":
    unittest.main()
