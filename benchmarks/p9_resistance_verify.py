"""Reconstruct the fixture, gate drivers, measurements, flux observer and closed-loop scores."""

import argparse
import json
from pathlib import Path

import numpy as np
from p9_deadtime_bridge import PROTOCOL, SPEC
from p9_pitch_verify import audit_flux_equation
from p9_resistance_experiment import ACTUATION_FILE, compensation_matrix, matrix
from p9_target_verify import PERIOD, TABLE_SHA, field_reader, stationary
from p9_tracking_plan import digest
from p9_tracking_verify import checked


def read(path):
    return json.loads(path.read_bytes())


def cols(data, pattern):
    return np.column_stack([data[pattern.format(p=p)] for p in "abc"])


def mask(bits):
    return np.column_stack([(bits >> i) & 1 for i in (2, 1, 0)])


def adc(phase, bus):
    return np.clip(np.rint(phase * 1024), -2048, 2047) / 1024, np.clip(
        np.rint(bus * 4096 / 20), 0, 4095
    ) * 20 / 4096


def artifacts(root, score):
    archives = []
    for n in ("signals", "edges"):
        path = root / (n + ".npz")
        if digest(path) != score[n + "_sha256"]:
            raise ValueError("raw evidence digest differs: " + str(path))
        with np.load(path, allow_pickle=False) as src:
            archives.append({k: src[k] for k in src.files})
    return archives


def check_edges(w, e, blank_ns):
    end = e["end_s"]
    start = np.r_[0.0, end[:-1]]
    k = e["tick"].astype(int)
    if np.any(end <= start) or np.any((np.diff(k) < 0) | (np.diff(k) > 1)):
        raise ValueError("non-monotone switching or control clock")
    n = len(w["tick"]) - 1
    # A domain stop can leave a partial next period in the raw event stream.
    closed = k < n
    idx = np.flatnonzero(np.r_[np.diff(k) != 0, True] & closed)
    checked("control period endpoints", end[idx], w["t_s"][1:])
    cmd, blank, pole = (mask(e[key]) for key in ("command_bits", "blank_bits", "pole_bits"))
    expect = np.zeros_like(blank)
    for j in range(3):
        transitions = np.r_[False, np.diff(cmd[:, j]) != 0]
        last = np.maximum.accumulate(np.where(transitions, start, -1.0))
        expect[:, j] = (start + end) / 2 < last + blank_ns * 1e-9
    checked("complementary turn-on delays", blank, expect, 0)
    current = cols(e, "i{p}_a")
    earlier = np.vstack(([0.0, 0.0, 0.0], current[:-1]))
    expected_poles = np.where(blank & (earlier != 0), earlier < 0, cmd)
    checked("diode conduction during blanking", pole, expected_poles, 0)

    def integrate(values):
        return np.bincount(k, weights=values, minlength=n)[:n]

    durations = end - start
    counts = np.diff(np.r_[0.0, np.rint(end * SPEC["timer_hz"])])
    for j, p in enumerate("abc"):
        checked(
            "terminal comparator counters",
            integrate(counts * pole[:, j]),
            w["pole_duty_" + p][1:] * (PERIOD * SPEC["timer_hz"]),
            1e-8,
        )
        checked(
            "requested carrier integration",
            integrate(durations * cmd[:, j]) / PERIOD,
            np.rint(w["applied_duty_" + p][1:] * 4096) / 4096,
            2e-10,
        )
    voltage = stationary(pole.astype(float)) * e["bus_mid_v"] * durations / PERIOD
    checked(
        "integrated physical terminal voltage",
        integrate(voltage.real) + 1j * integrate(voltage.imag),
        w["v_alpha_v"][1:] + 1j * w["v_beta_v"][1:],
        2e-9,
    )
    checked("ADC sampling location currents", current[idx], cols(w, "i_{p}_a")[1:])
    checked("DC link endpoints", e["bus_v"][idx], w["bus_v"][1:])
    checked("winding endpoints", e["winding_c"][idx], w["winding_c"][1:])
    checked(
        "thermal resistance law", w["resistance_ohm"], 0.300 * (1 + 0.00393 * (w["winding_c"] - 25))
    )
    checked(
        "actuation latency", cols(w, "applied_duty_{p}")[1:], cols(w, "requested_duty_{p}")[:-1]
    )
    checked("DC energy closure", w["dc_balance_j"], 0, 1e-8)
    checked("thermal energy closure", w["thermal_balance_j"], 0, 1e-7)
    return dict(
        segments=len(k),
        crossings=int(np.count_nonzero(blank & (earlier * current < 0))),
        peak_phase_a=float(abs(current).max()),
        peak_bus_v=float(max(10.8, e["bus_v"].max())),
    )


