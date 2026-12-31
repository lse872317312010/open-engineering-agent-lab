import unittest

from benchmarks import classic_han_simultaneous as m


class HanSimultaneous(unittest.TestCase):
    def test_bounds_and_domain(self):
        self.assertAlmostEqual(m.contraction("printed",m.H1),.0002)
        self.assertAlmostEqual(m.contraction("dimensional",m.H1),.5)
        for v in ("printed","dimensional"):
            self.assertEqual(m.boundary_check(v)["branch_crossing_secants"],20)
        with self.assertRaises(ValueError):
            m.simultaneous((0.,)*5,0.,1.,"dimensional",0.)
        with self.assertRaises(ValueError):
            m.contraction("unknown",m.H1)
        # Saturation negative uses raw to update z2 rather than applied; not source.
        state=(1.,0.,0.,0.,0.)
        nxt,raw,u=m.simultaneous(state,0.,1.,"dimensional",2.)
        self.assertLessEqual(abs(u),2.)
        self.assertNotEqual(raw,u)
        self.assertAlmostEqual(m.prior.eso(state[2:],0.,raw,m.H,m.B0)[1]-nxt[3],
                               m.H*m.B0*(raw-u))

    def test_actual(self):
        r=m.run()
        self.assertEqual(len(r["rows"]),3)
        self.assertFalse(r["prior_explicit_trajectories_replayed"])
        self.assertFalse(r["actual_author_order_known"])
        self.assertFalse(r["source_pdf_binary_reverified"])
        for v in r["rows"]:
            self.assertLess(v["fixed_point_residual_max"],1e-10)
            self.assertLess(v["same_state_independent_u_max"],1e-10)
            self.assertLess(max(v["same_input_native_position_speed_max"]),1e-9)
        self.assertGreater(r["rows"][-1]["clipped_ticks"],0)
        self.assertGreater(r["rows"][-1]["max_wrong_raw_feedback_z2_delta"],0)
