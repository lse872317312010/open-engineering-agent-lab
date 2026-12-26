"""Negative controls for membership, the sampled intervention and the shaft signals."""

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from export_shaft import SCALE, encoded, series
from read_shaft import index, inspect_single, load, swapped, trace
from scope import ONTIME, SINGLE, pairing, read
from shaft import evaluate
from verify_shaft import ARCHIVE, portable, reference
from work_study import summarize

# isort: split
from common import same_report
from design import extract
from independent import current, inspect
from review import field


class Archive(unittest.TestCase):
    def test_all_results_and_negatives(self):
        r = reference()
        self.assertEqual(
            (len(r["records"]), len(r["pairs"]), r["endpoint_total"]), (144, 94, 3340080)
        )
        answers = summarize(r["records"], r["pairs"], None)
        self.assertEqual(answers, {k: r[k] for k in answers})
        self.assertTrue(answers["outcomes"]["history_dominant"])
        self.assertFalse(answers["outcomes"]["single_sufficient"])
        self.assertTrue(answers["outcomes"]["original_exception"])
        self.assertTrue(answers["outcomes"]["transfer"])
        self.assertTrue(
            all(not q["current"] and q["mechanical"] for q in answers["outcomes"]["finer"].values())
        )
        self.assertEqual(sum(q["shaft"]["shaft_pass"] for q in r["pairs"]), 88)
        self.assertTrue(all(q["shaft"]["work_pass"] for q in r["pairs"]))
        self.assertLess(answers["period_work_j"], -0.003)

    def test_report_changes_are_not_portable(self):
        src = reference()
        expected = portable(src)
        a = next(r for r in src["records"] if r["role"] == "X")
        a["exchange"]["new_code"] += 1
        with self.assertRaisesRegex(ValueError, "new_code"):
            same_report(portable(src), expected)
        a["exchange"]["new_code"] -= 1
        a["work"]["windows"][1]["joules"]["load"] *= -1
        with self.assertRaisesRegex(ValueError, "load"):
            same_report(portable(src), expected)

    def test_unlisted_input_or_mislabelled_output(self):
        ref = read(ARCHIVE / "manifest.json")
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)

            def write():
                (base / "manifest.json").write_text(json.dumps(ref))

            write()
            with self.assertRaisesRegex(ValueError, "inherit setting"):
                index(base, {"angle_deg": 20})
            ref["inherit"] = False
            write()
            with self.assertRaisesRegex(ValueError, "local request"):
                index(base, {"angle_deg": 20})
            ref["inherit"] = True
            key = next(k for k in ref["files"] if k.endswith("-X"))
            item = ref["files"][key]
            item["trace"] = "../" + item["trace"]
            write()
            with self.assertRaisesRegex(ValueError, "unexpected file"):
                index(base, None)
            del ref["files"][key]
            write()
            with self.assertRaisesRegex(ValueError, "membership"):
                index(base, None)

    def test_truncated_input_or_changed_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "z.npz").write_bytes(b"bad input")
            with self.assertRaisesRegex(ValueError, "unexpected source"):
                trace(folder, "z", dict(trace="z.npz", origin="local", sha256="0" * 64))

    def test_display_round_trip(self):
        v = np.array([0, 1, -6, 2147484000, -2147484000], dtype=np.int64)
        self.assertEqual(encoded({"angle": v}, {}), {"angle": v.tolist()})
        self.assertEqual(encoded({"angle": v}, {"angle": -v}), {"angle": (v * 2).tolist()})


@unittest.skipUnless(
    (ARCHIVE / "wrap-m0800-pred_off-4to8-X.npz").is_file(), "requires repository raw traces"
)
class Trace(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.sources = Path(tmp.name) / "src"
        extract(cls.sources)
        cls.table = field(cls.sources)
        cls.rows = {r["key"]: r for r in reference()["records"]}
        cls.t = pairing(ONTIME, SINGLE["arm"], 4)
        cls.t["fine"] = pairing(ONTIME, SINGLE["arm"], 16)["D"]
        cls.raw = {}
        for label in ("A", "D", "X", "Y", "fine"):
            t = cls.t[label]
            cls.raw[label] = load(trace(ARCHIVE, t.key, cls.rows[t.key]), t.cell.n)

    def test_one_phase_at_exact_time(self):
        for k, src, other in [("X", "A", "D"), ("Y", "D", "A")]:
            z = self.raw[k]
            a = swapped(z, self.raw[other])
            idx = np.flatnonzero(a["edge_ia_a"] != z["edge_ia_a"])
            self.assertEqual(len(idx), 1)
            self.assertAlmostEqual(z["edge_end_s"][idx[0]], 0.000875, places=14)
            for key in set(z) - {"edge_ia_a"}:
                self.assertIs(z[key], a[key])
            with self.assertRaises(ValueError):
                inspect_single(self.t[k], z, self.raw[src], self.raw[src], self.sources)
            bad = {**z, "adc_b": z["adc_b"].copy()}
            bad["adc_b"][18] += 1
            with self.assertRaises(ValueError):
                inspect_single(self.t[k], bad, self.raw[other], self.raw[src], self.sources)

    def test_wrong_clock_or_pre_latch_history(self):
        z = self.raw["X"]
        end = z["edge_end_s"].copy()
        end[np.searchsorted(z["edge_half"], 35) - 1] += 1e-9
        with self.assertRaisesRegex(ValueError, "time"):
            swapped({**z, "edge_end_s": end}, self.raw["D"])
        bad = {**self.raw["A"], "edge_theta_rad": self.raw["A"]["edge_theta_rad"].copy()}
        bad["edge_theta_rad"][2] += 1e-8
        with self.assertRaisesRegex(ValueError, "before latch"):
            inspect_single(self.t["X"], z, self.raw["D"], bad, self.sources)

    def test_fine_shaft_and_electrical_corruption(self):
        z = self.raw["fine"]
        for k in ("edge_speed_rad_s", "edge_theta_rad", "edge_torque_nm"):
            x = z[k].copy()
            x[400] += 1
            with self.assertRaisesRegex(ValueError, "mechanical"):
                evaluate({**z, k: x}, ONTIME, self.table)
        for k in ("edge_tc_c", "edge_flux_alpha_wb", "edge_end_s"):
            x = z[k].copy()
            x[100] += 0.01
            with self.assertRaises(ValueError):
                inspect({**z, k: x}, self.t["fine"], self.sources)

    def test_correct_dtype_and_clock_required(self):
        z = self.raw["fine"]
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "x.npz"
            for name, value in (
                ("edge_end_s", z["edge_end_s"][:-1]),
                ("edge_speed_rad_s", z["edge_speed_rad_s"].astype("f4")),
            ):
                np.savez(f, **{**z, name: value})
                with self.assertRaises(ValueError):
                    load(f, 32)

    def test_plot_precision_and_unwrapped_displacement(self):
        z = self.raw["fine"]
        work, values = evaluate(z, ONTIME, self.table)
        actual = series(z, ONTIME, self.table, work)
        dq = current(z)
        values.update(d=dq.real, q=dq.imag)
        self.assertEqual(len(actual), len(SCALE))
        for k, a in actual.items():
            self.assertEqual(len(a), 286)
            self.assertLessEqual(max(abs(a / SCALE[k] - values[k])), 0.50001 / SCALE[k])
        self.assertGreater(values["angle"][-1], 0.14)
        self.assertLess(max(abs(np.diff(values["angle"]))), 0.001)