def check_fixture(root, fit):
    w, e = artifacts(root, fit)
    checked("fixed shaft speed", w["speed_rad_s"], 0, 0)
    checked("fixed shaft position", w["theta_rad"], np.deg2rad(7.5))
    edges = check_edges(w, e, fit["deadtime_ns"])
    phase, bus = adc(cols(w, "i_{p}_a"), w["bus_v"])
    v = (bus[1:] + bus[:-1]) / 2
    i = stationary((phase[:-1] + phase[1:]) / 2)
    cmd = stationary(np.rint(cols(w, "applied_duty_{p}")[1:] * 4096) / 4096) * v
    terminal = stationary(cols(w, "pole_duty_{p}")[1:]) * v
    polarity = stationary(np.sign(phase[:-1] + phase[1:])) * v
    averaged = np.array(
        [np.mean(x.reshape(6, 500)[:, -160:], axis=1) for x in (i, cmd, terminal, polarity)]
    )
    x, u, y, h = averaged
    for j, row in enumerate(fit["samples"]):
        for a, name in zip(
            averaged, ("current_ab_a", "command_ab_v", "pole_ab_v", "polarity_ab_v"), strict=True
        ):
            checked("plateau electrical mean", a[j], complex(*row[name]))

    # Regress both Cartesian intercepts explicitly. The two held-out levels never enter the design.
    def design(a, b=None):
        columns = [
            np.r_[a.real, a.imag],
            np.r_[np.ones(len(a)), np.zeros(len(a))],
            np.r_[np.zeros(len(a)), np.ones(len(a))],
        ]
        if b is not None:
            columns.append(np.r_[b.real, b.imag])
        return np.column_stack(columns)

    def fit4(v, extra):
        return np.linalg.lstsq(
            design(x[:4], h[:4] if extra else None), np.r_[v[:4].real, v[:4].imag], rcond=None
        )[0]

    rp, ra, rj = fit4(y, False), fit4(u, False), fit4(u, True)
    checked("pole fit resistance", fit["pole_resistance_ohm"], rp[0])
    checked("apparent resistance", fit["command_apparent_ohm"], ra[0])
    checked(
        "command fit resistance and blanking",
        [fit["joint_resistance_ohm"], fit["joint_deadtime_s"]],
        [rj[0], rj[-1] * PERIOD],
    )
    checked(
        "held-out pole residual",
        fit["validation_pole_error_v"],
        max(abs(y[4:] - rp[0] * x[4:] - complex(*rp[1:3]))),
    )
    checked(
        "held-out command residual",
        fit["validation_joint_error_v"],
        max(abs(u[4:] - rj[0] * x[4:] - rj[-1] * h[4:] - complex(*rj[1:3]))),
    )
    return edges


