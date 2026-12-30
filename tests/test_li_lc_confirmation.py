"""Source-pinned LC predictive ZOH controller confirmation and host-epoch boundary."""

import copy
import hashlib
import json
import os
import unittest
from pathlib import Path

import numpy as np

from benchmarks import li_lc_adrc as bench
from oeal import li_lc_confirmation as c
from oeal.paper_confirmation import confirm_generated
from oeal.paper_pipeline import generate_algorithm
from oeal.paper_source import ingest_source


class ProfileTests(unittest.TestCase):
    def test_independent_source_derived_matrices_and_unregistered_dispatch(self):
        mat, checks = c._derive()
        self.assertEqual([a.shape for a in mat], [(4, 4), (4,), (4,), (3, 3), (3,), (4,)])
        self.assertTrue(all(np.isfinite(a).all() for a in mat))
        self.assertLess(checks["observer_polynomial_max_coefficient_error"], 1e-10)
        self.assertLess(checks["independent_zoh_last_term_max"], 1e-30)
        with self.assertRaises(ValueError):
            confirm_generated({}, bench.source(), c.PROFILE)


@unittest.skipUnless(
    os.getenv("OEAL_LC_CONFIRMATION_ARCHIVE"), "actual generated LC archive required"
)
class ActualTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(os.environ["OEAL_LC_CONFIRMATION_ARCHIVE"])
        self.source = bench.source()
        self.raw = (self.root / "table_zp/model.json").read_bytes()
        self.model = json.loads(self.raw)

    def test_actual_exact_pdf_generated_model_tuple_and_repeat(self):
        pdf = Path(os.environ["OEAL_LC_CONFIRMATION_PDF"])
        data = pdf.read_bytes()
        self.assertEqual(len(data), 7597228)
        self.assertTrue(data.startswith(b"%PDF-"))
        self.assertEqual(hashlib.sha256(data).hexdigest(), c.REVIEWED_PDF)
        self.assertEqual(
            hashlib.sha256(self.raw).hexdigest(),
            "726d5bf3f2f14d59bc3570746915edf07cae507740547ac1b62908fba68f0218",
        )
        a, w, columns, rows = c.confirm(self.model, self.source)
        self.assertEqual(
            a["model_sha256"], "5168cf60eced987bc9442b1a6cdc7b692d2de7b20447aabbdf62eea3a8328ea9"
        )
        self.assertEqual(a["schema"], "oeal.algorithm-confirmation/1")
        self.assertEqual(a["model_confirmation"], "confirmed_scoped_recurrence")
        self.assertEqual((len(w), len(rows)), (53, 120))
        self.assertEqual(len(columns), len(rows[0]))
        self.assertEqual(a["checks"]["covered_equations"], 18)
        self.assertLess(a["checks"]["independent_matrix_max_abs_error"], 1e-11)
        self.assertLess(a["checks"]["sequential_max_error_by_unit"]["V"], 1e-9)
        self.assertTrue(a["scope"]["printed_eq4_resistance_product_omission_retained"])
        self.assertFalse(a["source_pdf_reverified_by_this_profile"])
        self.assertEqual(a["scientific_acceptance"], "not_evaluated")
        self.assertEqual(a["closed_loop_admission"], "blocked_experimental_binding_only")
        self.assertEqual((a, w, columns, rows), c.confirm(self.model, self.source))

    def test_recompiled_wrong_clock_gain_epoch_units_and_cross_axis(self):
        original = self.model["specification"]
        mutations = (
            (("period_s",), 0.0002),
            (("assumptions",), ["author hardware verified"]),
            (("parameters", "L0", "value"), 1.0),
            (("parameters", "G0", "unit"), "V/A"),
            (("states", "xd0", "initial"), 1.0),
            (("updates", "xd0"), "nxd1"),
            (("outputs", "ucd"), "ucq"),
            # The old-state predictive command and a cross-axis term that
            # algebraically cancels must not pass the reviewed structure.
            (("equations", 8, "expr"), "K0*(vd0-xd0)+K1*(vd1-xd1)+K2*(vd2-xd2)-K3*xd3"),
            (("equations", 1, "expr"), original["equations"][1]["expr"] + "+G0*upq"),
            (("equations", 1, "expr"), original["equations"][1]["expr"] + "+P00*(xq0-xq0)"),
            (("equations", 1, "anchor"), original["equations"][5]["anchor"]),
        )
        for path, value in mutations:
            with self.subTest(path=path), self.assertRaises(ValueError):
                spec = copy.deepcopy(original)
                dest = spec
                for key in path[:-1]:
                    dest = dest[key]
                dest[path[-1]] = value
                c.confirm(generate_algorithm(spec, self.source), self.source)
        with self.assertRaises(ValueError):
            c.confirm(self.model | {"scientific_acceptance": "passed"}, self.source)
        for kind, citation in (("paper", c.DOI), ("transcription", "wrong citation")):
            other = ingest_source(bench.PAPER_FILE, citation=citation, source_kind=kind)
            with self.assertRaisesRegex(ValueError, "source"):
                c.confirm(generate_algorithm(original, other), other)

    def test_host_timing_and_sensor_cases_same_recurrence_not_accepted(self):
        original = self.model["specification"]
        for case in ("wrong_sensor", "pre_limit", "two_beat", "stale"):
            other = json.loads((self.root / case / "model.json").read_bytes())
            self.assertEqual(other["specification"] | {"id": original["id"]}, original)
            with self.assertRaises(ValueError):
                c.confirm(other, self.source)
        report, *_ = c.confirm(self.model, self.source)
        self.assertFalse(report["scope"]["external_sensor_voltage_epoch_verified"])
        self.assertFalse(report["scope"]["physical_hold_delay_verified"])
        self.assertFalse(report["scope"]["author_firmware_verified"])
