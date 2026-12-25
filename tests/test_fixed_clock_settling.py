"""B1 uses a closed 5 ms limit. Shifting a trace by whole ticks must not move it."""

import json
import math
from pathlib import Path
from unittest import TestCase

import numpy as np

from oeal.experiments import run_experiment
from oeal.metrics import b1_passes, current_step_metrics

PERIOD = 50e-6
LIMIT = 0.005
EXAMPLE = Path(__file__).resolve().parents[1] / "examples/ir/foc-experiment.json"


def response(start, ticks):
    data = np.zeros((401, 13))
    data[:, 0] = np.arange(401) * PERIOD
    data[start + ticks:, 2] = 5.0
    return data


def measure(data, step):
    return current_step_metrics(data, step, 5.0, 48.0 / math.sqrt(3))


class FixedClockTests(TestCase):
    def test_translation_and_both_sides_of_the_closed_limit(self):
        for ticks in (99, 100, 101):
            with self.subTest(ticks=ticks):
                times, verdicts = set(), set()
                for start in range(101):
                    result = measure(response(start, ticks), start * PERIOD)
                    times.add(result["settling_time_s"])
                    verdicts.add(b1_passes(result))
                self.assertEqual(times, {ticks * PERIOD})
                self.assertEqual(verdicts, {ticks <= 100})

    def test_nominal_step_and_time_grid_can_use_period_or_frequency(self):
        for start in (1, 13, 21, 50, 98):
            for times in (np.arange(401) * PERIOD, np.arange(401) / 20_000):
                data = response(start, 100)
                data[:, 0] = times
                for step in (start * PERIOD, start / 20_000):
                    with self.subTest(start=start, step=step):
                        result = measure(data, step)
                        self.assertEqual(result["settling_time_s"], LIMIT)
                        self.assertTrue(b1_passes(result))

    def test_individually_rounded_clock_is_not_a_uniform_grid(self):
        data = response(1, 100)
        data[13, 0] = 13 / 20_000
        self.assertNotEqual(data[13, 0], 13 * PERIOD)
        result = measure(data, PERIOD)
        self.assertEqual(result["settling_time_s"], data[101, 0] - PERIOD)
        self.assertFalse(b1_passes(result))

    def test_native_step_with_and_without_one_tick_delay(self):
        for delay, gain in ((0, 780), (1, 768)):
            with self.subTest(delay=delay):
                model = json.loads(EXAMPLE.read_bytes())
                settings = model["settings"]
                settings.update(
                    step_time_s=PERIOD, delay_samples=delay,
                    bandwidth_per_s=gain, tracking_rate_per_s=gain,
                )
                result = run_experiment(model)
                rows = result["samples"]
                start = next(i for i, row in enumerate(rows) if row[11] == 5.0)
                last_bad = max(i for i in range(start, len(rows)) if abs(rows[i][2] - 5) > 0.1)
                self.assertEqual(last_bad + 1 - start, 100)
                self.assertGreater(rows[101][0] - PERIOD, LIMIT)
                self.assertEqual(result["metrics"]["settling_time_s"], LIMIT)
                self.assertTrue(b1_passes(result["metrics"]))

    def test_first_reentry_is_not_the_settling_event(self):
        data = response(1, 1)
        data[100, 2] = 4.8
        self.assertEqual(measure(data, PERIOD)["settling_time_s"], LIMIT)
        data[-1, 2] = 4.8
        self.assertIsNone(measure(data, PERIOD)["settling_time_s"])

    def test_zero_elapsed_time_and_settling_at_endpoint(self):
        self.assertEqual(measure(response(1, 0), PERIOD)["settling_time_s"], 0.0)
        data = response(300, 100)
        self.assertEqual(measure(data, data[300, 0])["settling_time_s"], LIMIT)

    def test_no_slack_for_late_or_missing_samples(self):
        late = response(1, 100)
        late[101, 0] = math.nextafter(late[101, 0], math.inf)
        missing = np.delete(response(1, 101), 55, axis=0)
        for data in (late, missing):
            result = measure(data, PERIOD)
            self.assertEqual(result["settling_time_s"], data[101, 0] - PERIOD)
            self.assertGreater(result["settling_time_s"], LIMIT)
            self.assertFalse(b1_passes(result))

    def test_off_grid_reference_or_nonzero_trace_origin(self):
        data = response(2, 100)
        step = 1.25 * PERIOD
        self.assertEqual(measure(data, step)["settling_time_s"], data[102, 0] - step)
        data[:, 0] += 7.5
        step = data[2, 0]
        self.assertEqual(measure(data, step)["settling_time_s"], data[102, 0] - step)

    def test_almost_aligned_step_preserves_timestamp_subtraction(self):
        data = response(1, 100)
        step = math.nextafter(PERIOD, 0.0)
        result = measure(data, step)
        self.assertEqual(result["settling_time_s"], data[101, 0] - step)
        self.assertFalse(b1_passes(result))

    def test_no_tolerance_added_to_the_b1_gate(self):
        result = measure(response(0, 100), 0)
        self.assertTrue(b1_passes(result))
        result["settling_time_s"] = math.nextafter(LIMIT, math.inf)
        self.assertFalse(b1_passes(result))
