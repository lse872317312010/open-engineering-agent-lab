"""Wang Fig13 source plateau comparison: traditional dq vs stationary prediction."""

# ruff: noqa: E501
import argparse
import cmath
import hashlib
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks import wang_pwm_split as w
from benchmarks.reproduce_hu_fscd import advance_electrical
from benchmarks.zhu_deadbeat_prediction import output_paths, publish
from oeal.algorithm_model import compile_model
from oeal.foc import average_svpwm
from oeal.paper_source import verify_source

DOI = w.DOI
PDF = "3b61ef19b226a8c0eee42d05bcf25294a0c92ad8172b8d94fff0e783a90883f5"
PAGES = {
    3: "a47f7190d9bc5de10338184acf7f9f746fb7b5d2c4cd3307d6bed531e25ea086",
    14: "17a68bc8be8c7ccb445ba8208e7f0fe8b2413d14c1254ea6aad6fab04fc5fb20",
}
R, L, PSI, POLES, BUS = w.R, w.L, w.PSI, w.P, w.BUS
T = 100e-6
RPM = 8000
W = RPM * POLES * math.tau / 60
ROT = cmath.exp(1j * W * T)
PHASE = 0.37
CORE = {
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/algorithm_model.py": "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "benchmarks/wang_pwm_split.py": "f7a2bdab05c87c8afc13c915f9f2323b6dab4804627d2195d149aa1635c26ee7",
    "benchmarks/reproduce_hu_fscd.py": "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093",
    "benchmarks/zhu_deadbeat_prediction.py": "ac2b264124bdfaf673bcf18dbfbffaad75f0204dde86bd938062dfe3b35f5434",
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
TEXT = (
    "Wang source printed Eq5 q update: (1-R*T/L)*iq+T*omega*id-T*omega*psi+T*uq/L.\n"
    "Dimension-restored cross-plus candidate: (1-R*T/L)*iq+T*omega*id-T*omega*psi/L+T*uq/L.\n"
    "Eq1 linearized cross-minus candidate: (1-R*T/L)*iq-T*omega*id-T*omega*psi/L+T*uq/L.\n"
)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def source_pages(pdf, pages_root=None):
    if pdf.is_symlink() or not pdf.is_file():
        raise ValueError("expected exact regular source PDF")
    with pdf.open("rb") as f:
        raw = f.read(17731278)
    if len(raw) != 17731277 or sha(raw) != PDF:
        raise ValueError("exact Wang VOR differs")
    out = {}
    if pages_root is None:
        import fitz

        with fitz.open(stream=raw, filetype="pdf") as d:
            for k in PAGES:
                p = d[k - 1].get_pixmap(matrix=fitz.Matrix(3, 3), alpha=False)
                if (p.width, p.height, p.n) != (1786, 2526, 3):
                    raise ValueError("Wang source page size differs")
                out[k] = p.samples
    else:
        for k in PAGES:
            p = pages_root / f"page-{k}.rgb"
            if p.is_symlink() or not p.is_file():
                raise ValueError("exact local Wang page required")
            with p.open("rb") as f:
                out[k] = f.read(1786 * 2526 * 3 + 1)
    for k, b in out.items():
        if len(b) != 1786 * 2526 * 3 or sha(b) != PAGES[k]:
            raise ValueError("exact Wang page pixels differ")
    return np.frombuffer(out[14], dtype=np.uint8).reshape(2526, 1786, 3)


def source_display(a):
    if a.shape != (2526, 1786, 3) or sha(a.tobytes()) != PAGES[14]:
        raise ValueError("exact source Fig13 required")
    data = {}
    for name, xs in (
        ("traditional", ((580, 625), (724, 800), (910, 1020))),
        ("improved", ((1165, 1215), (1300, 1390), (1490, 1590))),
    ):
        rows = []
        for k, (x0, x1) in enumerate(xs):
            axis = {}
            for n, y0, y1, zero in (
                ("q", *((430, 468), (396, 447), (355, 423))[k], 456.5),
                ("d", 610, 700, 670.0),
            ):
                v = a[y0:y1, x0:x1].astype(np.int16)
                r, g, b = (v[:, :, j] for j in range(3))
                mask = (g > r + 25) & (b > r + 20) & (abs(g - b) < 80) & (r < 130)
                yy, xx = np.nonzero(mask)
                if len(yy) < 100 or yy.min() == 0 or yy.max() == y1 - y0 - 1:
                    raise ValueError("source plateau aperture truncated")
                lo, hi = int(yy.min() + y0), int(yy.max() + y0)
                # Source trace support bounds plus ±2px stroke and ±2px zero,
                # 2A/div≈26.6px, conservative scale13..13.6px/A.
                vals = [
                    (z - y) / s
                    for z in (zero - 2, zero + 2)
                    for y in (lo - 2, hi + 2)
                    for s in (13.0, 13.6)
                ]
                axis[n] = dict(
                    ink_rows=[lo, hi],
                    ink_count=len(yy),
                    center_a=(zero - float(np.median(yy) + y0)) / 13.3,
                    display_bounds_a=[min(vals), max(vals)],
                )
            rows.append(dict(target_q_a=2 * k, target_d_a=0.0, axes=axis))
        data[name] = rows
    return dict(
        plateaus=data,
        source_header=dict(
            traditional_count=2500001,
            improved_count=1250001,
            sample_interval_s=8e-7,
            contiguous_traditional_s=2.0,
            contiguous_improved_s=1.0,
            printed_both_plot_s=2.0,
            printed_both_division_s=0.2,
            left_step_pixels=[668, 871],
            right_step_pixels=[1257, 1456],
            conditional_plot_step_s=[0.4, 1.2],
            conditional_right_header_step_s=[0.2, 0.6],
        ),
        printed_tracking_error_q_a=[1.0, 1.4],
    )


def compiler_witness():
    digest = sha(TEXT.encode())
    src = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI + " typed Eq5",
            source_kind="transcription",
            extractor="utf8",
            source_sha256=digest,
            pages=[dict(page=1, text=TEXT, sha256=digest)],
        )
    )
    exprs = [line.split(": ", 1)[1][:-1] for line in TEXT.splitlines()]
    out = []
    for i, expr in enumerate(exprs):
        line = TEXT.splitlines()[i]
        start = TEXT.index(line)
        eq = dict(
            name="qnext",
            unit="A",
            expr=expr,
            anchor=dict(page=1, start=start, end=start + len(line), sha256=sha(line.encode())),
        )
        spec = dict(
            schema="oeal.algorithm-spec/1",
            id="wang-fig13-q-predict",
            source_sha256=digest,
            period_s=T,
            assumptions=["typed source/candidate"],
            inputs={
                "iq": "A",
                "id": "A",
                "uq": "V",
                "omega": "1/s",
                "R": "V/A",
                "L": "V*s/A",
                "T": "s",
                "psi": "V*s",
            },
            parameters={},
            states={},
            equations=[eq],
            outputs={"qnext": "qnext"},
            updates={},
        )
        try:
            m = compile_model(spec, src)
            v = m.step(dict(iq=2.0, id=1.0, uq=250.0, omega=W, R=R, L=L, T=T, psi=PSI), {})[
                "outputs"
            ]["qnext"]
            out.append(dict(branch=i, status="admitted_scalar", compiled_q_a=v))
        except ValueError as exc:
            out.append(dict(branch=i, status="rejected", reason=str(exc)))
    return out


