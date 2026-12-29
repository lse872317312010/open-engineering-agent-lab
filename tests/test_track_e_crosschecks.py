"""Current source must not be accepted by historical E archive locks.

The complete old Crosschecks suite is executed at its immutable historical
revision by benchmarks/verify_historical_lanes.py, not against evolving src/.
"""
import unittest

from experiments.track_e_crosschecks import archive
from experiments.track_e_crosschecks.__main__ import ready


class Crosschecks(unittest.TestCase):
    def test_historical_catalog_rejects_new_test_or_source_bytes(self):
        with self.assertRaisesRegex(ValueError, "tests/test_track_e_evidence.py"):
            archive.locked()

    def test_historical_preflight_never_accepts_current_tree(self):
        with self.assertRaisesRegex(
            ValueError,
            "unreviewed native|bytes differ|no reviewed E ancestor|staged E dependency",
        ):
            ready()
