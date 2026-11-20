"""Keep missing inverse coverage and guarded current-indexed probes distinct."""

import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

import numpy as np

sys.path.insert(0, str(Path(__file__).parents[1] / "benchmarks"))
from guarded_magnetic_map import GuardedMagneticMap  # noqa: E402
from p8_magnetic_characteristics import (  # noqa: E402
    audit_current_indexed_mtpv,
    compute_loci,
)


class MagneticCharacteristicsTest(unittest.TestCase):
    def test_missing_inverse_coverage_still_runs_current_indexed_probe(self):
        def unexpected_inverse(dq):
            self.fail(f"inverse map received unsupported flux {dq}")

        def flux_domain(dq):
            return np.zeros(np.shape(dq), dtype=bool)

        forward = GuardedMagneticMap(lambda x: x + 1, lambda x: np.abs(x) <= 1 + 1e-12)
        inverse = GuardedMagneticMap(unexpected_inverse, flux_domain)
        loci = SimpleNamespace(
            par=SimpleNamespace(psi_f=1.0),
            compute_mtpa_locus=lambda radius, num: SimpleNamespace(
                i_s_dq=np.array([0j, 1j]), psi_s_dq=np.array([1 + 0j, 1 + 1j]),
                tau_M=np.array([0.0, 3.0]),
            ),
            compute_mtpv_current=lambda amplitude: 1j * amplitude,
            compute_mtpv_flux_angle=unexpected_inverse,
        )
        cfg = {"mtpa_samples": 2, "mtpa_check_angle_samples": 5, "mtpv_samples": 2}
        _, _, report = compute_loci(
            loci, forward, inverse, np.array([1 + 0j]), flux_domain, 1, 2, cfg,
        )
        self.assertEqual(report["mtpv_probes"], [])
        self.assertEqual(report["mtpv_initial_brackets"]["magnitude_count"], 0)
        current_probe = report["mtpv_current_indexed_probes"][-1]
        self.assertEqual(current_probe["status"], "computed")
        self.assertFalse(current_probe["flux_in_inverse_domain"])
        self.assertEqual(current_probe["torque_nm"], 3)
        self.assertEqual(inverse.evaluations, 0)

    def test_guarded_solver_reports_no_root_and_outside_current_separately(self):
        forward = GuardedMagneticMap(lambda x: x, lambda x: np.abs(x) <= 0.75)
        loci = SimpleNamespace(par=SimpleNamespace(psi_f=1.0),
                               compute_mtpv_current=lambda x: np.nan if x < 0.75 else 1j * x)
        results = audit_current_indexed_mtpv(loci, forward, forward.domain,
                                             np.array([0.5, 1.0]), 2)
        self.assertEqual([row["status"] for row in results],
                         ["no_bracketed_root", "domain_rejection"])
        self.assertEqual([row["both_bracket_endpoints_supported"] for row in results],
                         [True, False])
        self.assertEqual(forward.evaluations, 0)
