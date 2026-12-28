import hashlib
import math
import unittest
from unittest.mock import patch

import numpy as np

from benchmarks.track_e import liu
from oeal.models import PMSMState


def audit_run(run):
    """Independent sampled balance checks, usable on decimated replay event windows."""
    raw = run["trace"]
    matrix = np.asarray(raw["samples"], dtype="<f8")
    x = dict(zip(raw["columns"], matrix.T, strict=True))
    dt = 5e-6
    k = np.flatnonzero(np.isclose(np.diff(x["time_s"]), dt, rtol=0., atol=1e-14))
    if k.size < 239 or not np.isfinite(matrix).all() or not (np.diff(x["time_s"]) > 0).all():
        raise ValueError("missing or invalid event samples")
    if len(matrix) == run["ticks"]:
        if hashlib.sha256(matrix.tobytes()).hexdigest() != run["full_samples_f64le_sha256"]:
            raise ValueError("sample digest mismatch")

    def rate(a):
        return (a[k+1] - a[k])/dt

    def mean(a):
        return (a[k+1] + a[k])/2

    time = x["time_s"]
    post = np.flatnonzero(time >= run["load_step_s"])
    error = abs(x["position_error_rad"])
    peak = post[np.argmax(error[post])]
    if (abs(math.degrees(error[peak])-run["post_event_peak_deg"]) > 1e-10 or
            time[peak] != run["peak_time_s"]):
        raise ValueError("missing peak witness")
    if run["start_s"] == 0.:  # The short fixture has no settling claim.
        outside = post[error[post] > math.radians(.1)]
        expected = 0. if len(outside) == 0 else None
        if len(outside) and outside[-1]+1 < len(time):
            n = outside[-1]+1
            if abs(time[n]-time[n-1]-dt) > 1e-14:
                raise ValueError("missing recovery witness")
            expected = round((time[n]-run["load_step_s"])/dt)/200_000
        if expected != run["settling_s"]:
            raise ValueError("wrong settling time")

    # Trapezoidal residuals of stationary flux and mechanical momentum balances.
    j, b, psi = (.0045, .0018, .2826) if run["case"] in (1, 3) else (.009, .0054, .3454)
    w, theta, q = x["speed_rad_s"], x["angle_rad"], x["iq_a"]
    rotor = np.exp(2j*theta)
    dq = x["id_a"] + 1j*q
    current = rotor*dq
    voltage = x["alpha_v"] + 1j*x["beta_v"]
    flux = .05*current + psi*rotor
    residuals = {
        "flux_rate_v": rate(flux) + 1.5*mean(current) - voltage[k],
        "torque_nm": j*rate(w) + b*mean(w) + x["load_nm"][k] - 3*psi*mean(q),
        "speed_rad_s": rate(theta) - mean(w),
        "disturbance_nm": j*(314*q - .3*w + x["rho_rad_s2"]) + b*w
        + x["load_nm"] - 3*psi*q,
    }
    # Nominal 500 Hz decoupling, radial clipping and PI state in complex form.
    err = 1j*x["iq_ref_a"] - dq
    old = x["integral_d_v"] + 1j*x["integral_q_v"]
    trial = old + 1500*math.pi*dt*err
    demand = trial + 50*math.pi*err + 2j*w*(.05*dq + .314)
    limited = demand/np.maximum(1., abs(demand)*math.sqrt(3)/300)
    corrected = trial + (1-math.exp(-30*dt))*(limited-demand)
    residuals["pi_v"] = limited - x["vd_v"] - 1j*x["vq_v"]
    residuals["back_calculation_v"] = corrected[k] - old[k+1]
    residuals["hold_v"] = rotor*limited - voltage
    # Rearrange Eqs. 5, 8 and 11–12 without using the adapter's controller.
    e, v, h = x["ref_rad"]-theta, x["ref_rad_s"]-w, x["speed_hat_rad_s"]
    r, z = x["rho_hat_rad_s2"], x["z_rad_s2"]
    residuals["command_rad_s2"] = (
        314*x["iq_ref_a"] + r - x["ref_rad_s2"] - .3*w - z
        - 25*np.cbrt(160000*e) - 300*np.sign(v)*np.sqrt(abs(v))
    )
    residuals["integral_rad_s3"] = rate(z) - 920*np.sign(e[k]) - 440*np.sign(v[k])
    if run["controller"] != "cta":
        obs_q = x["iq_ref_a"] if run["observer_iq"] == "Fig 2 command" else q
        d = (w-h)[k]
        linear = run["controller"] == "modified"
        residuals["observer_rad_s2"] = (
            rate(h) - 314*obs_q[k] + .3*w[k] - r[k] - 100*np.sign(d)*np.sqrt(abs(d))
            - 30*linear*d
        )
        residuals["observer_rad_s3"] = rate(r) - 300*np.sign(d) - 50*linear*d
    maxima = {name: float(np.max(abs(value))) for name, value in residuals.items()}
    if not all(x < 1e-5 for x in maxima.values()):
        raise ValueError(f"independent residual exceeds budget {maxima}")
    return maxima


class LiuTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.probe = liu.probe()

    def test_flux_momentum_and_sampled_recurrence(self):
        self.assertEqual(len(self.probe["runs"]), 22)
        for name, run in self.probe["runs"].items():
            with self.subTest(run=name):
                audit_run(run)
                edges = run["targets"]
                if run["controller"] == "cta":
                    self.assertFalse(any("observer" in values for values in edges.values()))
                    self.assertNotIn("rho_hat_rad_s2", edges)
                else:
                    self.assertEqual("observer" in edges["iq_ref_a"], name.endswith("_fig2"))
                    self.assertEqual("observer" in edges["iq_a"], not name.endswith("_fig2"))
        # An alternative branch cannot be silently relabelled as Eq. 8.
        altered = self.probe["runs"]["t1_modified_fig2"] | {"observer_iq": "Eq 8 measured"}
        with self.assertRaisesRegex(ValueError, "independent residual"):
            audit_run(altered)

    def test_signed_controller_and_observer(self):
        # e=1/8, v=-4, d=-4. Test nonzero integrator and disturbance subtraction.
        state = PMSMState(0., -3., 5., 0.)
        ref = (.125, 1., 3.)
        mem = (-2., 9., 7.)
        iq, rates = liu.control(state, ref, mem, "modified")
        self.assertAlmostEqual(iq, .23600128709785484, places=13)
        self.assertAlmostEqual(rates[0], 480.)
        self.assertEqual(rates[1:], (-1256.5, -500.))
        _, standard = liu.control(state, ref, mem, "standard")
        self.assertEqual(standard, (rates[0], -1136.5, -300.))
        _, diagram = liu.control(state, ref, mem, "modified", True)
        self.assertAlmostEqual(diagram[1] - rates[1], 314. * (iq + 3.))
        self.assertEqual(liu.control(PMSMState(), (0.,)*3, (0.,)*3, "modified"),
                         (0., (0., 0., 0.)))
        with self.assertRaises(ValueError):
            liu.control(state, ref, mem, "unknown")

    def test_references(self):
        self.assertAlmostEqual(liu.reference(1, 5 * liu.HZ)[1], 7.895683520871486)
        self.assertAlmostEqual(liu.reference(2, 8 * liu.HZ)[0],
                               -math.tau * math.sin(math.pi / 5))
        before = liu.reference(3, 5 * liu.HZ - 1)
        self.assertEqual(before, (0., 0., 0.))
        self.assertEqual(liu.reference(4, 5 * liu.HZ), (0., 0., 30. * math.tau))
        self.assertAlmostEqual(liu.reference(3, 10 * liu.HZ)[0], math.tau, places=8)
        self.assertLess(liu.reference(3, 10 * liu.HZ)[2], -188.)
        self.assertLess(liu.reference(4, 13 * liu.HZ)[0], .00002)
        self.assertGreater(liu.reference(4, 13 * liu.HZ, True)[0], 4.)

    def test_filter_residual_and_si_timebase(self):
        for literal, edge in ((False, 5.), (True, 2.5)):
            for t in (1.1, 3., 5.7, 10.2, 13., 15.1):
                y, dy, ddy = liu.reference(3, int(round(200_000*t)), literal)
                u = math.tau * (int(t/edge) % 2)
                self.assertAlmostEqual(ddy + 11*dy + 30*y, 30*u, places=10)
        self.assertEqual(self.probe["settings"]["nominal_motor"]["pole_pairs"], 2)
        self.assertEqual(self.probe["settings"]["control_period_s"], 5e-6)

    def test_probe_and_load_epoch(self):
        result = self.probe
        for case in (1, 2, 3, 4):
            for law in ("cta", "standard", "modified"):
                run = result["runs"][f"t{case}_{law}"]
                trace = run["trace"]
                self.assertSetEqual(set(trace["columns"]), set(result["owners"]))
                i = trace["columns"].index
                rows = trace["samples"]
                event = 8. if case <= 2 else 13.
                k = next(j for j, row in enumerate(rows) if row[0] == event)
                self.assertGreater(k, 0)
                self.assertEqual((rows[k-1][i("load_nm")], rows[k][i("load_nm")]),
                                 (0., 3.) if case <= 2 else (3., .5))
                self.assertAlmostEqual(rows[k+1][0] - event, 5e-6)
                # The opposing load step increases speed error. Unloading decreases it.
                change = rows[k+1][i("speed_error_rad_s")] - rows[k][i("speed_error_rad_s")]
                j = .0045 if case in (1, 3) else .009
                self.assertAlmostEqual(change, (3. if case <= 2 else -2.5)*5e-6/j, delta=2e-7)

    def test_wrong_epoch_and_plant_rejected(self):
        with patch.object(liu, "inverse_park", return_value=(0., 0.)):
            with self.assertRaisesRegex(ValueError, "hold"):
                liu.probe()
        with patch.object(liu, "_advance_stationary", return_value=PMSMState()):
            with self.assertRaisesRegex(ValueError, "reference"):
                liu.probe()
