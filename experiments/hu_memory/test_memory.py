"""Exercise the single-knob intervention and reject plausible-looking substitutions."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

from frozen import b, base
from pairs import onset
from policy import calibration
from review_memory import audit, evaluate, load_memory
from run_memory import produce


class Pair(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name) / "trial"
        cls.t = base.short_task(-647, 0.72, -5.3, 42, 16555, "predicted")
        cls.cases = {"user": cls.t}
        produce(cls.root, cls.cases)
        doc = json.loads((cls.root / "manifest.json").read_bytes())
        cls.src = b.sources()
        cls.tune = calibration(cls.src, cls.t.hz)[0]
        cls.group = load_memory(cls.root, "user", cls.t, doc["records"]["user"], cls.src, cls.tune)

    def test_off_vs_prior(self):
        report = audit(self.root, self.cases)
        self.assertEqual(report["scope"], "local")
        self.assertIsNone(report["acceptance"])
        row = report["results"]["user"]
        self.assertEqual(
            row["events"],
            dict(first_over=5, active=47, first_memory=6, first_command=6, first_current=6),
        )
        a = row["scores"]["dual"]
        c = row["scores"]["off"]
        self.assertEqual(a["tail_q_a"], c["tail_q_a"])
        self.assertEqual(a["energy"]["pulse"], c["energy"]["pulse"])
        for k in ("dual", "edge", "off"):
            energy = row["scores"][k]["energy"]
            for name in ("input_j", "copper_j", "magnetic_j", "mechanical_j"):
                self.assertAlmostEqual(
                    energy["total"][name], energy["pulse"][name] + energy["return"][name], 12
                )
        with self.assertRaises(ValueError):
            audit(self.root)

    def test_modified_control_flag_or_duty(self):
        for name, n in [
            ("duty1_c", 12),
            ("trigger", 47),
            ("charged", 5),
            ("owner0", 36),
            ("err_q", 66),
            ("u2_d", -1),
            ("mem_q", 6),
        ]:
            tables = copy.deepcopy(self.group)
            tables["off"][name][n] += 1
            with self.assertRaises(ValueError, msg=name):
                evaluate("user", self.t, tables, self.tune[1])

    def test_changed_pulse_or_queued_half(self):
        for key, n in [("i_d", 34), ("pending_q", 47), ("duty0_c", 47)]:
            tables = copy.deepcopy(self.group)
            tables["off"][key][n] += 0.00001
            with self.assertRaises(ValueError):
                onset(self.t, tables)

    def test_relabeling(self):
        for substitute in ("dual", "edge"):
            with self.assertRaises(ValueError):
                evaluate("user", self.t, dict(self.group, off=self.group[substitute]), self.tune[1])

    def test_reset_is_not_automatic(self):
        with self.assertRaises(FileExistsError):
            produce(self.root, self.cases)

    def test_clean_command_import(self):
        import subprocess
        import sys

        result = subprocess.run(
            [sys.executable, "-c", "import review_memory"],
            cwd=Path(__file__).resolve().parent,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
