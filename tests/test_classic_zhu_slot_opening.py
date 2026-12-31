import unittest
from unittest.mock import patch

from benchmarks.classic_zhu_slot_opening import axis_box, ratio, run


class SourceIntervals(unittest.TestCase):
    def test_union_and_discrimination(self):
        r=run()
        self.assertEqual(r["Ct"],{"12/4":4,"6/4":2,"9/8":1})
        self.assertEqual(len(r["readings"]),9)
        for x in r["readings"]:
            lo,hi=x["union_hull_Nm"]
            for who in ("reviewer_A_Nm","reviewer_B_Nm"):
                a,b=x[who]
                self.assertLessEqual(lo,a)
                self.assertGreaterEqual(hi,b)
        for x in r["same_width"]:
            self.assertTrue(x["two_ratio_compatible"])
            self.assertTrue(x["half_ratio_compatible"])
            self.assertTrue(x["upper_strictly_above_mid"])
            self.assertIsNotNone(x["possible_common_Ct_coefficient_Nm"])
        self.assertEqual([x["mid_strictly_above_low"] for x in r["same_width"]],
                         [False,True,True])
        self.assertEqual([x["exact_linear_width_ratio_compatible"] for x in r["cross_width"]],
                         [False,False,True])
        self.assertEqual([x["adjacent_increase_resolved"] for x in r["cross_width"]],
                         [[True,True],[True,True],[False,False]])
        self.assertTrue(all(x["endpoint_increase_resolved"] for x in r["cross_width"]))
        self.assertFalse(any(x["exact_width_independent_ratio_compatible"]
                             for x in r["cross_width"]))

    def test_source_note_pin(self):
        with patch("benchmarks.classic_zhu_slot_opening.NOTE_SHA","0"*64), patch(
            "benchmarks.classic_zhu_slot_opening.axis_box"
        ) as math_step:
            with self.assertRaises(ValueError):
                run()
            math_step.assert_not_called()

    def test_no_denominator_or_border(self):
        for a,b in (((1,2),(0,2)),((1,2),(-1,2))):
            with self.assertRaises(ValueError):
                ratio(a,b)
        for y in ((140,426),(300,200)):
            with self.assertRaises(ValueError):
                axis_box(y)
