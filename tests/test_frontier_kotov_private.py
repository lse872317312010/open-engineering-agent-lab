"""Focused tests for the private, source-pinned Kotov diagnostic."""

import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import frontier_kotov_private as b


class TestKotovPrivate(unittest.TestCase):
    def test_permission_precedes_source(self):
        with patch.object(b, "render") as render:
            with self.assertRaisesRegex(ValueError, "authorization"):
                b.run(Path("missing"), Path("unused"))
            render.assert_not_called()

    def test_identity_and_link(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "data"
            data = b"test"
            path.write_bytes(data)
            pin = (len(data), b.sha(data), hashlib.sha1(b"blob 4\0" + data).hexdigest())
            self.assertEqual(b.read_pinned(path, pin), data)
            path.write_bytes(b"tEst")
            with self.assertRaisesRegex(ValueError, "identity"):
                b.read_pinned(path, pin)
            linked = Path(temp) / "linked"
            linked.symlink_to(path)
            with self.assertRaisesRegex(ValueError, "regular"):
                b.read_pinned(linked, pin)

    def test_compiler_and_nan(self):
        m = b.build_model()
        self.assertEqual(
            m.step({"p0": 2045, "p1": 2049, "sgn": -1})["outputs"]["counts"], 4
        )
        with self.assertRaises(ValueError):
            m.step({"p0": float("nan"), "p1": 2049, "sgn": -1})

    def test_geometry_missing_direction(self):
        m = b.build_model()
        # Only puller 0 has observations. No artificial zero estimate.
        metrics, residuals, _ = b.measures(m, [(0, [[10], [9]])] * 4, (1,))
        self.assertTrue(all(v["estimate"] is None for v in metrics))
        self.assertTrue(all(v["rms_counts"] is None for v in residuals))

    def test_atomic_replay(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            out = root / "out"
            with patch.object(b, "render", side_effect=ValueError("failure")):
                with self.assertRaisesRegex(ValueError, "failure"):
                    b.run(root, out, authorized_private_input=True)
            self.assertFalse(out.exists())
            with patch.object(b, "render", return_value={"test": True}):
                b.run(root, out, authorized_private_input=True)
                b.run(root, out, authorized_private_input=True, verify_only=True)
                (out / "result.json").write_bytes(b"tamper")
                with self.assertRaisesRegex(ValueError, "mismatch"):
                    b.run(root, out, authorized_private_input=True, verify_only=True)

    @unittest.skipUnless(os.environ.get("OEAL_KOTOV_PRIVATE_SOURCE_ROOT"), "source absent")
    def test_exact_private_source_optional(self):
        root = Path(os.environ["OEAL_KOTOV_PRIVATE_SOURCE_ROOT"])
        r = b.render(root)
        self.assertEqual((r["records"], r["attempted_windows"], r["accepted_windows"]),
                         (1669, 75, 60))
        self.assertEqual(r["strict_gate_accepted"], 0)
        self.assertEqual(r["logs"]["single_3250"]["rejected"], 14)
        self.assertTrue(all(x["rms_counts"] is None for x in r["logs"]["single_3250"]["holdout"]))
        self.assertFalse(r["independent_hardware_verified"])
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "out"
            b.run(root, out, authorized_private_input=True)
            b.run(root, out, authorized_private_input=True, verify_only=True)


if __name__ == "__main__":
    unittest.main()
