import os
import unittest
from unittest.mock import patch

import numpy as np

from benchmarks import neuralactuator_command_match as m


class NeuralCommandMatch(unittest.TestCase):
    def test_duplicate_and_wrong_domain(self):
        a=np.zeros((3,6))
        a[2,0]=.1
        q,k=m.matching(a,a)
        self.assertEqual(q.sum(axis=1).tolist(),[2,2,1])
        self.assertEqual(len(set(k)),2)
        with self.assertRaises(ValueError):
            m.matching(a,np.ones((2,5)))
        with self.assertRaises(ValueError):
            m.source(__file__)

    @unittest.skipUnless(os.getenv("OEAL_NAD_SUBSET_ARCHIVE"), "exact archive required")
    def test_actual(self):
        with patch.object(m.prior,"run",create=True,side_effect=AssertionError), patch.object(
                m.prior,"fit",side_effect=AssertionError):
            r=m.run(os.environ["OEAL_NAD_SUBSET_ARCHIVE"])
        self.assertEqual((r["contact_rows"],r["reference_rows"]),(542,542))
        self.assertEqual(r["reference_sentinel_axis_values"],1626)
        self.assertEqual(r["exact_same_recorded_timestamp_rows"],0)
        self.assertEqual(r["unique_command_keys"],244)
        self.assertEqual(r["max_candidate_count"],27)
        self.assertEqual(r["single_candidate_rows"]+r["ambiguous_rows"],542)
        for v in r["current_delta_A"]+r["position_delta_rad"]:
            self.assertEqual(v["definite_positive_count"]+v["definite_negative_count"]
                             +v["includes_zero_count"],542)
        self.assertFalse(r["reference_force_truth_available"])
        self.assertFalse(r["external_model_loaded"])
        self.assertFalse(r["native_replayed"])