def dq_predict(i, u, branch):
    d = (1 - R * T / L) * i.real + T * W * i.imag + T * u.real / L
    scale = 1.0 if branch == "literal_numeric" else L
    sign = -1 if branch == "physical" else 1
    q = (1 - R * T / L) * i.imag + sign * T * W * i.real - T * W * PSI / scale + T * u.imag / L
    return complex(d, q)


def command(i, held, theta, target, kind, epoch):
    z = cmath.exp(1j * theta)
    if kind.startswith("dq_"):
        branch = kind.removeprefix("dq_")
        p = dq_predict(i / z, held / z, branch)
        # Source Eq6 is physically sign-consistent with Eq1, not literal Eq5.
        u = R * p + L / T * (complex(0.0, target) - p) + 1j * W * (L * p + PSI)
        return u * z * cmath.exp(1j * W * T * epoch)
    next_i = (1 - R * T / L) * i + (T * held - PSI * z * (ROT - 1)) / L
    future = kind == "ab_future"
    goal = 1j * target * z * (ROT**2 if future else 1)
    delta = z * (ROT - 1) * (ROT if future else 1)
    return R * next_i + L / T * (goal - next_i) + PSI * delta / T


def carrier(i, voltage, k, bus, use_switch):
    a, b, duty = average_svpwm(voltage.real, voltage.imag, bus)
    applied = complex(a, b)
    if use_switch:
        seg = w.half_wave(duty, {}, "conventional", upward=bool(k % 2))
        volt = 0j
        last = i
        t = k * T + PHASE / W
        parity = 0.0
        for dt, s in seg:
            u = w.voltage(s) * (bus / BUS)
            volt += dt * u
            z = cmath.exp(1j * W * t)
            dq = last / z
            ref = w.ideal_hold(last, u, W * t, W, dt)
            out = advance_electrical(
                SimpleNamespace(w=W, h=dt),
                w.MOTOR,
                np.array([dq.real, dq.imag]),
                t,
                u.real,
                u.imag,
                4,
            )
            t += dt
            last = complex(*out) * cmath.exp(1j * W * t)
            parity = max(parity, abs(last - ref))
        return last, applied, len(seg), parity, abs(volt / T - applied)
    raise ValueError("only physical switched candidate admitted")


