"""Exact VOR Fig4/Table5 anchors and bounded independent native cascade sweep."""

import argparse
import json
import math
import os
import platform
import secrets
from pathlib import Path

import numpy as np

from benchmarks import frontier_lisinski_mppc as li
from benchmarks import jakobeit_stratified as atom
from benchmarks import lisinski_fig6_load as old
from oeal import current_control
from oeal.models import pmsm

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/frontier_lisinski_mppc.py":
        "3144f9dda7578c02a94ee7d3b2da06001c84c5ba819760743eabde2a67789b72",
    "benchmarks/lisinski_fig6_load.py":
        "b2f21957be39abd575172b53f3312b705daa3a2b19679aa323549b8e532f988d",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
    "src/oeal/models/pmsm.py":
        "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/current_control.py":
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2",
}
TABLE5 = {
    "full_CCS": [1.6373e-5, 1.226e-6, 4.360e-6, .6489, .3595],
    "hybrid_CCS": [1.3125e-5, 1.266e-6, 3.328e-6, .4387, .2996],
}
N = 60000
DISPLAY_AMPLITUDE = 4 / (math.tau * 10)
# Independent hypotheses, no optimizing against measured metrics.
AMP = {"display_speed_bound": DISPLAY_AMPLITUDE, "literal_rad": .5}


def check_code():
    for name, mod in zip(PINS, (li, old, atom, pmsm, current_control), strict=True):
        path = ROOT / name
        if (Path(mod.__file__).resolve() != path or path.resolve() != path
                or li.sha(path.read_bytes()) != PINS[name]):
            raise ValueError("reviewed dependency differs: " + name)
    return li.sha(Path(__file__).read_bytes())


def reference(t, amplitude, phase):
    if not 0 <= t <= 6 or amplitude not in AMP.values() or phase not in ("cos_offset", "sine"):
        raise ValueError("invalid bounded reference")
    if t < .5:
        return 0., 0., 0.
    z = t - .5
    slope = 8 / 5.5
    f = 2 + slope * z
    phi = math.tau * (2 * z + .5 * slope * z * z)
    w = math.tau * f
    a = math.tau * slope
    if phase == "cos_offset":
        return (amplitude * (1 - math.cos(phi)), amplitude * w * math.sin(phi),
                amplitude * (a * math.sin(phi) + w*w * math.cos(phi)))
    return (amplitude * math.sin(phi), amplitude * w * math.cos(phi),
            amplitude * (a * math.cos(phi) - w*w * math.sin(phi)))


def ripple_windows(ref):
    # Conditional deterministic nonreversal acceleration windows, not source epochs.
    candidates = []
    for k in range(5000, N - 200, 200):
        w, a = ref[k:k + 200, 1:].T
        if np.all(w * a > 0) and (np.all(w > 0) or np.all(w < 0)):
            candidates.append(k)
    if len(candidates) < 10:
        raise ValueError("insufficient conditional ripple windows")
    return [candidates[i] for i in np.linspace(0, len(candidates)-1, 10, dtype=int)]