def inspect(folder, score, fit, zero, field):
    w, e = artifacts(folder, score)
    edges = check_edges(w, e, score["deadtime_ns"])
    for key in ("peak_phase_a", "peak_bus_v"):
        checked(key, score[key], edges[key])
    if edges["crossings"] != score["zero_cross_blank_phases"]:
        raise ValueError("diode polarity crossing count differs")
    phase = cols(w, "i_{p}_a")
    theta = w["theta_rad"]
    n = len(theta) - 1
    checked("uniform clock", w["t_s"], np.arange(n + 1) * PERIOD)
    measured, bus = adc(phase[:-1], w["bus_v"][:-1])
    checked("phase ADC codes", cols(w, "adc_{p}_a")[1:], measured)
    checked("bus ADC code", w["adc_bus_v"][1:], bus)
    code = np.rint(theta[:-1] / (2 * np.pi) * 16384) % 16384
    centers = code * (2 * np.pi / 16384)
    checked("shaft angle codes", w["code_angle_rad"][1:], centers)
    applied = np.rint(cols(w, "applied_duty_{p}")[1:-1] * 4096) / 4096
    method = score["method"]
    if method.endswith("_pole"):
        duty = cols(w, "pole_duty_{p}")[1:-1]
    elif method == "fitted_sign":
        duty = applied - fit["joint_deadtime_s"] / PERIOD * np.sign(measured[1:] + measured[:-1])
    else:
        duty = applied
    checked("latched previous interval voltage channel", cols(w, "observed_duty_{p}")[2:], duty)
    voltage = stationary(duty) * (bus[:-1] + bus[1:]) / 2
    checked("voltage from sensors", w["recon_alpha_v"][2:] + 1j * w["recon_beta_v"][2:], voltage)
    r = (
        0.315
        if method.startswith("prior")
        else fit["joint_resistance_ohm"]
        if method == "fitted_sign"
        else fit["pole_resistance_ohm"]
    )
    checked("resistance assigned to observer", score["observer_resistance_ohm"], r)
    residual = audit_flux_equation(
        w, field, zero, stationary(measured), voltage, r, 1.0, code, centers
    )
    angle = w["encoder_angle_rad"][1:]
    frame = zero + 4 * angle
    vec = (w["vd_command_v"][1:] + 1j * w["vq_command_v"][1:]) * np.exp(1j * frame)
    vec *= np.minimum(1.0, bus / np.sqrt(3) / np.maximum(abs(vec), 1e-100))
    abc = np.column_stack(
        [np.real(vec * np.exp(-1j * a)) for a in (0.0, 2 * np.pi / 3, -2 * np.pi / 3)]
    )
    expected = np.clip(
        0.5 + (abc - (abc.max(axis=1) + abc.min(axis=1))[:, None] / 2) / bus[:, None], 0, 1
    )
    if method == "compensated_pole":
        expected = np.clip(expected + fit["joint_deadtime_s"] / PERIOD * np.sign(measured), 0, 1)
    checked(
        "actuator compensation and modulation", cols(w, "requested_duty_{p}")[1:], expected, 2e-12
    )
    dq = stationary(phase) * np.exp(-1j * (zero + 4 * theta))
    flux, torque = field(theta, dq.real, dq.imag)
    checked("independent flux", w["flux_alpha_wb"] + 1j * w["flux_beta_wb"], flux)
    checked("independent torque", w["torque_nm"], torque)
    t = w["t_s"]
    ref = score["direction"] * 0.03 * (1 - np.cos(np.pi * np.minimum(t / 0.024, 1))) / 2
    checked("fixed reference", w["speed_ref_rad_s"], ref)
    load = (
        score["direction"]
        * score["load_nm"]
        * (1 - np.cos(np.pi * np.clip((t[:-1] - 0.0075) / 0.0025, 0, 1)))
        / 2
    )
    checked("signed load", w["load_nm"][1:], load)
    for category, skip in (("hold", 600), ("steady", 1000)):
        errors = abs(w["speed_rad_s"] - ref)[skip + 1 :]
        grade = score[category]
        outside = np.flatnonzero(errors > 0.003)
        if (
            len(errors) != grade["observed_samples"]
            or len(errors) - len(outside) != grade["in_band_samples"]
        ):
            raise ValueError("sample count differs")
        if errors.size:
            checked("peak speed error", grade["peak_error_rad_s"], errors.max())
            checked("RMS speed error", grade["rmse_rad_s"], np.sqrt(np.mean(errors**2)))
        if bool(len(errors) == 5000 - skip and not len(outside)) != grade["passed"]:
            raise ValueError("speed window decision differs")
    electrical = edges["peak_phase_a"] < 0.95 and edges["peak_bus_v"] <= 16
    if (
        bool(electrical and score["hold"]["passed"]) != score["passed"]
        or electrical != score["electrical_pass"]
    ):
        raise ValueError("acceptance decision differs")
    return w, edges, residual


