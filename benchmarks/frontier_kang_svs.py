"""Kang/Choi source-pinned SVS current-reference numerical witness."""

import argparse
import csv
import hashlib
import io
import json
import math
from dataclasses import dataclass, replace
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from numpy.polynomial import Polynomial

from oeal import algorithm_model, paper_pipeline, paper_source
from oeal.models import pmsm

DOI = "10.3390/en19153621"
URL = "https://www.mdpi.com/1996-1073/19/15/3621"
PDF = "a1653c3dc0725ae407c5a734a7e9ea802f82c50f4faabfbec283cea3005f8b19"
ZIP = "e8f4c690580e56852853f30058b84d44bfa46f52d1e737478cb307c56917192d"
ROOT = Path(__file__).resolve().parents[1]
TRANS = ROOT / "examples/paper/kang_svs.md"
TRANS_SHA = "9f18f41d4f064694cca43fafd3794ade68c476bb216eba296980df8ab2a3f5ab"
PINS = {
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/paper_pipeline.py": (
        "4e517c93a3de18e58a0d8cc53195eaa4ccc6805dbb43c35316697e168a0bb40f"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
KT, RI, U0 = 3.0, 100.0, 0.72
TS = 1e-4  # Author Fig.5–7 script nominal sample, static probe index only.


# Source Table 2 and Figure 1 marker test speeds.
@dataclass(frozen=True)
class Motor:
    name: str
    rs: float
    ld: float
    lq: float
    flux: float
    im: float
    vm: float
    speeds: tuple


MODELS = (
    Motor("A", 1.1, 0.059, 0.101, 0.193, 6.0, 196.7, (120, 300, 500)),
    Motor("B", 0.72, 0.028, 0.070, 0.150, 7.0, 180.0, (120, 400, 750)),
    Motor("C", 0.95, 0.045, 0.083, 0.340, 6.5, 180.0, (120, 350, 700)),
)
ENDPOINT_TABLE = (
    (-3.2466, -5.3717, 4.9856, 3.3567),
    (-4.1368, -6.8236, 5.4844, 2.0455),
    (-2.8748, -6.5, 7.8569, 0.0),
)
# Table 3 Tmax/max/mean/RMS; Table 4 max/mean effective-index penalty.
TABLE = (
    (4.9856, 1.1409, 0.3015, 0.4410, 6.0635, 1.1983),
    (4.9856, 1.0617, 0.3579, 0.5052, 13.3067, 2.8475),
    (4.3586, 0.6270, 0.2782, 0.2985, 6.8791, 1.5090),
    (5.4844, 1.3656, 0.6720, 0.8110, 6.2091, 3.1008),
    (5.4844, 1.9427, 0.8896, 1.1235, 23.5113, 9.7914),
    (4.0851, 0.8946, 0.4432, 0.4984, 13.8338, 3.4242),
    (7.8569, 1.7645, 0.7939, 0.9506, 8.9626, 3.3938),
    (7.8105, 2.2240, 1.6582, 1.7145, 30.4037, 21.8329),
    (4.7979, 1.4157, 0.7976, 0.8936, 35.5925, 20.1222),
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(root, name, expected):
    p = root / name
    if not p.is_file() or p.is_symlink() or p.resolve() != p.absolute():
        raise ValueError("missing or linked source")
    raw = p.read_bytes()
    if sha(raw) != expected:
        raise ValueError("exact source hash differs")
    return raw


def source(root):
    pdf = pinned(root, "source.pdf", PDF)
    if len(pdf) != 1684569 or not pdf.startswith(b"%PDF-"):
        raise ValueError("wrong publisher source format")
    raw = pinned(root, "supplement.zip", ZIP)
    with ZipFile(io.BytesIO(raw)) as z:
        expected = {"make_svs_figures_1_4_revised.m", "make_svs_figures_5_7.m"}
        if set(z.namelist()) != expected or len(z.namelist()) != 2:
            raise ValueError("author archive inventory differs")
        scripts = {name: sha(z.read(name)) for name in expected}
    return scripts


def sal(m, d):
    return m.flux + (m.ld - m.lq) * d


def endpoints(m):
    dl = m.ld - m.lq
    da = (-m.flux + math.sqrt(m.flux * m.flux + 8 * dl * dl * m.im * m.im)) / (4 * dl)
    ta = KT * sal(m, da) * math.sqrt(m.im * m.im - da * da)
    if m.flux >= m.ld * m.im:
        dv, tv = -m.im, 0.0
    else:
        a = m.flux / m.ld
        b = m.lq * m.flux / (2 * m.ld * dl)
        c = m.lq / m.ld
        disc = b * b - c * c * (a * a + 2 * a * b - (1 + c * c) * m.im * m.im)
        dv = -(a + b + math.sqrt(disc)) / (1 + c * c)
        tv = KT * sal(m, dv) * math.sqrt(m.im * m.im - dv * dv)
    return da, dv, ta, tv


def anchors(m, t, e):
    da, dv, ta, tv = e
    low = da * t / ta
    if tv == 0:
        high = -m.im + (da + m.im) * t / ta
    elif t <= tv:
        high = -m.flux / m.ld + (dv + m.flux / m.ld) * t / tv
    else:
        high = dv + (da - dv) * (t - tv) / (ta - tv)
    return low, high


def voltage(m, d, q, w):
    return m.rs * d - w * m.lq * q, m.rs * q + w * (m.flux + m.ld * d)


def loss(m, d, q, w):
    return m.rs * (d * d + q * q) + w * w / RI * ((m.lq * q) ** 2 + (m.flux + m.ld * d) ** 2)


def candidate(m, t, w, vm, only, e):
    """Independent scalar translation of author Figure 1–4 source."""
    low, high = anchors(m, t, e)
    ql = t / (KT * sal(m, low))
    uv = math.hypot(*voltage(m, low, ql, w)) / vm
    kw = w * w / (w * w + m.rs * RI / (m.ld * m.ld))
    kv = 0.0 if only else min(1.0, max(0.0, (uv * uv - U0 * U0) / (1 - U0 * U0)))
    mu = 1.0 - (1.0 - kw) * (1.0 - kv)
    d = (1.0 - mu) * low + mu * high
    return d, t / (KT * sal(m, d)), mu, kv


def create_model(m, src):
    params = {
        key: dict(value=value, unit=unit)
        for key, value, unit in (
            ("kt", KT, "1"),
            ("flux", m.flux, "V*s"),
            ("deltaL", m.ld - m.lq, "V*s/A"),
            ("rs", m.rs, "V/A"),
            ("ld", m.ld, "V*s/A"),
            ("lq", m.lq, "V*s/A"),
            ("wc2", m.rs * RI / (m.ld * m.ld), "1/s**2"),
            ("u0sq", U0 * U0, "1"),
        )
    }
    units = dict(qL="A", vdL="V", vqL="V", util="1", kw="1", kvRaw="1", mu="1", dRaw="A", qRaw="A")
    lines = src["pages"][0]["text"]
    equations = []
    for name, unit in units.items():
        line = next(text for text in lines.splitlines() if text.startswith(name + " = "))
        start = lines.index(line)
        equations.append(
            dict(
                name=name,
                unit=unit,
                expr=line.split(" = ", 1)[1],
                anchor=dict(page=1, start=start, end=start + len(line), sha256=sha(line.encode())),
            )
        )
    spec = dict(
        schema="oeal.algorithm-spec/1",
        id="kang-svs-" + m.name,
        source_sha256=src["source_sha256"],
        period_s=TS,
        assumptions=[
            "Stateless arithmetic probe. No physical controller clock.",
            "Anchor selection and pressure clamp external. Projection separate.",
        ],
        inputs=dict(torque="V*A*s", w="1/s", vm="V", dL="A", dH="A", kv="1"),
        parameters=params,
        states={},
        equations=equations,
        outputs={k: k for k in units},
        updates={},
    )
    generated = paper_pipeline.generate_algorithm(spec, src)
    return generated, algorithm_model.compile_model(spec, src)


def compiled_candidate(compiled, m, t, w, vm, only, e):
    low, high = anchors(m, t, e)
    inp = dict(torque=t, w=w, vm=vm, dL=low, dH=high, kv=0.0)
    initial = compiled.step(inp)["outputs"]
    inp["kv"] = 0.0 if only else min(1.0, max(0.0, initial["kvRaw"]))
    out = compiled.step(inp)["outputs"]
    return out["dRaw"], out["qRaw"], out["mu"], inp["kv"]


def tmax_author(m, w, vm):
    """Figure 1 exact 16,001-point author grid, quadratic voltage boundary."""
    d = np.linspace(-m.im, 0.0, 16001)
    a = m.rs * m.rs + (w * m.lq) ** 2
    b = 2 * m.rs * w * sal(m, d)
    c = m.rs * m.rs * d * d + w * w * (m.flux + m.ld * d) ** 2 - vm * vm
    disc = b * b - 4 * a * c
    sq = np.sqrt(np.maximum(0.0, disc))
    q = np.minimum(np.sqrt(np.maximum(0.0, m.im * m.im - d * d)), (-b + sq) / (2 * a))
    valid = (disc >= 0) & (q >= np.maximum(0.0, (-b - sq) / (2 * a)))
    if not np.any(valid):
        return None
    return float(np.max(KT * sal(m, d[valid]) * q[valid]))


def feasible_grid(m, t, w, vm, n=12000):
    d = np.linspace(-m.im, 0.0, n)
    q = t / (KT * sal(m, d))
    vd, vq = voltage(m, d, q, w)
    valid = (
        (q >= 0)
        & (q <= m.im)
        & (d * d + q * q <= m.im * m.im + 1e-10)
        & (vd * vd + vq * vq <= vm * vm + 1e-8)
    )
    return d[valid], q[valid]


def feasible(m, d, q, w, vm):
    return (
        -m.im - 1e-9 <= d <= 1e-9
        and -1e-9 <= q <= m.im + 1e-9
        and d * d + q * q <= m.im * m.im + 1e-8
        and math.hypot(*voltage(m, d, q, w)) <= vm + 1e-8
    )


def project(m, d, q, t, w, vm):
    """Author Figure 1–4 grid projection; empty set remains blocked."""
    if feasible(m, d, q, w, vm):
        return d, q, False
    ds, qs = feasible_grid(m, t, w, vm)
    if len(ds) == 0:
        return None
    index = int(np.argmin(abs(ds - d)))
    return float(ds[index]), float(qs[index]), True


def exact_intervals(m, t, w, vm):
    """Independent polynomial root feasibility after multiplication by positive S²."""
    d = Polynomial([0, 1])
    s = Polynomial([m.flux, m.ld - m.lq])
    q = t / KT
    current = (d * d - m.im * m.im) * s * s + q * q
    vd = m.rs * d * s - w * m.lq * q
    vq = m.rs * q + w * (m.flux + m.ld * d) * s
    volts = vd * vd + vq * vq - vm * vm * s * s
    roots = [-m.im, 0.0]
    roots.extend(
        float(r.real)
        for poly in (current, volts)
        for r in poly.roots()
        if abs(r.imag) < 1e-8 and -m.im < r.real < 0
    )
    roots = sorted(set(roots))
    return [
        (a, b)
        for a, b in zip(roots[:-1], roots[1:], strict=True)
        if current((a + b) / 2) <= 0 and volts((a + b) / 2) <= 0
    ]


def optimum(m, t, w, vm):
    """Independent root of scalar-loss derivative, global candidates incl. boundaries."""
    d = Polynomial([0, 1])
    s = Polynomial([m.flux, m.ld - m.lq])
    q = t / KT
    aa = m.rs * d * d + w * w / RI * (m.flux + m.ld * d) ** 2
    bb = q * q * (m.rs + w * w / RI * m.lq * m.lq)
    derivative = aa.deriv() * s**3 - 2 * bb * s.deriv()
    intervals = exact_intervals(m, t, w, vm)
    if not intervals:
        return None
    roots = [float(r.real) for r in derivative.roots() if abs(r.imag) < 1e-8]
    choices = [x for a, b in intervals for x in (a, b, *[r for r in roots if a <= r <= b])]
    best = min(choices, key=lambda x: loss(m, x, t / (KT * sal(m, x)), w))
    return best, t / (KT * sal(m, best))


def equilibrium(m, d, q, w, t):
    # Only Model A has source mechanical parameters (Eq58 author script).
    motor = pmsm.MotorParameters(m.rs, m.ld, m.lq, m.flux, 2, 0.00042, 0.0001)
    state = pmsm.PMSMState(d, q, w / 2, 0.0)
    vd, vq = voltage(m, d, q, w)
    derivatives = pmsm.state_derivative(state, pmsm.PMSMInput(vd, vq, t - 0.0001 * w / 2), motor)
    return max(
        abs(derivatives.id_a), abs(derivatives.iq_a), abs(derivatives.mechanical_speed_rad_s)
    )


def render(root):
    scripts = source(root)
    pinned(ROOT, str(TRANS.relative_to(ROOT)), TRANS_SHA)
    for mod in (paper_source, paper_pipeline, algorithm_model, pmsm):
        path = "src/" + mod.__name__.replace(".", "/") + ".py"
        if Path(mod.__file__).resolve() != ROOT / path:
            raise ValueError("actual imported dependency differs")
        pinned(ROOT, path, PINS[path])
    src = paper_source.ingest_source(TRANS, citation=DOI, source_kind="transcription")
    cases = []
    traces = []
    models = {}
    comp_error = 0.0
    native_error = 0.0
    projection_error = 0.0
    negative_raw = 0
    total = 0
    for m, original in zip(MODELS, ENDPOINT_TABLE, strict=True):
        e = endpoints(m)
        if max(abs(a - b) for a, b in zip(e, original, strict=True)) > 5.01e-5:
            raise ValueError("Table 2 endpoint rounding mismatch")
        generated, compiled = create_model(m, src)
        models[m.name] = generated
        for w in m.speeds:
            tm = tmax_author(m, w, m.vm)
            if tm is None:
                raise ValueError("published torque-grid domain empty")
            entries = []
            penalties = []
            speed_errors = []
            speed_penalties = []
            for t in np.linspace(0.02 * tm, 0.98 * tm, 61):
                t = float(t)
                opt = optimum(m, t, w, m.vm)
                if opt is None:
                    raise ValueError("source torque grid not feasible")
                for only in (False, True):
                    val = compiled_candidate(compiled, m, t, w, m.vm, only, e)
                    ref = candidate(m, t, w, m.vm, only, e)
                    comp_error = max(
                        comp_error, max(abs(a - b) for a, b in zip(val, ref, strict=True))
                    )
                    d, q, mu, kv = val
                    issued = project(m, d, q, t, w, m.vm)
                    if issued is None:
                        raise ValueError("author projection grid empty")
                    dd, qq, projected = issued
                    if not feasible(m, dd, qq, w, m.vm):
                        raise ValueError("issued point outside physical constraints")
                    intervals = exact_intervals(m, t, w, m.vm)
                    closest = min(
                        [min(max(d, a), b) for a, b in intervals], key=lambda x: abs(x - d)
                    )
                    projection_error = max(projection_error, abs(dd - closest))
                    if projected and not only:
                        negative_raw += 1
                    if m.name == "A":
                        native_error = max(native_error, equilibrium(m, dd, qq, w, t))
                    err = math.hypot(dd - opt[0], qq - opt[1])
                    penalty = 100 * (loss(m, dd, qq, w) / loss(m, *opt, w) - 1)
                    (speed_errors if only else entries).append(err)
                    (speed_penalties if only else penalties).append(penalty)
                    traces.append(
                        dict(
                            model=m.name,
                            w=w,
                            torque=t,
                            speed_only=only,
                            id_raw=d,
                            iq_raw=q,
                            id_issued=dd,
                            iq_issued=qq,
                            mu=mu,
                            kv=kv,
                            projected=projected,
                            id_opt=opt[0],
                            iq_opt=opt[1],
                            error_a=err,
                            penalty_pct=penalty,
                        )
                    )
                    total += 1
            values = [
                tm,
                max(entries),
                float(np.mean(entries)),
                float(np.sqrt(np.mean(np.square(entries)))),
                max(penalties),
                float(np.mean(penalties)),
            ]
            published = TABLE[len(cases)]
            cases.append(
                dict(
                    model=m.name,
                    w=w,
                    actual=values,
                    published=published,
                    differences=[a - b for a, b in zip(values, published, strict=True)],
                    speed_only_rms=float(np.sqrt(np.mean(np.square(speed_errors)))),
                    speed_only_mean_penalty=float(np.mean(speed_penalties)),
                )
            )
    # Exact published sag operating point, not dynamic speed-loop reproduction.
    m = MODELS[0]
    e = endpoints(m)
    sag = []
    for vm in (m.vm, 0.88 * m.vm):
        for only in (False, True):
            d, q, mu, kv = candidate(m, 4.5, 375, vm, only, e)
            issued = project(m, d, q, 4.5, 375, vm)
            sag.append(
                dict(
                    vm=vm,
                    speed_only=only,
                    raw_voltage=math.hypot(*voltage(m, d, q, 375)),
                    issued=issued,
                    mu=mu,
                    kv=kv,
                    raw_feasible=feasible(m, d, q, 375, vm),
                )
            )
    # Explicit 10% Lq underestimated, figure/section 8.7 reported high-speed limitation.
    test = replace(m, lq=0.9 * m.lq)
    bad = []
    for w in (375, 500):
        vm = m.vm
        for t in (1.5, 4.0, 4.5):
            d, q, *_ = candidate(test, t, w, vm, False, endpoints(test))
            issued = project(test, d, q, t, w, vm)
            if issued:
                dd, qq, _ = issued
                bad.append(
                    dict(
                        w=w,
                        torque=t,
                        true_voltage=math.hypot(*voltage(m, dd, qq, w)),
                        estimated_voltage=math.hypot(*voltage(test, dd, qq, w)),
                        true_torque=KT * sal(m, dd) * qq,
                        voltage_violation=not feasible(m, dd, qq, w, vm),
                    )
                )
    omitted = [
        (w, t)
        for w in (375, 500)
        for t in (1.5, 4.0, 4.5)
        if not any(r["w"] == w and r["torque"] == t for r in bad)
    ]
    for w, t in omitted:
        bad.append(dict(w=w, torque=t, status="estimated_projection_empty"))
    derate_tmax = tmax_author(m, 500, m.vm)
    requested = 4.5
    # Table 3 A 500 rad/s Tmax 4.3586; requested torque truly infeasible.
    if exact_intervals(m, requested, 500, m.vm):
        raise ValueError("expected torque limit counterexample not retained")
    derated = 0.995 * derate_tmax
    d, q, *_ = candidate(m, derated, 500, m.vm, False, e)
    issued_derated = project(m, d, q, derated, 500, m.vm)
    if issued_derated is None:
        raise ValueError("derated source reserve diagnostic failed")
    derating = dict(
        requested_nm=requested,
        author_grid_tmax_nm=derate_tmax,
        issued_nm=derated,
        issued=issued_derated,
        scope="0.995 reserve from companion dynamic code, static projection witness",
    )
    if (
        comp_error > 1e-10
        or native_error > 1e-9
        or projection_error > max(m.im for m in MODELS) / 11999 + 1e-8
    ):
        raise ValueError("compiled/native/independent projection mismatch")
    return dict(
        schema="oeal.kang.svs/1",
        doi=DOI,
        source_pdf_sha256=PDF,
        author_zip_sha256=ZIP,
        scripts_sha256=scripts,
        transcription_sha256=src["source_sha256"],
        static_cases=cases,
        native_pins=PINS,
        table_rounding_matches=sum(abs(x) < 5.00001e-5 for c in cases for x in c["differences"]),
        table_cells=6 * len(cases),
        table_rms_case_mean=float(np.mean([c["actual"][3] for c in cases])),
        table_mean_penalty_case_mean=float(np.mean([c["actual"][5] for c in cases])),
        speed_only_rms_case_mean=float(np.mean([c["speed_only_rms"] for c in cases])),
        speed_only_mean_penalty_case_mean=float(
            np.mean([c["speed_only_mean_penalty"] for c in cases])
        ),
        derating_static=derating,
        compiled_samples=total,
        stateless_compiler_calls=2*total,
        native_model_a_equilibrium_points=366,
        raw_infeasible_projected=negative_raw,
        compiled_max_error=comp_error,
        native_model_a_equilibrium_max_derivative=native_error,
        author_grid_vs_independent_projection_max_a=projection_error,
        sag_static=sag,
        lq_underestimated_static=bad,
        models=models,
        trace=traces,
        scope=(
            "Table 2–4 static reference generation; no original dynamics, no hardware. "
            "Author ZIP lacks fixed PCG64 noise/reference CSVs."
        ),
        author_dynamics_reproduced=False,
        hardware_verified=False,
        scientific_acceptance=False,
    )


def jbytes(x):
    return (json.dumps(x, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def run(root, out, verify=False):
    report = render(root)
    models = report.pop("models")
    trace = report.pop("trace")
    files = {name + ".generated.json": jbytes(model) for name, model in models.items()}
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(trace[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(trace)
    files["trace.csv"] = stream.getvalue().encode()
    files["result.json"] = jbytes(report)
    files["receipt.json"] = jbytes(
        dict(
            schema="oeal.kang.svs.receipt/1",
            benchmark_sha256=sha(Path(__file__).read_bytes()),
            artifacts={
                name: dict(bytes=len(data), sha256=sha(data)) for name, data in files.items()
            },
        )
    )
    if verify:
        if out.is_symlink() or not out.is_dir() or set(p.name for p in out.iterdir()) != set(files):
            raise ValueError("receipt inventory differs")
        for name, data in files.items():
            if (out / name).is_symlink() or (out / name).read_bytes() != data:
                raise ValueError("replay differs")
    else:
        if out.exists() or out.is_symlink():
            raise ValueError("fresh output required")
        import tempfile

        with tempfile.TemporaryDirectory(dir=out.parent) as temp:
            stage = Path(temp) / "out"
            stage.mkdir()
            for name, data in files.items():
                (stage / name).write_bytes(data)
            if out.exists() or out.is_symlink():
                raise ValueError("fresh output required")
            stage.rename(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    a = parser.parse_args()
    run(a.source_root, a.out, a.verify_only)
