"""Common support is not a waveform or a substitute for rejected pulse data."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import leggate_common_support as m


class CommonSupportTests(unittest.TestCase):
    def test_independent_integral_and_phase(self):
        for h in m.ORDERS:
            a, b = 0.0123, 0.012345
            self.assertLess(abs(m.pulse_integral(a, b, h) - m.reference_integral(a, b, h)), 1e-14)
        with self.assertRaises(ValueError):
            m.pulse_integral(0.01, 0.02, 0)
        with self.assertRaises(ValueError):
            m.pulse_integral(0.02, 0.01, 1)
        self.assertAlmostEqual(abs(sum(m.WEIGHTS)), 0.0)

    def test_missing_and_rejected(self):
        fake = {(0, j): {"status": "admitted"} for j in range(3)}
        self.assertEqual(m.admitted_carriers(fake, 1), {0})
        fake[0, 2]["status"] = "polarity_crossing_in_blanking"
        self.assertEqual(m.admitted_carriers(fake, 1), set())
        with self.assertRaises(ValueError):
            m.projection(fake, {0})
        with self.assertRaises(ValueError):
            m.admitted_carriers(fake, 2)
        n = m.measures(fake, set(), 1)
        self.assertIsNone(n["projections"])
        self.assertIsNone(n["fundamental_amplitude_ratio_on_mask"])
        self.assertEqual(n["full_period_omitted_error_bound_normalized"], 2.0)

    def test_actual_complete_and_empty(self):
        m.gate()
        c = m.case(4000, 0.2, 0.17)
        self.assertEqual(c["common_carriers"], 400)
        rows = {r["method"]: r for r in c["branches"]}
        ideal = rows["PBDTC_TCR/oracle"]["common"]
        stale = rows["PBDTC_TCR/reload"]["common"]
        self.assertEqual(ideal["full_period_omitted_error_bound_normalized"], 0.0)
        self.assertLess(
            max(p["residual_magnitude_normalized"] for p in ideal["projections"]), 1e-12
        )
        self.assertGreater(stale["projections"][0]["residual_magnitude_normalized"], 5e-5)
        self.assertGreater(
            rows["none/reload"]["common"]["projections"][0]["residual_magnitude_normalized"], 0.01
        )
        c = m.case(10000, 0.57, 0.17)
        self.assertEqual(c["common_carriers"], 0)
        rows = {r["method"]: r for r in c["branches"]}
        self.assertEqual(rows["PBDTC_TCR/reload"]["prior_pulse_mask_admitted"], 1282)
        self.assertEqual(rows["PBDTC_TCR/reload"]["own_full_carrier"]["carriers"], 0)
        self.assertTrue(all(r["common"]["projections"] is None for r in rows.values()))
        self.assertTrue(all(r["own_minus_common_fundamental_ratio"] is None for r in rows.values()))

    def test_atomic_output(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            p = root / "result.json"
            with patch.object(m, "report", return_value={"ok": True}):
                m.publish(p)
                m.publish(p, True)
                self.assertEqual(p.read_bytes(), b'{\n  "ok": true\n}\n')
                with self.assertRaises(FileExistsError):
                    m.publish(p)
                p.write_bytes(b"wrong")
                with self.assertRaises(ValueError):
                    m.publish(p, True)
                link = root / "alias.json"
                link.symlink_to(p)
                with self.assertRaises(ValueError):
                    m.publish(link, True)
                with patch.object(m.os, "link", side_effect=OSError("failure")):
                    with self.assertRaises(OSError):
                        m.publish(root / "failure.json")
                self.assertFalse((root / "failure.json").exists())
                self.assertFalse(
                    any(x.name.startswith(".leggate-common-stage-") for x in root.iterdir())
                )