def simulate(kind, epoch, clock_scale=1.0, bus=BUS, *, counts=None):
    if kind not in ("dq_literal_numeric", "dq_cross_plus", "dq_physical", "ab_same", "ab_future"):
        raise ValueError("unknown conditional controller")
    if epoch not in (0.0, 1.0, 1.5) or clock_scale not in (0.5, 1.0) or bus not in (300.0, BUS):
        raise ValueError("outside source-conditioned timing/bus branch")
    # Printed horizontal spans 200ms/div 10 divisions, steps at divisions 2,6;
    # source improved header instead suggests half duration. Both conditional.
    counts = counts or [round(v * clock_scale / T) for v in (0.4, 0.8, 0.8)]
    i = 0j
    seed = w.ideal_hold(0j, 0j, PHASE, W, T)
    gain = (1 - math.exp(-R / L * T)) / R
    held = -seed / gain
    rows = []
    tick = 0
    parity = ve = 0.0
    holds = 0
    clipped = 0
    stop = None
    for target, count in zip((0.0, 2.0, 4.0), counts, strict=True):
        vals = []
        maxnorm = 0.0
        c = 0
        for j in range(count):
            theta = PHASE + tick * W * T
            # Pending voltage is the actually held output this tick; issue next
            # request from sample at start, no future measured current.
            a, b, _ = average_svpwm(held.real, held.imag, bus)
            act = complex(a, b)
            if abs(act - held) > 1e-9:
                c += 1
                clipped += 1
            requested = command(i, act, theta, target, kind, epoch)
            i, _, h, error, volt_error = carrier(i, held, tick, bus, True)
            tick += 1
            holds += h
            parity = max(parity, error)
            ve = max(ve, volt_error)
            dq = i * cmath.exp(-1j * (theta + W * T))
            maxnorm = max(maxnorm, abs(dq))
            if j >= count // 2:
                vals.append([dq.real, dq.imag])
            held = requested
            if abs(dq) > 19.3:
                stop = dict(tick=tick, reason="conditional rated-number vector guard")
                break
        ar = np.array(vals)
        rows.append(
            dict(
                target_q_a=target,
                requested_ticks=count,
                executed_ticks=j + 1,
                second_half_samples=len(vals),
                clipped_ticks=c,
                max_norm_a=maxnorm,
                d_mean=float(np.mean(ar[:, 0])) if len(vals) else None,
                q_mean=float(np.mean(ar[:, 1])) if len(vals) else None,
                d_extent=[float(np.min(ar[:, 0])), float(np.max(ar[:, 0]))] if len(vals) else None,
                q_extent=[float(np.min(ar[:, 1])), float(np.max(ar[:, 1]))] if len(vals) else None,
            )
        )
        if stop:
            break
    return dict(
        kind=kind,
        epoch=epoch,
        clock_scale=clock_scale,
        bus_assumed_v=bus,
        ticks=tick,
        split_holds=holds,
        max_local_reference_a=parity,
        max_average_voltage_error_v=ve,
        clipped_ticks=clipped,
        stop=stop,
        plateaus=rows,
    )


