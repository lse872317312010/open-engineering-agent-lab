"""Detect a stale/future dq voltage view even with a fresh trace receipt."""

import csv
import hashlib
import json
import math
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from oeal.foc import FOCTrace, simulate_foc
from oeal.foc_io import run_foc
from oeal.model_view import project_native_foc
from oeal.study_tools import StudyTools
from oeal.transforms import clarke, park

REVISION = "6e5247f0914b468192044b80c56b49ba6027d1d5"
ROOT = Path(__file__).resolve().parents[1]


def reexpress(rows, voltage_row, angle_row, vdc, pole_pairs):
    """Keep physical duties, but report dq in an intentionally wrong frame."""
    alpha, beta, _ = clarke(*rows[voltage_row][7:10])
    old = rows[voltage_row][5:7].copy()
    d, q = park(alpha * vdc, beta * vdc, pole_pairs * rows[angle_row][4])
    rows[voltage_row][5:7] = [d, q]
    return math.hypot(d - old[0], q - old[1])


class NativeVoltageEpochTests(unittest.TestCase):
    def test_projection_rejects_stale_future_and_wrong_endpoint_with_fresh_receipt(self):
        cases = [
            {}, {"delay_samples": 1}, {"actuation_delay_s": 0.},
            {"actuation_delay_s": 17e-6}, {"actuation_delay_s": 50e-6},
        ]
        for case in cases:
            with self.subTest(case=case), TemporaryDirectory() as directory:
                root = Path(directory)
                cfg = dict(
                    model=dict(stator_resistance_ohm=.1, d_inductance_h=.002,
                               q_inductance_h=.002, flux_linkage_wb=.03, pole_pairs=4,
                               inertia_kg_m2=.001),
                    control=dict(duration_s=.03, step_time_s=.00005,
                                 iq_reference_a=4, vdc_v=96, bandwidth_per_s=2000,
                                 tracking_rate_per_s=1000,
                                 delay_samples=case.get("delay_samples", 0)),
                    initial_state=dict(mechanical_speed_rad_s=100., mechanical_angle_rad=.37),
                )
                if "actuation_delay_s" in case:
                    cfg["actuation_delay_s"] = case["actuation_delay_s"]
                config = root / "config.json"
                config.write_text(json.dumps(cfg))
                trace, summary = run_foc(config, root)
                view = project_native_foc(config, trace, summary, source_revision=REVISION)
                self.assertTrue(view["gate"]["passed"])
                original = json.loads(summary.read_text())
                with trace.open() as handle:
                    header, *raw = list(csv.reader(handle))
                rows = [[float(v) for v in row] for row in raw]
                fractional = case.get("actuation_delay_s") == 17e-6
                claimed_angle = len(rows)-1 if fractional else len(rows)-2
                self.assertEqual(view["samples"]["row_meta"][-1]["voltage_angle_epoch"],
                                 claimed_angle)
                wrong_endpoint = len(rows)-2 if fractional else len(rows)-1
                for location, angle in [(8, 7), (8, 9), (len(rows)-1, wrong_endpoint)]:
                    faulty = [row.copy() for row in rows]
                    self.assertGreater(reexpress(faulty, location, angle, 96., 4), 1e-5)
                    # Legacy endpoints have a carry invariant; the angle check
                    # is meaningful independently even when the carry is checked first.
                    with trace.open("w", newline="") as handle:
                        writer = csv.writer(handle)
                        writer.writerow(header)
                        writer.writerows(faulty)
                    evidence = dict(original)
                    evidence["run_metadata"] = dict(original["run_metadata"])
                    evidence["run_metadata"]["trace_sha256"] = hashlib.sha256(
                        trace.read_bytes()).hexdigest()
                    summary.write_text(json.dumps(evidence))
                    with self.assertRaisesRegex(ValueError, "angle epoch|endpoint carry"):
                        project_native_foc(config, trace, summary, source_revision=REVISION)

    def test_study_rejects_stale_future_from_trusted_native_producer(self):
        spec = json.loads((ROOT / "examples/studies/native_foc_v1.json").read_text())
        with TemporaryDirectory() as directory:
            tools = StudyTools(spec, directory)
            candidate = tools.propose_change({"bandwidth_per_s": 1500})
            clean = tools.run_experiment(candidate)
            self.assertTrue(tools.verify_change(candidate, clean)["passed"])
            for shift in (-1, 1):
                def wrong_angle(*args, shift=shift, **kwargs):
                    result = simulate_foc(*args, **kwargs)
                    rows = result.samples.copy()
                    self.assertGreater(reexpress(rows, 300, 300+shift, args[1].vdc_v,
                                                args[0].pole_pairs), 1e-5)
                    return FOCTrace(rows)

                with self.subTest(shift=shift), patch("oeal.studies.simulate_foc",
                                                     side_effect=wrong_angle):
                    with self.assertRaisesRegex(ValueError, "voltage angle epoch mismatch"):
                        tools.run_experiment(candidate)
