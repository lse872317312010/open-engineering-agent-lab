import importlib.util
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from benchmarks import ju_fuzzy_pid_scope as m

# Independent labels in reading order from source Table 1.
ROWS = (
    "PB,NB,PS PB,NB,NS PM,NM,NB PM,NM,NB PS,NS,NB Z,Z,NM Z,Z,PS",
    "PB,NB,PS PB,NB,NS PM,NM,NB PS,NS,NM PS,NS,NM Z,Z,NS NS,Z,Z",
    "PM,NB,Z PM,NM,NS PM,NS,NM PS,NS,NM Z,Z,NS NS,PS,NS NS,PS,Z",
    "PM,NM,Z PM,NM,NS PS,NS,NS Z,Z,NS NS,PS,NS NM,PM,NS NM,PM,Z",
    "PS,NM,Z PS,NS,Z Z,Z,Z NS,PS,Z NS,PS,Z NM,PM,Z NM,PB,Z",
    "PS,Z,PB Z,Z,NS NS,PS,PS NM,PS,PS NM,PM,PS NM,PB,PS NB,PB,PB",
    "Z,Z,PB Z,Z,PM NM,PS,PM NM,PM,PM NM,PM,PS NB,PB,PS NB,PB,PB",
)


class JuFuzzyTests(unittest.TestCase):
    def test_centers_and_overlap(self):
        symbols = dict(zip("NB NM NS Z PS PM PB".split(), range(-3, 4), strict=True))
        source = np.array(
            [[[symbols[x] for x in triple.split(",")] for triple in row.split()] for row in ROWS]
        )
        np.testing.assert_array_equal(source, m.RULES)
        result = m.rules_audit(m.compiler())
        self.assertEqual(result["center_cases"], 49)
        self.assertEqual(result["center_error"], 0)
        self.assertEqual(result["overlap_cases"], 169)
        self.assertLess(result["independent_error"], 1e-12)
        self.assertGreater(result["grouped_max_difference"], 0.4)
        self.assertGreater(result["transposed_difference"], 4)
        self.assertGreater(result["sigma_difference"], 0.4)
        with self.assertRaises(ValueError):
            m.membership(3.01, 0.425)

    def test_native(self):
        comp = m.compiler()
        jl = 1.6072793081482615e-5
        cases = [m.conditional(comp, mode, jl, 8) for mode in ("fixed", "fuzzy", "reversed")]
        fine = m.conditional(comp, "fuzzy", jl, 16)
        self.assertTrue(cases[0]["right_censored"])
        self.assertTrue(cases[1]["right_censored"])
        self.assertGreater(cases[1]["peak_rad_s"], cases[0]["peak_rad_s"] + 1)
        self.assertEqual(cases[2]["stop"], "nonfinite_or_speed_domain")
        self.assertEqual(cases[2]["ticks"], 244)
        self.assertLess(fine["parity_speed_rad_s"], cases[1]["parity_speed_rad_s"] / 10)
        self.assertLess(fine["parity_angle_rad"], 1e-8)

    def test_guards(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            wrong = root / "wrong.pdf"
            wrong.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                m.gate(wrong)
            source_dir = root / "source"
            source_dir.mkdir()
            source = source_dir / "source.pdf"
            source.write_bytes(b"mock")
            f = root / "result.json"
            with patch.object(m, "report", return_value={"test": 1}):
                m.publish(source, f)
                self.assertEqual(f.read_bytes(), b'{\n  "test": 1\n}\n')
                m.publish(source, f, verify_only=True)
                with self.assertRaises(FileExistsError):
                    m.publish(source, f)
                with self.assertRaises(ValueError):
                    m.publish(source, source_dir / "new.json")
                with self.assertRaises(ValueError):
                    m.publish(source, root / "source" / ".." / "new.json")
                link = root / "link"
                link.symlink_to(root, target_is_directory=True)
                with self.assertRaises(OSError):
                    m.publish(source, link / "new.json")
                linked = root / "linked.json"
                linked.symlink_to(f)
                with self.assertRaises(ValueError):
                    m.publish(source, linked, verify_only=True)
                self.assertFalse((root / "new.json").exists())
                with patch.object(m.os, "link", side_effect=OSError("forced")):
                    with self.assertRaises(OSError):
                        m.publish(source, root / "failed.json")
                self.assertFalse((root / "failed.json").exists())
                self.assertFalse(any(p.name.startswith(".ju-stage-") for p in root.iterdir()))

    @unittest.skipUnless(
        os.getenv("OEAL_JU_PDF")
        and importlib.util.find_spec("PIL")
        and importlib.util.find_spec("fitz"),
        "exact local source and optional raster dependency required",
    )
    def test_actual(self):
        d = m.report(Path(os.environ["OEAL_JU_PDF"]))
        self.assertEqual(len(d["display"]), 7)
        rows = {x["figure"]: x for x in d["display"]}
        self.assertGreater(rows["8b_fixed"]["visible_max_interval_deg_s"][0], 2200)
        self.assertLess(rows["8b_fuzzy"]["visible_max_interval_deg_s"][1], 2100)
        self.assertGreater(rows["9a_fixed"]["visible_max_interval_deg_s"][0], 2390)
        self.assertLess(rows["9a_fixed"]["visible_max_interval_deg_s"][1], 2420)
        self.assertLess(rows["9b_fixed"]["visible_min_interval_deg_s"][1], 1940)
        self.assertGreater(rows["10_fuzzy"]["visible_max_interval_deg_s"][0], 2000)
        self.assertEqual(len(d["embedded_display_sensitivity"]), 7)
        original = {x["figure"]: x for x in d["embedded_display_sensitivity"]}
        self.assertGreater(original["10_fuzzy"]["last_possible_visible_outside_elapsed_s"][0], 8.7)
        self.assertGreater(original["8b_fuzzy"]["last_possible_visible_outside_elapsed_s"][1], 0.53)
        self.assertGreater(original["9a_fixed"]["last_possible_visible_outside_elapsed_s"][1], 0.43)
        self.assertLess(rows["10_fuzzy"]["last_possible_visible_outside_elapsed_s"][1], 0.65)
        hull = {x["figure"]: x for x in d["display_method_hulls"]}
        self.assertGreater(hull["10_fuzzy"]["last_possible_visible_outside_elapsed_s"][1], 8.76)
        self.assertLess(hull["10_fuzzy"]["last_possible_visible_outside_elapsed_s"][0], 0.59)
        self.assertEqual(len(d["conditional_native"]), 8)
        self.assertFalse(d["original_scientific_acceptance"])
        self.assertFalse(d["hardware_acceptance"])

    @unittest.skipUnless(importlib.util.find_spec("scipy"), "optional scipy cross-check")
    def test_reference_exponential(self):
        from scipy.linalg import expm

        a = np.array([[0.0, 1, 0], [10, -5, 500], [0, 0, 0]]) * 0.005
        np.testing.assert_allclose(m.held_transition(a), expm(a), rtol=1e-13, atol=1e-13)
