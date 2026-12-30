"""Zhang 2020 Eq10/25 bounded native fixed-speed, source-clock diagnostic."""

import argparse
import cmath
import csv
import hashlib
import io
import json
import math
import tempfile
from pathlib import Path

import numpy as np

from oeal import algorithm_model, foc, multiphysics, paper_pipeline, paper_source, transforms
from oeal.models import pmsm

DOI = "10.3390/en13061458"
URL = "https://www.mdpi.com/1996-1073/13/6/1458"
PDF_SHA = "17a7e9c617c7c28e1fd070e8bc7ddbdc456bf00ef556a3689c4129e10c50907e"
TRANS_SHA = "e1e810cc0b2f45045f713ec5c5ffd029052f6e0e658cad55d9baf04882ba4e85"
ROOT = Path(__file__).resolve().parents[1]
TRANS = ROOT / "examples/paper/zhang_flywheel_discrete.md"
R, L, PSI, VDC, T = 0.17, 0.00352, 0.091, 300.0, 0.0002
N = 1000
STEPS = (100, 350, 600, 850)
FIGURES = {
    13: (
        "a3c3cf5dafae66b4ade8a37457353de69f0030d9c18f7a4d7eca0914b9ccb864",
        416,
        32,
        539,
        234,
        288,
        6000,
        500,
    ),
    16: (
        "06cacea899534835f5aae22862ff59f066f5a62fed24da548b63147ab99e5d54",
        416,
        28,
        539,
        239,
        292,
        6000,
        1000,
    ),
    19: (
        "1dd20ae0eab79c9533c19302a45111a1fafb7d627da2f34794f6aaae295c3299",
        417,
        31,
        540,
        237,
        292,
        12000,
        500,
    ),
    22: (
        "38ece63b5a0f833c10e71ce3604a6fbdfc00ada38916d7608b57851c36f85948",
        418,
        29,
        537,
        237,
        293,
        12000,
        1000,
    ),
}
MOTOR = pmsm.MotorParameters(R, L, L, PSI, 1, 0.011)
NATIVE = (
    (paper_source, "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078"),
    (paper_pipeline, "4e517c93a3de18e58a0d8cc53195eaa4ccc6805dbb43c35316697e168a0bb40f"),
    (algorithm_model, "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"),
    (foc, "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c"),
    (transforms, "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0"),
    (multiphysics, "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae"),
    (pmsm, "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"),
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def jbytes(obj):
    return (json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def pinned(path, digest):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Missing/linked source: {path.name}")
    raw = path.read_bytes()
    if sha(raw) != digest:
        raise ValueError(f"Source hash mismatch: {path.name}")
    return raw


def load_source(root):
    raw = pinned(root / "source.pdf", PDF_SHA)
    if not raw.startswith(b"%PDF-") or len(raw) != 8311142:
        raise ValueError("Invalid exact PDF")
    try:
        paper_source.ingest_source(root / "source.pdf", citation=DOI, source_kind="paper")
    except ValueError as exc:
        if str(exc) != "empty or invalid page text; no OCR or guess fallback":
            raise
        intake = str(exc)
    else:
        intake = "accepted by local extractor; independently typed transcription retained"
    return paper_source.ingest_source(TRANS, citation=DOI, source_kind="transcription"), intake


def terms(w, inductance=L):
    a = cmath.exp(complex(-R / inductance, -w) * T)
    b = cmath.exp(-2j * w * T) * (-math.expm1(-R * T / inductance)) / R
    c = -1j * w * PSI * (1 - a) / complex(R, w * inductance)
    return a, b, c


def make_spec(source, w, factor, lhat):
    if source["source_sha256"] != TRANS_SHA:
        raise ValueError("Unreviewed transcription")
    a, _, _ = terms(w, lhat)
    g = factor * math.pi * L * cmath.exp(2j * w * T)
    h = -g * a
    params = {
        n: dict(value=v, unit="V/A")
        for n, v in (("gr", g.real), ("gi", g.imag), ("hr", h.real), ("hi", h.imag))
    }
    eqs = []
    for name, expr, unit in (
        ("e_d", "r_d - i_d", "A"),
        ("e_q", "r_q - i_q", "A"),
        ("u_d", "old_u_d + gr*e_d - gi*e_q + hr*old_e_d - hi*old_e_q", "V"),
        ("u_q", "old_u_q + gi*e_d + gr*e_q + hi*old_e_d + hr*old_e_q", "V"),
    ):
        line = name + " = " + expr
        start = source["pages"][0]["text"].index(line)
        eqs.append(
            dict(
                name=name,
                expr=expr,
                unit=unit,
                anchor=dict(page=1, start=start, end=start + len(line), sha256=sha(line.encode())),
            )
        )
    return dict(
        schema="oeal.algorithm-spec/1",
        id="zhang-flywheel-eq10",
        source_sha256=TRANS_SHA,
        period_s=T,
        parameters=params,
        assumptions=[
            "Fixed speed, Eq10 feedback only, no author ESO.",
            "Issue-angle stationary hold and one whole sample computation delay.",
        ],
        inputs=dict.fromkeys(("i_d", "i_q", "r_d", "r_q"), "A"),
        states={
            n: dict(unit=u, initial=0)
            for n, u in (("old_u_d", "V"), ("old_u_q", "V"), ("old_e_d", "A"), ("old_e_q", "A"))
        },
        equations=eqs,
        outputs=dict(u_d="u_d", u_q="u_q"),
        updates=dict(old_u_d="u_d", old_u_q="u_q", old_e_d="e_d", old_e_q="e_q"),
    )


def ref_controller(e, old_e, old_u, w, factor, lhat):
    p = cmath.exp(-(R / lhat + 1j * w) * T)
    return old_u + factor * math.pi * L * cmath.exp(2j * w * T) * (e - p * old_e)


def request(k):
    return 1j * (0 if k < 100 else -6 if k < 350 else -12 if k < 600 else -6 if k < 850 else 0)


def ideal25(factor, ref):
    g = factor * math.pi * L * (-math.expm1(-R * T / L)) / R
    i = np.zeros(len(ref) + 1, dtype=complex)
    for k in range(2, len(i)):
        i[k] = i[k - 1] + g * (ref[k - 2] - i[k - 2])
    return i, g


def native_hold(i, w, t, v, substeps=12):
    def rhs(at, x):
        vd, vq = transforms.park(v.real, v.imag, w * at)
        dx = pmsm.state_derivative(pmsm.PMSMState(*x, w, w * at), pmsm.PMSMInput(vd, vq), MOTOR)
        return np.array([dx.id_a, dx.iq_a])

    x = np.array([i.real, i.imag])
    h = T / substeps
    for p in range(substeps):
        x = multiphysics.rk4(rhs, t + p * h, x, h)
    return complex(*x)


def exact_hold(i, w, t, v):
    # Independent stationary-frame solution with rotating PM back EMF.
    rho = math.exp(-R * T / L)
    theta = cmath.exp(1j * w * t)
    x = complex(R / L, w)
    emf = -1j * w * PSI / L * theta * rho * (cmath.exp(x * T) - 1) / x
    return (i * theta * rho + v * (1 - rho) / R + emf) * cmath.exp(-1j * w * (t + T))


def word(u, angle):
    alpha, beta = transforms.inverse_park(u.real, u.imag, angle)
    a, b, duty = foc.average_svpwm(alpha, beta, VDC)
    if any(not 0 <= x <= 1 for x in duty):
        raise ValueError("Duty outside bound")
    return complex(a, b), abs(complex(a, b) - complex(alpha, beta)) > 1e-9


def independent_word(u, angle):
    v = u * cmath.exp(1j * angle)
    cap = VDC / math.sqrt(3)
    return v if abs(v) <= cap else v * cap / abs(v)


def run_case(source, rpm, factor, lratio, mode):
    if mode not in ("oracle", "advance_angle", "no_delay", "q_cold", "literal_d_cold"):
        raise ValueError("Invalid mode")
    w = rpm * math.tau / 60
    lhat = L * lratio
    a, b, c = terms(w)
    ff = (
        -c / b
        if mode in ("oracle", "advance_angle", "no_delay")
        else (1j * w * PSI if mode == "q_cold" else w * PSI)
    )
    name = f"{rpm}-{factor}-{lratio}-{mode}"
    spec = make_spec(source, w, factor, lhat)
    generated = paper_pipeline.generate_algorithm(spec, source)
    model = algorithm_model.compile_model(generated["specification"], source)
    state = model.initial_state
    i = ir = pe = pu = 0j
    pending, limit = word(ff, -w * T)
    pending_ref = independent_word(ff, -w * T)
    prev_command = ff
    refs = np.array([request(k) for k in range(N)])
    expected, gain = ideal25(factor, refs)
    v = [0j]
    rows = []
    parity = step_diff = loop_diff = eq8_diff = 0.0
    limits = int(limit)
    for k, r in enumerate(refs):
        t = k * T
        old_e = complex(state["old_e_d"], state["old_e_q"])
        old_u = complex(state["old_u_d"], state["old_u_q"])
        out = model.step(dict(i_d=i.real, i_q=i.imag, r_d=float(r.real), r_q=float(r.imag)), state)
        u = complex(out["outputs"]["u_d"], out["outputs"]["u_q"])
        parity = max(parity, abs(u - ref_controller(r - i, old_e, old_u, w, factor, lhat)))
        state = out["state"]
        command = u + ff
        angle = w * (t + T) if mode == "advance_angle" else w * t
        nxt, clipped = word(command, angle)
        limits += int(clipped)
        ru = ref_controller(r - ir, pe, pu, w, factor, lhat)
        pe, pu = r - ir, ru
        nxt_ref = independent_word(ru + ff, angle)
        old = nxt if mode == "no_delay" else pending
        old_ref = nxt_ref if mode == "no_delay" else pending_ref
        end = native_hold(i, w, t, old)
        exact = exact_hold(i, w, t, old)
        ir = exact_hold(ir, w, t, old_ref)
        eq8_diff = max(eq8_diff, abs(exact - (a * i + b * prev_command + c)))
        step_diff = max(step_diff, abs(end - exact))
        loop_diff = max(loop_diff, abs(end - ir))
        rows.append(
            [
                name,
                k,
                t,
                r.real,
                r.imag,
                i.real,
                i.imag,
                command.real,
                command.imag,
                angle,
                k if mode == "no_delay" else k - 1,
                old.real,
                old.imag,
                end.real,
                end.imag,
                ir.real,
                ir.imag,
                expected[k + 1].real,
                expected[k + 1].imag,
                int(clipped),
            ]
        )
        i, pending, pending_ref, prev_command = end, nxt, nxt_ref, command
        v.append(i)
    v = np.array(v)
    settle = []
    for k in STEPS:
        hits = [n for n in range(k, k + 26) if max(abs(v.imag[n : n + 25] - refs[k].imag)) <= 0.3]
        settle.append((hits[0] - k) * T if hits else None)
    s = dict(
        case=name,
        rpm=rpm,
        gain_factor=factor,
        lhat_ratio=lratio,
        mode=mode,
        ticks=N,
        g0=gain,
        clip_count=limits,
        ff_dq=[ff.real, ff.imag],
        scalar_complex_diff_v=parity,
        native_exact_step_diff_a=step_diff,
        native_independent_loop_diff_a=loop_diff,
        printed_eq8_old_issue_diff_a=eq8_diff,
        nominal_eq25_diff_a=float(max(abs(v - expected))),
        max_abs_id_poststep_a=float(max(abs(v[100:].real))),
        peak_before_first_reference_a=float(max(abs(v[:100]))),
        min_iq_a=float(min(v.imag)),
        max_iq_a=float(max(v.imag)),
        settle_0p3_a_5ms_s=settle,
    )
    return generated, s, rows


def figures(root):
    from PIL import Image

    result = []
    for num, (pin, height, x0, x1, yd, yq, rpm, gain) in FIGURES.items():
        raw = pinned(root / f"fig{num:03}.jpg", pin)
        with Image.open(io.BytesIO(raw)) as im:
            if im.size != (550, height) or im.format != "JPEG":
                raise ValueError("Figure dimensions mismatch")
            r, g, b = np.array(im.convert("RGB"), dtype=np.int16).transpose(2, 0, 1)
        dmask = np.minimum(r, b) - g > 35
        qmask = g - np.maximum(r, b) > 35
        dy, dx = np.where(dmask[yd - 20 : yd + 21, x0 + 5 : x1 - 5])
        qy, qx = np.where(qmask[yq - 20 : yq + 60, x0 + 5 : x1 - 5])
        if len(set(dx)) < 0.8 * (x1 - x0 - 10) or len(set(qx)) < 0.8 * (x1 - x0 - 10):
            raise ValueError("Source trace coverage")
        dm = float(max(abs(dy - 20)))
        qm = float(max(qy - 20))

        def bound(m, div=yq - yd):
            return [max(0, m - 3) * 16 / (div + 2), (m + 3) * 16 / (div - 2)]

        result.append(
            dict(
                figure=num,
                sha256=pin,
                rpm=rpm,
                gain_factor=gain,
                visible_d_max_ink_a=bound(dm),
                visible_q_negative_max_ink_a=bound(qm),
                time_pixel_s=0.2 / (x1 - x0),
                amplitude_pixel_a=16 / (yq - yd),
                scope="Visible color-ink envelope, not raw sample data",
            )
        )
    return result


def render(root):
    pins = {}
    for module, digest in NATIVE:
        path = ROOT / "src" / Path(*module.__name__.split(".")).with_suffix(".py")
        if Path(module.__file__).resolve() != path.resolve():
            raise ValueError("Native module path mismatch")
        pinned(path, digest)
        pins[str(path.relative_to(ROOT))] = digest
    source, intake = load_source(root)
    fs = figures(root)
    cs = [(rpm, g, 1.0, "oracle") for rpm in (6000, 12000) for g in (500, 1000)]
    cs += [(12000, g, ratio, "oracle") for g in (500, 1000) for ratio in (0.8, 1.2)]
    cs += [(12000, 500, 1.0, m) for m in ("advance_angle", "no_delay", "q_cold", "literal_d_cold")]
    rows, ss, files = [], [], {}
    for args in cs:
        model, s, trace = run_case(source, *args)
        files[s["case"] + ".generated.json"] = jbytes(model)
        ss.append(s)
        rows.extend(trace)
    if max(s["nominal_eq25_diff_a"] for s in ss[:3]) > 2e-7 or any(s["clip_count"] for s in ss[:3]):
        raise ValueError("Unclipped nominal recurrence failure")
    if ss[3]["clip_count"] == 0 or ss[3]["nominal_eq25_diff_a"] < 0.1:
        raise ValueError("High-speed high-gain voltage-limit failure not retained")
    if (
        max(s["native_independent_loop_diff_a"] for s in ss) > 2e-6
        or max(s["scalar_complex_diff_v"] for s in ss) > 1e-9
    ):
        raise ValueError("Reference mismatch")
    if min(s["nominal_eq25_diff_a"] for s in ss[8:10]) < 0.1:
        raise ValueError("Timing negative did not distinguish")
    for f in fs:
        s = next(s for s in ss[:4] if s["rpm"] == f["rpm"] and s["gain_factor"] == f["gain_factor"])
        lo, hi = f["visible_q_negative_max_ink_a"]
        f["native_q_negative_max_a"] = -s["min_iq_a"]
        f["native_q_negative_max_within_ink_bounds"] = lo <= -s["min_iq_a"] <= hi
        f["native_max_abs_id_a"] = s["max_abs_id_poststep_a"]
    report = dict(
        schema="oeal.zhang.flywheel/1",
        doi=DOI,
        source=URL,
        source_pdf_sha256=PDF_SHA,
        source_pdf_verified=True,
        source_ingest_strict_status=intake,
        transcription_sha256=TRANS_SHA,
        source_kind="transcription",
        base_commit="f45c0aafc0590b4e39f1ca6795c865a8e1698183",
        native_pins=pins,
        source_figures=fs,
        cases=ss,
        native_periods=len(rows),
        compiled_eq10_verified=True,
        nominal_eq25_unclipped_cases_verified=3,
        nominal_eq25_high_speed_high_gain_failed=True,
        author_eso_verified=False,
        original_author_experiment_reproduced=False,
        independent_hardware_verified=False,
        scientific_acceptance=False,
        scope="Source-clock averaged PMSM, exact discrete EMF cancellation fixture, not author ESO",
    )
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(
        (
            "case tick time_s ref_d ref_q id iq issued_d issued_q issue_angle "
            "loaded_epoch applied_alpha applied_beta id_next iq_next id_exact iq_exact "
            "eq25_d eq25_q clipped"
        ).split()
    )
    writer.writerows(rows)
    files.update({"result.json": jbytes(report), "trace.csv": stream.getvalue().encode()})
    files["receipt.json"] = jbytes(
        dict(
            schema="oeal.zhang.flywheel.receipt/1",
            benchmark_sha256=sha(Path(__file__).read_bytes()),
            artifacts={n: dict(sha256=sha(v), bytes=len(v)) for n, v in files.items()},
        )
    )
    return files


def run(root, out, verify=False):
    root, out = Path(root), Path(out)
    if out.is_symlink() or (out.exists() and not verify):
        raise ValueError("Output must be fresh or verify-only")
    files = render(root)
    if verify:
        if not out.is_dir() or {p.name for p in out.iterdir()} != set(files):
            raise ValueError("Receipt inventory mismatch")
        for n, r in files.items():
            p = out / n
            if p.is_symlink() or not p.is_file() or p.read_bytes() != r:
                raise ValueError(f"Receipt replay mismatch: {n}")
    else:
        with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
            stage = Path(tmp) / "result"
            stage.mkdir()
            for n, r in files.items():
                p = stage / n
                p.write_bytes(r)
                if p.read_bytes() != r:
                    raise ValueError("Staged artifact mismatch")
            if out.exists() or out.is_symlink():
                raise ValueError("Output must remain fresh")
            stage.rename(out)
    return json.loads(files["result.json"])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--verify-only", action="store_true")
    a = parser.parse_args(argv)
    try:
        run(a.source_root, a.out, a.verify_only)
    except (OSError, ValueError, RuntimeError, ImportError) as exc:
        parser.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