def run(j, mode, amp, ff, epoch, scale, phase="cos_offset", substeps=1, steps=N):
    if (j not in li.JS or mode not in TABLE5 or amp not in AMP or not isinstance(ff, bool)
            or epoch not in ("held_k1", "held_k2") or scale not in (1, 100)
            or phase not in ("cos_offset", "sine") or substeps not in (1, 2)
            or not 1 <= steps <= N or (mode == "hybrid_CCS" and scale != 1)):
        raise ValueError("unsupported bounded sweep branch")
    motor = pmsm.MotorParameters(li.R, li.L, li.L, li.FLUX, li.P, j, li.B)
    refs = np.array([reference(k*li.DT, AMP[amp], phase) for k in range(steps)])
    x = np.zeros(4)
    queue = np.zeros(2)
    zp = zs = 0.
    zi = np.zeros(2)
    rows = np.zeros((steps, 5))
    sat = frozen = current_over = speed_over = vr_clip = ir_clip = 0
    max_error = np.zeros(4)
    maxcost = max_voltage = 0.
    stop = None
    h = li.DT / substeps

    def deriv(n, v, load):
        return old.derivative(n, v, load, motor)

    def independent(n, v, load):
        return old.reference_deriv(n, v, load, j)

    for k, (theta_ref, wref, aref) in enumerate(refs):
        d, q, w, theta = x
        # Source inverse-model FF gains not printed: nominal J/B and torque constant branch.
        ff_w = wref if ff else 0.
        ff_q = (li.JS[1]*aref + li.B*wref)/li.KT if ff else 0.
        ep = theta_ref - theta
        kp = 150. if mode == "full_CCS" else 200.
        vr_clip += int(abs(kp*ep + zp + ff_w) > 50)
        wr, zp, f1 = old.limited_pi(ep, zp, kp, 8.3333, -50, 50, ff_w)
        es = wr - w
        ir_clip += int(abs(1.18*es + zs + ff_q) > 5)
        qref, zs, f2 = old.limited_pi(es, zs, 1.18, 8.3333, -5, 5, ff_q)
        frozen += int(f1) + int(f2)
        ref = np.array([0., qref])
        we = li.P*w
        if mode == "full_CCS":
            e = ref - x[:2]
            decouple = np.array([-we*li.L*q, we*(li.L*d + li.FLUX)])
            raw = scale*.2386*e + zi + decouple
            issued = np.array(current_control.radial_limit(*raw, 100.))
            clip = np.linalg.norm(raw-issued) > 1e-10
            for i in range(2):
                if not clip or e[i]*(raw[i]-issued[i]) <= 0:
                    zi[i] += scale*82.6772*li.DT*e[i]
                else:
                    frozen += 1
        else:
            pre = li.euler(x, queue, j, 0.)
            er = ref - (pre[:2] if epoch == "held_k1"
                        else li.euler(pre, queue, j, 0., frozen_speed=w)[:2])
            options = li.candidates(er)
            preds = [li.euler(pre, v, j, 0., frozen_speed=w)[:2] for v in options]
            costs = [float(np.sum((p-ref)**2)) for p in preds]
            issued = options[int(np.argmin(costs))]
            if k % 100 == 0:
                a, b = pre[:2]
                vt = np.array([li.R*a-we*li.L*b+li.L/li.DT*(ref[0]-a),
                               li.R*b+we*(li.L*a+li.FLUX)+li.L/li.DT*(ref[1]-b)])
                rc = [float(np.sum((v-vt)**2)*(li.DT/li.L)**2) for v in options]
                maxcost = max(maxcost, max(abs(c-r) for c, r in zip(costs, rc, strict=True)))
            clip = np.linalg.norm(issued) >= 99.999999
        sat += int(clip)
        max_voltage = max(max_voltage, float(np.linalg.norm(issued)))
        if max_voltage > 100 + 1e-9 or abs(wr) > 50 or abs(qref) > 5:
            raise ValueError("reference/voltage limit violation")
        applied, queue = queue, issued
        rows[k] = [theta_ref-theta, w, d, q, qref]
        current_over += int(abs(q) > 5)
        speed_over += int(abs(w) > 50)
        before = x
        for _ in range(substeps):
            x = old.rk(x, deriv, applied, 0., h)
        if k % 100 == 0:
            r = before
            for _ in range(4*substeps):
                r = old.rk(r, independent, applied, 0., h/4)
            max_error = np.maximum(max_error, abs(r-x))
        if not np.all(np.isfinite(x)) or math.hypot(*x[:2]) > 15 or abs(x[2]) > 100:
            stop = "conditional_state_guard"
            rows = rows[:k+1]
            break
    out = dict(J=j, mode=mode, amplitude_case=amp, amplitude_rad=AMP[amp],
               feedforward=ff, epoch=epoch, current_gain_scale=scale, phase=phase,
               substeps=substeps, controller_ticks=len(rows), native_rk4_steps=len(rows)*substeps,
               stop=stop, saturation_ticks=sat, pi_frozen=frozen,
               speed_reference_clip_ticks=vr_clip, current_reference_clip_ticks=ir_clip,
               actual_iq_above5_ticks=current_over, actual_speed_above50_ticks=speed_over,
               max_voltage_V=max_voltage, max_iq_A=float(np.max(abs(rows[:, 3]))),
               max_speed_rad_s=float(np.max(abs(rows[:, 1]))),
               independent_local_max_abs=max_error.tolist(), candidate_cost_max_delta=maxcost)
    if stop is None and steps == N:
        e2 = rows[:, 0]**2
        windows = ripple_windows(refs)
        q_ripple, w_ripple = [
            float(np.mean([np.ptp(rows[k:k+200, col]) for k in windows])) for col in (3, 1)
        ]
        out["conditional_metrics"] = [float(li.DT*np.sum(e2)),
            float(li.DT*np.sum(e2[:10000])), float(li.DT*np.sum(e2[-10000:])),
            q_ripple, w_ripple]
        out["conditional_window_ticks"] = windows
        out["source_metric_ratio_not_reproduction"] = [
            v/r for v, r in zip(out["conditional_metrics"], TABLE5[mode], strict=True)]
    return out


