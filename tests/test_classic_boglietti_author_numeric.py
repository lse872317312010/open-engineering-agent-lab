"""Source identity, native gate and optional exact PDF replay (no network)."""

import csv
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import classic_boglietti_author_numeric as bench


class TestBogliettiAuthorNumeric(unittest.TestCase):
    def test_pins_and_negative_source_scope(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            fake = root / "not-source.pdf"
            fake.write_bytes(b"not an exact source PDF")
            with self.assertRaisesRegex(ValueError, "Boglietti 2009"):
                bench.run(fake, fake, root / "fresh")
            self.assertFalse((root / "fresh").exists())
            with patch.object(bench, "B_SHA", bench.sha(fake)):
                with self.assertRaisesRegex(ValueError, "Mejuto 2010"):
                    bench.verify_inputs(fake, fake)
            with (
                patch.object(bench, "B_SHA", bench.sha(fake)),
                patch.object(bench, "M_SHA", bench.sha(fake)),
                patch.dict(bench.PINS, {"src/oeal/multiphysics.py": "0" * 64}),
            ):
                with self.assertRaisesRegex(ValueError, "OEAL source pin mismatch"):
                    bench.verify_inputs(fake, fake)

    def test_native_retained_failure_and_fixed_horizon(self):
        model, rk4 = bench.native_bindings()
        failed = bench.network(1, 1.0, model, rk4, horizon=36)
        self.assertEqual(failed["steps"], 18)
        self.assertGreater(failed["native_ref_max_K"], 1e-9)
        self.assertGreater(failed["heat_balance_W"], 1e-7)
        recovered = bench.network(1, 1.0, model, rk4)
        self.assertAlmostEqual(recovered["native_peak_K"], 60.5, places=10)
        self.assertLess(recovered["native_ref_max_K"], 1e-9)

    def test_fresh_directory_required(self):
        with tempfile.TemporaryDirectory() as td, patch.object(bench, "verify_inputs"):
            root = Path(td)
            with self.assertRaises(FileExistsError):
                bench.run(root / "fake.pdf", root / "fake.pdf", root)
            self.assertEqual(list(root.iterdir()), [])

    @unittest.skipUnless(
        os.environ.get("OEAL_BOGLIETTI_PDF") and os.environ.get("OEAL_MEJUTO_PDF"),
        "exact source PDFs supplied explicitly",
    )
    def test_exact_source_replay_and_tamper(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "output"
            bog = Path(os.environ["OEAL_BOGLIETTI_PDF"])
            mej = Path(os.environ["OEAL_MEJUTO_PDF"])
            result = bench.run(bog, mej, root)
            self.assertEqual(result["native_cases"], 22)
            self.assertEqual(result["native_relaxation_steps"], 13392)
            self.assertEqual(result["scientific_acceptance"], "not_evaluated")
            before = {p.name: (bench.sha(p), p.stat().st_mtime_ns) for p in root.iterdir()}
            receipt = bench.verify_output(bog, mej, root)
            self.assertEqual(receipt["hardware_acceptance"], "not_evaluated")
            after = {p.name: (bench.sha(p), p.stat().st_mtime_ns) for p in root.iterdir()}
            self.assertEqual(before, after)
            with self.assertRaises(FileExistsError):
                bench.run(bog, mej, root)
            with self.assertRaisesRegex(ValueError, "Boglietti 2009"):
                bench.run(mej, bog, Path(td) / "swapped")

            # A resealed manifest is not evidence of a valid historic replay.
            # Each attack preserves all unrelated records and reseals exact file hashes.
            def assert_resealed_rejected(name, edit, message):
                target = root / name
                saved = target.read_bytes()
                try:
                    edit(target)
                    bench.write_json(root / "provenance.json", bench.provenance(root))
                    with self.assertRaisesRegex(ValueError, message):
                        bench.verify_output(bog, mej, root)
                finally:
                    target.write_bytes(saved)
                    bench.write_json(root / "provenance.json", bench.provenance(root))

            def edit_table(path):
                with path.open(newline="", encoding="utf-8") as f:
                    rows = list(csv.DictReader(f))
                self.assertEqual(float(rows[0]["source_Pcu_W"]), 100)
                rows[0]["source_Pcu_W"] = "101.0"
                with path.open("w", newline="", encoding="utf-8") as f:
                    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
                    writer.writeheader()
                    writer.writerows(rows)

            def edit_failure(path):
                failure = json.loads(path.read_text())
                failure["next_horizon"] = 99
                failure["case"]["steps"] = 1
                bench.write_json(path, failure)

            def edit_summary(path):
                summary = json.loads(path.read_text())
                summary["native_cases"] = 999
                summary["withheld_figure_comparison"]["square_reference"][
                    "mejuto_matches_conditional_raster"
                ] = 999
                bench.write_json(path, summary)

            assert_resealed_rejected(
                "table5-3-comparison.csv", edit_table, "Historical sealed output digest mismatch"
            )
            assert_resealed_rejected(
                "failure-retained.json", edit_failure, "Retained failure receipt differs"
            )
            assert_resealed_rejected(
                "summary.json", edit_summary, "Historical sealed output digest mismatch"
            )
            self.assertEqual(bench.verify_output(bog, mej, root), receipt)
            (root / "summary.json").write_text("{}", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "digest or provenance"):
                bench.verify_output(bog, mej, root)
