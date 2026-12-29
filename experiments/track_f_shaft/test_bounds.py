"""Check queue causality, a discrete-only negative and the saved dual witnesses."""

import unittest
from importlib.util import find_spec
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

from experiments.track_f_shaft.bounds import evaluate


@unittest.skipUnless(find_spec("scipy"), "optional research dependency")
class ShaftBounds(unittest.TestCase):
    def check_witnesses(self, state, queue):
        from scipy.linalg import expm

        # Recreate every signed slack by exponentiating the augmented held-input ODE.
        phi = expm(
            0.005
            * np.array([[0, 0, -1, 0, 1], [0, 0, 1, -1, 0], [1, -1, 0, 0, 0], [0] * 5, [0] * 5])
            / np.array([0.203, 0.203, 0.0026, 1, 1])[:, None]
        )

        def slacks(u, v):
            x, out = state, []
            for command in (u, v, v) if queue is None else (queue, u, v, v):
                x = phi[:4] @ [*x, command]
                limits = np.array([0.8, 0.8, 0.6])
                out.extend(np.column_stack((limits - x[:3], limits + x[:3])).ravel())
            return np.array(out)

        cert = {}
        out = evaluate(state, queue, certificate=cert)
        support, weights = cert["dual_support"], np.array(cert["dual_weights"])
        self.assertTrue(np.all(weights > 0))
        p = weights / weights.sum()
        rhs = slacks(0, 0)
        penalty = sum(abs(p @ (rhs - s)[support]) for s in (slacks(1, 0), slacks(0, 1)))
        self.assertAlmostEqual(penalty, cert["box_penalty_pu"], places=12)
        self.assertAlmostEqual(p @ rhs[support] + penalty, out["upper_pu"], places=12)
        lower = min(slacks(out["relaxed_u_pu"], out["relaxed_v_pu"]))
        self.assertAlmostEqual(lower, out["lower_pu"], places=12)
        self.assertTrue(0 <= out["upper_pu"] - out["lower_pu"] < 1e-8)
        return out

    def test_committed_prefix(self):
        # Archived delayed stand stress, pre-state at k=14 and k=15 (load held at zero).
        early = [0.07770098892919683, 0.020821178558487894, 0.4381826186116497, 0]
        late = [0.07795992480291068, 0.03287751362073464, 0.5370045906491421, 0]
        first = self.check_witnesses(early, 0.5)
        self.assertEqual((first["feasible_pairs"], first["first_mask"]), (12, 7))
        self.assertGreater(self.check_witnesses(late, None)["discrete_pu"], 0.026)
        stuck = self.check_witnesses(late, 0.5)
        self.assertLess(stuck["upper_pu"], -0.011)
        self.assertGreater(stuck["first_min_pu"], 0.608)

    def test_quantization_only(self):
        # Synthetic steady point with admissible continuous drive -0.595 but no discrete u.
        out = self.check_witnesses([0.799, 0.799, -0.595, -0.595], None)
        self.assertGreater(out["lower_pu"], 0.001)
        self.assertLess(out["discrete_pu"], -0.005)
        self.assertEqual(out["feasible_pairs"], 0)
        with self.assertRaises(ValueError):
            evaluate([0] * 4, -0.595)

    def test_optimizer_success_alone_cannot_certify(self):
        result = SimpleNamespace(
            success=True, x=[1.0, 1.0, 0.0], ineqlin=SimpleNamespace(marginals=[-1.0] * 18)
        )
        with (
            patch("scipy.optimize.linprog", return_value=result),
            self.assertRaisesRegex(ValueError, "enclosure"),
        ):
            evaluate([0] * 4, None)