def audit(table, root):
    zero, field = field_reader(table)
    out = dict(
        schema="oeal.p9.resistance-audit.v1",
        field_sha256=TABLE_SHA,
        protocol_sha256=digest(PROTOCOL),
        actuation_sha256=digest(ACTUATION_FILE),
        comparisons=[],
        audited_runs=0,
        control_ticks=0,
        segments=0,
        fixture_segments=0,
        max_observer_reconstruction_rad_s=0.0,
    )
    fits = {}
    fixture = read(root / "commissioning/report.json")
    if fixture["protocol_sha256"] != digest(PROTOCOL):
        raise ValueError("incorrect fixture protocol")
    for entry in fixture["fits"]:
        t, sub = int(entry["initial_winding_c"]), entry["substeps"]
        folder = root / f"commissioning/{t}C-{sub}"
        if read(folder / "fit.json") != entry:
            raise ValueError("calibration report differs")
        rms = check_fixture(folder, entry)
        out["fixture_segments"] += rms["segments"]
        fits[t, sub] = entry, digest(folder / "fit.json")
    if set(fits) != {(t, s) for t in (25, 65) for s in (1, 2)}:
        raise ValueError("missing calibration")
    out["commissioning_sha256"] = digest(root / "commissioning/report.json")
    pair = []
    required = [f"{c['key']}-{t}C-{b}ns-{m}" for c, t, b, m in (*matrix(), *compensation_matrix())]
    for folder in ("primary", "refined"):
        path = root / folder / "report.json"
        rep = read(path)
        if (
            rep["field_sha256"] != TABLE_SHA
            or rep["protocol_sha256"] != digest(PROTOCOL)
            or rep["actuation_sha256"] != digest(ACTUATION_FILE)
            or [r["key"] for r in rep["runs"]] != required
        ):
            raise ValueError("unexpected registered matrix")
        pair.append(rep["runs"])
        out[folder + "_sha256"] = digest(path)
    for coarse, fine in zip(*pair, strict=True):
        waves = []
        for sub, (stage, r) in enumerate((("primary", coarse), ("refined", fine)), 1):
            folder = root / stage / r["key"]
            fit, sha = fits[r["temperature_c"], sub]
            if r["fit_sha256"] != sha or read(folder / "score.json") != r or r["substeps"] != sub:
                raise ValueError("mismatched commissioning or result")
            wave, edges, err = inspect(folder, r, fit, zero, field)
            waves.append(wave)
            out["segments"] += edges["segments"]
            out["audited_runs"] += 1
            out["control_ticks"] += len(wave["tick"]) - 1
            out["max_observer_reconstruction_rad_s"] = max(
                err, out["max_observer_reconstruction_rad_s"]
            )
        n = min(len(w["tick"]) for w in waves)
        out["comparisons"].append(
            dict(
                key=coarse["key"],
                decision_agrees=coarse["passed"] == fine["passed"],
                steady_agrees=coarse["steady"]["passed"] == fine["steady"]["passed"],
                peak_speed_difference_rad_s=float(
                    abs(waves[0]["speed_rad_s"][:n] - waves[1]["speed_rad_s"][:n]).max()
                ),
            )
        )
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--table", type=Path, required=True)
    cli.add_argument("--results", type=Path, required=True)
    a = cli.parse_args()
    (a.results / "verification.json").write_text(
        json.dumps(audit(a.table, a.results), indent=2, allow_nan=False) + "\n"
    )
