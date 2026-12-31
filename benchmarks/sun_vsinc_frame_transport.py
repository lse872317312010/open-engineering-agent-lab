"""Sun source-scoped stationary polarity transport discriminator, no author timing claim."""
from __future__ import annotations

import argparse
import cmath
import json
import math
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import sun_vsinc_native_scope as b

ROOT = Path(__file__).resolve().parents[1]
FROZEN_RUNNER = "019e3291596b8769c8a0f621b66d3eec4c0fbe281df8ff9349e4a360a53a041f"
FROZEN_RESULT = "c86b91d9a8a2d55e4c5239bee4f90c24eb984d7e2bff892c29a97ea1d7694c83"
FROZEN_BYTES = 60525
LABELS = ("transported_vsinc50", "transported_scalar_oracle")


def transport(w, sample_angle, act_angle):
    if not all(math.isfinite(x) for x in (w.real, w.imag, sample_angle, act_angle)):
        raise ValueError("nonfinite transport")
    return w * cmath.exp(1j * (sample_angle - act_angle))


def phase_polarities(current, theta):
    # Same host zero convention, independently inspect actual phase signs.
    currents = b.inverse_clarke(*b.inverse_park(current.real, current.imag, theta))
    return tuple(x >= 0 for x in currents)


def geometry(w, theta, true_next, future, predicted, act_angle):
    """All vectors compared in stationary frame; no feedback from true-next."""
    sampled = w * cmath.exp(1j * theta)
    transported = transport(w, theta, act_angle) * cmath.exp(1j * act_angle)
    untransported = w * cmath.exp(1j * act_angle)
    actual = true_next * cmath.exp(1j * future)
    pred = predicted * cmath.exp(1j * future)
    return dict(
        preservation_error=abs(transported - sampled),
        polarity_transition=abs(sampled - actual) > 1e-8,
        transported_mismatch=abs(transported - actual) > 1e-8,
        untransported_mismatch=abs(untransported - actual) > 1e-8,
        predicted_mismatch=abs(pred - actual) > 1e-8,
    )


def check_frozen(pdf, result):
    p = b.check_source(pdf)
    q = Path(result).absolute()
    if q.resolve() != q or not q.is_file() or q.stat().st_size != FROZEN_BYTES:
        raise ValueError("exact unlinked prior aggregate required")
    raw = q.read_bytes()
    if b.sha(raw) != FROZEN_RESULT:
        raise ValueError("prior result digest differs")
    if (Path(b.__file__).resolve() != ROOT / "benchmarks/sun_vsinc_native_scope.py"
            or b.sha(Path(b.__file__).read_bytes()) != FROZEN_RUNNER):
        raise ValueError("frozen runner digest differs")
    r = json.loads(raw)
    if (r["runner_sha256"] != FROZEN_RUNNER or r["source_sha256"] != b.PDF_SHA
            or r["dependencies"] != b.PINS or r["holds"] != 40500
            or r["original_numerical_acceptance"] or r["independent_hardware_acceptance"]):
        raise ValueError("frozen result identity differs")
    return p, r


