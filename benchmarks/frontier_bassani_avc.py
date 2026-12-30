"""Bassani AVC: measured phase/amplitude table and conditional source-native injection."""

import argparse
import hashlib
import json
import math
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from types import SimpleNamespace

from benchmarks.reproduce_hu_fscd import advance_electrical
from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.models.pmsm import MotorParameters
from oeal.paper_source import verify_source
from oeal.transforms import inverse_park

DOI = "10.3390/electronics13173442"
SOURCE = "https://mdpi-res.com/d_attachment/electronics/electronics-13-03442/article_deploy/electronics-13-03442.pdf"
DATASET = "10.5281/zenodo.11221063"
PINS = {
    "paper.pdf": (4485997, "b50bfb1c7a6e2b1faad74115fca61be30ceee5571e071b0c400fdb8f46a0e27a"),
    "Data_analysis_650-rpm.xlsx": (
        28708,
        "f0890718f19ad62d2f73367a67d5f94152d2d7f09daf9df997026d975c1c2d90",
    ),
}
ARCHIVE = dict(
    size=821375634,
    md5="96e1a9a9c1afb959f34cded6f67512b3",
    selected_member_crc32="7ebf5ed8",
    header_crc32="07b57e5c",
    decoded_header_crc32="afa8f24a",
    acquired_ranges=[[0, 31], [821310098, 821375633], [32, 262175]],
)

