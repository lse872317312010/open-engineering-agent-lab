"""Gier Eq10/Fig16 actual procedural-current sequence, native nonlinear FEM conditional replay."""

import argparse
import cmath
import hashlib
import json
import math
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import gier_fem_reference as fem
from benchmarks import gierczynski_identification as measured
from oeal.algorithm_model import compile_model
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import average_svpwm
from oeal.multiphysics import rk4
from oeal.paper_source import ingest_source

DOI = "10.3390/en17236096"
PDF_SHA = "4b31229e5f03aeffc8551ce7b7360a96d178d5d27f0b487a94e32a8aed7e2763"
PDF_BYTES = 3863038
FEM_BOOK_SHA = "cced6502d091bf78ba86174d52239891008760cd7d9ebd1632a96f3a7c0ac588"
DT = 0.0001
P = 4
BUS = 600.0  # Source maximal DC bus, not actual experimental bus.
BW = math.tau * 200  # Engineering PI, NOT recovered author gains.
TARGET = (-80.0, 100.0)
ROW = (2, 271)
ROOT = Path(__file__).resolve().parents[1]
CORE = {
    "benchmarks/gier_fem_reference.py": (
        "90058b8fe25cc26e5e93e2c22432a3c78ab9ba9654346810a324c4d6e54b1270"
    ),
    "benchmarks/gierczynski_identification.py": (
        "df779cc3cf1e4fe349735a1facf8c89b80ce2ee8c680f99dba62981d41702faf"
    ),
    "examples/paper/gier_fem_reference.md": (
        "b9bb3a39f50321f62a8d5396e3674604af86a162f8d2f4b3eb55e51372dd4575"
    ),
    "examples/paper/gierczynski_identification.md": (
        "48ccde2c94957db0d6d51832ef59d59adcc7fc5aefcf00be0f44d2352b88682e"
    ),
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/current_control.py": (
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2"
    ),
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
}
COLS = (
    "k",
    "time_s",
    "phase",
    "ref_id_a",
    "ref_iq_a",
    "id_a",
    "iq_a",
    "sample_id_a",
    "sample_iq_a",
    "req_d_v",
    "req_q_v",
    "held_alpha_v",
    "held_beta_v",
    "r_ohm",
    "next_id_a",
    "next_iq_a",
    "clip",
)


def sha(x):
    return hashlib.sha256(x).hexdigest()


