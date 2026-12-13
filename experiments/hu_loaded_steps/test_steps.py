"""Data-independent controls plus corruption tests against the saved raw observations."""

import copy
import tempfile
import unittest
from pathlib import Path

import numpy as np
from contrasts import endpoints, ordering, peak, prefix, signed
from export_steps import digital
from independent import check_donor, current, inspect, read_npz, repeated_rails
from plan import PROFILES, RAW, groups, read, roles
from step_review import inventory, summarize
from verify_steps import ARCHIVE, portable, reference

# isort: split
from common import same_report
from design import TICKS, extract, points


class Outcome(unittest.TestCase):
    def test_first_equal_peak_and_terminal(self):
        a = np.zeros(TICKS + 1, dtype=complex)
        d = a.copy()
        d[-1] = 3 + 4j
        self.assertEqual(peak(a, d), (TICKS, 5.0))
        d[1] = 4 - 3j
        self.assertEqual(peak(a, d), (1, 5.0))
        paths = dict(A=a, R=a, B=a, C=d, D=d)
        self.assertEqual(signed(paths, 0)["screen"], "zero")
        q = signed(paths, 1)
        self.assertEqual(q["screen"], "words")
        self.assertAlmostEqual(q["total"], 5.0)
        self.assertEqual(ordering(1, 1), "mixed")
        self.assertEqual(ordering(1, -0.99), "fixed")

    def test_both_gates_and_failure_are_frozen(self):
        r = reference()
        self.assertEqual(len(r["pairs"]), 90)
        self.assertEqual(len(r["records"]), 174)
        self.assertEqual(r["profiles"]["pred_off"]["above_screen"], ["wrap-m0800"])
        self.assertEqual(len(r["profiles"]["raw_off"]["above_screen"]), 15)
        self.assertTrue(r["decisions"]["strict"])
        self.assertFalse(r["decisions"]["resolution"]["pred_off"])
        self.assertTrue(all(not q["disagree"] for q in r["pairs"]))
        self.assertEqual(sum(q["available"] for q in r["pairs"]), 18)
        self.assertEqual(sum(row["edge_count"] for row in r["records"]), 2630408)
        actual = summarize(points(), r["records"], r["pairs"])
        self.assertEqual(actual, {k: r[k] for k in actual})

    def test_mislabelled_or_missing_path_not_excused_by_portability(self):
        expected = portable(reference())
        edited = copy.deepcopy(expected)
        edited["records"][0]["status"] = "domain_stop"
        with self.assertRaises(ValueError):
            same_report(edited, expected)
        with self.assertRaisesRegex(ValueError, "coverage"):
            summarize(points(), expected["records"], expected["pairs"][:-1])
        edited = copy.deepcopy(expected)
        edited["pairs"][-1]["peak_a"] += 1e-4
        with self.assertRaises(ValueError):
            same_report(edited, expected)

    def test_lost_case_vetoes_cost_and_recovery(self):
        r = reference()
        row = next(
            q
            for q in r["records"]
            if q["arm"] == PROFILES[1] and q["role"] == "natural" and q["input"] in r["cohorts"]
        )
        row.update(status="domain_stop", full_pass=False, joint_pass=False)
        g = summarize(points(), r["records"], r["pairs"])
        for k in ("strict", "sampled", "cost", "complete"):
            self.assertFalse(g["decisions"][k])

    def test_foreign_trace_name_fails_before_open(self):
        m = read(ARCHIVE / "manifest.json")
        next(iter(m["files"].values()))["trace"] = "../not-local.npz"
        with tempfile.TemporaryDirectory() as tmp:
            import json

            f = Path(tmp)
            (f / "manifest.json").write_text(json.dumps(m))
            with self.assertRaisesRegex(ValueError, "filename"):
                inventory(f, None)

    def test_inexact_lattice_fails(self):
        with self.assertRaisesRegex(ValueError, "off-lattice"):
            endpoints(dict(edge_end_s=np.array([1.1e-12])))


@unittest.skipUnless(
    (ARCHIVE / "dusk-p0800-raw_off-1to2-R.npz").exists(), "requires the repository traces"
)
class Interventions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory()
        cls.sources = Path(cls.work.name) / "src"
        extract(cls.sources)
        p, arm = next((p, arm) for p, arm in groups() if p.key == "dusk-p0800" and arm == "raw_off")
        cls.paths = roles(p, arm, 1)
        cls.z = {
            role: read_npz((RAW if t.inherited else ARCHIVE) / (t.key + ".npz"), t.cell.n)
            for role, t in cls.paths.items()
        }

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def test_not_a_copy_of_the_physical_state(self):
        a, b = self.z["A"], self.z["B"]
        check_donor(b, a)
        self.assertGreater(np.max(abs(current(a) - current(b))), 0.001)
        with self.assertRaisesRegex(ValueError, "drift"):
            check_donor(b, self.z["D"])
        for k in (
            "seen_id_a",
            "memory_q_v",
            "u1a",
            "compare_c",
            "bias_d_v",
            "word_tick",
            "adc_bus",
        ):
            bad = {**b, k: b[k].copy()}
            bad[k][42] += 1
            with self.assertRaisesRegex(ValueError, k):
                check_donor(bad, a)

    def test_forced_masks_must_match(self):
        t = self.paths["R"]
        r, a, b = self.z["R"], self.z["A"], self.z["B"]
        repeated_rails(r, t.cell.case, a)
        with self.assertRaisesRegex(ValueError, "imposed"):
            repeated_rails({**r, "edge_rails": b["edge_rails"]}, t.cell.case, a)
        with self.assertRaisesRegex(ValueError, "diode direction"):
            inspect(r, self.paths["B"], self.sources, a)

    def test_correct_word_does_not_hide_corrupted_physics(self):
        t = self.paths["R"]
        r, a = self.z["R"], self.z["A"]
        for key in (
            "edge_vdc_v",
            "edge_torque_nm",
            "edge_tc_c",
            "edge_flux_alpha_wb",
            "edge_blank",
        ):
            bad = {**r, key: r[key].copy()}
            bad[key][20] += 1
            with self.assertRaises(ValueError):
                inspect(bad, t, self.sources, a)

    def test_wrong_clock_or_early_physics(self):
        a, c, d = self.z["A"], self.z["C"], self.z["D"]
        flags = digital(a, d)
        self.assertEqual(next(k for k, f in enumerate(flags) if f & 15), 7)
        self.assertEqual(next(k for k, f in enumerate(flags) if f & 192), 7)
        prefix(a, c, 15)
        with self.assertRaisesRegex(ValueError, "latch"):
            prefix(a, c, 16)
        with self.assertRaisesRegex(ValueError, "latch"):
            prefix(a, {**c, "edge_tw_c": c["edge_tw_c"] + 0.01}, 15)

    def test_channel_names_dtype_and_clock(self):
        for key, values in (
            ("u2c", self.z["B"]["u2c"].astype("f8")),
            ("edge_tc_c", np.array([0.0])),
        ):
            with tempfile.TemporaryDirectory() as tmp:
                file = Path(tmp) / "invalid.npz"
                np.savez(file, **{**self.z["B"], key: values})
                with self.assertRaisesRegex(ValueError, key):
                    read_npz(file, 2)
