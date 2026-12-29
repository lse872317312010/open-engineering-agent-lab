"""Checks of source binding, model confirmation and the physical sampling epoch."""

import copy
import csv
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

import numpy as np

from benchmarks.paper_inventory import FIXTURES, SYRM, _fixed, export, inventory
from oeal.cli import main
from oeal.hinkkanen_confirmation import PROFILE, SOURCE
from oeal.ir import document_hash
from oeal.paper_confirmation import confirm_generated
from oeal.paper_pipeline import generate_algorithm
from oeal.paper_source import ingest_source, read_json

PAPER = FIXTURES[0].parent / "hinkkanen_syrm.md"


def queue(path):
    args = ["paper-discover", "--offline", *map(str, FIXTURES), "--output", str(path)]
    if main(args):
        raise ValueError("unexpected failed search")
    return path


class PaperJoin(unittest.TestCase):
    def test_pinned_inventory_and_byte_replay(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            a, b = queue(root / "a.json"), queue(root / "b.json")
            self.assertEqual(a.read_bytes(), b.read_bytes())
            summary = export(root / "index")
            self.assertEqual(summary["queue_document_sha256"], document_hash(read_json(a)))
            self.assertEqual(summary["first_overlap"], ["10.1109/tte.2025.3619989"])
            self.assertEqual(
                summary["expansion_overlap_fixed"], ["10.3390/en18164306", "10.3390/s26031072"]
            )
            self.assertEqual(summary["expansion_overlap_first"], [])
            self.assertEqual((summary["first_additions"], summary["expansion_additions"]), (16, 24))
            with (root / "index/candidates.csv").open(encoding="utf-8-sig") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len({r["doi"] for r in rows}), 40)
            self.assertFalse(any(int(r["in_fixed_24"]) for r in rows))
            self.assertTrue(all(r["query"] and r["source_url"] for r in rows))
            self.assertEqual([r["doi"] for r in rows if r["command"]], [SYRM])
            with self.assertRaises(FileExistsError):
                export(root / "index")

    def test_no_silent_promotions(self):
        rows = {r["doi"]: r for r in inventory()[0]}
        self.assertEqual(len(rows), 64)
        self.assertEqual(sum(r["in_fixed_24"] for r in rows.values()), 24)
        for row in rows.values():
            self.assertEqual(row["scientific_acceptance"], "not_evaluated")
            self.assertTrue(row["next_gate"])
        sun_doi = "10.1109/tie.2025.3552258"
        sun = rows[sun_doi]
        self.assertEqual(
            sun["scope"], "exact_source_verified_scoped_math_and_conditional_native_witness"
        )
        self.assertEqual(
            sun["latest_scoped_receipt_sha256"],
            "fa8bab727f8ef0ceb32f917078827848e4deee9e1e5c92251fc4c9f618935c18",
        )
        self.assertEqual(
            sun["native_conditional_receipt_sha256"],
            "07f8266fdcabec7dbcffcb1e82c1552dc85357cf1020b4726baa5f5f2d94eaa4",
        )
        historical = _fixed()[sun_doi]
        for gate in ("algorithm", "integration", "publication", "hardware"):
            self.assertEqual(sun[gate], historical[gate])
        self.assertEqual(sun["scientific_acceptance"], "not_evaluated")
        self.assertEqual(rows["10.1109/access.2021.3072959"]["scope"], "review_only")
        self.assertIn("weights", rows["10.3390/electronics15122722"]["scope"])
        self.assertEqual(rows["10.3390/ai6080173"]["scope"], "synthetic_only")


class Controller(unittest.TestCase):
    def setUp(self):
        self.source = ingest_source(PAPER, citation=SYRM, source_kind="transcription")
        self.spec = read_json(PAPER.with_name("hinkkanen_d4.json"))

    def test_positive_and_wrong_profile(self):
        doc = generate_algorithm(self.spec, self.source)
        report, state_tests, _, sequence = confirm_generated(doc, self.source, PROFILE)
        self.assertEqual(report["source_sha256"], SOURCE)
        self.assertEqual(report["scientific_acceptance"], "not_evaluated")
        self.assertIn("blocked", report["closed_loop_admission"])
        self.assertEqual((len(state_tests), len(sequence)), (28, 120))
        self.assertLess(report["checks"]["sequential_max_abs_error"], 1e-10)
        with self.assertRaises(ValueError):
            confirm_generated(doc, self.source)
        for broken in ({}, doc | {"scientific_acceptance": "passed"}):
            with self.assertRaises(ValueError):
                confirm_generated(broken, self.source, PROFILE)

    def test_recompiled_mutations_fail(self):
        def changed(*path):
            spec = copy.deepcopy(self.spec)
            value = spec
            for key in path[:-2]:
                value = value[key]
            value[path[-2]] = path[-1]
            return spec

        for mutation in (
            ("period_s", 0.001),
            ("id", "hinkkanen_d2"),
            ("id", "hinkkanen_d4_printed"),
            ("assumptions", ["unscoped claims"]),
            ("parameters", "kt_dd", "value", 19.925),
            ("parameters", "k2_dq", "unit", "V/A"),
            ("equations", 1, "expr", self.spec["equations"][1]["expr"].replace("- k2", "+ k2")),
            ("equations", 3, "anchor", self.spec["equations"][1]["anchor"]),
            ("states", "x_d", "initial", 1.0),
            ("updates", "held_d", "cmd_q"),
            ("outputs", "cmd_d", "cmd_q"),
        ):
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                doc = generate_algorithm(changed(*mutation), self.source)
                confirm_generated(doc, self.source, PROFILE)
        source = self.source | {"source_kind": "paper"}
        with self.assertRaises(ValueError):
            confirm_generated(generate_algorithm(self.spec, source), source, PROFILE)


