"""Short paper-port fixtures. Full CSV runs and source audits use the research CLI."""

import json
import sys
import unittest
from contextlib import redirect_stderr, redirect_stdout
from importlib.util import find_spec
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from experiments.track_e_ports import __main__ as cli
from experiments.track_e_ports import kahsay, liu, plates, recovery, study, wang, zhang
from oeal.studies import signal_unit

SCIENCE = unittest.skipUnless(find_spec("scipy"), "optional SciPy for the research audit")


class PortCLI(unittest.TestCase):
    def test_missing_optional_dependency(self):
        with (
            patch.object(cli, "find_spec", return_value=None),
            patch.object(sys, "argv", ["ports", "unused", "--paper", "liu"]),
            redirect_stderr(StringIO()) as stream,
            self.assertRaises(SystemExit) as error,
        ):
            cli.main()
        self.assertEqual(error.exception.code, 2)
        self.assertIn("requires SciPy", stream.getvalue())

    def test_doi_and_saved_selection(self):
        with TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / "inputs.json").write_text(json.dumps({"selection": ["wang"]}))
            with (
                patch.object(cli, "find_spec", return_value=True),
                patch.object(cli, "study", return_value={}) as invoke,
                redirect_stdout(StringIO()),
            ):
                for args in [["--doi", wang.DOI], ["--verify"]]:
                    with patch.object(sys, "argv", ["ports", tmp, *args]):
                        cli.main()
                    invoke.assert_called_with(out, ["wang"], 1, "--verify" in args)
                (out / "inputs.json").write_text(json.dumps({"selection": ["wang", "wang"]}))
                with (
                    patch.object(sys, "argv", ["ports", tmp, "--verify"]),
                    redirect_stderr(StringIO()),
                    self.assertRaises(SystemExit),
                ):
                    cli.main()

    def test_scope_and_names(self):
        self.assertFalse(study.parent.SCOPE["author_reproduction"])
        self.assertEqual(study.parent.SCOPE["scientific_acceptance"], "not_evaluated")
        for name, module in study.PAPERS.items():
            self.assertEqual(module.DOI, study.evidence.PAPERS[name].DOI)
            self.assertIn(name, study.GAPS)
        with self.assertRaises(ValueError):
            study.layout("../")
        with self.assertRaises(ValueError):
            study.identity(["kahsay", "zhang"])

    @SCIENCE
    def test_columns_and_chart_groups(self):
        for slug, count in zip(study.PAPERS, [10, 11, 26, 17], strict=True):
            layout = study.layout(slug)
            self.assertEqual(len(layout), count)
            for cols, h in layout.values():
                self.assertGreater(h, 0)
                self.assertEqual(cols[0], "time_s")
                self.assertEqual(len(cols), len(set(cols)))
                self.assertTrue(all(signal_unit(c) for c in cols))
            shown = {k for _, cases, _ in study.view.GROUPS[slug] for k in cases.split()}
            self.assertEqual(shown, {k for k in layout if not k.endswith(("_drive", "_outer"))})


class PaperPorts(unittest.TestCase):
    def test_pole_support(self):
        r = plates.report()
        self.assertEqual(len(r["tables"]), 48)
        self.assertEqual(sum(c["within_0005"] for c in r["tables"]), 43)
        exact = [c for c in r["plates"] if c["mode"] == "equations"]
        self.assertEqual(sum(c["matched_markers"] for c in exact), 40)
        self.assertLess(max(c["max_linf_px"] for c in exact), 2.0)
        for c in r["plates"]:
            if c["mode"] != "equations":
                self.assertEqual(c["matched_markers"], 0 if c["figure"] == 5 else 4)

    def test_interval_witness(self):
        key = "100_ipf"
        q = recovery.Q
        bound, cert = recovery.cell(key, q * 95 // 100, q * 951 // 1000, 56)
        self.assertGreater(bound, 50)
        self.assertGreater(int(cert["early_Q"]), 0)
        with self.assertRaisesRegex(ValueError, "outside damping"):
            recovery.cell(key, 0, q, 56)

    @SCIENCE
    def test_opposing_step_and_clock(self):
        amp = zhang.calibration()["normalized_step"]
        self.assertAlmostEqual(amp, 0.15002919999563, places=11)
        for tag, sign in [("fig11_ipf", 1), ("reversed_ipf", -1)]:
            cfg = zhang.setup(tag, amp) | dict(event_tick=5, steps=11)
            x = zhang.simulate(cfg)
            self.assertEqual(x[5, 3], sign * amp)
            self.assertEqual(x[5, 2], -sign * amp)
            self.assertLess(sign * (x[6, 7] - x[5, 7]), 0)
            zhang.check(cfg, zhang.COLUMNS, x)
            x[5, 2] *= -1
            with self.assertRaisesRegex(ValueError, "event"):
                zhang.check(cfg, zhang.COLUMNS, x)

    def test_liu_both_load_edges(self):
        for case in range(1, 5):
            x = liu.simulate(case, "measured", 4.0, count=61)
            self.assertEqual(x[0, 1], 3 if case <= 2 else 0.5)
            self.assertLess(liu._control(x, case, "measured", 4.0), 1e-9)
            self.assertLess(liu._rotor(x, case)[0]["momentum_nm"], 5e-6)
            with self.assertRaisesRegex(ValueError, "control or port"):
                liu._control(x, case, "request", 4.0)

    def test_wang_static_limit_and_cadence(self):
        self.assertAlmostEqual(wang.ideal(0)["peak_nm"], 214.0)
        self.assertLess(wang.ideal(0.25)["peak_nm"], 169.0)
        t = wang.table_checks()
        self.assertFalse(t["paired_observations"])
        self.assertTrue(all(x["min_with_last_digit_rpm"] > 0 for x in t["rows"]))

    @SCIENCE
    def test_wang_dissipative_load(self):
        s = wang.simulate("rolling")
        v = wang.per_case("rolling", s)
        self.assertGreater(v["rolling"]["output_floor_rad_s"], 0.0)
        self.assertLess(v["max_tick_input_j"], 0.0)
        self.assertLessEqual(v["max_scaled_reference_nm"], 107.000001)
        self.assertGreater(v["peak_shaft_nm"], 190.0)
        s["rolling"][1][9, 10] += 0.05
        with self.assertRaisesRegex(ValueError, "shaft port"):
            wang.per_case("rolling", s)

    def test_kahsay_conditional_budget(self):
        self.assertAlmostEqual(kahsay._bound(2)["min_reverse_torque_pu"], 4.534064428276, places=10)
        self.assertGreater(kahsay._bound(2, aid=0.65)["min_reverse_torque_pu"], 2.5)
        self.assertLess(kahsay._bound(2, speed=0.3)["min_reverse_torque_pu"], 2.5)
        s = {k: kahsay._sample(k, 1.14) for k in ("limit", "request", "windup")}
        h = kahsay._hidden(s)
        self.assertEqual(h["first_different_state_tick"], 875)
        self.assertGreater(h["peak_hidden_shaft_gap_pu"], 8.8)
        self.assertTrue(np.array_equal(s["limit"][1][:875, :6], s["request"][1][:875, :6]))
        s["request"][1][220, 12] += 0.001
        with self.assertRaisesRegex(ValueError, "port mismatch"):
            kahsay._hidden(s)


if __name__ == "__main__":
    unittest.main()
