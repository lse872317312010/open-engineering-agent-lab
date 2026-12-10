import json
import math
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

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

    def test_actual_integration_budget_rejected_before_running_plant(self):
        # Both requests pass the old duration / maximum-step lower bound, but
        # require 2.4 million RK4 steps after tick/event boundary rounding.
        for maximum_step, delay in ((50e-6, 25e-6), (30e-6, 0)):
            with self.subTest(maximum_step=maximum_step, delay=delay):
                with patch(
                    'oeal.foc._advance_stationary',
                    side_effect=AssertionError('plant ran before budget rejection'),
                ) as advance:
                    with self.assertRaisesRegex(ValueError, 'simulation budget exceeded'):
                        settings = replace(
                            self.settings, duration_s=60, integration_step_s=maximum_step,
                        )
                        simulate_foc(self.motor, settings, actuation_delay_s=delay)
                    advance.assert_not_called()

    def test_exact_budget_and_accepted_tick_rounding_are_not_rejected(self):
        # Ten ticks, two fractional holds per tick. Keep the test small while
        # exercising the inclusive limit and an already accepted timing epsilon.
        settings = replace(
            self.settings, duration_s=10 * self.settings.control_period_s + 1e-15,
            integration_step_s=self.settings.control_period_s,
        )
        expected = simulate_foc(self.motor, settings, actuation_delay_s=25e-6).samples
        with patch('oeal.foc._MAX_INTEGRATION_STEPS', 20):
            actual = simulate_foc(self.motor, settings, actuation_delay_s=25e-6).samples
            np.testing.assert_array_equal(actual, expected)
            for delay in (0, settings.control_period_s):
                endpoint_settings = replace(
                    settings, duration_s=20 * settings.control_period_s + 1e-15,
                )
                trace = simulate_foc(self.motor, endpoint_settings, actuation_delay_s=delay)
                self.assertEqual(len(trace.samples), 21)
            with self.assertRaisesRegex(ValueError, 'simulation budget exceeded'):
                simulate_foc(
                    self.motor, replace(settings, duration_s=11 * settings.control_period_s),
                    actuation_delay_s=25e-6,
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
