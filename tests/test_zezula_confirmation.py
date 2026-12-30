import copy
import tempfile
import unittest
from pathlib import Path

from benchmarks.confirm_zezula_fault import generated, publish
from oeal.paper_pipeline import generate_algorithm
from oeal.zezula_confirmation import MODELS, confirm


class ZezulaConfirmationTest(unittest.TestCase):
    def test_all_archived_models(self):
        for rsc, digest in MODELS.items():
            with self.subTest(rsc=rsc):
                model, source = generated(rsc)
                report, witnesses, _, rows = confirm(model, source)
                self.assertEqual(report["archived_description_sha256"], digest)
                self.assertEqual(len(witnesses), 32)
                self.assertEqual(len(rows), 160)
                self.assertLess(report["checks"]["sequential_max_error_A"], 1e-11)
                self.assertGreater(report["checks"]["sequential_wrong_epoch_max_A"], 0.08)
                self.assertEqual(report["scientific_acceptance"], "not_evaluated")
                self.assertFalse(report["scope"]["source_hardware_verified"])

    def test_compilation_identity_and_changed_nonlinearity(self):
        model, source = generated(0.0200)
        broken = copy.deepcopy(model)
        broken["description"]["equations"][0]["expr"] = "idh+g*c*f+g*s*f"
        with self.assertRaises(ValueError):
            confirm(broken, source)
        for expression in ("idh+g*c*n", "idh-g*c*f", "idh+g*s*f", "idh+g*c*f+g*s*f"):
            spec = copy.deepcopy(model["specification"])
            next(e for e in spec["equations"] if e["name"] == "d")["expr"] = expression
            with self.assertRaises(ValueError):
                confirm(generate_algorithm(spec, source), source)

    def test_clock_parameter_and_source_mutations(self):
        model, source = generated(0.0200)
        for key, value in (
            ("period_s", 0.0002),
            ("parameters", copy.deepcopy(model["specification"]["parameters"])),
        ):
            spec = copy.deepcopy(model["specification"])
            spec[key] = value
            if key == "parameters":
                spec[key]["g"]["value"] *= 2
            with self.assertRaises(ValueError):
                confirm(generate_algorithm(spec, source), source)
        changed = copy.deepcopy(source)
        changed["citation"] = "10.0000/wrong"
        with self.assertRaises(ValueError):
            confirm(model, changed)
        with self.assertRaises(ValueError):
            generated(0.03)

    def test_wrong_pdf_never_creates_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            pdf = Path(tmp) / "paper.pdf"
            pdf.write_bytes(b"%PDF-wrong")
            output = Path(tmp) / "out"
            with self.assertRaises(ValueError):
                publish(0.02, pdf, output)
            self.assertFalse(output.exists())
