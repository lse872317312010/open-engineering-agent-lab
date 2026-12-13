"""Negative controls on committed files and on a standalone recomputation."""

import shutil
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

import numpy as np
from design import HERE, Cell, cells, extract, points, read, request, sha
from generate import simulate, with_tracking
from load_witness import check_native, selection
from review import audit_one, compare_arms, inspect, load_trace, paired_cost, paired_prefix
from verify_loaded import ARCHIVE, golden, portable

# isort: split
import drive
from common import same_report
from protocol import bind_sources


class Tamper(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.base = Path(cls.tmp.name)
        cls.kit = cls.base / "sources"
        extract(cls.kit)
        bind_sources(cls.kit)
        cls.cell = Cell(next(p for p in points() if p.key == "ember-p0800"), "pred_on", 2)
        file = cls.cell.key + ".npz"
        path = ARCHIVE / "raw" / file
        if not path.exists():
            simulate(cls.cell, sources=cls.kit, folder=cls.base)
            path = cls.base / file
        cls.z = load_trace(path)
        cls.report = golden()
        cls.rows = {r["key"]: r for r in cls.report["records"]}

    def test_record(self):
        row = inspect(self.z, self.cell, self.kit)
        self.assertFalse(row["pulse_pass"])
        self.assertTrue(row["edge_pass"])
        self.assertEqual(row["first_saturation_tick"], 5)
        self.assertIsNot(with_tracking().VoltageBias, drive.VoltageBias)

    def test_lag_cannot_be_relabelled(self):
        for arm in ["raw_on", "pred_off"]:
            with self.subTest(arm=arm), self.assertRaises(ValueError):
                inspect(self.z, Cell(self.cell.point, arm, 2), self.kit)

    def test_current_clock_codes_bias_and_command_mutations(self):
        for key, delta in (
            ("t_s", 1e-8),
            ("sample_s", 1e-6),
            ("adc_a", 1),
            ("adc_bus", 1),
            ("encoder", 1),
            ("seen_id_a", 1e-5),
            ("seen_speed_rad_s", 0.05),
            ("bias_q_v", 1e-5),
            ("memory_d_v", 1e-4),
            ("u2c", 1),
            ("word_slot", 1),
            ("word_tick", 1),
            ("reason", 1),
            ("ref_q_a", 0.002),
        ):
            with self.subTest(key=key), self.assertRaises(ValueError):
                bad = {**self.z, key: self.z[key].copy()}
                bad[key][15] += delta
                inspect(bad, self.cell, self.kit)

    def test_bridge_map_and_energy_mutations(self):
        for key in (
            "end_s",
            "half",
            "cmd",
            "blank",
            "rails",
            "vdc_v",
            "bridge_a",
            "source_a",
            "sink_a",
            "r_ohm",
            "tc_c",
            "tw_c",
            "copper_w",
            "ia_a",
            "torque_nm",
            "br_t",
            "flux_beta_wb",
            "speed_rad_s",
            "theta_rad",
            "iq_a",
            "valpha_v",
        ):
            column = "edge_" + key
            with self.subTest(column=column), self.assertRaises((ValueError, IndexError)):
                v = self.z[column].copy()
                v[41] += 1 if v.dtype.kind == "i" else 1e-6
                inspect({**self.z, column: v}, self.cell, self.kit)

    def test_duplicate_completion_or_false_halt(self):
        path = self.base / (self.cell.key + ".json")
        path.write_text("{}")
        fake = {path.name: sha(path)}
        with self.assertRaisesRegex(ValueError, "duplicate"):
            audit_one(
                self.cell,
                folder=self.base,
                sources=self.kit,
                files={**fake, self.cell.key + ".npz": "0" * 64},
            )
        with self.assertRaisesRegex(ValueError, "unreproducible domain stop"):
            audit_one(self.cell, folder=self.base, sources=self.kit, files=fake)

    def test_forbid_reordering_or_relabelling(self):
        original = portable(self.report)
        for edit in ("order", "verdict", "signal"):
            altered = deepcopy(original)
            if edit == "order":
                altered["records"].reverse()
            elif edit == "verdict":
                altered["summary"]["transfer"] = False
            else:
                altered["records"][0]["peak_phase_a"] += 1e-3
            with self.assertRaises(ValueError):
                same_report(altered, original)

    def test_local_request_cannot_inherit_registered_identity(self):
        custom = request(read(HERE / "request.json"))
        self.assertEqual(len(list(cells([custom]))), 8)
        self.assertFalse(custom.fresh)
        self.assertEqual(custom.key, "local")

    def test_lose_one_refinement(self):
        p = self.cell.point
        rows = deepcopy(self.rows)
        rows[Cell(p, "pred_off", 1).key]["joint_pass"] = False
        rows[Cell(p, "raw_off", 1).key]["joint_pass"] = True
        rows[Cell(p, "raw_off", 2).key]["joint_pass"] = True
        self.assertEqual(compare_arms(rows, [p], "joint_pass")["raw_off"]["losses"], [p.key])
        self.assertEqual(compare_arms(rows, [p], "joint_pass", 2)["pred_off"]["passed"], [p.key])

    def test_two_cost_checks_are_independent(self):
        row = self.rows[self.cell.key]
        for key, flag in (("peak_phase_a", "higher_phase"), ("copper_energy_j", "higher_copper")):
            changed = {**row, key: row[key] + 1e-5}
            pair = paired_cost(row, changed)
            self.assertTrue(pair[flag])
            self.assertFalse(pair["cost_pass"])
        self.assertFalse(paired_cost(row, {**row, "status": "domain_stop"})["cost_pass"])

    def test_prefix_mismatch_is_failure(self):
        a = self.rows[self.cell.key]
        b = self.rows[Cell(self.cell.point, "pred_off", 2).key]
        memory = self.z["memory_d_v"].copy()
        memory[4] += 0.1
        with self.assertRaisesRegex(ValueError, "pre-activation"):
            paired_prefix(a, b, {a["key"]: self.z, b["key"]: {**self.z, "memory_d_v": memory}})

    def test_nonfinite_record(self):
        col = self.z["edge_iq_a"].copy()
        col[-1] = np.nan
        with self.assertRaisesRegex(ValueError, "nonfinite"):
            inspect({**self.z, "edge_iq_a": col}, self.cell, self.kit)


@unittest.skipUnless(
    (ARCHIVE / "native" / "ember-phase" / "trial.ans").is_file(),
    "native archives live in the repository",
)
class Native(unittest.TestCase):
    def test_selection_and_tie_order(self):
        picks, missing = selection(ARCHIVE / "raw")
        self.assertFalse(missing)
        self.assertEqual(len(picks), 6)
        frozen = read(ARCHIVE / "native/index.json")["points"]
        self.assertEqual([p["key"] for p in picks], [p["key"] for p in frozen])
        for pick, f in zip(picks, frozen, strict=True):
            self.assertEqual(pick["index"], f["index"])
            self.assertEqual(pick["trace_sha256"], f["trace_sha256"])

    def test_wrong_point_and_solution_do_not_count(self):
        selection = read(ARCHIVE / "native/index.json")["points"][0]
        path = ARCHIVE / "native" / selection["key"]
        with self.assertRaisesRegex(ValueError, "native excitation"):
            check_native(path, {**selection, "request": {}})
        with tempfile.TemporaryDirectory() as tmp:
            copy = Path(tmp) / "native"
            shutil.copytree(path, copy)
            with (copy / "trial.ans").open("ab") as f:
                f.write(b"\n")
            with self.assertRaisesRegex(ValueError, "pinned input"):
                check_native(copy, selection)
