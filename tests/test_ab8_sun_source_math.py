"""Offline regression for the exact-source scoped mathematical replay."""

import hashlib
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import ab8_sun_source_math as sun


class SunSourceMathTests(unittest.TestCase):
    def test_wrong_source_before_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            wrong = root / "not-a-paper.pdf"
            wrong.write_bytes(b"synthetic wrong source")
            out = root / "new" / "output"
            with self.assertRaisesRegex(ValueError, "pinned source"):
                sun.run(wrong, out)
            self.assertFalse(out.parent.exists())

    def test_fixed_output_hash_blocks_reseal(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            raw = {"scoped-witness.json": b'{"scientific_acceptance":"not_evaluated"}\n'}
            fixed = {name: hashlib.sha256(value).hexdigest() for name, value in raw.items()}
            with patch.object(sun, "SEALED_OUTPUTS", fixed):
                for name, value in raw.items():
                    (p / name).write_bytes(value)
                sun.verify_output(p)
                altered = {"scientific_acceptance": "passed", "self_reported_hash": "changed"}
                (p / "scoped-witness.json").write_text(json.dumps(altered))
                with self.assertRaisesRegex(ValueError, "pinned source"):
                    sun.verify_output(p)

    def test_inventory_never_promotes_original_gates(self):
        from benchmarks.paper_inventory import COMMANDS, _fixed, inventory

        paper = "10.1109/tie.2025.3552258"
        old = _fixed()[paper]
        rows, counts = inventory()
        current = next(row for row in rows if row["doi"] == paper)
        self.assertIn(paper, COMMANDS)
        self.assertEqual(counts["fixed"], 24)
        expected_scope = (
            "exact_source_verified_scoped_math_and_conditional_native_witness"
            if current["native_conditional_receipt_sha256"]
            else "exact_source_verified_scoped_math_compiled_only"
        )
        self.assertEqual(current["scope"], expected_scope)
        self.assertIn("ab8_sun_source_math", current["supplemental_command"])
        for field in ("algorithm", "integration", "publication", "hardware"):
            self.assertEqual(current[field], old[field])
        self.assertEqual(current["scientific_acceptance"], "not_evaluated")

    @unittest.skipUnless(os.environ.get("OEAL_SUN_PDF"), "exact local PDF supplied explicitly")
    def test_actual_source_replay_and_no_overwrite(self):
        path = Path(os.environ["OEAL_SUN_PDF"])
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "output"
            sun.run(path, out)
            before = {f.name: (sun.sha(f), f.stat().st_mtime_ns) for f in out.iterdir()}
            self.assertEqual({n: a[0] for n, a in before.items()}, sun.SEALED_OUTPUTS)
            sun.run(path, out, verify_only=True)
            self.assertEqual(
                before, {f.name: (sun.sha(f), f.stat().st_mtime_ns) for f in out.iterdir()}
            )
            with self.assertRaisesRegex(ValueError, "fresh"):
                sun.run(path, out)


if __name__ == "__main__":
    unittest.main()
