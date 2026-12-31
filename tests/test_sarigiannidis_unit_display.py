import math
import os
import tempfile
import unittest
from pathlib import Path

from benchmarks import sarigiannidis_unit_display as m


class DisplayTests(unittest.TestCase):
    def test_conventions_and_negative(self):
        for fig in range(18, 24):
            actual = (20, 40, 60)[(fig-18) % 3]
            for guard in (2, 4):
                b = m.bounds(m.DISPLAYS[fig][1], guard)
                self.assertTrue(m.inside(actual*math.sqrt(2), b))
                self.assertFalse(m.inside(actual, b))
        for guard in (2, 4):
            b = m.bounds(m.DISPLAYS[10][0], guard)
            p = m.bounds(m.DISPLAYS[11][0], guard)
            self.assertFalse(m.overlap(p, [1.5*m.RS[0]*x*x for x in b]))
            self.assertTrue(m.overlap(p, [1.5*m.RS[1]*x*x for x in b]))

    def test_missing_source_no_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "out.json"
            with self.assertRaises(ValueError):
                m.main([tmp, "--output", str(path)])
            self.assertFalse(path.exists())

    @unittest.skipUnless(os.getenv("OEAL_SARIGIANNIDIS_DISPLAY_SOURCE"), "exact JPEGs required")
    def test_actual_sources(self):
        root = os.environ["OEAL_SARIGIANNIDIS_DISPLAY_SOURCE"]
        r = m.replay(root)
        self.assertEqual(r["ke_printed_rounding_matches"], ["line_line_rms"])
        self.assertEqual(len(r["rows"]), 12)
        self.assertEqual(sum(q["torque_overlap"] for q in r["rows"]), 11)
        self.assertTrue(all(q["peak_convention_overlap"] and not q["rms_convention_overlap"]
                            for q in r["rows"]))
        self.assertFalse(r["fig10_fig11_synchronous"])
        self.assertFalse(r["native_dynamic_replayed"])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "out.json"
            args = [root, "--output", str(path)]
            m.main(args)
            m.main([*args, "--verify-only"])
            with self.assertRaises(ValueError):
                m.main(args)
