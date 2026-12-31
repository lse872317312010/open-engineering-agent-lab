"""Bounded display-source witness and negative tests."""
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from benchmarks import skarolek_fig1112_input as m


class SkarolekDisplayTests(unittest.TestCase):
    def test_conditional_native_and_negative(self):
        rows = m.conditional()
        self.assertEqual(len(rows), 10)
        self.assertEqual(sum(r["native_samples"] for r in rows), 4)
        self.assertEqual(sum(r["status"] == "rejected_voltage_circle" for r in rows), 6)
        for r in rows:
            if r["native_samples"]:
                self.assertLess(r["reference_max_error_a_per_s"], 1e-10)
                if r["wrong_q_emf_sign"]:
                    self.assertLess(r["residual_a_per_s"][1], -9000)
                else:
                    self.assertEqual(r["residual_a_per_s"], (0., 0.))
        for args in ((0., 0., 1., .1), (3001., 0., 1., .1), (2500., -3.6, 1., .1),
                     (2500., 0., 1., 0.), (2500., 0., float("nan"), .1)):
            with self.assertRaises(ValueError):
                m.equilibrium(*args)
        with self.assertRaises(ValueError):
            m.equilibrium(2500., 0., 1., .1, headroom=1.1)
        for val, base, h in ((1., 0., .1), (1., 1., -1.), (1., 1., 1.)):
            with self.assertRaises(ValueError):
                m.ratio_interval(val, base, h)
        self.assertEqual(m.ratio_interval(2., 4., 0.), (.5, .5))

    def test_defined_origin_even_if_raster_hidden(self):
        raw = {(2500, 200): ([100.] * 21, .1)}
        # At zero the color is unseen; analytically origin is 1, not an unknown
        # minimum. One known adjacent edge from origin to .9 is resolved down.
        vals = [None, .9] + [None] * 19
        vals[-1] = .90
        row = m.summarize(raw, {(2500, 200): (vals, .001)})[0]
        guard = row["guard_4_3"]
        self.assertEqual(row["normalized_visible"], 2)
        self.assertEqual(guard["compared_nonzero"], 2)
        self.assertNotIn(0, guard["normalized_min_candidates_including_unresolved"])
        self.assertIn(2, guard["normalized_min_candidates_including_unresolved"])
        self.assertEqual(guard["normalized_adjacent_visible_pairs"], 0)
        self.assertEqual(guard["normalized_adjacent_known_pairs_including_defined_origin"], 1)
        self.assertEqual(guard["normalized_resolved_falling_edges"], 1)
        self.assertEqual(guard["normalized_defined_origin_interval_pu"], (1., 1.))

    def test_atomic_and_source_guard(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            local = root/"source"
            local.mkdir()
            pdf = local/"source.pdf"
            pdf.write_bytes(b"not source")
            with self.assertRaises(ValueError):
                m.source(pdf)
            symlink = root/"link.pdf"
            symlink.symlink_to(pdf)
            with self.assertRaises(ValueError):
                m.source(symlink)
            with self.assertRaises(ValueError):
                m.publish(pdf, local/"output.json")
            out = root/"output.json"
            with patch.object(m, "run", return_value={"test": 1}):
                m.publish(pdf, out)
                original = out.read_bytes()
                m.publish(pdf, out, verify_only=True)
                self.assertEqual(original, out.read_bytes())
                with self.assertRaises(FileExistsError):
                    m.publish(pdf, out)
                link = root/"link.json"
                link.symlink_to(out)
                with self.assertRaises(FileExistsError):
                    m.publish(pdf, link)
                with self.assertRaises(ValueError):
                    m.publish(pdf, link, verify_only=True)
                folder = root/"alias"
                folder.symlink_to(local, target_is_directory=True)
                with self.assertRaises(ValueError):
                    m.publish(pdf, folder/"x.json")
                other = root/"other.json"
                with patch.object(m.os, "link", side_effect=OSError("collision")):
                    with self.assertRaises(OSError):
                        m.publish(pdf, other)
                self.assertFalse(other.exists())
                short = Mock()
                short.write.return_value = 1
                with self.assertRaisesRegex(OSError, "short staged"):
                    m.stage_bytes(short, b"long")
                short.flush.assert_not_called()
                with patch.object(m, "stage_bytes", side_effect=OSError("injected stage failure")):
                    with self.assertRaises(OSError):
                        m.publish(pdf, other)
                self.assertFalse(other.exists())
                self.assertEqual(list(root.glob(".skarolek-display-stage-*")), [])
                out.write_bytes(b"wrong")
                with self.assertRaises(ValueError):
                    m.publish(pdf, out, verify_only=True)

    def test_actual_source(self):
        pdf = os.environ.get("OEAL_SKAROLEK_PDF")
        if not pdf:
            self.skipTest("operator-local exact source PDF not supplied")
        if importlib.util.find_spec("fitz") is None:
            self.skipTest("optional exact source display decoder unavailable")
        got = m.run(Path(pdf))
        self.assertEqual(len(got["source_display"]), 15)
        self.assertEqual(sum(r["raw_markers"] for r in got["source_display"]), 315)
        for key in ("guard_4_3", "guard_8_6"):
            self.assertEqual(sum(r[key]["compared_nonzero"] for r in got["source_display"]), 284)
            self.assertEqual(sum(r[key]["normalization_miss_count"]
                                 for r in got["source_display"]), 0)
            self.assertEqual(sum(r[key]["wrong_shared_speed_baseline_miss_count"]
                                 for r in got["source_display"]), 224)
        table_1500 = [r for r in got["source_display"] if r["rpm"] == 1500 and
                      "table2_baseline_overlap" in r["guard_4_3"]]
        self.assertEqual(len(table_1500), 4)
        self.assertFalse(any(r["guard_4_3"]["table2_baseline_overlap"] for r in table_1500))
        fw = [r for r in got["source_display"] if r["rpm"] == 2500]
        self.assertTrue(all(r["guard_8_6"]["normalized_endpoint_interval_pu"][1] < 1.
                            for r in fw))
        self.assertFalse(any(r["guard_4_3"]["normalized_resolved_rising_edges"] for r in fw))
        for r in fw:
            self.assertNotIn(0, r["guard_8_6"]["normalized_min_candidates_including_unresolved"])
        self.assertFalse(got["original_scientific_acceptance"])
        result = os.environ.get("OEAL_SKAROLEK_RESULT")
        if result:
            self.assertEqual(json.loads(Path(result).read_bytes()), json.loads(json.dumps(got)))


if __name__ == "__main__":
    unittest.main()
