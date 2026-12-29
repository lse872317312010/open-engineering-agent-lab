"""Directional work, local reciprocity and the limits of voltage screening."""

import json
import math
import unittest
from copy import deepcopy
from importlib.util import find_spec

from experiments.track_f_closure import magnet


@unittest.skipUnless(find_spec("scipy"), "optional dependencies of the reviewed input adapter")
class MagneticClosure(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data, cls.report = magnet.run()

    def test_trace_and_independent_work_reference(self):
        as_csv = {s: [{k: float(v) for k, v in r.items()} for r in rows]
                  for s, rows in self.data.items()}
        stats = magnet.verify(as_csv, json.loads(json.dumps(self.report, allow_nan=False)))
        self.assertEqual((len(as_csv["flux"]), stats["independent_loops"]), (384, 24))
        self.assertEqual(stats["vertices_per_completion"], 128)
        self.assertLess(stats["max_abs_by_unit"]["W"], 1e-10)
        for row in as_csv["work"]:
            magnitude = {1: .22383, 2: .022503}[row["motor"]]
            expected = 0. if row["map"] else -row["direction"]*magnitude
            self.assertAlmostEqual(row["field_work_j"], expected, places=12)
            self.assertAlmostEqual(row["co_work_j"], -expected, places=12)

    def test_axis_match_does_not_fix_torque_or_inverter_demand(self):
        flux, work = self.data["flux"], self.data["work"]
        metrics = self.report["metrics"]
        self.assertEqual(metrics["axis_mismatches"], 0)
        self.assertAlmostEqual(metrics["paired_torque_gap_nm"], .321755625, places=10)
        self.assertGreater(metrics["paired_voltage_gap_v"], 1.6)
        self.assertEqual(metrics["local_gate_disagreements"], 1)
        self.assertEqual(metrics["feasible_reciprocal_loops"], 12)
        # Motor 1, 800 rpm, clockwise. Same left-hand velocity at t = 12 ms.
        a, b = [r for r in flux if r["case_id"] in (11, 12) and not r["edge"] and r["tick"] == 120]
        self.assertLess(a["required_v"], a["limit_v"])
        self.assertGreater(b["required_v"], b["limit_v"])
        self.assertAlmostEqual(b["limited_v"], b["limit_v"])
        self.assertFalse(any(r["voltage_ok"] for r in work if r["case_id"] in (11, 12)))

    def test_print_rounding_gate_on_the_one_disagreement(self):
        gate = deepcopy(self.report["precision_gate"])
        a, b = (gate["completions"][k] for k in ("A", "B"))
        self.assertTrue(gate["opposed_at_nominal_dc"])
        self.assertEqual((a["status"], b["status"]), ("pass_all", "fail_all"))
        self.assertAlmostEqual(gate["opposed_dc_v"][0], 199.936288642, places=8)
        self.assertAlmostEqual(gate["opposed_dc_v"][1], 200.884951866, places=8)
        # A bound can preserve both qualitative decisions yet exclude a real vertex.
        a["required_v"][1] -= .001
        with self.assertRaisesRegex(ValueError, "vertex"):
            magnet._vertices(self.report["parameters"]["motors"][0], gate)

    def test_circular_policy_is_not_ideal_hexagon_necessity(self):
        gate = self.report["precision_gate"]
        for key, span in (("A", 194.85089070207937), ("B", 196.63610832346734)):
            h = gate["completions"][key]["ideal_hexagon_local"]
            self.assertTrue(h["feasible"])
            self.assertAlmostEqual(h["required_dc_v"], span, places=9)
            self.assertTrue(all(0 <= x <= 1 for x in h["duties"]))
            self.assertLess(h["max_required_dc_v_over_print_box"], 200)
        b = next(r for r in self.data["flux"] if r["case_id"] == 12
                 and not r["edge"] and r["tick"] == 120)
        # Same magnitude as the local B witness, rotated to a hexagon side.
        theta = math.pi/6-math.atan2(b["vq_v"], b["vd_v"])
        no = magnet._ideal_hexagonal_request(b["vd_v"], b["vq_v"], theta, 200)
        self.assertFalse(no["feasible"])
        self.assertAlmostEqual(no["required_dc_v"], math.sqrt(3)*b["required_v"])
        self.assertTrue(any(x < 0 or x > 1 for x in no["duties"]))

    def test_tampering_fails_even_after_recomputing_metrics(self):
        for stream, col in (("flux", "jqd_h"), ("flux", "field_power_w"), ("flux", "duty_b"),
                            ("flux", "tick"), ("work", "peak_bound_v"), ("work", "field_work_j")):
            data = deepcopy(self.data)
            data[stream][0][col] += .001
            altered = self.report | {"metrics": magnet._metrics(data)}
            with self.subTest(col=col), self.assertRaisesRegex(ValueError, col):
                magnet.verify(data, altered)

    def test_metadata_and_complete_coverage_required(self):
        bad = deepcopy(self.report)
        bad["units"]["flux"]["jqq_h"] = "mH"
        with self.assertRaisesRegex(ValueError, "protocol"):
            magnet.verify(self.data, bad)
        with self.assertRaisesRegex(ValueError, "missing"):
            magnet.verify(self.data | {"flux": self.data["flux"][:-1]}, self.report)
