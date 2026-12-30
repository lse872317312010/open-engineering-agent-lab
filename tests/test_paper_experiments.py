"""The paper catalog is a read-only projection, not an execution or acceptance path."""

import copy
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from oeal.ir import document_hash
from oeal.paper_experiments import catalog, load_manifest, validate_manifest
from oeal.paper_queue import build_queue, load_batches
from tools.workbench.paper_experiments import frontier_fixture_paths

ROOT = Path(__file__).resolve().parents[1]
LC = "10.3390/en18112894"
LEGGATE = "10.1109/41.564157"
OPENMCT = "10.1016/j.dib.2026.113274"


def indexed(document):
    return {entry["doi"]: entry for entry in document["entries"]}


class PaperExperimentCatalogTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.queue = build_queue(load_batches([
            ROOT / "examples/paper/hu-discovery.json",
            ROOT / "examples/paper/motor-control-discovery.json",
            ROOT / "examples/paper/drive-control-discovery.json",
            ROOT / "examples/paper/drive-observers-discovery.json",
            *frontier_fixture_paths(ROOT),
        ]))

    def test_exact_queue_join_preserves_unmatched_and_blocked(self):
        unchanged = copy.deepcopy(self.queue)
        report = catalog(queue=self.queue)
        rows = indexed(report)
        recent = build_queue(load_batches(frontier_fixture_paths(ROOT)))
        latest_dois = {r["doi"] for r in recent["candidates"]}
        projected_dois = {doi for doi, r in rows.items()
                          if r["intake_cohort"] == "frontier_dec30"}
        self.assertGreaterEqual(len(latest_dois), 25)
        self.assertIn("10.3390/eng7080397", latest_dois)
        self.assertIn("10.1016/j.ohx.2026.e00767", latest_dois)
        self.assertIn("10.3390/machines11080784", latest_dois)
        self.assertIn("10.1016/j.dib.2025.111286", latest_dois)
        self.assertIn("10.4230/oasics.dx.2024.18", latest_dois)
        self.assertIn("10.3390/machines14121511", latest_dois)
        self.assertIn("10.1109/icra55743.2025.11128710", latest_dois)
        self.assertIn("10.3390/en13061458", latest_dois)
        self.assertIn("10.3390/fractalfract10070491", latest_dois)
        self.assertIn("10.3390/en19153621", latest_dois)
        self.assertIn("10.3390/machines14080896", latest_dois)
        self.assertIn("10.1109/jestpe.2023.3292526", latest_dois)
        self.assertIn("10.1109/tie.2026.3688838", latest_dois)
        self.assertIn("10.1109/tie.2026.3755345", latest_dois)
        self.assertIn("10.3390/act14040181", latest_dois)
        self.assertIn("10.1109/tpel.2023.3256424", latest_dois)
        self.assertIn("10.3390/aerospace9060314", latest_dois)
        self.assertIn("10.3390/wevj17110612", latest_dois)
        self.assertIn("10.1109/tie.2025.3591680", latest_dois)
        self.assertIn("10.3390/electronics13173442", latest_dois)
        self.assertEqual(rows["10.3390/electronics13173442"]["input_policy"], "operator_local")
        self.assertEqual(rows["10.1109/robot.1994.351077"]["entrypoint"]["module"],
                         "benchmarks.classic_colgate_figure4")
        self.assertEqual(projected_dois, latest_dois)
        self.assertEqual(len(rows), len(latest_dois) + 37)
        self.assertEqual(rows["10.48550/arxiv.2608.14937"]["pipeline_stages"],
                         ["paper-ingest", "generate-algorithm"])
        added = {
            "10.3390/electronics15245954", "10.3390/en19163745", "10.3390/en19235672",
            "10.3390/en19235925", "10.3390/en19245979", "10.3390/machines14091041",
        }
        for doi in added:
            self.assertEqual(rows[doi]["availability"], "documented_checkout_entrypoint")
            self.assertIsNotNone(rows[doi]["entrypoint"])
        self.assertEqual(rows["10.1177/0278364907073776"]["input_policy"], "bundled")
        self.assertEqual(rows["10.3390/eng7080397"]["input_policy"], "operator_local")
        self.assertEqual(rows["10.1016/j.ohx.2026.e00767"]["input_policy"], "operator_local")
        self.assertEqual(rows["10.3390/machines11080784"]["input_policy"], "operator_local")
        self.assertEqual(rows["10.1016/j.dib.2025.111286"]["input_policy"], "operator_local")
        xiang = rows["10.3390/electronics15122722"]
        self.assertEqual(xiang["cohort_ref"]["group"], "fixed24")
        self.assertEqual(xiang["input_policy"], "operator_local")
        self.assertEqual(rows["10.3390/s26031072"]["cohort_ref"]["group"], "fixed24")
        self.assertEqual(rows["10.4230/oasics.dx.2024.18"]["input_policy"], "operator_local")
        self.assertEqual(rows["10.1109/iros.2017.8206141"]["cohort_ref"]["id"], "6.2")
        self.assertEqual(rows["10.1109/iros.2008.4651049"]["cohort_ref"]["id"], "6.4")
        self.assertEqual(rows["10.1109/robot.1994.351077"]["cohort_ref"]["id"], "8.7")
        self.assertEqual(rows["10.1109/tie.2010.2054055"]["cohort_ref"]["id"], "3.2")
        self.assertEqual(rows["10.1109/tie.2026.3755345"]["input_policy"], "operator_local")
        self.assertEqual(rows["10.1109/tie.2006.870875"]["cohort_ref"]["id"], "3.3")
        self.assertEqual(rows["10.1631/fitee.1601390"]["cohort_ref"]["group"], "fixed24")
        self.assertEqual(rows["10.1109/tie.2008.2011621"]["cohort_ref"]["id"], "2.4")
        self.assertEqual(rows["10.3390/electronics13040699"]["cohort_ref"]["group"], "fixed24")
        self.assertEqual(rows["10.1109/tro.2016.2640183"]["cohort_ref"]["id"], "8.2")
        self.assertEqual(rows["10.1109/9.376053"]["cohort_ref"]["id"], "6.1")
        self.assertEqual(rows["10.3390/en18236113"]["cohort_ref"]["group"], "fixed24")
        self.assertEqual(rows["10.1177/027836499701600207"]["cohort_ref"]["id"], "7.4")
        self.assertEqual(rows["10.3390/en17122974"]["cohort_ref"]["group"], "fixed24")
        self.assertEqual(rows["10.15938/j.emc.2024.09.014"]["cohort_ref"]["group"], "fixed24")
        self.assertEqual(rows["10.3390/en18081914"]["cohort_ref"]["group"], "fixed24")
        self.assertEqual(rows["10.1109/28.370269"]["cohort_ref"]["id"], "5.5")
        self.assertEqual(rows["10.1109/tpel.2003.810852"]["cohort_ref"]["id"], "4.2")
        self.assertEqual(rows["10.3390/en17010147"]["cohort_ref"]["group"], "fixed24")
        self.assertEqual(rows["10.3390/machines13110995"]["cohort_ref"]["group"], "fixed24")
        self.assertEqual(rows["10.3390/en18164306"]["cohort_ref"]["group"], "fixed24")
        self.assertEqual(rows["10.3390/wevj14030064"]["cohort_ref"]["group"], "fixed24")
        self.assertEqual(rows["10.3390/machines14080896"]["input_policy"], "operator_local")
        self.assertEqual(rows["10.1109/jestpe.2023.3292526"]["input_policy"], "bundled")
        self.assertEqual(rows["10.1109/tie.2026.3688838"]["input_policy"], "operator_local")
        self.assertEqual(rows["10.1109/tec.2015.2473673"]["cohort_ref"]["id"], "9.1")
        self.assertEqual(rows["10.3390/machines14121511"]["input_policy"], "bundled")
        self.assertEqual(rows["10.1109/icra55743.2025.11128710"]["input_policy"], "operator_local")
        self.assertEqual(rows["10.3390/en13061458"]["input_policy"], "operator_local")
        self.assertEqual(rows["10.3390/fractalfract10070491"]["input_policy"], "operator_local")
        self.assertEqual(rows["10.3390/en19153621"]["input_policy"], "operator_local")
        self.assertTrue(all(
            r["entrypoint"] is None for r in rows.values() if r["input_policy"] == "blocked"
        ))
        self.assertEqual(self.queue, unchanged)
        self.assertEqual(report["queue_sha256"], document_hash(unchanged))
        self.assertEqual(rows[LC]["queue_match"], "matched")
        self.assertEqual(rows[LC]["queue_metadata"]["evidence_level"], "metadata_only")
        self.assertEqual(rows[LEGGATE]["queue_match"], "not_in_queue")
        self.assertEqual(rows[LEGGATE]["cohort_ref"]["id"], "1.3")
        self.assertEqual(rows[OPENMCT]["queue_match"], "matched")
        self.assertEqual(rows[OPENMCT]["availability"], "blocked_no_entrypoint")
        self.assertIsNone(rows[OPENMCT]["entrypoint"])
        self.assertEqual(rows[OPENMCT]["expected_artifacts"], [])
        self.assertEqual(catalog(doi="https://doi.org/10.1109/41.564157")["entries"][0]["doi"],
                         LEGGATE)
        self.assertEqual(indexed(catalog())[LEGGATE]["queue_match"], "not_requested")
        for row in rows.values():
            self.assertEqual(row["scientific_acceptance"], "not_evaluated")
            self.assertEqual(row["receipt_state"], "not_loaded_or_verified")
            self.assertEqual(set(row["gates"].values()), {"not_evaluated_by_catalog"})

    def test_catalog_is_not_a_physical_module_dependency(self):
        # The exact catalog-only path exception is valid only while the data
        # remains a read-only CLI/view input. A new direct physical consumer
        # must reopen the dependency review and remove the exception.
        allowed = {"src/oeal/entrypoint.py", "src/oeal/paper_experiments.py"}
        references = set()
        for directory in ("src", "benchmarks", "experiments"):
            for path in (ROOT / directory).rglob("*.py"):
                source = path.read_text(encoding="utf-8")
                if "paper_experiments" in source or "paper-experiments.json" in source:
                    references.add(path.relative_to(ROOT).as_posix())
        self.assertEqual(references, allowed)
        exception = "      - '!src/oeal/data/paper-experiments.json'"
        workflows = ROOT / ".github/workflows"
        physical = {
            "coupling-evidence.yml", "cyclic-mismatch.yml", "energy-evidence.yml",
            "fmi-host.yml", "fmi-servo.yml", "joint-robustness.yml", "p6-evidence.yml",
            "refined-models.yml", "thermal-endurance.yml", "unified-design.yml",
        }
        for workflow in workflows.glob("*.yml"):
            lines = workflow.read_text().splitlines()
            locations = [i for i, line in enumerate(lines) if line == exception]
            if workflow.name in physical:
                self.assertEqual(len(locations), 2)
                self.assertTrue(all(lines[i - 1] == "      - 'src/**'" for i in locations))
            else:
                self.assertFalse(locations, workflow.name)

    def test_manifest_code_paths_and_cohort_pointers(self):
        from benchmarks.paper_inventory import _fixed, classic_inventory

        classic = {r["id"]: r for r in classic_inventory()[0]}
        fixed = _fixed()
        for row in load_manifest()["entries"]:
            self.assertTrue((ROOT / row["documentation"]).is_file())
            command = row["entrypoint"]
            if command:
                data = (ROOT / command["path"]).read_bytes()
                self.assertEqual(hashlib.sha256(data).hexdigest(), command["sha256"])
                self.assertEqual(command["argv"][:3], ["python", "-m", command["module"]])
            ref = row["cohort_ref"]
            if ref:
                index = classic if ref["group"] == "classic" else fixed
                self.assertIn(ref["id"], index)
        self.assertEqual(classic["1.3"]["source_status"], "exact_source_pending")
        self.assertEqual(indexed(catalog())[LEGGATE]["source_status"],
                         "indexed_exact_text_transcription")

    def test_duplicate_and_mutations_fail_closed(self):
        doc = load_manifest()
        duplicate = copy.deepcopy(doc)
        # Isolate duplicate identity rejection from the V1 row-count boundary.
        # Appending to a full 128-row catalog would test capacity instead.
        duplicate["entries"] = [copy.deepcopy(doc["entries"][0]) for _ in range(2)]
        with self.assertRaisesRegex(ValueError, "duplicate DOI"):
            validate_manifest(duplicate)
        overflow = copy.deepcopy(doc)
        overflow["schema"] = "oeal.paper-experiment-manifest/1"
        overflow["entries"] = [copy.deepcopy(doc["entries"][0]) for _ in range(129)]
        with self.assertRaisesRegex(ValueError, "invalid manifest row count"):
            validate_manifest(overflow)
        for mutation in ("command", "gate", "blocked", "private"):
            bad = copy.deepcopy(doc)
            rows = indexed(bad)
            if mutation == "command":
                rows[LC]["entrypoint"]["argv"][2] = "os"
            elif mutation == "gate":
                rows[LC]["hardware_gate"] = "accepted"
            elif mutation == "blocked":
                rows[OPENMCT]["entrypoint"] = rows[LC]["entrypoint"]
            else:
                rows["10.1108/compel-11-2024-0462"]["entrypoint"]["argv"] = [
                    "python", "-m", "benchmarks.creator_pmsm_private", "--out", "{output_dir}",
                ]
            with self.assertRaises(ValueError, msg=mutation):
                validate_manifest(bad)
        malicious = copy.deepcopy(doc)
        indexed(malicious)[LC]["entrypoint"]["argv"].append("$(touch /tmp/unsafe)")
        with self.assertRaises(ValueError):
            validate_manifest(malicious)
        bad_queue = copy.deepcopy(self.queue)
        bad_queue["candidates"][0]["evidence_level"] = "hardware_validated"
        with self.assertRaises(ValueError):
            catalog(queue=bad_queue)
        with self.assertRaises(ValueError):
            catalog(doi="10.1234/unknown")

    def test_cli_repeatability_and_no_outputs_or_runtime_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "queue.json"
            path.write_text(json.dumps(self.queue), encoding="utf-8")
            env = dict(os.environ, PYTHONPATH=str(ROOT / "src"),
                       PYTHONDONTWRITEBYTECODE="1")
            cmd = [sys.executable, "-B", "-m", "oeal", "paper-experiments",
                   "--queue", str(path)]
            first = subprocess.check_output(cmd, cwd=tmp, env=env)
            second = subprocess.check_output(cmd, cwd=tmp, env=env)
            self.assertEqual(first, second)
            self.assertEqual(json.loads(first), catalog(queue=self.queue))
            self.assertEqual(list(Path(tmp).iterdir()), [path])
            invalid = subprocess.run(cmd + ["--doi", "bad"], cwd=tmp, env=env,
                                     capture_output=True, check=False)
            self.assertEqual(invalid.returncode, 2)
            self.assertEqual(invalid.stdout, b"")

    def test_router_preserves_existing_cli_dispatch(self):
        from unittest.mock import patch

        from oeal.entrypoint import main

        argv = ["paper-discover", "--offline", "input.json", "--output", "queue.json"]
        with patch("oeal.entrypoint.existing_main", return_value=17) as old:
            self.assertEqual(main(argv), 17)
            old.assert_called_once_with(argv)


if __name__ == "__main__":
    unittest.main()
