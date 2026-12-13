"""Independent element checks, area weighting and geometry semantics."""

import unittest
from copy import deepcopy

import numpy as np
from inventory_model import inventory
from material_coverage import check_area, distribution, element_field


class MaterialInputs(unittest.TestCase):
    def test_rotated_linear_potential_and_reversed_element(self):
        # A_z = 2 x + 3 y + 4, B = (3, -2) with coordinates in m.
        nodes = np.array([[0, 0, 4], [2, 0, 8], [1, 3, 15], [0, 1, 7]], float)
        cells = np.array([[0, 1, 2, 0], [0, 2, 1, 0], [0, 3, 1, 0]])
        b, a = element_field(nodes, cells)
        np.testing.assert_allclose(b, [[3, -2]] * 3)
        np.testing.assert_allclose(a, [3, 3, 1])
        with self.assertRaisesRegex(ValueError, "degenerate"):
            element_field(nodes, np.array([[0, 1, 1, 0]]))

    def test_area_weighted_quantile_and_strict_boundary(self):
        x = distribution(np.array([2.5, 2.3, 1.0, 3.0]), np.array([6, 5, 9985, 4]), 2.3)
        self.assertEqual(x["over_cells"], 2)
        self.assertEqual(x["over_fraction"], 0.001)
        self.assertEqual((x["q99_t"], x["q999_t"]), (1.0, 2.3))
        with self.assertRaises(ValueError):
            distribution(np.array([np.nan]), np.array([1.0]), 2.3)

    def test_native_area_agrees_and_rejects_switched_group(self):
        a = dict(rotor=dict(area_m2=0.001), stator=dict(area_m2=0.003))
        check_area(b"IRON 0.001 0.003\n", deepcopy(a))
        for x in (
            b"IRON 0.003 0.001\n",
            b"IRON 1 3\n",
            b"IRON 0.001 nan\n",
            b"error\nIRON 0.001 0.003\n",
        ):
            with self.assertRaises(ValueError):
                check_area(x, deepcopy(a))

    def test_material_and_winding_semantics(self):
        v = inventory()
        q = v["geometry"]
        self.assertEqual(q["radii_mm"][5] - q["radii_mm"][2], 1.0)
        self.assertEqual(len(q["points_mm"]), 97)
        self.assertEqual(len(q["arcs_deg"]), 85)
        self.assertEqual(q["materials"][2]["bh_t_am"][-1], [2.3, 170000])
        self.assertEqual(len([x for x in q["labels"] if x["turns"] == -34]), 12)
        np.testing.assert_allclose(
            [r["block_mesh_mm"][34] for r in v["grids"]], [0.1, 0.1 / 1.5, 0.05]
        )
