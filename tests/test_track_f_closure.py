"""Small offline source gates and energy checks. No dataset or Git network required."""

import json
import tempfile
import unittest
from copy import deepcopy
from importlib.util import find_spec
from pathlib import Path

import numpy as np

from benchmarks import f_tnn_real_data as real
from experiments.track_f_closure import inputs, sources


class SourceChecks(unittest.TestCase):
    def test_offline_is_explicit_and_intake_is_pinned(self):
        self.assertEqual(sources.INTAKE["csv_sha256"], real.DATA_SHA256)
        self.assertEqual(sources.INTAKE["doi"], real.DATA_DOI)
        self.assertEqual(set(sources.MODELS), {"thermal", "sheng", "wrobel", "yan"})
        data, source = inputs.load()
        self.assertIsNone(data)
        self.assertFalse(source["full_csv_verified"])
        self.assertEqual(source["mode"], "none")

    def test_refuse_wrong_data_even_if_file_looks_like_notebook(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory)/"sample"
            p.write_text('{"cells":[]}')
            for params in [{"notebook": p}, {"dataset": p}, {"notebook": p, "dataset": p}]:
                with self.assertRaises(ValueError):
                    inputs.load(**params)

    def test_anchors_are_endpoint_temperature_only(self):
        fake = np.full((50, 13), 25.)
        digest = inputs.anchors(fake)
        self.assertFalse(digest["matches_display"])
        fake[10:-10, :] = 11.
        fake[:, real.HEADER.index("torque")] = 20.
        self.assertEqual(inputs.anchors(fake), digest)
        fake[-1, real.HEADER.index("coolant")] += 1.
        self.assertNotEqual(inputs.anchors(fake), digest)


@unittest.skipUnless(find_spec("scipy"), "optional SciPy research dependency")
class ThermalChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from experiments.track_f_closure import heat

        cls.heat = heat

    def test_positive_hot_port_and_zero_bath(self):
        tables, report = json.loads(json.dumps(self.heat.run()))
        self.assertNotIn("heat_cut", tables)
        self.assertEqual(self.heat.verify(tables, report)["holds"], 18)
        for r in tables["heat_port"]:
            if r["case"] == 1 and r["tick"] == 0:
                self.assertAlmostEqual(r["two_boundary_c"], 60., places=12)
                self.assertLess(r["native_c"], 60.)
                self.assertLess(r["bath_delta_k"], 0)
            if r["case"] == 2:
                self.assertAlmostEqual(r["native_c"], 25., places=12)
        m = report["metrics"]
        self.assertLess(m["node_closure_j"], 2e-9)
        self.assertGreater(m["literal_error_k"], 20.)
        self.assertLess(m["corrected_error_k"], 1e-9)
        self.assertLess(m["scale_error_k"], 1e-9)

    def test_tampered_clock_or_signed_heat_cannot_pass(self):
        t, r = self.heat.run()
        for stem, key in (("heat_native", "tick"), ("heat_native", "exchange_in_j"),
                          ("heat_port", "bath_delta_k"), ("heat_port", "double_scale_c"),
                          ("heat_edges", "sink"), ("heat_edges", "transfer_j")):
            v = deepcopy(t)
            v[stem][0][key] += .001
            with self.assertRaises(ValueError):
                self.heat.verify(v, r)
        r["parameters"]["effective_w_per_k"][1][2] += .1
        with self.assertRaises(ValueError):
            self.heat.verify(t, r)

    def test_constructed_cold_pair_and_no_cross_profile_difference(self):
        # Synthetic columns only. Both printed pieces are reset at their first row.
        a = np.full((20, 13), 50.)
        a[:, -1] = np.repeat([17, 71], 10)
        y, t = [real.HEADER.index(c) for c in real.NAMES[1:3]]
        a[0, [y, t]], a[1:10, [y, t]] = [25., 10.], [21., 11.]
        a[10:, :-1] = 5.
        rows, report = self.heat.run(a)
        self.heat.verify(rows, report, a)
        first, second = rows["heat_cut"]
        self.assertEqual((first["tick"], first["candidates"]), (0, 1))
        self.assertEqual(first["numerator_uk"], 3_999_990)
        self.assertEqual(first["denominator_uk"], 1_000_010)
        self.assertEqual(first["equal_linf_lower_uk"], 749_995)
        self.assertEqual((second["tick"], second["intervals"]), (-1, 9))
        rows["heat_cut"][0]["denominator_uk"] += 1
        with self.assertRaises(ValueError):
            self.heat.verify(rows, report, a)

    def test_unmeasured_input_uses_only_selected_profiles(self):
        data = np.repeat(np.array([1, 4, 60, 62, 74]), 2)
        v = np.zeros((len(data), len(real.HEADER)))
        v[:, -1] = data
        first, _ = self.heat.run(v)
        v[:2, :-1] = -99.
        second, _ = self.heat.run(v)
        self.assertEqual(first, second)
        self.assertEqual([r["profile"] for r in first["heat_cut"]], [4, 60, 62, 74])
        with self.assertRaises(ValueError):
            self.heat.run(np.vstack([v, v[2:4]]))


if __name__ == "__main__":
    unittest.main()