R, L, P, TS = 0.0082, 32e-6, 4, 1e-4
K = (0.05, 0.06, 0.07, 0.08, 0.09)
PHASE = (-1.05, -0.79, 0.0, 0.79, 1.05)
TABLE = {
    650: (
        (-7.5, -10, -7.5, -1, 0),
        (-5, -8.5, -11.5, -1, 0.5),
        (-5, -8, -13.5, -1.5, 0),
        (0, -2, -9, -1, 0.5),
        (1.5, 0, -5, -1, 1),
    ),
    800: (
        (-2.5, -5, -11, -2, 0),
        (-1.5, -4, -17.5, -2.5, -0.5),
        (-0.5, -3, -29, -2, 0),
        (1.5, 0, -13, -2, 0),
        (2, 0, -8, -2, 0),
    ),
}
TEXT = (
    "Bassani et al. DOI 10.3390/electronics13173442 Eq16-17 and Fig3. "
    "v'q=vq+vo; vo=Kinj sin(72 theta_mech+phi). "
    "Voltage modulation index dimensionless, actual V conversion unavailable. "
    "Section1.3 says d-axis, Eq16-17 and Fig3 support q-axis; preserve both."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_inputs(root):
    root = Path(root)
    if root.resolve() != root.absolute():
        raise ValueError("linked source root")
    for n, (size, digest) in PINS.items():
        p = root / n
        if (
            not p.is_file()
            or p.is_symlink()
            or p.stat().st_size != size
            or sha(p.read_bytes()) != digest
        ):
            raise ValueError(f"wrong source identity: {n}")


def workbook_metrics(root):
    """Read only exact worksheet cells; no formulas, macros, chart execution."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    path = Path(root) / "Data_analysis_650-rpm.xlsx"
    with zipfile.ZipFile(path) as x:
        strings = [
            n.text for n in ET.fromstring(x.read("xl/sharedStrings.xml")).findall("m:si/m:t", ns)
        ]
        cells = {}
        for c in ET.fromstring(x.read("xl/worksheets/sheet1.xml")).findall(".//m:c", ns):
            v = c.find("m:v", ns)
            if v is None:
                continue
            if c.find("m:f", ns) is not None:
                raise ValueError("unexpected worksheet formula")
            cells[c.attrib["r"]] = strings[int(v.text)] if c.get("t") == "s" else float(v.text)
    bands = []
    for top, freq in zip((2, 10, 18), (771, 782, 793), strict=True):
        if cells[f"B{top}"] != f"{freq} Hz" or cells[f"C{top + 1}"] != "Vd":
            raise ValueError("wrong source band/axis label")
        if [cells[f"{c}{top + 1}"] for c in "DEFGH"] != list(PHASE):
            raise ValueError("wrong source phase")
        q = []
        for i, k in enumerate(K):
            row = top + 2 + i
            if cells[f"B{row}"] != 650 or not math.isclose(cells[f"C{row}"], k, abs_tol=1e-12):
                raise ValueError("wrong source speed/amplitude")
            q.append([cells[f"{c}{row}"] for c in "DEFGH"])
        bands.append(q)
    count = sum(len(row) for b in bands for row in b)
    if count != 75 or bands[1] != [list(x) for x in TABLE[650]]:
        raise ValueError("workbook and publisher center table differ")
    ids = [int(cells[f"{c}{row}"]) for row in range(4, 9) for c in "JKLMN"]
    if sorted(ids) != list(range(36, 61)):
        raise ValueError("wrong source recording IDs")
    return dict(
        measured_cells=count,
        publisher_center_table_matches=25,
        workbook_band_labels_Hz=[771, 782, 793],
        nominal_harmonics_Hz=[769.1666666666666, 780.0, 790.8333333333334],
        workbook_axis_label="Vd",
        unique_recordings=len(ids),
        optimal_recording_id=ids[12],
        optimum_db_by_band=[b[2][2] for b in bands],
        positive_db_cells_by_band=[sum(v > 0 for row in b for v in row) for b in bands],
        workbook_is_processed_summary=True,
        raw_waveform_replayed=False,
    )


def compile_injection():
    d = sha(TEXT.encode())
    src = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=d,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=d)],
        )
    )
    a = dict(page=1, start=0, end=len(TEXT), sha256=d)
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="bassani-avc-eq16-17",
            period_s=TS,
            source_sha256=d,
            assumptions=[
                "q-axis Eq16; separate d-axis negative.",
                "sin/cos evaluated with 72 times measured mechanical angle.",
            ],
            inputs=dict(k="1", s="1", c="1", sp="1", cp="1", q="1"),
            parameters={},
            states={},
            equations=[
                dict(name="vo", expr="k*(s*cp+c*sp)", unit="1", anchor=a),
                dict(name="qp", expr="q+vo", unit="1", anchor=a),
            ],
            outputs=dict(vo="vo", qp="qp"),
            updates={},
        ),
        src,
    )


def phasor_fit(y, k, p, mask):
    import numpy as np

    x = k * np.exp(1j * p)
    # Physically constrained normalized single-complex-transfer model.
    # Use deterministic exhaustive 2D grid with local refinement (no SciPy).
    centre = 0j
    half = 32.0
    for _ in range(5):
        q = np.linspace(-half, half, 65)
        h = (centre + q[:, None] + 1j * q[None, :]).reshape(-1)
        pred = np.abs(1 + h[:, None] * x[mask]) ** 2
        loss = np.sum((pred - y[mask]) ** 2, axis=1)
        centre = h[int(np.argmin(loss))]
        half /= 16
    pred = np.abs(1 + centre * x) ** 2
    return centre, pred


def table_metrics():
    import numpy as np

    k, p = np.meshgrid(K, PHASE, indexing="ij")
    result = {}
    for rpm, table in TABLE.items():
        db = np.asarray(table, float)
        y = 10 ** (db / 10)
        mask = p != 0  # no optimal phase column in training
        X = np.stack((2 * k * np.cos(p), -2 * k * np.sin(p), k * k), axis=-1)
        coef = np.linalg.lstsq(X[mask], y[mask] - 1, rcond=None)[0]
        unrestricted = 1 + X @ coef
        h, pred = phasor_fit(y, k, p, mask)
        h_all, pred_all = phasor_fit(y, k, p, np.ones_like(mask, bool))
        hold_db = 10 * np.log10(pred[~mask])
        all_db = 10 * np.log10(pred_all)
        minimum = np.unravel_index(int(np.argmin(db)), db.shape)
        result[str(rpm)] = dict(
            measured_conditions=25,
            training_conditions=20,
            heldout_conditions=5,
            improves=int((db < 0).sum()),
            worsens=int((db > 0).sum()),
            unchanged=int((db == 0).sum()),
            reported_best_db=float(db[minimum]),
            reported_best_k=float(k[minimum]),
            reported_best_phase_rad=float(p[minimum]),
            measured_heldout_db=db[~mask].tolist(),
            predicted_heldout_db=hold_db.tolist(),
            heldout_rmse_db=float(np.sqrt(np.mean((hold_db - db[~mask]) ** 2))),
            full_fit_rmse_db=float(np.sqrt(np.mean((all_db - db) ** 2))),
            h_train=[float(h.real), float(h.imag)],
            h_all=[float(h_all.real), float(h_all.imag)],
            unconstrained_holdout_negative_power=int((unrestricted[~mask] < 0).sum()),
            closure_error=float(coef[2] - coef[0] ** 2 - coef[1] ** 2),
            amplitude_ratio=float(10 ** (db[minimum] / 20)),
            wrong_db_as_amplitude_ratio=float(10 ** (db[minimum] / 10)),
        )
    return result


def native_probe():
    import numpy as np

    # Flux and inertia are arbitrary placeholders, not paper identification.
    # Subtract the common baseline at fixed speed: they cancel electrical perturbation.
    motor = MotorParameters(R, L, L, 0.01, P, 0.01)
    compiled = compile_injection()
    result = []
    maxc = 0.0
    for rpm in TABLE:
        w = rpm * 2 * math.pi * P / 60
        target = rpm * 72 / 60
        case = SimpleNamespace(w=w, h=TS)
        a = np.exp(complex(-R / L, -w) * TS)
        b = np.exp(-1j * w * TS) * (-math.expm1(-R * TS / L)) / R
        for axis, order in (("q", 72), ("d", 72), ("q", 72 * P)):
            x = np.zeros(2)
            base = np.zeros(2)
            exact = 0j
            data = []
            err = 0.0
            for tick in range(1200):
                t = tick * TS
                theta = t * 2 * math.pi * rpm / 60
                ph = order * theta
                vo = math.sin(ph)
                # Test Eq17 dimensionless source modulation on compiled ports.
                k = K[tick % 5]
                phi = PHASE[tick % 5]
                got = compiled.step(
                    dict(
                        k=k,
                        s=math.sin(ph),
                        c=math.cos(ph),
                        sp=math.sin(phi),
                        cp=math.cos(phi),
                        q=0.1,
                    ),
                    compiled.initial_state,
                )["outputs"]
                maxc = max(maxc, abs(got["vo"] - k * math.sin(ph + phi)))
                # Conditional unit voltage perturbation, not author's modulator scale.
                u = complex(vo, 0) if axis == "d" else complex(0, vo)
                baseline = complex(0, w * motor.flux_linkage_wb)
                va, vb = inverse_park((baseline + u).real, (baseline + u).imag, w * t)
                ba, bb = inverse_park(baseline.real, baseline.imag, w * t)
                x = advance_electrical(case, motor, x, t, va, vb, 4)
                base = advance_electrical(case, motor, base, t, ba, bb, 4)
                exact = a * exact + b * u
                delta = complex(*(x - base))
                err = max(err, abs(delta - exact))
                if tick >= 200:
                    data.append(delta)
            data = np.asarray(data)
            t = np.arange(201, 1201) * TS
            iq = data.imag

            def mag(f, values=iq, times=t):
                return float(abs(np.mean(values * np.exp(-2j * math.pi * f * times))) * 2)

            # Independent complex discrete steady-state phasor from positive/negative
            # sinusoidal frequency components.
            nu = 2 * math.pi * (rpm * order / 60) * TS
            u0 = 1j if axis == "q" else 1.0
            pos = b * u0 / (2j) / (np.exp(1j * nu) - a)
            neg = -b * u0 / (2j) / (np.exp(-1j * nu) - a)
            ideal_q = abs((pos - np.conj(neg)) / 1j)
            actual_q = mag(rpm * order / 60)
            result.append(
                dict(
                    rpm=rpm,
                    axis=axis,
                    mechanical_order=order,
                    ticks=1200,
                    target_hz=target,
                    generated_hz=rpm * order / 60,
                    q_current_at_target_A_per_V=mag(target),
                    q_current_at_generated_A_per_V=actual_q,
                    exact_steady_q_A_per_V=float(ideal_q),
                    steady_q_difference_A_per_V=abs(actual_q - ideal_q),
                    native_exact_max_A=err,
                )
            )
    return dict(
        rows=result, compiler_max_modulation=maxc, compiler_sha=document_hash(compiled.description)
    )


def run(root):
    verify_inputs(root)
    return dict(
        doi=DOI,
        source=SOURCE,
        dataset=DATASET,
        asset_sha256={n: v[1] for n, v in PINS.items()},
        paper_table_label="torque",
        paper_measurement_body="Y-axis acceleration level",
        model_axis_intro="d",
        model_axis_eq16_fig3="q",
        current_bandwidth_Hz=700,
        pwm_Hz=10000,
        measured=table_metrics(),
        native=native_probe(),
        workbook=workbook_metrics(root),
        archive=ARCHIVE,
        original_closed_loop_acceptance=False,
        independent_hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source_root", type=Path)
    a = p.parse_args()
    print(json.dumps(run(a.source_root.resolve()), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
