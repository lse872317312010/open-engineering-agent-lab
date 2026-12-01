"""Apply the pinned motulator V/Hz controller to a measured three-phase target port."""

import math
import sys
from pathlib import Path
from types import SimpleNamespace

from p9_pmsm_preflight import COMMIT, DOI, TREE_SHA256, verify


def _read_upstream(root):
    root = Path(root).resolve(strict=True)
    verify(root)
    for name, module in tuple(sys.modules.items()):
        if name == "motulator" or name.startswith("motulator."):
            origin = getattr(module, "__file__", None)
            if not origin or not Path(origin).resolve().is_relative_to(root / "motulator"):
                raise RuntimeError(f"{name} already imported outside verified motulator source")
    sys.path.insert(0, str(root))
    try:
        from motulator.common.utils import abc2complex
        from motulator.drive.control.sm import ObserverBasedVHzControl, ObserverBasedVHzControlCfg
        from motulator.drive.utils import SynchronousMachinePars
    finally:
        sys.path.pop(0)
    return abc2complex, ObserverBasedVHzControl, ObserverBasedVHzControlCfg, SynchronousMachinePars


class TargetVHz:
    """One tick reads simultaneous phase currents, DC bus and mechanical speed reference."""

    def __init__(self, control, abc_to_complex, gain_policy, formula_gain):
        self.control = control
        self._abc_to_complex = abc_to_complex
        self._reference_elec_rad_s = 0.0
        control.ref.w_m = lambda t: self._reference_elec_rad_s
        self.diagnostics = {}
        self.config = {
            "doi": DOI,
            "upstream_commit": COMMIT,
            "source_tree_sha256": TREE_SHA256,
            "gain_policy": gain_policy,
            "pole_pairs": control.par.n_p,
            "resistance_ohm": control.par.R_s,
            "ld_h": control.par.L_d,
            "lq_h": control.par.L_q,
            "pm_wb": control.par.psi_f,
            "ts_s": control.T_s,
            "psi_ref_wb": control.par.psi_f,
            "k_omega_per_nm_s": float(control.cfg.k_tau),
            "target_formula_gain_per_nm_s": float(formula_gain),
            "alpha_psi_rad_s": float(control.cfg.alpha_psi),
            "alpha_f_rad_s": float(control.cfg.alpha_f),
            "alpha_o_rad_s": float(control.observer.alpha_o),
            "zeta_inf": control.observer.zeta_inf,
            "initial_assumed_electrical_angle_rad": float(control.theta_s),
            "initial_assumed_load_angle_rad": float(control.observer.est.delta),
            "initial_flux_estimate_wb": float(control.observer.est.psi_s),
            "initial_filtered_estimated_torque_nm": float(control.ref.tau_M),
            "current_trip_owned_by_plant_runner": True,
        }

    def step(self, *, i_abc_a, dc_bus_v, speed_ref_rad_s):
        phases = tuple(i_abc_a)
        if len(phases) != 3 or not all(math.isfinite(i) for i in phases):
            raise ValueError("three finite simultaneous phase currents required")
        if not math.isfinite(dc_bus_v) or dc_bus_v <= 0 or not math.isfinite(speed_ref_rad_s):
            raise ValueError("positive measured bus voltage and finite speed reference required")
        ctrl = self.control
        self._reference_elec_rad_s = speed_ref_rad_s * ctrl.par.n_p
        # This is the upstream DriveControlSystem.get_electrical_measurements port.
        # At tick k the source PWM estimates voltage using commands from k-1 and k-2.
        # The plant runner owns the independent physical one-tick duty hold.
        fbk = SimpleNamespace(
            i_ss=self._abc_to_complex(phases),
            u_dc=dc_bus_v,
            u_ss=ctrl.pwm.get_realized_voltage(),
        )
        fbk = ctrl.observer.output(fbk)
        ref = ctrl.output(fbk)
        ctrl.update(fbk, ref)
        duty = tuple(float(x) for x in ref.d_abc)
        self.diagnostics = {
            "theta_s_elec_rad": float(fbk.theta_s),
            "psi_est_wb": float(abs(fbk.psi_s)),
            "tau_est_nm": float(fbk.tau_M),
            "w_s_elec_rad_s": float(fbk.w_s),
            "observer_u_alpha_v": float(fbk.u_ss.real),
            "observer_u_beta_v": float(fbk.u_ss.imag),
            "delta_est_rad": float(fbk.delta),
            "psi_ref_wb": float(ref.psi_s),
        }
        if not all(math.isfinite(x) for x in self.diagnostics.values()) or not all(
            0 <= x <= 1 for x in duty
        ):
            raise ValueError("nonfinite observer output or invalid bridge command")
        return duty


def candidate(
    upstream,
    *,
    ts_s,
    resistance_ohm,
    ld_h,
    lq_h,
    pm_wb,
    pole_pairs,
    current_limit_a,
    gain_policy="paper",
):
    """Build either the unretuned paper kω or the authors' target-parameter gain rule."""
    positive = (ts_s, resistance_ohm, ld_h, lq_h, pm_wb, current_limit_a)
    if not all(math.isfinite(x) and x > 0 for x in positive):
        raise ValueError("positive finite target parameters required")
    if isinstance(pole_pairs, bool) or not isinstance(pole_pairs, int) or pole_pairs < 1:
        raise ValueError("positive integer pole pair count required")
    if gain_policy not in ("paper", "target_formula"):
        raise ValueError(f"unknown damping gain policy: {gain_policy}")
    transform, control_type, config_type, params_type = _read_upstream(upstream)
    par = params_type(n_p=pole_pairs, R_s=resistance_ohm, L_d=ld_h, L_q=lq_h, psi_f=pm_wb)
    cfg = config_type(par, max_i_s=current_limit_a)
    ctrl = control_type(par, cfg, T_s=ts_s)
    formula_gain = cfg.k_tau
    if gain_policy == "paper":
        cfg.k_tau = 3.0
    ctrl.observer.zeta_inf = 0.7

    def fixed_flux(fbk, ref):
        # With a fixed operating flux, Eq. (5) uses the filtered torque directly.
        # There is no stator-current clamp in this paper controller.
        ref.psi_s = pm_wb
        return ref

    ctrl.flux_torque_reference = fixed_flux
    return TargetVHz(ctrl, transform, gain_policy, formula_gain)
