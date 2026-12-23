"""Unit, analytic, integrity and raw-to-compact regression checks for MASK.md."""

import math
import tempfile
import unittest
from pathlib import Path

import numpy as np
from archive import HERE, unpack
from mask_math import Stress, build_masks, contrasts, work
from masks import calculate, published, review
from measure_masks import NODES, POINTS, SIZE, check_frame


class PlaneTest(unittest.TestCase):
    def setUp(self):
        # One triangle of area 1/2, with lever centred at (1/3,1/3).
        self.xy = np.array([[0.0, 0], [1.0, 0], [0.0, 1]])
        self.cells = np.array([[0, 1, 2]])
        self.modes = np.array([[0.0, 1, 0], [1.0, 0, 1]])
        self.stress = Stress(self.xy, self.cells, self.modes)

    def test_known_horizontal_and_vertical_fields(self):
        # A_z=y gives B=(1,0). Negative grad(x) and stress give F_x=-1/(2 mu0).
        expected = 0.05 / (12 * 4e-7 * math.pi)
        for offset in (0.0, 103.0):
            b_x = self.stress.torque(self.xy[:, 1] + offset)
            b_y = self.stress.torque(-self.xy[:, 0] + offset)
            np.testing.assert_allclose(b_x, [expected, -expected], rtol=1e-14)
            np.testing.assert_allclose(b_y, -b_x, rtol=1e-14)

    def test_shear_and_sign(self):
        # B=(1,1) and n=(-1,0) give F_y=-1/mu0. Reversing B has no effect.
        az = np.array([0.0, -1.0, 1.0])
        expected = -0.05 / (6 * 4e-7 * math.pi)
        for factor in (1, -1, 2):
            t = self.stress.torque(factor * az)
            np.testing.assert_allclose(t, np.array([expected, -expected]) * factor**2, rtol=1e-14)

    def test_support_and_orientation(self):
        x = np.vstack([self.xy, [[1.0, 1.0]]])
        calc = Stress(x, np.array([[0, 1, 2], [1, 3, 2]]), np.array([[1.0, 0, 0, 0]]))
        self.assertEqual(calc.nodes.tolist(), [0, 1, 2])
        for bad in ([1, 0, 2], [1, 1, 2], [-1, 1, 2], [1, 2, 3]):
            with self.subTest(cell=bad), self.assertRaises(ValueError):
                Stress(self.xy, np.array([bad]), self.modes)
        with self.assertRaises(ValueError):
            calc.torque(np.array([1.0, 0.0, np.nan]))

    def test_signed_work_and_contrast(self):
        trace = np.ones((POINTS, 7))
        trace[:, 1] *= -1
        for row in contrasts(trace).values():
            a = row["arms"]["regional"]
            self.assertAlmostEqual(a["binary_minus_continuous_J"], math.pi)
            self.assertEqual(a["continuous_vs_native_rms_Nm"], 2.0)
        self.assertAlmostEqual(work([1, 0, 1], 1), math.pi / 180)

    def test_strict_threshold(self):
        v = np.zeros((4, NODES))
        v[1:, :3] = [0.5, np.nextafter(0.5, 1.0), 1.0]
        v[0, :3] = [0, 1, 1]
        _, stats = build_masks(v)
        self.assertEqual(stats["regional"]["equal_to_threshold"], 1)
        v[0, 0] = 1
        with self.assertRaisesRegex(ValueError, "threshold"):
            build_masks(v)
        v[2, 0] = np.inf
        with self.assertRaisesRegex(ValueError, "weights"):
            build_masks(v)

    def test_truncated_or_divergent_observer(self):
        with self.assertRaisesRegex(ValueError, "size"):
            check_frame(bytes(SIZE - 1), 0)
        with self.assertRaisesRegex(ValueError, "native vs Lua"):
            check_frame(bytes(SIZE), 1.1e-10)


class EvidenceTest(unittest.TestCase):
    def test_published(self):
        self.assertEqual(published()["angles"], POINTS)

    def test_substitutions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            unpack(root)
            with np.load(HERE / "masks" / "records.npz", allow_pickle=False) as archive:
                data = dict(archive)
            data["torques"][0, 3] += 1e-5
            with self.assertRaisesRegex(ValueError, "independent torque"):
                calculate(root, data)
            data["potentials"] = data["potentials"][:-1]
            with self.assertRaisesRegex(ValueError, "coverage"):
                calculate(root, data)
            (root / "records.npz").write_bytes(b"replacement")
            with self.assertRaisesRegex(ValueError, "published mask records changed"):
                review(root, root, pinned=True)


if __name__ == "__main__":
    unittest.main()
