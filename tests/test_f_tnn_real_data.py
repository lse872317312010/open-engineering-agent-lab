"""Data intake and held-out isolation without dataset or SciPy in base CI."""

import tempfile
import unittest
from pathlib import Path

import numpy as np

from benchmarks.f_tnn_real_data import read_source, rollout, train_only


class TestTnnDataBaseline(unittest.TestCase):
    def test_wrong_source_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "data.csv"
            source.write_text("profile_id\n74\n")
            with self.assertRaisesRegex(ValueError, "dataset byte identity"):
                read_source(source)

    def test_holdout_profiles_excluded(self):
        data = np.zeros((10, 13))
        data[:, -1] = [4, 4, 60, 60, 62, 62, 74, 74, 1, 1]
        train, ids = train_only(data)
        self.assertEqual(ids, [1])
        np.testing.assert_array_equal(train, data[-2:])

    def test_rollout_has_initial_state_only(self):
        transition = np.eye(11)
        transition[:4, :4] *= 0.5
        inputs = np.zeros((4, 7))
        result = rollout(transition, inputs, [16, 8, 4, 2])
        np.testing.assert_allclose(result[-1], [2, 1, 0.5, 0.25])


if __name__ == "__main__":
    unittest.main()
