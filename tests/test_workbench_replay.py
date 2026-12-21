"""Replay integrity and browser-kernel checks using only bundled data."""

import base64
import hashlib
import json
import runpy
import shutil
import subprocess
import unittest
import zlib
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1] / "tools/workbench"
NODE = shutil.which("node")


def asset(name):
    return json.loads((LAB / "data" / f"{name}.json").read_bytes())


def unpack(record, key):
    result = {}
    for name, value in record["embedded"][key].items():
        raw = zlib.decompress(base64.b64decode(value, validate=True))
        dtype = (
            "<u4"
            if name in ("tri", "edges")
            else "<f4"
            if name.endswith("F32")
            else "<i2"
            if name.endswith("I16")
            else "<f8"
        )
        result[name] = np.frombuffer(raw, dtype=dtype)
    return result


@unittest.skipUnless((LAB / "data").exists(), "Requires the Actions workbench data artifact")
class LinkedReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.motor = asset("motor")
        cls.replay = asset("replay")
        cls.induction = asset("replay-magnetic")
        cls.tracks = [t for t in cls.motor["traces"] if t["kind"] == "motion"]

    def test_builder_rejects_partial_or_mixed_sources(self):
        validate = runpy.run_path(str(LAB.parent / "build_workbench.py"))["validate_replay"]
        data = {
            "motor": self.motor,
            "induction": self.induction,
            "replay": self.replay,
            "embedded": {
                **asset("embedded"),
                **self.motor["embedded"],
                **self.replay["embedded"],
                **self.induction["embedded"],
            },
        }
        validate(data)
        incomplete = self.induction["runs"].copy()
        incomplete.pop("51")
        mixed = self.induction["runs"].copy()
        mixed["0"] = mixed["1"]
        for fields in [incomplete, mixed]:
            with self.assertRaises(ValueError):
                validate({**data, "induction": {**self.induction, "runs": fields}})
        for mismatch in [{"dt": 1e-4}, {"table": "different"}]:
            with self.assertRaises(ValueError):
                validate({**data, "replay": {**self.replay, **mismatch}})
        data["embedded"].pop(self.replay["thermal"]["mesh"])
        with self.assertRaises(ValueError):
            validate(data)

    def test_paired_control_clock_and_hashes(self):
        self.assertEqual(self.replay["table"], self.motor["map"]["sha256"])
        self.assertEqual(self.induction["model"], self.motor["map"]["model_sha256"])
        self.assertEqual(len(self.tracks), 52)
        self.assertEqual(len(self.replay["cases"]), 52)
        self.assertEqual(sum(t["joint_pass"] for t in self.tracks), 20)
        self.assertEqual(set(self.induction["runs"]), set(map(str, range(52))))
        self.assertEqual((self.replay["dt"], self.replay["n"]), (50e-6, 285))
        self.assertEqual(
            {t["controller"] for t in self.tracks},
            {"hu_dual", "hu_tracking", "hu_bias_return", "hu_return_edge"},
        )
        self.assertEqual({t["scenario"] for t in self.tracks}, {"forward", "reverse", "midangle"})
        for i, t in enumerate(self.tracks):
            gate = self.replay["cases"][i]["gate"]
            self.assertEqual(gate["joint_pass"], t["joint_pass"])
            self.assertEqual(gate["joint_pass"], gate["pulse_pass"] and gate["recovery_pass"])
            self.assertEqual(t["sha256"], self.induction["runs"][str(i)]["trace"])
            self.assertEqual(t["sha256"], self.replay["cases"][i]["trace"])
            values = unpack(self.motor, t["data"])["values"].reshape(len(t["head"]), 285)
            np.testing.assert_allclose(values[0], np.arange(285) * 50e-6, rtol=0, atol=1e-15)
            np.testing.assert_array_equal(
                values[3], np.r_[np.zeros(5), np.full(40, t["target_a"]), np.zeros(240)]
            )
            self.assertLessEqual(abs(values[1]).max(), 0.6)
            self.assertLessEqual(abs(values[2]).max(), 1.5)
            self.assertLess(max(self.replay["cases"][i]["map_error"]), 2e-12)

    def test_thermal_clock_and_nonnegative_energy(self):
        info = self.replay["thermal"]
        shared = unpack(self.replay, info["data"])
        self.assertEqual(len(shared["basis"]), info["rank"] * 14566)
        self.assertEqual(len(shared["cold"]), info["initial_rank"] * 14566)
        self.assertEqual(len(shared["initial"]), 285 * info["initial_rank"])
        mesh = unpack({"embedded": asset("embedded")}, info["mesh"])
        self.assertEqual(mesh["xy"].size, 2 * 14566)
        self.assertEqual(mesh["tri"].size, 3 * 27185)
        for t, item in zip(self.tracks, self.replay["cases"], strict=True):
            h = unpack(self.replay, item["data"])
            self.assertEqual(h["tw"][0], self.replay["setups"][t["scenario"]]["winding_c"])
            self.assertEqual(h["tc"][0], 25)
            self.assertEqual(h["energy"][0], 0)
            self.assertEqual(h["peak"][0], 0)
            self.assertEqual(h["coeff"].size, 285 * info["rank"])
            self.assertTrue((h["energy"][1:] > 0).all())
            self.assertTrue(np.all(h["tmin"] <= h["tmax"]))
            self.assertGreater(float(h["peak"][-1]), 0)
            self.assertLess(item["heat_error_k"], 1e-12)
            self.assertLess(item["energy_error_j"], 1e-13)
        self.assertLess(info["initial_error_k_per_k"], 1e-10)

    def test_native_field_delivery(self):
        meshes = self.induction["meshes"]
        for m in meshes:
            geom = unpack(self.induction, m["id"])
            self.assertEqual(geom["xy"].shape, (m["n"] * 2,))
            self.assertEqual(geom["tri"].shape, (m["m"] * 3,))
            self.assertLess(int(geom["tri"].max()), m["n"])
            self.assertLessEqual(m["max_error_t"], 1e-4)
            basis = unpack(self.induction, m["basis"])
            self.assertEqual(len(basis["modesF32"]) + len(basis["modesI16"]), m["n"] * m["rank"])
        for r in self.induction["runs"].values():
            field = unpack(self.induction, r["data"])
            idx = field["index"].reshape(285, 9)
            self.assertTrue(np.isfinite(idx).all())
            self.assertTrue(np.all((idx[:, 4] > 0) & (idx[:, 4] < 4)))
            m = idx[:, 0].astype(int)
            ranks = np.array([meshes[i]["rank"] for i in m])
            np.testing.assert_array_equal(idx[:, 1], ranks.cumsum() - ranks)
            np.testing.assert_array_equal(idx[:, 2], 3 * (idx[:, 3].cumsum() - idx[:, 3]))
            self.assertEqual(len(field["coefF32"]), ranks.sum())
            self.assertEqual(len(field["deltaF32"]), 3 * idx[:, 3].sum())
        # Content addressing also protects against accidental source/metadata mixups.
        for record in [self.replay, self.induction]:
            for key, obj in record["embedded"].items():
                digest = hashlib.sha256(json.dumps(obj, sort_keys=True).encode("ascii")).hexdigest()
                self.assertEqual(digest[:24], key)

    @unittest.skipUnless(NODE, "Node.js is required for the production replay kernel")
    def test_js_reconstruction_and_sliding_band(self):
        # Run the actual playback functions without a DOM or external files.
        result = subprocess.run(
            [NODE, "verify_replay_data.cjs"],
            encoding="utf8",
            cwd=LAB,
            capture_output=True,
            timeout=120,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        audit = json.loads(result.stdout)
        self.assertEqual(audit["frames"], 7 * len(self.induction["runs"]))
        self.assertLess(audit["temperature_extrema_error_k"], 1e-8)
        self.assertLess(audit["peak_rise_error_k"], 1e-12)
