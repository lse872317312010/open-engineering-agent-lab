"""Source-bound integration checks; repository CLI is the actual entry point."""

import copy
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.paper_source import ingest_source

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "examples/paper/lan_lq_pulse.md"
SPEC = ROOT / "examples/paper/lan_lq_pulse.json"


class LanPulse(unittest.TestCase):
    def test_source_anchor_and_units_negative(self):
        source = ingest_source(PAPER, citation="Lan Eq.3", source_kind="transcription")
        spec = json.loads(SPEC.read_text())
        compile_model(spec, source)
        for change in ("unit", "anchor"):
            bad = copy.deepcopy(spec)
            if change == "unit":
                bad["equations"][0]["unit"] = "A"
            else:
                bad["equations"][0]["anchor"]["sha256"] = "0" * 64
            with self.assertRaises(ValueError):
                compile_model(bad, source)

    def test_cli_native_fixture_and_ledger(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for p in (PAPER, SPEC):
                (root / p.name).write_bytes(p.read_bytes())

            def run(*args):
                return subprocess.run([sys.executable, *map(str, args)], check=True,
                                      capture_output=True, text=True)

            bench = ROOT / "benchmarks/lan_lq_pulse.py"
            run(bench, root)
            run("-m", "oeal", "paper-ingest", PAPER, "--citation", "Lan Eq.3",
                "--source-kind", "transcription", "--output", root / "manifest.json")
            run("-m", "oeal", "generate-algorithm", SPEC, "--paper", PAPER,
                "--source", root / "manifest.json", "--output", root / "model.json")
            run("-m", "oeal", "run-algorithm", root / "model.json", "--paper", PAPER,
                "--source", root / "manifest.json", "--sequence", root / "sequence.json",
                "--output", root / "run")

            def reject(label, mutate, expected):
                bad = root / label
                bad.mkdir()
                for name in ("lan_lq_pulse.md", "lan_lq_pulse.json", "manifest.json",
                             "model.json", "sequence.json"):
                    shutil.copyfile(root / name, bad / name)
                shutil.copytree(root / "run", bad / "run")
                mutate(bad)
                result = subprocess.run([sys.executable, "-O", str(bench), str(bad)],
                                        capture_output=True, text=True)
                self.assertNotEqual(result.returncode, 0, label)
                self.assertIn(expected, result.stderr, label)
                self.assertFalse((bad / "ledger").exists(), label)
                self.assertFalse((bad / "verification.json").exists(), label)

            def mutate_trace(bad, fix_hash=False):
                path = bad / "run/trace.csv"
                rows = path.read_bytes().splitlines(keepends=True)
                rows[1], rows[2] = rows[2], rows[1]
                path.write_bytes(b"".join(rows))
                if fix_hash:
                    p = bad / "run/receipt.json"
                    receipt = json.loads(p.read_text())
                    receipt["trace_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
                    p.write_text(json.dumps(receipt))

            reject("broken-trace", mutate_trace, "raw trace SHA mismatch")
            reject("coordinated-trace", lambda bad: mutate_trace(bad, True),
                   "raw trace differs from deterministic replay")

            def mutate_receipt(bad):
                p = bad / "run/receipt.json"
                receipt = json.loads(p.read_text())
                receipt["source_manifest_sha256"] = "0" * 64
                p.write_text(json.dumps(receipt))

            reject("broken-receipt", mutate_receipt, "receipt differs from deterministic replay")

            def reordered(bad):
                p = bad / "sequence.json"
                seq = json.loads(p.read_text())
                seq["inputs"][0], seq["inputs"][1] = seq["inputs"][1], seq["inputs"][0]
                p.write_text(json.dumps(seq))
                shutil.rmtree(bad / "run")
                run("-m", "oeal", "run-algorithm", bad / "model.json",
                    "--paper", bad / "lan_lq_pulse.md", "--source", bad / "manifest.json",
                    "--sequence", p, "--output", bad / "run")

            reject("consistent-reordered-sequence", reordered, "sequence/native fixture mismatch")

            def mutate_model(bad):
                p = bad / "model.json"
                model = json.loads(p.read_text())
                model["scientific_acceptance"] = "passed"
                p.write_text(json.dumps(model))

            reject("modified-model", mutate_model, "generated algorithm differs")
            run("-O", bench, root)
            report = json.loads((root / "verification.json").read_text())
            self.assertEqual(len(report["cases"]), 12)
            self.assertEqual(report["full_paper_admission"], "blocked")
            self.assertEqual(report["scientific_acceptance"], "not_evaluated")
            self.assertTrue((root / "ledger" / f"{report['ledger_sha256']}.json").is_file())
            self.assertLess(report["negative_reversed_pair_output_H"], 0)
            self.assertGreater(max(c["physical_bias_pct"] for c in report["cases"]), 7.0)
            with self.assertRaises(subprocess.CalledProcessError):
                run("-m", "oeal", "run-algorithm", root / "model.json", "--paper", PAPER,
                    "--source", root / "manifest.json", "--sequence", root / "sequence.json",
                    "--output", root / "run")


if __name__ == "__main__":
    unittest.main()
