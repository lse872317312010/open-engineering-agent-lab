"""One small, archive-free diagnostic in a fresh process per paper."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

from benchmarks.track_e import evidence
from experiments.track_e_crosschecks.archive_audit import digest
from oeal.studies import stream


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def prefix(trace):
    return dict(rows=len(trace["samples"]), semantics=trace["sample_semantics"],
                sha256=digest(evidence._csv(trace)))


def zhang(lean):
    import sampled

    cases, csv = {}, {}
    for key in ("100_ip", "056_ipf"):
        a = sampled.native(key, "diff", 0., 1, count=180)
        b = sampled.analytic(key, "diff", 0., 1, count=180)
        wrong = sampled.analytic(key, "diff", 0., 0, count=180)
        # Compare all 13 columns, then quantify only the motor-speed contrast.
        np.testing.assert_allclose(a, b, atol=sampled.CHECK_LIMIT, rtol=0)
        gap = float(np.max(abs(a[:, 3] - wrong[:, 3])))
        require(gap > .01, "delay change not detected")
        path = f"zhang/output/native/{key}/zhang/{key}_delayed.csv"
        csv[path] = prefix(stream(sampled.COLUMNS, a, "control_ticks_and_endpoint"))
        cases[key] = dict(rows=len(a), max_abs_by_column=dict(zip(
            sampled.COLUMNS, np.max(abs(a-b), axis=0).tolist(), strict=True)),
            no_delay_gap_rad_s=gap)
    result = dict(cases=cases, csv_prefixes=csv, period_s=sampled.H, integration_s=sampled.DT,
                  input="50 rad/s, ideal torque, unloaded, backward speed, one tick delay")
    if lean:
        import zproof

        result["lean"] = zproof.checked()
    return result


def startup(run):
    import diagnostics
    import probe

    # Reuse the original two-level driver. Its short branch stops at 240 ticks.
    patch = probe.HERE / "feedback.patch"
    require(probe.sha(patch) == probe.PATCH, "unreviewed feedback delta")
    old = probe.HERE.parent / "legacy/audit"
    with tempfile.TemporaryDirectory() as tmp:
        driver = Path(tmp) / "liu_sensed.py"
        subprocess.run(["patch", "--batch", "-s", "-o", driver, old / "liu_drive.py"],
                       input=patch.read_bytes(), cwd=tmp, check=True)
        require(probe.sha(driver) == probe.DRIVER, "unreviewed Liu driver")
        sys.path[:0] = [tmp, str(old)]
        import liu_sensed

        config = liu_sensed.inputs("t1_modified", run)
        trace, gates = liu_sensed.simulate(config, short=True)
        x = dict(zip(trace["columns"], np.asarray(trace["samples"]).T, strict=True))
        ticks = np.arange(240)
        require(np.array_equal(x["time_s"], ticks / diagnostics.HZ), "startup clock")
        csv = {"liu/native/liu/t1_modified.csv": prefix(trace),
               "liu/native/liu/t1_modified_gates.csv": prefix(gates)}
        return csv, dict(rows=len(ticks), gate_intervals=len(gates["samples"]),
                    input="test 1 modified, two-level PWM, secant feedback from rest",
                    residuals=diagnostics.signals(x, ticks, config))


def liu(lean):
    import diagnostics

    from benchmarks.track_e import liu as law

    # Read a local native averaged-drive event. The secant is an offline readout.
    run = law._run((1, "modified", False, False, False))
    trace = run["trace"]
    x = dict(zip(trace["columns"], np.asarray(trace["samples"]).T, strict=True))
    ticks = np.rint(x["time_s"] * diagnostics.HZ).astype(int)
    x["measured_speed_rad_s"] = np.diff(x["angle_rad"], prepend=np.nan) / diagnostics.D
    check = diagnostics.shock(x, ticks, run)
    rejected = []
    for field, value, reason in (("measured_speed_rad_s", x["speed_rad_s"],
                                  "opposing half impulse"),
                                 ("load_nm", -x["load_nm"], "load sign")):
        try:
            diagnostics.shock(x | {field: value}, ticks, run)
        except ValueError as error:
            require(str(error) == reason, str(error))
            rejected.append(reason)
    require(len(rejected) == 2, "speed or load substitution accepted")
    csv, initial = startup(run)
    result = dict(rows=len(ticks), period_s=diagnostics.D, load_step_s=run["load_step_s"],
                  input="test 1 modified, local equilibrium, averaged drive, offline secant",
                  rejected=rejected, shock=check, separate_startup=initial, csv_prefixes=csv)
    if lean:
        import proof

        result["lean"] = proof.receipt()
    return result


def wang(lean):
    import wang_timing as timing
    from observer import check

    direct = timing.run_joint(timing.M, timing.C, timing.J)["samples"][:, :10]
    np.testing.assert_array_equal(direct, timing.simulate()[0])
    policy = timing.POLICIES["mo_latest"]
    packet = timing.simulate(policy)
    stats = timing.inspect(policy, packet, direct)
    require(stats["mismatched_frame_ticks"] == 30, "mixed frame count")
    # The normalized Eq. 28 counterexample prescribes the true disturbance.
    constant = list(check.rows(True))
    require(all(r[6:9] == ["0", "-1", "-1"] for r in constant), "observer port")
    csv = {}
    for key, cols, data in (("direct_state", timing.STATES, direct),
                            ("mo_latest_state", timing.STATES, packet[0]),
                            ("mo_latest_read", timing.DISPATCH, packet[1]),
                            ("mo_latest_packets", timing.PACKETS, packet[2])):
        kind = "control_ticks_and_endpoint" if key.endswith("state") else "solver_samples"
        csv[f"wang/evidence/wang/{key}.csv"] = prefix(stream(cols, data, kind))
    result = dict(input="OEAL FOC, motor first, latest packets. Separate imposed input",
                  csv_prefixes=csv,
                  control_ns=timing.U, frame_ns=timing.H, transmission_ns=timing.L,
                  rows=len(direct), mismatched_frame_ticks=stats["mismatched_frame_ticks"],
                  first_motor_read_us=stats["first_motor_read_us"], checks=stats["checks"],
                  observer_columns=check.HEAD,
                  balanced_example=constant[4])
    if lean:
        result["lean"] = dict(timing=timing.lean_audit(), observer=check.proof())
    return result


def kahsay(lean):
    import native
    import transfer

    from benchmarks.track_e import kahsay as k

    # One selected f7 condition, including the load edge. Fig. 9b is calibration.
    t2 = k.T2_CASES[0]
    rows = native.integrate(t2, k.F7, "p90", .2)
    request, load, _ = transfer.separated(t2, k.F7, k.P, .2)
    y = rows[:, 5:9]
    positive = np.max(abs(y-request-load), axis=0)
    negative = float(np.max(abs(y-request+load)))
    require(max(positive) < 1e-6 and negative > 1., "transfer or load polarity")
    trace = stream(k.COLUMNS + k.EST, rows, "solver_samples")
    csv = {"kahsay/output/study/kahsay/f7_p90_1x.csv": prefix(trace)}
    result = dict(csv_prefixes=csv, rows=len(y), period_s=k.DT, t2_s=t2, tau_s=.2,
                  load_step_s=k.DT*k.EVENT,
                  input="f7, p90, normalized joint, conditional one-pole command",
                  max_abs_pu=dict(zip(("motor_speed", "load_speed", "shaft_torque", "drive_torque"),
                                      positive.tolist(), strict=True)),
                  reversed_load_gap_pu=negative)
    if lean:
        import replay

        result["lean"] = replay.lean()
    return result


if __name__ == "__main__":
    name = sys.argv[1]
    origin = evidence.provenance(name)
    fn = {"zhang": zhang, "liu": liu, "wang": wang, "kahsay": kahsay}[name]
    sample = fn("--lean" in sys.argv)
    print(json.dumps(dict(doi=evidence.PAPERS[name].DOI, adapter_base=origin["base"],
                          sample=sample), allow_nan=False))