@unittest.skipUnless(find_spec("scipy"), "requires the existing benchmark SciPy dependency")
class Integration(unittest.TestCase):
    def test_design2_distinguishes_input_from_state_rotation(self):
        from itertools import product

        from benchmarks import hinkkanen_design2 as d

        bounds = d.angles()
        lower, upper = bounds["euler_step_deg"]
        self.assertTrue(lower < 36 < upper < bounds["eq21_step_required_deg"][0])
        # Independently evaluate both eigenvalues for every corner of the K2 rounding box.
        for signs in product((-1, 1), repeat=4):
            k2 = d.PRINTED[3] + 0.0005 * np.reshape(signs, (2, 2))
            roots = np.linalg.eigvals(k2 / (1 - np.exp(-np.pi / 10)))
            loss = 4 - roots.real.sum()
            self.assertGreater(loss, 0)
            self.assertGreaterEqual(np.degrees(abs(roots[0].imag)), lower - 1e-10)
            self.assertLessEqual(np.degrees(np.hypot(roots[0].imag, loss / 2)), upper + 1e-10)
        endpoint, rows = d.compare_gains()
        np.testing.assert_allclose(endpoint, d._endpoint_reference(), rtol=0, atol=1e-9)
        self.assertGreater(rows["eq21"]["unsigned_permutation_floor_pu"], 0.31)
        self.assertGreater(rows["lossless_pair"]["max_error_pu"], 0.78)
        self.assertEqual(rows["endpoint"]["over_half_digit"], 5)
        for key in ("eq21", "pu_hz_eq21", "pu_rpm_eq21", "pu_rounded_eq21"):
            self.assertGreater(rows[key]["max_error_pu"], 1.25)

    def test_design2_skew_bound_with_free_bandwidth(self):
        from itertools import product

        from benchmarks import hinkkanen_design2 as d

        bound = d.angles()
        self.assertLess(bound["eq21_skew_p_max"], 0.136)
        self.assertGreater(bound["trace_p_min"], 0.266)
        for signs in product((-1, 1), repeat=4):
            k2 = d.PRINTED[3] + 0.0005 * np.reshape(signs, (2, 2))
            limit = 2 * (k2[0, 1] - k2[1, 0]) / np.trace(k2)
            self.assertLessEqual(np.degrees(limit), bound["free_pole_step_upper_deg"] + 1e-10)
        self.assertLess(bound["free_pole_step_upper_deg"], bound["eq21_step_required_deg"][0])
        # Verify the skew identity on the actual placement well away from the paper clock.
        for ts, w, alpha in ((0.0004, 550, 111), (0.0008, 1100, 900), (0.0005, -900, 628)):
            k2 = d.h.gains(2, ts=ts, w=w, alpha=alpha)[3]
            self.assertAlmostEqual(k2[0, 1] - k2[1, 0], 2 * (1 - np.exp(-alpha * ts)) * w * ts)

    def test_design2_external_caps_and_immutable_failures(self):
        from benchmarks import hinkkanen_design2 as d
        from benchmarks import hinkkanen_review as review

        with tempfile.TemporaryDirectory() as name:
            base = Path(name)
            root = base / "diagnostics"
            q = queue(base / "queue.json")
            self.assertEqual(d.run(root, q), 1)
            with self.assertRaises(FileExistsError):
                d.run(root, q)
            e = review._ledger(root)
            self.assertEqual([k for k, v in e["checks"].items() if not v], ["appendix_b"])
            original = e["settings"]["recurrence_only"]
            self.assertEqual(set(original), {"eq21", "printed"})
            view = review._projection(root, e)
            waves, _ = review._streams(root, e, view)
            self.assertEqual(len(waves), 9)
            for key, data in waves.items():
                path = root / key
                source, model = (read_json(path / f) for f in ("source.json", "model.json"))
                self.assertEqual(source, read_json(root / "source.json"))
                run = e["runs"][key]
                review._trace(path, source, model, run["receipt"])
                # Duty reconstruction checks the physical hold independently of controller state.
                phases = data[:-1, 15:18] * run["synthetic_vdc_v"]
                abc = phases - phases.mean(axis=1, keepdims=True)
                np.testing.assert_allclose(abc[:, 0], data[1:, 9], atol=1e-10, rtol=0)
                np.testing.assert_allclose(
                    (abc[:, 1] - abc[:, 2]) / np.sqrt(3), data[1:, 10], atol=1e-10, rtol=0
                )
                np.testing.assert_array_equal(data[1:, 13:15], data[:-1, 5:7])
                if key.startswith("endpoint"):
                    with self.assertRaises(ValueError):
                        confirm_generated(model, source, PROFILE)
                else:
                    self.assertEqual(original[key.split("_")[0]]["model_sha256"],
                                     document_hash(model))
                if key.endswith("dc360"):
                    self.assertEqual(run["first_clip_tick"], 80)
                    self.assertEqual(run["clips_affecting_samples"], 2)
            self.assertLess(waves["eq21_cap90"][44, 4], 0)
            self.assertGreater(waves["printed_cap90"][44, 4], 0)
            self.assertGreater(waves["endpoint_cap90"][44, 4], 0)
            damaged = root / "streams/endpoint_dc320.csv"
            damaged.write_bytes(damaged.read_bytes() + b" ")
            with self.assertRaisesRegex(ValueError, "altered raw CSV"):
                review._streams(root, e, view)

    def test_each_plant_and_companion(self):
        from benchmarks.hinkkanen_stability import radii
        from benchmarks.reproduce_hinkkanen import gains, plant

        f, g = plant()
        a, b = radii(f, g, np.array([gains(d) for d in range(1, 5)]))
        np.testing.assert_allclose(a, b, atol=1e-8, rtol=0)
        self.assertLess(a[-1], 1)
        self.assertAlmostEqual(a[-1], np.exp(-np.pi / 10), places=8)

    def test_native_and_published_branches(self):
        from benchmarks.reproduce_hinkkanen import run

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = queue(root / "queue.json")
            d4, d2 = root / "d4", root / "d2"
            self.assertEqual(run(d4, source, 4), 0)
            self.assertEqual(run(d2, source, 2), 1)
            with self.assertRaises(FileExistsError):
                run(d4, source, 4)
            self.assertEqual(
                read_json(d4 / "spec.json"), read_json(PAPER.with_name("hinkkanen_d4.json"))
            )
            good, bad = (read_json(d / "evidence.json") for d in (d4, d2))
            self.assertTrue(all(good["checks"].values()))
            self.assertEqual([k for k, v in bad["checks"].items() if not v], ["appendix_b"])
            self.assertGreater(bad["settings"]["appendix"]["max_discrepancy_pu"], 1.25)
            angle = bad["settings"]["appendix"]["direction_check"]
            self.assertAlmostEqual(angle["computed_qd_over_dd"], np.tan(np.pi / 10), places=13)
            self.assertGreater(angle["printed_lower"], angle["required_qd_over_dd"])
            self.assertLess(angle["printed_lower"], angle["full_period_ratio"])
            self.assertLess(angle["full_period_ratio"], angle["printed_upper"])
            self.assertLess(bad["runs"]["nominal"]["signed_q_excursion_pu"], -0.1)
            self.assertGreater(bad["runs"]["printed"]["signed_q_excursion_pu"], 0.18)
            self.assertGreater(good["runs"]["nominal"]["no_delay_error_a"], 1)
            self.assertGreater(good["runs"]["nominal"]["old_angle_error_a"], 7)
            self.assertGreater(good["runs"]["half"]["q_step_crossings"], 1)
            self.assertLess(good["runs"]["nominal"]["eq32_error_a"], 2e-6)
            for evidence in (good, bad):
                self.assertEqual(evidence["closed_loop_admission"], "blocked")
                self.assertEqual(evidence["scientific_acceptance"], "not_evaluated")
                for data in evidence["runs"].values():
                    self.assertEqual(data["receipt"]["ticks"], 321)
                    self.assertLess(data["fine_error_a"], data["max_current_error_a"])
            self._check_review(root, d4)

    def _check_review(self, root, d4):
        import json

        from benchmarks.hinkkanen_review import verify_design

        self.assertEqual(verify_design(root, 2)["status"], "component_checks_failed")
        verified = verify_design(root, 4)
        key = verified["ledger_object_sha256"]
        for path in (
            d4 / "nominal/run/trace.csv",
            d4 / "streams/old_angle.csv",
            d4 / "table/confirmation/independent-cases.csv",
            d4 / "ledger" / (key + ".json"),
            root / "queue.json",
        ):
            with self.subTest(file=path):
                original = path.read_bytes()
                path.write_bytes(original + b" ")
                with self.assertRaises(ValueError):
                    verify_design(root, 4)
                path.write_bytes(original)
        path = d4 / "view.json"
        for section, field, new in (
            ("signals", "unit", "V"),
            ("signals", "epoch", "other"),
            ("nodes", "parent", "orphan"),
            ("signals", "status", "measured"),
        ):
            with self.subTest(field=field):
                original = path.read_bytes()
                view = read_json(path)
                view[section][0][field] = new
                path.write_text(json.dumps(view), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "topology"):
                    verify_design(root, 4)
                path.write_bytes(original)
