import json
import math
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from oeal.cli import main
from oeal.foc import FOCConfig, simulate_foc
from oeal.models import MotorParameters


class ActuationDelayTests(TestCase):
    def setUp(self):
        self.motor = MotorParameters(0.3, 0.0008, 0.0008, 0.03, 7, 0.002, 1e-5)
        self.settings = FOCConfig(duration_s=0.001, step_time_s=0)

    def test_delay_endpoints_match_legacy(self):
        for legacy in (0, 1):
            old = simulate_foc(self.motor, replace(self.settings, delay_samples=legacy))
            new = simulate_foc(
                self.motor, self.settings,
                actuation_delay_s=legacy * self.settings.control_period_s,
            )
            np.testing.assert_array_equal(new.samples, old.samples)

    def test_fractional_hold_matches_exact_d_axis_rl_solution(self):
        # iq=0 and omega=0 makes d a scalar RL plant without changing the motor model.
        period, delay = 50e-6, 17e-6
        settings = replace(
            self.settings, duration_s=period, id_reference_a=1, iq_reference_a=0,
        )
        trace = simulate_foc(self.motor, settings, actuation_delay_s=delay).samples
        resistance, inductance = 0.3, 0.0008
        voltage = settings.bandwidth_per_s * (inductance + resistance * period)
        expected = -voltage / resistance * math.expm1(
            -resistance / inductance * (period - delay)
        )
        self.assertEqual(trace[0, 5], 0)
        self.assertAlmostEqual(trace[-1, 5], voltage, delta=1e-12)
        self.assertAlmostEqual(trace[-1, 1], expected, delta=1e-10)
        self.assertEqual(trace[-1, 2], 0)

    def test_invalid_delay_and_competing_delay_settings(self):
        for value in (True, -1e-6, 51e-6, math.nan, math.inf):
            with self.subTest(value=value), self.assertRaises(ValueError):
                simulate_foc(self.motor, self.settings, actuation_delay_s=value)
        with self.assertRaisesRegex(ValueError, 'cannot be combined'):
            simulate_foc(
                self.motor, replace(self.settings, delay_samples=1), actuation_delay_s=17e-6,
            )

    def test_signed_cli_step_reports_mirrored_metrics(self):
        config = json.loads(Path('examples/foc_step.json').read_text())
        config['actuation_delay_s'] = 17e-6
        config['control']['bandwidth_per_s'] = 2 * math.pi * 2000
        reports = []
        with TemporaryDirectory() as temp:
            for sign in (1, -1):
                root = Path(temp) / str(sign)
                root.mkdir()
                config['control']['iq_reference_a'] = sign
                source = root / 'input.json'
                source.write_text(json.dumps(config))
                self.assertEqual(main(['simulate-foc', str(source), '--output', str(root)]), 0)
                reports.append(json.loads((root / 'summary.json').read_text()))
        self.assertEqual(reports[0]['run_metadata']['actuation_delay_s'], 17e-6)
        pos, neg = (r['metrics'] for r in reports)
        self.assertEqual(pos.keys(), neg.keys())
        self.assertGreater(pos['overshoot_a'], 1e-4)
        self.assertIsNotNone(neg['settling_time_s'])
        for key in pos:
            self.assertAlmostEqual(pos[key], neg[key], delta=1e-11)
