"""Finite Xiang replay contracts. Deliberately no author metric or host-specific ADC equality."""

import hashlib
import json
import math
import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from benchmarks import cd_xiang_snapshot as s
from oeal.agent_tools import record_ledger_object
from oeal.ir import document_hash
from oeal.paper_pipeline import generate_algorithm


class XiangSnapshot(unittest.TestCase):
    def test_frozen_without_rng_or_optimizer(self):
        data = s.fixture()
        with (
            patch.object(s.x, "train", side_effect=AssertionError("training")),
            patch.object(np.random, "default_rng", side_effect=AssertionError("RNG")),
        ):
            mode, parent, net, w = s.select(data, {})
            self.assertEqual((mode, parent), ("frozen_v1", None))
            self.assertEqual(
                hashlib.sha256(struct.pack("<16d", *w)).hexdigest(),
                "372a8ea0a47bdb8f7ea97c11f5ebf04703e666b405d72f145f2b54673e6bc436",
            )
            src = s.reviewed(s.x.TEXT, f"Xiang {s.x.DOI}, §§3–5 Eqs17–25", s.x.SHA)
            spec = s.x.approximation(src, w)
            spec["parameters"]["zero"]["value"] = net["zero_v"]
            self.assertEqual(
                document_hash(generate_algorithm(spec, src)),
                data["original"]["receipt"]["generated_model_sha256"],
            )
            z, case = s.x.drive(
                w,
                True,
                True,
                hot=True,
                phase_law=True,
                quantize=True,
                delay=True,
                align=True,
                ticks=60,
            )
        self.assertTrue(case["adc"] and case["compensated"] and not case["encoder"])
        self.assertLess(case["native_error_a"], 1e-6)
        np.testing.assert_allclose(z[:, 13:15], 0.2 * z[:, 29:31] + 0.8 * z[:, 31:33], atol=1e-10)

    def test_common_native_measurement_and_split(self):
        data = s.fixture()
        rows = s.samples(data)
        self.assertEqual(len(rows), 2041)
        amps, requests, targets = np.array(data["static_v1"]).T
        self.assertEqual([v["current"] for v in rows[-40:]], amps.tolist())
        self.assertEqual(len(np.intersect1d(amps[:20], amps[20:])), 0)
        self.assertAlmostEqual(
            np.mean(np.diff(requests[14:20]) / np.diff(amps[14:20])), data["R_ohm"], places=13
        )
        for i, v, y in zip(amps, requests, targets, strict=True):
            independent = 2 * i + 0.44 * (2 / 3) * (math.tanh(10 * i) + math.tanh(5 * i))
            self.assertAlmostEqual(s.x.lock(i), independent, places=12)
            self.assertAlmostEqual(v - data["R_ohm"] * i, y, places=13)
        with TemporaryDirectory() as d:
            _, metrics = s.common(Path(d), data, np.array(data["weights"]))
        self.assertAlmostEqual(metrics["holdout_max_v"], 0.007476733354282228, places=12)
        self.assertGreater(metrics["odd_direct_max_v"], 0.1)
        self.assertLess(metrics["recovered_phase_max_v"], 0.03)

    def test_reject_altered_identity_sequence_and_ledger(self):
        with TemporaryDirectory() as d:
            root = Path(d)
            for field in ("weights", "order", "static_v1", "original", "zero_v"):
                data = s.fixture()
                data[field] = None
                p = root / "modified.json"
                p.write_text(json.dumps(data))
                with self.assertRaisesRegex(ValueError, "fixture changed"):
                    s.fixture(p)
            data = s.fixture()
            p.write_text(json.dumps({"inputs": s.samples(data)}))
            with self.assertRaisesRegex(ValueError, "5041-row"):
                s.run(root / "bad", sequence=p)
            sha = record_ledger_object(
                root,
                dict(
                    doi=s.x.DOI,
                    binding_sha256=s.digest(s.__file__),
                    settings=dict(mode="frozen_v1"),
                ),
            )
            obj = root / (sha + ".json")
            with self.assertRaisesRegex(ValueError, "retraining ledger"):
                s.run(root / "bad", candidate=obj)
            obj.write_text("{}")
            with self.assertRaisesRegex(ValueError, "corrupt ledger"):
                s.run(root / "bad", candidate=obj)
            self.assertFalse((root / "bad").exists())
            with self.assertRaises(FileExistsError):
                s.run(root, retrain=True)

    def test_explicit_fit_stays_a_candidate(self):
        data = s.fixture()
        env = s.environment()
        mode, _, net, w = s.select(data, env, retrain=True)
        self.assertEqual(mode, "trained_candidate")
        self.assertEqual(net["version"], "candidate-" + s.weight_sha(w))
        self.assertEqual(net["generation"], env)
        self.assertEqual(net["fit"]["adam_iterations"], 4000)
        self.assertEqual(net["fit"]["seed"], 129)
        self.assertEqual(len(net["static"]), 40)
        with self.assertRaises(ValueError):
            s.select(data, env, retrain=True, candidate=Path("unused"))
        for bad in (w[:-1], np.full(16, math.nan), np.full(16, 33.0)):
            with self.assertRaises(ValueError):
                s.weight_sha(bad)
