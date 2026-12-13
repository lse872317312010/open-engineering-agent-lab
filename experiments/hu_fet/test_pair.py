"""The user path must not inherit the authority of the registered fixture."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from acquisition import ROOT
from archive import batch, load_one
from characteristics import admittance, charges, match, static
from fixture import STEPS, anchors, cases
from measure import signals
from pair import compact, evaluate, matrix, parse, source, verify


class Local(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.c = cases()[0]
        cls.pair = [source(cls.c, ps, 100, False) for ps in STEPS]
        cls.csv = [matrix(cls.c, ps, 100, a) for ps, a in zip(STEPS, cls.pair, strict=True)]

    def test_conversion(self):
        a = parse(self.csv[0])
        np.testing.assert_allclose(a, self.pair[0], rtol=5e-16, atol=0)
        self.assertEqual(np.sign(a[-1, 4]), -1)
        q, _ = signals(self.c, 50, a)
        self.assertGreater(q["drain_a"][-1], 0)
        for scale in (1e-9, 1e9):
            bad = a.copy()
            bad[:, 0] *= scale
            with self.assertRaises(ValueError):
                signals(self.c, 50, bad)

    def test_clocks_signs_and_order(self):
        for k in (0, 1, 2, 3, 4, 5):
            a = self.pair[0].copy()
            a[:, k] *= -1
            with self.assertRaises(ValueError):
                signals(self.c, 50, a)
        with self.assertRaises(ValueError):
            signals(self.c, 12.5, self.pair[0])
        with self.assertRaises(ValueError):
            source(self.c, 50, 200, False)
        with self.assertRaises(ValueError):
            source(cases()[12], 50, 400, False)

    def test_syntax(self):
        header, rest = self.csv[0].split(b"\n", 1)
        for b in (
            b"",
            b"1;2\n",
            header + b"\n1,2,3,4\n",
            header + b"\n1,2,3,4,5,nan\n",
            header + b"\n# hi\n" + rest,
            header + b"\n" + rest + b"\n",
            header.replace(b"_ns", b"_ms") + b"\n" + rest,
        ):
            with self.assertRaises(ValueError):
                parse(b)

    def test_reparse(self):
        r = evaluate(self.c, 100, *self.csv)
        self.assertFalse(r["applicable"])
        self.assertEqual(r["kind"], "external_csv")
        self.assertTrue(verify(r, self.c, 100, *self.csv))
        for change in ("grid", "value", "source", "reads", "type"):
            z = copy.deepcopy(r)
            if change == "grid":
                z["half_ns"] = 400
            if change == "value":
                z["result"]["coarse"]["second"]["excess_nj"] += 0.1
            if change == "source":
                z["kind"] = "registered"
            if change == "reads":
                z["result"]["fine"]["preview"]["second"][1][1] = 1e4
            if change == "type":
                z["applicable"] = 0
            with self.assertRaises(ValueError):
                verify(z, self.c, 100, *self.csv)
        tiny = compact(r["result"])
        for k in ("coarse", "fine"):
            self.assertTrue(len(tiny[k]["preview"]["second"][0]) > 20)
            self.assertLess(len(tiny[k]["preview"]["second"][0]), 2000)


class Mutation(unittest.TestCase):
    def test_frozen_anchors(self):
        root = ROOT / "evidence/native"
        rows = json.loads((root / "anchors.json").read_bytes())["entries"]
        with self.assertRaises(ValueError):
            batch(root / "anchors", rows[:-1], anchors())
        inputs = batch(root / "anchors", rows, anchors())
        for field, val in (("gate_ac", 0), ("qoss_50", 2), ("r45_mohm", 1)):
            bad = copy.deepcopy(inputs)
            bad[field][:, val] += 1.0
            with self.assertRaises(ValueError):
                if field == "gate_ac":
                    admittance(bad)
                elif field == "qoss_50":
                    charges(bad, 50)
                else:
                    static(bad)
        for field in ("gate_ac", "drain_ac"):
            bad = copy.deepcopy(inputs)
            bad[field][:, 1:5] *= -1
            with self.assertRaises(ValueError):
                admittance(bad)
        one = next(anchors())
        for change in (
            dict(flags=["warning"]),
            dict(bsim3v32=False),
            dict(complete=False),
            dict(archive_sha256="0" * 64),
            dict(deck_sha256="1" * 64),
        ):
            with self.assertRaises(ValueError):
                load_one(root / "anchors", dict(rows[0], **change), one)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / (one[0] + ".npz")
            path.write_bytes((root / "anchors" / path.name).read_bytes()[:-1])
            with self.assertRaises(ValueError):
                load_one(Path(tmp), rows[0], one)

    def test_budget_is_not_a_limit(self):
        row = match("static", "threshold_v", 1.6)
        self.assertTrue(row["limits"])
        self.assertFalse(row["typical"])
        self.assertFalse(row["passed"])
        self.assertFalse(match("timing", "rise_ns", None)["passed"])
        self.assertIsNone(match("dynamic", "qoss_nc", 3.8)["limits"])