def inventory():
    # Main display-limited branch across all inertias, no-FF negative at nominal.
    cases = [(j,m,"display_speed_bound",True,"held_k1",100 if m=="full_CCS" else 1)
             for j in li.JS for m in TABLE5]
    cases += [(li.JS[1],m,a,ff,"held_k1",100 if m=="full_CCS" else 1)
              for m in TABLE5 for a,ff in (("display_speed_bound",False),("literal_rad",True))]
    cases += [(li.JS[1],"full_CCS","display_speed_bound",True,"held_k1",1),
              (li.JS[1],"hybrid_CCS","display_speed_bound",True,"held_k2",1)]
    extra = [(li.JS[1],m,"display_speed_bound",True,"held_k1",
              100 if m=="full_CCS" else 1,"sine",1) for m in TABLE5]
    extra += [(li.JS[1],m,"display_speed_bound",True,"held_k1",
              100 if m=="full_CCS" else 1,"cos_offset",2) for m in TABLE5]
    return cases + extra


def replay(pdf):
    code = check_code()
    li.source_identity(pdf)
    runs = [run(*c) for c in inventory()]
    return dict(doi=li.DOI, source_sha256=li.PDF_SHA, runner_sha256=code, core_pins=PINS,
                runtime=dict(python=platform.python_version(), numpy=np.__version__),
                source_fig4_page=11, source_axis_s=[0,6], source_initial_quiet_approx_s=.5,
                source_late_speed_display_abs_approx_rad_s=4,
                source_text_amplitude_untyped=.5, source_frequency_Hz=[2,10],
                source_table5_metric_order=["ISE_total","ISE_first1s","ISE_last1s",
                                             "iq_peak_to_peak_10x20ms","speed_peak_to_peak_10x20ms"],
                source_table5=TABLE5, source_chirp_law_unknown=True,
                source_feedforward_gain_and_normalization_unknown=True,
                source_ripple_windows_unknown=True, source_raw_measurements_available=False,
                conditional_reference_amplitudes_rad=AMP, rows=runs,
                original_scientific_acceptance=False, independent_hardware=False)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pdf", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    args = p.parse_args(argv)
    path = atom.checked_output(args.out, args.pdf.parent, args.verify_only)
    with atom.output_directory(path) as fd:
        result = replay(args.pdf)
        raw = (json.dumps(result, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()
        atom.checked_output(path, args.pdf.parent, args.verify_only)
        atom.same_parent(path, fd)
        if args.verify_only:
            with os.fdopen(os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW, dir_fd=fd), "rb") as f:
                if f.read() != raw:
                    raise ValueError("existing exact result differs")
            return
        name = ".lisinski-stage-"+secrets.token_hex(16)
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW
        stage = os.open(name, flags, 0o600, dir_fd=fd)
        try:
            atom.write_stage(stage, raw)
            atom.checked_output(path, args.pdf.parent, False)
            atom.same_parent(path, fd)
            os.link(name, path.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(name, dir_fd=fd)


if __name__ == "__main__":
    main()
