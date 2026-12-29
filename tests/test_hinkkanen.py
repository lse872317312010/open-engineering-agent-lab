"""Checks of source binding, model confirmation and the physical sampling epoch."""

import copy
import csv
import tempfile
import unittest
from importlib.util import find_spec
from pathlib import Path

import numpy as np

from benchmarks.paper_inventory import FIXTURES, SYRM, export, inventory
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
        self.assertEqual(rows["10.1109/tie.2025.3552258"]["scope"], "blocked_authorized_full_text")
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
