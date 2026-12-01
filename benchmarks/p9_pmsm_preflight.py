"""Probe Fig. 4 IPMSM parameter sensitivity using pinned motulator v0.5.0 and its schedule."""

import argparse
import csv
import hashlib
import json
import math
import sys
from pathlib import Path

COMMIT = "8734bea080dc7c62d79212d7178fcaf582e0fa8a"
TREE_SHA256 = "a67884bab6835504a2450992e75b3cac3cda9d0c8a2472972cf9b848ce3fdd88"
DOI = "10.1109/ECCE50734.2022.9947858"
CASES = ("stock", "gains", "paper")


def verify(root):
    paths = list((root / "motulator").rglob("*.py"))
    paths.append(root / "examples/drive/obs_vhz/plot_obs_vhz_ctrl_pmsm_2kw.py")
    h = hashlib.sha256()
    for p in sorted(paths):
        h.update(
            (
                p.relative_to(root).as_posix()
                + "\n"
                + hashlib.sha256(p.read_bytes()).hexdigest()
                + "\n"
            ).encode()
        )
    if h.hexdigest() != TREE_SHA256:
        raise ValueError("unexpected motulator source digest for this adapter")
    return paths[-1]


def simulate(case, root, example, output):
    import numpy as np
    import scipy

    if "motulator" in sys.modules and not Path(sys.modules["motulator"].__file__).is_relative_to(
        root
    ):
        raise RuntimeError("motulator already imported from another source")
    import motulator.drive.control.sm as control
    from motulator.drive import model
    from motulator.drive.utils import BaseValues, NominalValues, Sequence, SynchronousMachinePars

    # Initialize directly from the author's pinned example for the reference variant.
    if case == "stock":
        env = {}
        setup = example.read_text().split("sim.simulate(t_stop=8)")[0]
        exec(compile(setup, str(example), "exec"), env)
        base, par, cfg, ctrl, mdl, sim = (
            env[k] for k in ("base", "par", "cfg", "ctrl", "mdl", "sim")
        )
    else:
        nom = NominalValues(U=370, I=4.3, f=75, P=2.2e3, tau=14)
        base = BaseValues.from_nominal(nom, n_p=3)
        par = SynchronousMachinePars(
            n_p=3, R_s=3.6, L_d=0.036, L_q=0.051, psi_f=0.55 if case == "paper" else 0.545
        )
        mdl = model.Drive(
            model.VoltageSourceConverter(u_dc=540),
            model.SynchronousMachine(par),
            model.StiffMechanicalSystem(J=0.015),
        )
        cfg = control.ObserverBasedVHzControlCfg(par, max_i_s=1.5 * base.i)
        ctrl = control.ObserverBasedVHzControl(par, cfg, T_s=250e-6)
        cfg.k_tau = 3.0
        ctrl.observer.zeta_inf = 0.7
        if case == "paper":
            # Eq. (4): fixed positive x-axis flux. Eq. (5): use filtered estimated torque unchanged.
            def constant_flux(fbk, ref):
                ref.psi_s = base.psi
                return ref

            ctrl.flux_torque_reference = constant_flux
        ctrl.ref.w_m = Sequence(np.arange(9), np.array([0, 0, 1, 1, 0, -1, -1, 0, 0]) * base.w)
        mdl.mechanics.tau_L = Sequence([0, 1, 1, 7, 7, 8], np.array([0, 0, 1, 1, 0, 0]) * nom.tau)
        sim = model.Simulation(mdl, ctrl)

    sim.simulate(t_stop=8)
    machine = mdl.machine.data
    fbk, ref = ctrl.data.fbk, ctrl.data.ref
    t = np.arange(8001) * 0.001
    if abs(machine.t[-1] - 8) > 0.000251 or ref.t[-1] < 7.99974:
        raise ValueError("solver stopped before 8 s")
    # Use the sampled controller records at the coincident tick; hold the last command at 8 s.
    ix = np.minimum(np.arange(8001) * 4, len(ref.t) - 1)
    if np.max(abs(ref.t[ix[:-1]] - t[:-1])) > 1e-9:
        raise ValueError("unexpected control sampling grid")

    def plant(v):
        return np.interp(t, machine.t, v)

    actual_angle = plant(np.unwrap(machine.theta_m))
    control_angle = fbk.theta_s[ix]
    delta_deg = np.degrees(np.angle(np.exp(1j * (control_angle - actual_angle))))
    signals = dict(
        t_s=t,
        w_ref_pu=ref.w_m[ix] / base.w,
        w_m_pu=plant(machine.w_m) / base.w,
        tau_load_pu=mdl.mechanics.tau_L(t) / base.tau,
        tau_em_pu=plant(machine.tau_M) / base.tau,
        tau_est_pu=fbk.tau_M[ix] / base.tau,
        i_x_pu=fbk.i_s.real[ix] / base.i,
        i_y_pu=fbk.i_s.imag[ix] / base.i,
        flux_pu=plant(abs(machine.psi_s)) / base.psi,
        flux_est_pu=abs(fbk.psi_s[ix]) / base.psi,
        flux_ref_pu=ref.psi_s[ix] / base.psi,
        delta_deg=delta_deg,
        delta_est_deg=np.degrees(fbk.delta[ix]),
        delta_act_deg=np.degrees(np.angle(plant(machine.psi_s))),
        id_pu=plant(machine.i_s.real) / base.i,
        iq_pu=plant(machine.i_s.imag) / base.i,
        voltage_pu=abs(fbk.u_s[ix]) / base.u,
    )
    if any(not np.isfinite(v).all() for v in signals.values()):
        raise ValueError("nonfinite figure trace")
    dest = output / case
    dest.mkdir(parents=True, exist_ok=True)
    with (dest / "trace.csv").open("w") as f:
        writer = csv.writer(f)
        writer.writerow(signals)
        writer.writerows(zip(*signals.values(), strict=True))
    error = signals["w_m_pu"] - signals["w_ref_pu"]
    metrics = dict(
        speed_rms_pu=float(np.sqrt(np.mean(error**2))),
        peak_abs_speed_error_pu=float(max(abs(error))),
        peak_current_pu=float(max(np.hypot(signals["i_x_pu"], signals["i_y_pu"]))),
        peak_torque_pu=float(max(abs(signals["tau_em_pu"]))),
        flux_reference_min_pu=float(min(signals["flux_ref_pu"])),
        flux_reference_max_pu=float(max(signals["flux_ref_pu"])),
    )
    result = dict(
        case=case,
        k_omega=float(cfg.k_tau),
        zeta_inf=ctrl.observer.zeta_inf,
        psi_f_wb=par.psi_f,
        flux_policy="constant_1pu" if case == "paper" else "upstream_mtpa_voltage_limit",
        metrics=metrics,
        sampling_s=0.00025,
        output_step_s=0.001,
        records=len(t),
        base_voltage_v=base.u,
        base_peak_current_a=base.i,
        base_flux_wb=base.psi,
        base_torque_nm=base.tau,
        numpy_version=np.__version__,
        scipy_version=scipy.__version__,
        trace_sha256=hashlib.sha256((dest / "trace.csv").read_bytes()).hexdigest(),
    )
    (dest / "metrics.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    return result


def summarize(output):
    variants = [json.loads((output / c / "metrics.json").read_bytes()) for c in CASES]
    with (output / "paper/trace.csv").open() as f:
        ref = list(csv.DictReader(f))
    changes = []
    for c in ("stock", "gains"):
        with (output / c / "trace.csv").open() as f:
            rows = list(csv.DictReader(f))
        stats = {}
        for key in ("w_m_pu", "tau_em_pu", "i_x_pu", "i_y_pu", "flux_pu"):
            d = [float(a[key]) - float(b[key]) for a, b in zip(rows, ref, strict=True)]
            stats[key] = dict(
                rms=math.sqrt(math.fsum(x * x for x in d) / len(d)), max_abs=max(map(abs, d))
            )
        changes.append(dict(relative_to="paper", case=c, differences=stats))
    result = dict(
        schema="oeal.p9-pmsm-preflight.v1",
        doi=DOI,
        source_commit=COMMIT,
        python_source_digest=TREE_SHA256,
        variants=variants,
        comparisons=changes,
    )
    (output / "preflight.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--upstream", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--case", choices=CASES)
    args = p.parse_args()
    upstream = args.upstream.resolve()
    example = verify(upstream)
    sys.path.insert(0, str(upstream))
    for case in (args.case,) if args.case else CASES:
        simulate(case, upstream, example, args.output)
    if not args.case:
        summarize(args.output)