def experiment(models, label):
    if label not in LABELS:
        raise ValueError("unreviewed branch")
    qref = 10.0 / (1.5 * b.P * b.PSI)
    i = z = 1j * qref
    v0 = complex(-b.WE * b.L * qref, b.R * qref + b.WE * b.PSI)
    active, _, _ = b.limit(v0 * cmath.exp(1j * b.THETA0))
    active_base = active
    f = -b.prior.ALPHA * v0
    lp = v0.real
    last_est = 0.
    wmodel = models["sun-w-basis-eq26"]
    obs = models["sun-eso-eq14-positive"]
    pred = models["sun-predict-eq19"]
    comp = models["sun-compensation-eq31-eq32-conditional"]
    counts = dict(wd_guard=0, estimate_clip=0, command_clip=0, applied_circle_excess=0,
                  polarity_transition=0, transported_mismatch=0, untransported_mismatch=0,
                  predicted_mismatch=0, rotation_only_untransported=0)
    max_preserve = max_native = max_basis = max_obs = max_command = max_comp = peak = 0.
    samples = []
    estimated = []
    stop = None
    for k in range(b.WARM + b.WINDOW):
        theta = b.THETA0 + b.WE * b.T * k
        phase = cmath.exp(1j * theta)
        w, err = b.basis(wmodel, theta, i)
        max_basis = max(max_basis, err)
        applied = active - .5 * w * phase
        volt = active / phase
        # Frozen positive Eq14/Eq19, old states and issued previous voltage.
        zs = []
        fs = []
        us = []
        for old, ff, meas, u, target in zip(
                (z.real, z.imag), (f.real, f.imag), (i.real, i.imag),
                (volt.real, volt.imag), (0., qref), strict=True):
            res = obs.step(dict(measured_i=meas, voltage=u),
                           dict(ihat=old, fhat=ff))["outputs"]
            nz, nf = res["i_est_next"], res["f_est_next"]
            e = old - meas
            max_obs = max(max_obs,
                          abs(nz - (old + b.T * (ff + b.prior.ALPHA*u - b.prior.B1*e))),
                          abs(nf - (ff - b.T*b.prior.B2*e))*b.T)
            uref = pred.step(dict(i_target=target, i_pred=nz, f_pred=nf))["outputs"]["u"]
            max_command = max(max_command,
                              abs(uref - (target-nz)/(b.T*b.prior.ALPHA) + nf/b.prior.ALPHA))
            zs.append(nz)
            fs.append(nf)
            us.append(uref)
        z, f, nominal = complex(*zs), complex(*fs), complex(*us)
        scalar = .5
        if label == "transported_vsinc50":
            uobs = (active_base / phase).real
            a = math.exp(-math.tau * 50 * b.T)
            lp = a * lp + (1-a) * uobs
            if abs(w.real) < .2:
                counts["wd_guard"] += 1
                scalar = last_est
            else:
                q = comp.step(dict(lowpass_d=lp, u_observed_d=uobs, wd=w.real,
                                   wq=w.imag, ud_ref=nominal.real,
                                   uq_ref=nominal.imag))["outputs"]
                raw = q["v"]
                max_comp = max(max_comp, abs(raw - (lp-uobs)/w.real))
                scalar = max(-b.V_EST_LIMIT, min(b.V_EST_LIMIT, raw))
                counts["estimate_clip"] += int(scalar != raw)
                last_est = scalar
        future = theta + b.WE*b.T
        # Boundary actuation matched to frozen baseline; sampled stationary vector
        # is unchanged by transport, no future sample is used for actuation.
        w_app = transport(w, theta, future)
        command = nominal + w_app*scalar
        act_next, clip, _ = b.limit(command * cmath.exp(1j*future))
        counts["command_clip"] += clip
        base_next = nominal * cmath.exp(1j*future)
        next_i, err = b.hold(i, theta, applied)
        max_native = max(max_native, err)
        counts["applied_circle_excess"] += int(abs(applied) > b.V_CAP)
        if not (math.isfinite(next_i.real) and math.isfinite(next_i.imag)):
            raise ValueError("nonfinite native endpoint")
        actual, _ = b.basis(wmodel, future, next_i)
        predicted, _ = b.basis(wmodel, future, z)
        geo = geometry(w, theta, actual, future, predicted, future)
        max_preserve = max(max_preserve, geo["preservation_error"])
        transition = phase_polarities(i, theta) != phase_polarities(next_i, future)
        if transition != geo["polarity_transition"]:
            raise ValueError("explicit phase sign transition differs from stationary basis")
        if geo["transported_mismatch"] != geo["polarity_transition"]:
            raise ValueError("stationary transport classification mismatch")
        for name in ("polarity_transition", "transported_mismatch",
                     "untransported_mismatch", "predicted_mismatch"):
            counts[name] += int(geo[name])
        counts["rotation_only_untransported"] += int(
            geo["untransported_mismatch"] and not geo["polarity_transition"])
        samples.append((i.real, i.imag, (i*phase).real))
        estimated.append(scalar)
        i = next_i
        peak = max(peak, abs(i))
        if abs(i) > b.I_LIMIT:
            stop = "conditional 15A endpoint guard"
            break
        active, active_base = act_next, base_next
    report = dict(label=label, load_Nm=10., holds=len(samples), stop=stop,
                  peak_current_A=peak, counts=counts, max_stationary_transport_error=max_preserve,
                  native_reference_max_A=max_native, basis_reference_max=max_basis,
                  observer_reference_max_A=max_obs, command_reference_max_V=max_command,
                  compensation_reference_max_V=max_comp)
    if stop is None and len(samples) == b.WARM+b.WINDOW:
        x = np.asarray(samples[-b.WINDOW:])
        v = np.asarray(estimated[-b.WINDOW:])
        report["primary"] = dict(
            dq_tracking_rms_A=float(np.sqrt(np.mean(x[:,0]**2+(x[:,1]-qref)**2))),
            phase_a=b.spectrum(x[:,2],coherent=True),
            next_command_estimate_mean_V=float(v.mean()),
            next_command_estimate_rms_V=float(np.sqrt(np.mean(v*v))))
        report["secondary"] = [b.spectrum(x[:n,2],coherent=False) for n in (937,938)]
    return report


def run(pdf, previous):
    p, r = check_frozen(pdf, previous)
    with tempfile.TemporaryDirectory(prefix="sun-frame-math-") as t:
        models = b.prior.load_models(p, Path(t)/"math")
        rows = [experiment(models,label) for label in LABELS]
    # Exact prior controls, never re-run. Only aggregate fields needed.
    prior = {}
    for row in r["rows"]:
        label = row["options"]["label"]
        if row["load_Nm"]==10 and label in (
                "ESO_start","VSINC_50","VSINC_50_predicted","oracle_scalar_sample"):
            prior[label] = dict(
                dq_tracking_rms_A=row["primary"]["dq_tracking_rms_A"],
                phase_thd_2_20_percent=row["primary"]["phase_a"]["thd_2_20_percent"],
                stationary_geometry_mismatch=row["counts"]["next_basis_vector_mismatch_hypothesis"])
    return dict(doi="10.1109/TIE.2025.3552258", source_sha256=b.PDF_SHA,
                frozen_result_sha256=FROZEN_RESULT, frozen_runner_sha256=FROZEN_RUNNER,
                runner_sha256=b.sha(Path(__file__).read_bytes()), rows=rows,
                prior_controls=prior, holds=sum(x["holds"] for x in rows),
                substeps=b.SUB*sum(x["holds"] for x in rows),
                scope=("Only new transported sampled-basis branches at prior conditional 400rpm "
                       "10Nm. Physical .5V polarity loss and scalar sharing remain hypotheses. "
                       "Actual next endpoint basis used only in diagnostics, not actuation. "
                       "Untransported/predicted geometry same new trajectory, not old controls. "
                       "No author timing, original controller, source waveform or hardware claim."),
                original_numerical_acceptance=False, independent_hardware_acceptance=False)


def main():
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument("--pdf", type=Path, required=True)
    arg.add_argument("--previous", type=Path, required=True)
    a = arg.parse_args()
    print(json.dumps(run(a.pdf,a.previous),sort_keys=True,indent=2,allow_nan=False))


if __name__ == "__main__":
    main()
