"""Failures at clock, graph and evidence boundaries. No paper simulations are run here."""
import copy
import hashlib
import tempfile
import unittest
from pathlib import Path

import numpy as np
from catalog import MAIN
from projection import check_clock, graph_for, ledger, matched, paired_metrics, raw_trace, safe, sha
from report import single
from source_view import source


def edge_fixture():
    cols = {"run": ["time_s", "iq_a"], "unit": ["s", "A"]}
    sig = [dict(id="run."+key, label=key, column=key, unit=unit, node_id="motor",
                status="recorded", run="run", epoch="row")
           for key, unit in zip(cols["run"], cols["unit"], strict=True)]
    nodes = [dict(id="motor", parent=None, signals=[s["id"] for s in sig]),
             dict(id="pi", parent=None, signals=[])]
    edges = [dict(signal="run.iq_a", unit="A", source="motor", target="pi")]
    return dict(nodes=nodes, edges=edges, signals=sig), dict(
        run=dict(columns=cols["run"], units=cols["unit"]))


class ProjectionTests(unittest.TestCase):
    def test_topology(self):
        view, traces = edge_fixture()
        graph = graph_for(view, traces, {})
        self.assertEqual(len(graph["nodes"]), 2)
        for section, field, value in [
            ("edges", "source", "pi"), ("edges", "target", "unseen"),
            ("edges", "unit", "V"), ("edges", "signal", "run.iq_b"),
            ("signals", "column", "wrong"), ("signals", "epoch", "not_recorded"),
            ("signals", "status", "unavailable"), ("signals", "unit", "s"),
            ("nodes", "parent", "pi"), ("nodes", "id", "motor"),
        ]:
            with self.subTest(section=section, field=field):
                altered = copy.deepcopy(view)
                altered[section][-1][field] = value
                with self.assertRaises(ValueError):
                    graph_for(altered, traces, {})
        for section in ("edges", "signals", "nodes"):
            bad = copy.deepcopy(view)
            bad[section].append(bad[section][0])
            with self.assertRaises(ValueError):
                graph_for(bad, traces, {})

    def test_omitted_observer(self):
        view = dict(
            nodes=[dict(id="observer", parent=None, signals=["n_cta.estimate"])], edges=[],
            signals=[dict(id="n_cta.estimate", label="estimate", unit="rad/s", node_id="observer",
                          run="n_cta", epoch="not_recorded", status="not_recorded", column=None)])
        tr = dict(n_cta=dict(columns=["estimate"], units=["rad/s"]))
        self.assertFalse(graph_for(view, tr, {})["signals"])
        view["signals"][0].update(status="recorded", column="estimate", epoch="row")
        with self.assertRaises(ValueError):
            graph_for(view, tr, {})

    def test_held_and_measured_clocks(self):
        t = np.arange(10)*.00005
        self.assertEqual(check_clock("wang", "p_inner", t), .00005)
        self.assertEqual(check_clock("wang", "p", t*20+.00005), .001)
        self.assertEqual(check_clock("kahsay", "p", t*10), .0005)
        self.assertEqual(check_clock("liu", "p", t), .00005)
        for stamp in (t, t+.00005, t*20, t*20+.00004):
            with self.assertRaises(ValueError):
                check_clock("wang", "p", stamp)

    def test_common_inputs(self):
        cases = {}
        columns = ["time_s", "reference_rad_s", "load_nm"]
        for law, pair in (("ip", "ipf"), ("ipf", "ip")):
            cases[law] = dict(pair=pair, traces={law: dict(columns=columns)},
                              inputs=dict(law=law, speed_gains=[law], bus_v=48.))
        arrays = {k: np.eye(3) for k in cases}
        matched("zhang", cases, arrays)
        self.assertEqual(cases["ip"]["common_inputs_sha256"], cases["ipf"]["common_inputs_sha256"])
        for index in range(3):
            altered = copy.deepcopy(arrays)
            altered["ipf"][0, index] += 1.
            with self.assertRaisesRegex(ValueError, "disagree"):
                matched("zhang", cases, altered)
        cases["ipf"]["inputs"]["bus_v"] = 12.
        with self.assertRaisesRegex(ValueError, "fixture"):
            matched("zhang", cases, arrays)

    def test_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root/"ledger").mkdir()
            payload = b'{"example":true}'
            digest = hashlib.sha256(payload).hexdigest()
            f = root/"ledger"/(digest+".json")
            f.write_bytes(payload+b"\n")
            self.assertEqual(ledger(root, digest), digest)
            f.write_bytes(payload+b"x\n")
            with self.assertRaisesRegex(ValueError, "ledger"):
                ledger(root, digest)
            with self.assertRaises(ValueError):
                safe(root, "../exterior")
            (root/"link").symlink_to(f)
            with self.assertRaises(ValueError):
                safe(root, "link")
            f = root/"run.csv"
            f.write_text("time_s,iq_a\n0,1\n0.001,2\n", encoding="utf-8")
            desc = dict(csv_sha256=sha(f), units=["s", "A"], columns=["time_s", "iq_a"], rows=2)
            self.assertEqual(raw_trace(f, desc, True)[1][1, 1], 2.)
            f.write_text("time_s,iq_a\n0,1\n0.001,3\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "hash"):
                raw_trace(f, desc, False)
            for second in ("0,1", ".001,nan"):
                f.write_text("time_s,iq_a\n0,1\n"+second+"\n", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "stream"):
                    raw_trace(f, desc | dict(csv_sha256=sha(f)), False)

    def test_guard_comparator_is_prefix(self):
        columns = ["motor_actual_rad_s", "speed_feedback_rad_s", "ref_rad_s"]
        inner = ["motor_angle_rad", "load_angle_rad", "current_limited", "voltage_limited"]
        cases, traces = {}, {}
        for key, use, value in (("pi", "compatible", [1, 3]), ("guard", "pi", [10]),
                                ("compatible", "pi", [2, 2])):
            n = len(value)
            traces[key] = np.column_stack((value, value, np.zeros(n)))
            traces[key+"_inner"] = np.zeros((n, len(inner)))
            own = float(np.sqrt(np.mean(np.square(value))))
            scores = dict(rms_ref_speed_error_rad_s=own, rms_true_e_rad=0.,
                          peak_abs_feedback_error_rad_s=0., current_limited_ticks=0,
                          voltage_limited_ticks=0)
            # The originally stored PI result is a self-comparison for the PI row.
            cases[key] = dict(
                pair=use, matched=[dict(rows=n, full_horizon=n == 2)]*2,
                traces={key: dict(columns=columns), key+"_inner": dict(columns=inner)},
                inputs=dict(joint=dict(ratio=81.)), metrics=scores,
                native_pi_comparison=dict(reference="pi", common_outer_ticks=n,
                                          reference_rms_rad_s=1 if n == 1 else np.sqrt(5.)))
        paired_metrics("wang", cases, traces)
        key = "rms_ref_speed_error_rad_s"
        self.assertEqual(cases["pi"]["comparison"]["comparator"][key], 2.)
        self.assertEqual(cases["guard"]["comparison"]["comparator"][key], 1.)
        cases["guard"]["native_pi_comparison"]["reference_rms_rad_s"] = np.sqrt(5.)
        with self.assertRaisesRegex(ValueError, "prefix"):
            paired_metrics("wang", cases, traces)

    def test_sources_and_escape(self):
        src = source("src/oeal/current_control.py:current_control_step")
        self.assertIn(MAIN, src["url"])
        self.assertIn("radial_limit", src["text"])
        fragment = "</script><em>untrusted title</em>"
        page = single(dict(paper=dict(title=fragment)))
        self.assertNotIn(fragment, page)
        self.assertIn("\\u003c/script\\u003e", page)


if __name__ == "__main__":
    unittest.main()