def encode(x):
    return (json.dumps(x, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def bound_sources(pdf, experiment, archive):
    for f in (pdf, experiment, archive):
        if f.is_symlink() or not f.is_file():
            raise ValueError("Gier input must be regular local source")
    if pdf.stat().st_size != PDF_BYTES or sha(pdf.read_bytes()) != PDF_SHA:
        raise ValueError("Gier PDF identity mismatch")
    for f, h in CORE.items():
        if sha((ROOT / f).read_bytes()) != h:
            raise ValueError("Gier native core identity mismatch")
    rows, _ = measured.observations(experiment)
    observed = [d for q, n, d in rows if (q, n) == ROW]
    if len(observed) != 1 or tuple(round(observed[0][x] / 10) * 10 for x in ("id", "iq")) != TARGET:
        raise ValueError("Gier exact source row mismatch")
    maps, book = fem.load_maps(archive)
    if book != FEM_BOOK_SHA:
        raise ValueError("Gier FEM workbook identity mismatch")
    return maps, observed[0]


def sequence(omega):
    # Ten mechanical turns at fixed observed electrical speed; nearest sample-grid count.
    if not math.isfinite(omega) or omega <= 0:
        raise ValueError("invalid source speed")
    real_seconds = 10 * P * math.tau / omega
    ave = round(real_seconds / DT)
    ends = np.cumsum([10000, ave, 30000, ave, 30000, ave]).tolist()
    return ends, ave, real_seconds


class BoundModel:
    """Existing differential table semantics; vectorized same-cell lookup for long native run."""

    keys = ("FluxD", "FluxQ", "Ldd", "Lqq", "Ldq,Lqd")

    def __init__(self, maps):
        self.maps = maps
        self.table = np.stack([maps[k] for k in self.keys], axis=-1)
        src = ingest_source(
            fem.SOURCE, citation=DOI + " FEM differential map", source_kind="transcription"
        )
        self.ir = compile_model(fem.specification(src), src)
        stat = ingest_source(
            measured.SOURCE, citation=DOI + " static Eq7", source_kind="transcription"
        )
        self.id_model = compile_model(measured.specification(stat), stat)

    def lookup(self, i):
        d, q = map(float, i)
        if not -280 <= d <= 280 or not -280 <= q <= 280 or math.hypot(d, q) > 250:
            raise ValueError("current outside source admitted map disk")
        x, y = (d + 280) / 10, (q + 280) / 10
        j, k = min(int(x), 55), min(int(y), 55)
        a, b = x - j, y - k
        z = self.table
        return (
            (1 - a) * (1 - b) * z[j, k]
            + a * (1 - b) * z[j + 1, k]
            + (1 - a) * b * z[j, k + 1]
            + a * b * z[j + 1, k + 1]
        )

    def rate(self, i, volts, w, r):
        d, q, ld, lq, x = self.lookup(i)
        den = ld * lq - x * x
        if ld <= 0 or den <= 0:
            raise ValueError("indefinite source differential map")
        a = volts.real - r * i[0] + w * q
        b = volts.imag - r * i[1] - w * d
        return np.array([(lq * a - x * b) / den, (ld * b - x * a) / den])

    def audit(self, i, volts, w, r):
        p = fem.sample(self.maps, float(i[0]), float(i[1]), w, r, volts.real, volts.imag)
        ir = self.ir.step(p, self.ir.initial_state)["outputs"]
        truth = fem.independent_derivative(p)
        return float(
            max(
                np.max(abs(self.rate(i, volts, w, r) - truth)),
                np.max(abs(np.array([ir["dd"], ir["dq"]]) - truth)),
            )
        )

    def identify(self, u, i, w, r):
        sample = dict(id=float(i[0]), iq=float(i[1]), ud=float(u[0]), uq=float(u[1]), omega=w, R=r)
        out = self.id_model.step(sample, self.id_model.initial_state)["outputs"]
        a = (u[1] - r * i[1]) / w
        b = (r * i[0] - u[0]) / w
        te = 1.5 * P * (a * i[1] - b * i[0])
        if max(abs(out["dflux"] - a), abs(out["qflux"] - b), abs(out["torque"] - te)) > 1e-10:
            raise ValueError("compiled flux identity differs")
        return {"dflux_wb": float(a), "qflux_wb": float(b), "torque_nm": float(te)}


def run_case(model, obs, predict, filter_delay):
    if predict not in (0.0, 1.5) or filter_delay not in (1.31e-6, 50e-6):
        raise ValueError("unknown source timing/negative branch")
    w = obs["omega"]  # Actual measured steady row speed, not measured transient speed history.
    ends, ave, ave_seconds = sequence(w)
    total = ends[-1]
    # Engineering interpolation through measured pre/post resistance averages.
    midpoint1 = (ends[0] + ends[1]) / 2
    midpoint2 = (ends[4] + ends[5]) / 2

    def resistance(k):
        f = max(0.0, min(1.0, (k - midpoint1) / (midpoint2 - midpoint1)))
        return obs["r1"] + f * (obs["r2"] - obs["r1"])

    p0 = model.lookup((0.0, 0.0))
    pi = CurrentPIParameters(
        BW * p0[2], BW * 0.073, BW * p0[3], BW * 0.073, BUS / math.sqrt(3), 250.0, BW
    )
    state = CurrentPIState()
    i = np.zeros(2)
    lastalpha = 0j
    held = complex(-w * p0[1], w * p0[0]) * cmath.exp(-0.5j * w * DT)
    phase = 0
    counts = np.zeros(3, int)
    sums = np.zeros((3, 4))
    history = hashlib.sha256()
    sparse = []
    clipcount = 0
    max_native = 0.0
    max_audit = 0.0
    max_flux_gap = 0.0
    max_coarse = 0.0
    peak = 0.0
    for k in range(total):
        if k >= ends[phase]:
            phase += 1
        ref = TARGET if phase in (2, 3) else (-100.0, 0.0)
        r = resistance(k)
        theta = w * k * DT
        turn = cmath.exp(1j * theta)
        sta = complex(*i) * turn
        lam = filter_delay / DT
        sensed = (sta * (1 - lam) + lastalpha * lam) / turn
        flux = model.lookup((sensed.real, sensed.imag))[:2]
        # Engineering decoupling uses the same map; identified data not used for flux.
        udff = -w * flux[1] + 0.073 * sensed.real
        uqff = w * flux[0] + 0.073 * sensed.imag
        u = current_control_step(
            pi,
            state,
            reference_d_a=ref[0],
            reference_q_a=ref[1],
            measured_d_a=sensed.real,
            measured_q_a=sensed.imag,
            period_s=DT,
            feedforward_d_v=float(udff),
            feedforward_q_v=float(uqff),
        )
        cmd = complex(u.vd_v, u.vq_v)
        stage = cmd * turn * cmath.exp(1j * predict * w * DT)
        stage = complex(*average_svpwm(stage.real, stage.imag, BUS)[:2])
        if abs(stage - turn * cmd * cmath.exp(1j * predict * w * DT)) > 1e-8:
            raise ValueError("unexpected second voltage limiter discrepancy")
        clipcount += int(u.voltage_limited)
        # Native RK4 with actual rotating projection of a stationary command hold.
        dq0 = held / turn
        mid = cmath.exp(-0.5j * w * DT)

        def rate(t, x, dq0=dq0, r=r):
            return model.rate(x, dq0 * cmath.exp(-1j * w * t), w, r)

        xn = rk4(rate, 0.0, i, DT / 2)
        xn = rk4(rate, DT / 2, xn, DT / 2)
        # At every retained anchor compare compiled/independent map derivative and
        # independently integrate same hold with existing scalar source lookup.
        keep = k % 1000 == 0 or k == total - 1 or any(abs(k - e) <= 12 for e in (0, *ends))
        if keep:
            max_audit = max(max_audit, model.audit(i, dq0, w, r))

            def independent(t, x, dq0=dq0, r=r):
                v = dq0 * cmath.exp(-1j * w * t)
                d = fem.sample(model.maps, float(x[0]), float(x[1]), w, r, v.real, v.imag)
                return fem.independent_derivative(d)

            fine = i
            for j in range(4):
                fine = rk4(independent, j * DT / 4, fine, DT / 4)
            coarse = rk4(rate, 0.0, i, DT)
            max_coarse = max(max_coarse, float(np.max(abs(coarse - fine))))
            max_native = max(max_native, float(np.max(abs(xn - fine))))
            f0 = model.lookup(i)[:2]
            f1 = model.lookup(xn)[:2]
            im = (i + xn) / 2
            fm = model.lookup(im)[:2]
            rhs = np.array(
                [(dq0 * mid).real - r * im[0] + w * fm[1], (dq0 * mid).imag - r * im[1] - w * fm[0]]
            )
            max_flux_gap = max(max_flux_gap, float(np.max(abs((f1 - f0) / DT - rhs))))
        if phase % 2 == 1:
            j = phase // 2
            counts[j] += 1
            sums[j] += np.array([sensed.real, sensed.imag, cmd.real, cmd.imag])
        row = [
            k,
            k * DT,
            phase,
            *ref,
            *i.tolist(),
            sensed.real,
            sensed.imag,
            cmd.real,
            cmd.imag,
            held.real,
            held.imag,
            r,
            *xn.tolist(),
            int(u.voltage_limited),
        ]
        history.update(np.asarray(row, dtype="<f8").tobytes())
        if keep:
            sparse.append(row)
        peak = max(peak, float(np.linalg.norm(xn)))
        i, lastalpha, state, held = xn, sta, u.next_state, stage
    if not np.all(counts == ave) or max_audit > 1e-7 or max_native > 0.1:
        raise ValueError(
            f"source interval counts/independent audit mismatch {counts=} {ave=} "
            f"{max_audit=} {max_native=}"
        )
    p1, target, p2 = sums / counts[:, None]
    r1 = p1[2] / p1[0]
    r2 = p2[2] / p2[0]
    rr = (r1 + r2) / 2
    ident = model.identify(target[2:], target[:2], w, float(rr))
    direct = model.lookup(target[:2])
    te = 1.5 * P * (direct[0] * target[1] - direct[1] * target[0])
    return {
        "prediction_samples": predict,
        "filter_effective_delay_s": filter_delay,
        "omega_rad_s": w,
        "ticks": total,
        "window_end_ticks": ends,
        "averaging_ticks": counts.tolist(),
        "source_ten_turn_duration_s": ave_seconds,
        "actual_average_mechanical_turns": ave * DT * w / (P * math.tau),
        "peak_current_a": peak,
        "clip_ticks": clipcount,
        "max_independent_lookup_ir_rate_a_s": max_audit,
        "max_halfstep_local_error_a": max_native,
        "max_coarse_single_step_shadow_gap_a": max_coarse,
        "native_integration_subdivisions": 2,
        "independent_anchor_subdivisions": 4,
        "max_flux_interpolant_derivative_gap_v": max_flux_gap,
        "averaged_pre_target_post_id_iq_ud_uq": (sums / counts[:, None]).tolist(),
        "estimated_r1_ohm": r1,
        "estimated_r2_ohm": r2,
        "estimated_rmean_ohm": rr,
        "identified": ident,
        "fem_flux_at_averaged_measured_current_wb": direct[:2].tolist(),
        "fem_torque_at_averaged_measured_current_nm": float(te),
        "conditional_identification_minus_fem_torque_nm": ident["torque_nm"] - float(te),
        "source_row_differences": {
            "dflux_wb": ident["dflux_wb"] - obs["dflux"],
            "qflux_wb": ident["qflux_wb"] - obs["qflux"],
            "torque_nm": ident["torque_nm"] - obs["torque"],
        },
        "full_trace_f64le_sha256": history.hexdigest(),
        "trace": {"columns": COLS, "samples": sparse},
    }


def run(pdf, experiment, archive, out):
    maps, obs = bound_sources(pdf, experiment, archive)
    if out.exists() or not out.parent.is_dir():
        raise ValueError("output must be fresh")
    model = BoundModel(maps)
    result = {
        "doi": DOI,
        "pdf_sha256": PDF_SHA,
        "pdf_bytes": PDF_BYTES,
        "experiment_sha256": measured.SUPPLEMENT_SHA256,
        "fem_archive_sha256": fem.FEM_SHA,
        "fem_workbook_sha256": FEM_BOOK_SHA,
        "source_row": ROW,
        "source_observation": obs,
        "target_nominal_a": TARGET,
        "period_s": DT,
        "source_switching_hz": 5000,
        "conditional_bus_v": BUS,
        "engineering_pi_bw_rad_s": BW,
        "retained_initial_coarse_rejection": {
            "prediction_samples": 1.5,
            "filter_effective_delay_s": 1.31e-6,
            "ticks": 102265,
            "single_step_vs_two_halfstep_local_gap_a": 0.13974569924822333,
            "local_budget_a": 0.1,
            "status": "rejected_before_refining_internal_step",
        },
        "core_sha256": CORE,
        "full_scientific_acceptance": False,
        "hardware_acceptance": False,
        "runs": [],
    }
    for predict, delay in ((1.5, 1.31e-6), (0.0, 1.31e-6), (1.5, 50e-6)):
        result["runs"].append(run_case(model, obs, predict, delay))
    raw = encode(result)
    with tempfile.TemporaryDirectory(dir=out.parent) as t:
        stage = Path(t) / "stage"
        stage.mkdir()
        (stage / "result.json").write_bytes(raw)
        (stage / "receipt.json").write_bytes(
            encode({"pdf_sha256": PDF_SHA, "result_sha256": sha(raw), "bytes": len(raw)})
        )
        stage.rename(out)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--experiment", type=Path, required=True)
    parser.add_argument("--fem", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    r = run(args.source_pdf, args.experiment, args.fem, args.out)
    print(json.dumps([{k: v for k, v in x.items() if k != "trace"} for x in r["runs"]], indent=2))


if __name__ == "__main__":
    main()
