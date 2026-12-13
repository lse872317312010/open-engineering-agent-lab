"""Independent boundary, mutation and stored-wave tests, using the pinned public record."""

import copy
import json
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np
from audit import check_net, check_waves, external, network, same
from heat import ROOT, evaluate, fit, load_points
from history import check_records, read_power, registry
from spice import compare
from study import POINTS, run


class Integrity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = registry()
        cls.base = ROOT / "evidence" / "registered"
        cls.record = json.loads((cls.base / "review.json").read_bytes())
        cls.net = network(cls.record["curve"])

    def test_selection(self):
        rows = [r for r, _ in self.rows]
        check_records(rows)
        for change in (
            dict(inner="other"),
            dict(direction=-1),
            dict(n=4),
            dict(key=rows[0]["key"] + "-r1"),
            dict(key=rows[1]["key"]),
        ):
            with self.assertRaises(ValueError):
                check_records([dict(rows[0], **change), *rows[1:]])

    def test_single_and_periodic_scored_separately(self):
        points = load_points(POINTS)
        check_net(self.net, fit(points))
        for subset in ("periodic", "single"):
            bad = copy.deepcopy(points)
            next(p for p in bad if p["set"] == subset and p["reason"] == "ok")["z"] *= 0.25
            verdict = evaluate(bad, fit(bad))
            self.assertFalse(verdict["passed"])
            self.assertFalse(verdict["checks"][subset])
            self.assertEqual(len(verdict["samples"]), 99)

    def test_corrupt_watts_and_temperature(self):
        r, spec = self.rows[0]
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / r["trace"]
            dest.write_bytes(b"not authenticated")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                read_power(r, spec, Path(tmp))
            with np.load(self.base / "waves" / r["trace"], allow_pickle=False) as data:
                fields = dict(data)
            for k in fields:
                np.savez_compressed(dest, **dict(fields, **{k: np.roll(fields[k], 1)}))
                with self.assertRaisesRegex(ValueError, "thermal endpoints"):
                    check_waves(dest, fields, self.record["rows"][0])

    def test_wrong_deck_wrong_endpoints(self):
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "step"
            shutil.copytree(self.base / "spice" / "step", dest)
            path = dest / "coarse" / "thermal.cir"
            raw = path.read_bytes()
            path.write_bytes(raw + b"* addition\n")
            with self.assertRaisesRegex(ValueError, "changed circuit"):
                compare(dest, self.net, np.ones(2000))
            path.write_bytes(raw)
            endpoints = dest / "endpoints.npz"
            with np.load(endpoints, allow_pickle=False) as data:
                cols = dict(data)
            cols["fine_k"][9] += 0.1
            np.savez_compressed(endpoints, **cols)
            with self.assertRaisesRegex(ValueError, "endpoints"):
                compare(dest, self.net, np.ones(2000))

    def test_no_fallback_or_clobber(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "bad"
            with self.assertRaisesRegex(ValueError, "ngspice"):
                run(out, None, Path(tmp) / "missing")
            self.assertEqual(json.loads((out / "failure.json").read_bytes())["stage"], "setup")
            self.assertFalse((out / "review.json").exists())
            with self.assertRaises(FileExistsError):
                run(out, None, Path(tmp) / "missing")

    def test_external(self):
        for bad in [float("nan"), float("inf"), 1e-8, False, 0]:
            with self.assertRaises(ValueError):
                same(bad, 0.0)
        external(self.record, self.record)
        changed = copy.deepcopy(self.record)
        changed["rows"][0]["peak_upper_k"] += 0.01
        with self.assertRaises(ValueError):
            external(changed, self.record)
        changed = copy.deepcopy(self.record)
        changed["rows"][1]["checks"]["energy"] = False
        with self.assertRaises(ValueError):
            external(changed, self.record)


if __name__ == "__main__":
    unittest.main()
