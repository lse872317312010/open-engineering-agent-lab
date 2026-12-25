"""Native model view evidence contract and epoch negative controls."""

import copy
import json
import math
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from oeal.foc_io import run_foc
from oeal.model_view import _validate_graph, project_native_foc

REVISION = "1d8fac0277a2f936ccde6f28d7d75c3fb96e97e7"


class NativeViewTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def run_case(self, name, d, delay_samples, explicit=None):
        case = self.root/name
        case.mkdir()
        config = dict(
            model=dict(stator_resistance_ohm=.1, d_inductance_h=.002,
                       q_inductance_h=.002, flux_linkage_wb=.03, pole_pairs=4,
                       inertia_kg_m2=.001),
            control=dict(duration_s=.001, step_time_s=.00005, id_reference_a=d,
                         iq_reference_a=4, vdc_v=10*math.sqrt(3), current_limit_a=10,
                         bandwidth_per_s=1000, tracking_rate_per_s=1000,
                         delay_samples=delay_samples),
        )
        if explicit is not None:
            config["actuation_delay_s"] = explicit
        path = case/"config.json"
        path.write_text(json.dumps(config, sort_keys=True)+"\n")
        trace, summary = run_foc(path, case)
        return project_native_foc(path, trace, summary, source_revision=REVISION), case

    def test_same_applied_voltage_different_command_flag(self):
        q, _ = self.run_case("q", 0, 1)
        dq, _ = self.run_case("dq", 4, 1)
        for view in (q, dq):
            self.assertFalse(view["gate"]["passed"])
            self.assertEqual(view["samples"]["row_meta"][1]["command_epoch"], 1)
            self.assertEqual(view["samples"]["row_meta"][1]["applied_epoch"], 0)
            self.assertEqual(view["samples"]["rows"][1][6], 0)
            self.assertEqual(view["samples"]["row_meta"][-1]["kind"], "endpoint")
            self.assertEqual(view["samples"]["row_meta"][-1]["voltage_kind"], "carried_prior")
            self.assertEqual(view["samples"]["row_meta"][-1]["applied_epoch"], 18)
            self.assertEqual(view["samples"]["rows"][-1][5:], view["samples"]["rows"][-2][5:])
            self.assertNotEqual(view["samples"]["rows"][-1][1:5],
                                view["samples"]["rows"][-2][1:5])
        self.assertEqual(q["samples"]["rows"][1][12], 0)
        self.assertEqual(dq["samples"]["rows"][1][12], 1)
        self.assertAlmostEqual(q["samples"]["rows"][2][6], 8.02)
        self.assertAlmostEqual(dq["samples"]["rows"][2][6], 10/math.sqrt(2))
        signals = {s["id"]: s for s in dq["signals"]}
        self.assertEqual(signals["q_integral"]["status"], "unrecorded")
        self.assertIsNone(signals["q_prelimit"]["column"])

    def test_fractional_endpoint_and_no_delay_comparator(self):
        frac, _ = self.run_case("frac", 4, 0, 17e-6)
        zero, _ = self.run_case("zero", 4, 0)
        self.assertEqual(frac["samples"]["rows"][1][6], 0)
        self.assertAlmostEqual(zero["samples"]["rows"][1][6], 10/math.sqrt(2))
        m = frac["samples"]["row_meta"][-1]
        self.assertEqual(m["kind"], "endpoint")
        self.assertEqual(m["voltage_kind"], "reexpressed_endpoint")
        self.assertEqual(m["applied_epoch"], 19)
        self.assertEqual(m["command_epoch"], 19)
        self.assertEqual(frac["samples"]["rows"][-1][10:], frac["samples"]["rows"][-2][10:])
        self.assertNotEqual(frac["samples"]["rows"][-1][5:10], frac["samples"]["rows"][-2][5:10])
        self.assertEqual(zero["samples"]["row_meta"][1]["applied_epoch"], 1)
        self.assertEqual(zero["samples"]["row_meta"][-1]["voltage_kind"], "carried_prior")

    def test_hash_and_gate_tampering_rejected(self):
        _, case = self.run_case("bad", 4, 1)
        cfg, trace, summary = (case/n for n in ("config.json", "trace.csv", "summary.json"))
        old = trace.read_bytes()
        trace.write_bytes(old+b"\n")
        with self.assertRaisesRegex(ValueError, "hash mismatch"):
            project_native_foc(cfg, trace, summary, source_revision=REVISION)
        trace.write_bytes(old)
        evidence = json.loads(summary.read_text())
        evidence["b1_acceptance_passed"] = True
        summary.write_text(json.dumps(evidence))
        with self.assertRaisesRegex(ValueError, "gate mismatch"):
            project_native_foc(cfg, trace, summary, source_revision=REVISION)

    def test_graph_wrong_unit_column_status_and_references(self):
        view, _ = self.run_case("graph", 4, 1)

        def reject(mutate):
            nodes, edges, signals = copy.deepcopy((view["nodes"], view["edges"],
                                                  view["signals"]))
            mutate(nodes, edges, signals)
            with self.assertRaises(ValueError):
                _validate_graph(nodes, edges, signals)

        reject(lambda n, e, s: s[1].update(unit="V"))
        reject(lambda n, e, s: s[1].update(column="iq_a"))
        reject(lambda n, e, s: s[1].update(status="unknown"))
        reject(lambda n, e, s: s[13].update(status="recorded", column="vd_v"))
        reject(lambda n, e, s: n[0]["signals"].append("bogus"))
        reject(lambda n, e, s: n[0]["signals"].append("time_s"))
        reject(lambda n, e, s: e[0].update(source="q_pi"))
        reject(lambda n, e, s: e[0].update(unit="V"))
        reject(lambda n, e, s: e.append(e[0]))
        reject(lambda n, e, s: n[0].update(parent="q_pi"))

    def test_endpoint_explicit_plant_and_command_epochs(self):
        legacy, _ = self.run_case("legacy", 4, 1)
        fractional, _ = self.run_case("frac_meta", 4, 0, 17e-6)
        for view in (legacy, fractional):
            end = view["samples"]["row_meta"][-1]
            self.assertFalse(end["command_is_new"])
            self.assertEqual(end["plant_epoch"], 20)
            self.assertEqual(end["command_epoch"], 19)
        self.assertEqual(legacy["samples"]["row_meta"][-1]["voltage_angle_epoch"], 19)
        self.assertEqual(fractional["samples"]["row_meta"][-1]["voltage_angle_epoch"], 20)
