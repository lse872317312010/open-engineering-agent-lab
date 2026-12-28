"""Exercise the public CLI pipeline and its evidence boundaries."""
import csv
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

from oeal.cli import main
from oeal.paper_source import read_json

CASES = Path(__file__).resolve().parents[1] / "examples" / "paper"


class TestPaperPipeline(unittest.TestCase):
    def test_cli_runs_generated_artifact_and_rejects_tampering(self):
        paper = CASES / "hu_dual.md"
        proposal = CASES / "hu_dual.json"
        sequence = CASES / "hu_dual-inputs.json"
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            manifest = root / "source.json"
            model = root / "model.json"
            out = root / "run"
            ingest = [
                "paper-ingest", str(paper), "--source-kind", "transcription",
                "--citation", "Hu et al.; OEAL recurrence transcription",
                "--output", str(manifest),
            ]
            self.assertEqual(main(ingest), 0)
            with self.assertRaises(FileExistsError):
                main(ingest)
            shared = ["--source", str(manifest), "--paper", str(paper)]
            generate = [
                "generate-algorithm", str(proposal), *shared, "--output", str(model),
            ]
            self.assertEqual(main(generate), 0)
            generated = read_json(model)
            self.assertEqual(generated["scientific_acceptance"], "not_evaluated")
            run = [
                "run-algorithm", str(model), *shared,
                "--sequence", str(sequence), "--output", str(out),
            ]
            self.assertEqual(main(run), 0)
            with (out / "trace.csv").open(newline="", encoding="utf-8") as stream:
                rows = list(csv.DictReader(stream))
            receipt = read_json(out / "receipt.json")
            self.assertEqual(receipt["ticks"], len(rows))
            self.assertEqual(receipt["scientific_acceptance"], "not_evaluated")
            self.assertEqual(rows[0]["tick"], "0")
            self.assertEqual(float(rows[1]["time_s"]), 50e-6)
            self.assertIn("output.u1_q", rows[0])
            self.assertIn("state_before.memory_d", rows[0])
            self.assertEqual(
                receipt["trace_sha256"],
                hashlib.sha256((out / "trace.csv").read_bytes()).hexdigest(),
            )
            with self.assertRaises(FileExistsError):
                main(run)
            # A changed generated graph must not be trusted or produce a new receipt.
            tampered = root / "tampered.json"
            generated["description"]["period_s"] *= 2
            tampered.write_text(json.dumps(generated), encoding="utf-8")
            failed = root / "failed"
            with self.assertRaises(ValueError):
                main(["run-algorithm", str(tampered), *shared,
                      "--sequence", str(sequence), "--output", str(failed)])
            self.assertFalse(failed.exists())
            # Reusing the manifest with changed source bytes is rejected before generation.
            changed = root / "changed.md"
            changed.write_bytes(paper.read_bytes() + b"\nchanged\n")
            with self.assertRaises(ValueError):
                main(["generate-algorithm", str(proposal), "--source", str(manifest),
                      "--paper", str(changed), "--output", str(root / "wrong.json")])
            self.assertFalse((root / "wrong.json").exists())


if __name__ == "__main__":
    unittest.main()