def replay(pdf, pages_root=None):
    root = Path(__file__).resolve().parents[1]
    if any(sha((root / p).read_bytes()) != h for p, h in CORE.items()):
        raise ValueError("native core pins differ")
    d = source_display(source_pages(pdf, pages_root))
    c = compiler_witness()
    if [a["status"] for a in c] != ["rejected", "admitted_scalar", "admitted_scalar"]:
        raise ValueError("source Eq5 dimension gate changed")
    cases = []
    for kind, epoch, scale, bus in (
        ("dq_literal_numeric", 0.0, 1.0, BUS),
        ("dq_cross_plus", 0.0, 1.0, BUS),
        ("dq_physical", 0.0, 1.0, BUS),
        ("dq_physical", 1.0, 1.0, BUS),
        ("dq_physical", 1.5, 1.0, BUS),
        ("ab_same", 0.0, 1.0, BUS),
        ("ab_future", 0.0, 1.0, BUS),
        ("ab_future", 0.0, 0.5, BUS),
        ("ab_future", 0.0, 1.0, 300.0),
    ):
        r = simulate(kind, epoch, scale, bus)
        group = "traditional" if kind.startswith("dq_") else "improved"
        for k, a in enumerate(r["plateaus"]):
            a["source_display_mean_numeric_inside"] = {
                axis: d["plateaus"][group][k]["axes"][axis]["display_bounds_a"][0]
                <= a[f"{axis}_mean"]
                <= d["plateaus"][group][k]["axes"][axis]["display_bounds_a"][1]
                if a[f"{axis}_mean"] is not None and r["stop"] is None and bus == BUS
                else None
                for axis in ("d", "q")
            }
        cases.append(r)
    return dict(
        doi=DOI,
        pdf_sha256=PDF,
        page_rgb_sha256=PAGES,
        scope="Fig13 displayed plateaus and conditional delayed switched native comparison; no author firmware or hardware reproduction",
        source_parameters=dict(
            R_ohm=R,
            L_H=L,
            flux_Wb=PSI,
            pole_pairs=POLES,
            rpm=RPM,
            T_s=T,
            pwm_hz=5000,
            rated_voltage_v=BUS,
            rated_current_number_a=19.3,
        ),
        source=d,
        compiler_witness=c,
        cases=cases,
        total_ticks=sum(a["ticks"] for a in cases),
        total_split_holds=sum(a["split_holds"] for a in cases),
        reference_max_a=max(a["max_local_reference_a"] for a in cases),
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--pages", type=Path)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    output_paths(a.output)
    r = replay(a.pdf, a.pages)
    raw = (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    receipt = (
        json.dumps(
            dict(
                doi=DOI,
                source_sha256=PDF,
                result_sha256=sha(raw),
                entry_sha256=sha(Path(__file__).read_bytes()),
                core_sha256=CORE,
            ),
            sort_keys=True,
            indent=2,
        )
        + "\n"
    ).encode()
    publish(a.output, raw, receipt)


if __name__ == "__main__":
    main()
