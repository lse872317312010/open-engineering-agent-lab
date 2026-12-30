"""Fixed nominal Zhang Eq10 confirmation, independent of dynamic plant admission."""

import copy
import hashlib
import json
import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import frontier_zhang_flywheel as bench
from benchmarks.confirm_zhang_feedback import confirm_file
from oeal import zhang_confirmation as z
from oeal.ir import document_hash
from oeal.paper_confirmation import confirm_generated
from oeal.paper_pipeline import generate_algorithm
from oeal.paper_source import ingest_source


def source():
    return ingest_source(bench.TRANS, citation=z.DOI, source_kind="transcription")


def nominal(src):
    return generate_algorithm(bench.make_spec(src, 12000 * math.tau / 60, 500, bench.L), src)


class ProfileTests(unittest.TestCase):
    def test_actual_nominal_source_model_tuple_and_no_existing_global_dispatch(self):
        src = source()
        doc = nominal(src)
        result, witnesses, columns, rows = z.confirm(doc, src)
        self.assertEqual(result["schema"], "oeal.algorithm-confirmation/1")
        self.assertEqual(result["model_sha256"], document_hash(doc))
        self.assertEqual(result["model_confirmation"], "confirmed_scoped_recurrence")
        self.assertEqual(result["scientific_acceptance"], "not_evaluated")
        self.assertEqual(result["closed_loop_admission"], "blocked_experimental_binding_only")
        self.assertTrue(result["checks"]["exact_affine"])
        self.assertLess(result["checks"]["independent_gain_max_error_v_per_a"], 1e-12)
        self.assertEqual((len(witnesses), len(rows)), (29, 120))
        self.assertEqual(len(columns), len(rows[0]))
        self.assertLess(result["checks"]["sequential_max_error_by_unit"]["V"], 1e-10)
        self.assertFalse(result["scope"]["author_eso_verified"])
        self.assertFalse(result["scope"]["fixture_feedforward_verified"])
        self.assertIn("assumptions only", result["scope"]["physical_hold_and_delay"])
        self.assertFalse(result["source_pdf_reverified_by_this_profile"])
        # This isolated candidate deliberately does not register itself.
        with self.assertRaises(ValueError):
            confirm_generated(doc, src, z.PROFILE)

    def test_recompiled_mutations_rejected(self):
        src = source()
        good = nominal(src)
        mutations = (
            (("period_s",), 0.0004),
            (("id",), "another-eq10"),
            (("assumptions",), ["author ESO verified"]),
            (("parameters", "gr", "value"), 4.84),
            (("states", "old_u_d", "initial"), 1.0),
            (("updates", "old_u_d"), "u_q"),
            (("updates", "old_e_d"), "e_q"),
            (("outputs", "u_d"), "u_q"),
            (("equations", 2, "expr"), "old_u_d + gr*e_d + gi*e_q + hr*old_e_d - hi*old_e_q"),
        )
        for path, value in mutations:
            with self.subTest(path=path), self.assertRaises(ValueError):
                spec = copy.deepcopy(good["specification"])
                field = spec
                for key in path[:-1]:
                    field = field[key]
                field[path[-1]] = value
                z.confirm(generate_algorithm(spec, src), src)
        with self.assertRaises(ValueError):
            z.confirm(good | {"scientific_acceptance": "passed"}, src)

    def test_other_operating_points_and_mislabeled_source_rejected(self):
        src = source()
        for rpm, factor, ratio in ((12000, 1000, 1.0), (6000, 500, 1.0), (12000, 500, 0.8)):
            spec = bench.make_spec(src, rpm * math.tau / 60, factor, bench.L * ratio)
            with self.assertRaisesRegex(ValueError, "gain point"):
                z.confirm(generate_algorithm(spec, src), src)
        other = ingest_source(
            bench.TRANS, citation="alternate citation", source_kind="transcription"
        )
        with self.assertRaisesRegex(ValueError, "source"):
            z.confirm(nominal(other), other)
        paper = ingest_source(bench.TRANS, citation=z.DOI, source_kind="paper")
        with self.assertRaisesRegex(ValueError, "source"):
            z.confirm(nominal(paper), paper)


@unittest.skipUnless(
    os.getenv("OEAL_ZHANG_CONFIRMATION_SOURCE_ROOT"),
    "actual source bundle and generated archive required",
)
class ActualArchiveTests(unittest.TestCase):
    def test_existing_exact_pdf_archive_and_identical_controller_negative(self):
        src, _ = bench.load_source(Path(os.environ["OEAL_ZHANG_CONFIRMATION_SOURCE_ROOT"]))
        root = Path(os.environ["OEAL_ZHANG_CONFIRMATION_ARCHIVE"])
        path = root / "12000-500-1.0-oracle.generated.json"
        raw = path.read_bytes()
        self.assertEqual(
            hashlib.sha256(raw).hexdigest(),
            "855e6bf76e08711a3a8cfd37b18f47c975a9bc76990e2ce87b7135965c4ab36a",
        )
        doc = json.loads(raw)
        self.assertEqual(doc, nominal(src))
        report, witnesses, columns, rows = z.confirm(doc, src)
        self.assertEqual((report["checks"]["arbitrary_states"], len(rows)), (29, 120))
        self.assertEqual(
            report["model_sha256"],
            "283dcaa21e55000fa631ac6cbe745aa4a155bd7ea4dc818d5effae0c5de3e209",
        )
        # No-delay runtime witness uses identical feedback/controller artifact;
        # the scoped confirmation must never imply its physical timing is valid.
        no_delay = (root / "12000-500-1.0-no_delay.generated.json").read_bytes()
        self.assertEqual(no_delay, raw)
        self.assertIn("not confirmed", report["scope"]["physical_hold_and_delay"])
        self.assertIn("blocked", report["closed_loop_admission"])
        self.assertEqual((report, witnesses, columns, rows), z.confirm(doc, src))


    def test_explicit_wrapper_immutable_and_source_bound(self):
        root = Path(os.environ["OEAL_ZHANG_CONFIRMATION_SOURCE_ROOT"])
        archive = Path(os.environ["OEAL_ZHANG_CONFIRMATION_ARCHIVE"])
        model = archive / "12000-500-1.0-oracle.generated.json"
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "confirmation"
            report_path = confirm_file(model, root, out)
            raw = report_path.read_bytes()
            report = json.loads(raw)
            self.assertTrue(report["pdf_identity_checked_by_wrapper"])
            self.assertFalse(report["source_pdf_reverified_by_this_profile"])
            self.assertEqual(report["closed_loop_admission"], "blocked_experimental_binding_only")
            self.assertEqual(report["scientific_acceptance"], "not_evaluated")
            self.assertEqual(
                report["trace_sha256"], hashlib.sha256((out / "trace.csv").read_bytes()).hexdigest()
            )
            with self.assertRaises(FileExistsError):
                confirm_file(model, root, out)
            self.assertEqual(report_path.read_bytes(), raw)
            bad = Path(temp) / "bad"
            with self.assertRaises(ValueError):
                confirm_file(model, bad, bad)
            self.assertFalse(bad.exists())
            wrong = archive / "12000-1000-1.0-oracle.generated.json"
            with self.assertRaises(ValueError):
                confirm_file(wrong, root, bad)
            self.assertFalse(bad.exists())
