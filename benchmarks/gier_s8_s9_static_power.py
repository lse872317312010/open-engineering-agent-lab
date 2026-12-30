"""Gier source S8/S9 static loss/port arithmetic; no dynamic or hardware claim."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import zipfile
from pathlib import Path

import numpy as np

from oeal import algorithm_model, ir, paper_source, transforms

BASE = "d73620d48d5f59ea0bca1bf478c982a984606432"
DOI = "10.3390/en17236096"
COMPANION = "10.3390/en17194796"
PDF = (3863038, "4b31229e5f03aeffc8551ce7b7360a96d178d5d27f0b487a94e32a8aed7e2763")
ZIP = (9556860, "d1d1df8c2da700e2536567fbd2ea1d05bb8bba72e7dead7308c66ad37589b35a")
S8 = (5557638, "615b0d43d23b75312457ad93ebc753498c5956af6ef30fc2b8343bca9d35534c")
S9 = (4598272, "374f4c8583329dda4d0f872480267111f29b5fe96455a55ec41ee8de05d4534d")
PINS = {
    algorithm_model: "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    paper_source: "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    transforms: "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    ir: "cd48428285886634162285207235cc74f1ee97beb807a164664359f28302f54b",
}
CATEGORIES = (
    "Stator_Copper_Loss",
    "Iron_Loss",
    "Magnet_Loss",
    "Sleeve_Loss",
    "Banding_Loss",
    "Mechanical_Loss",
    "External_Line_Loss",
    "Custom_Loss_Total",
)
NOTE = (
    "Derived conditional static power identities using author S8/S9 source column units. "
    "Amplitude-invariant dq peak, terminal power 1.5*(vd*id+vq*iq), DC power bus*idc; "
    "shaft and electromagnetic power torque*mechanical angular speed. "
    "Torque N*m represented by energy-equivalent A*V*s; omega in 1/s. "
    "No time-step integration or author controller."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(path, identity):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != identity[0]:
        raise ValueError("exact unlinked source required")
    raw = p.read_bytes()
    if sha(raw) != identity[1]:
        raise ValueError("reviewed source bytes differ")
    return raw


def check_runtime():
    root = Path(__file__).resolve().parents[1]
    for mod, digest in PINS.items():
        path = root / "src/oeal" / (mod.__name__.split(".")[-1] + ".py")
        if Path(mod.__file__).resolve() != path or sha(path.read_bytes()) != digest:
            raise ValueError("reviewed native adapter differs")


def scalar_unit(v):
    if v.size == 0:
        return ""
    return str(v.item())


def load_sources(pdf, companion):
    import openpyxl
    from scipy.io import loadmat

    exact(pdf, PDF)
    with zipfile.ZipFile(io.BytesIO(exact(companion, ZIP))) as z:
        raw8, raw9 = z.read("File S8.xlsx"), z.read("File S9.mat")
    if (len(raw8), sha(raw8)) != S8 or (len(raw9), sha(raw9)) != S9:
        raise ValueError("reviewed S8/S9 members differ")
    mat = loadmat(io.BytesIO(raw9), verify_compressed_data_integrity=True)
    units = {scalar_unit(k): scalar_unit(v) for k, v in mat["Units"]}
    wb = openpyxl.load_workbook(io.BytesIO(raw8), read_only=True, data_only=True)
    if len(units) != 71 or set(wb.sheetnames) != set(units) | {"Units", "Arkusz1"}:
        raise ValueError("source 71-channel inventory differs")
    excel_units = {k: v or "" for k, v in wb["Units"].values}
    expected_units = {
        "Speed": "rpm",
        "Shaft_Torque": "Nm",
        "Electromagnetic_Torque": "Nm",
        "Shaft_Power": "W",
        "Electromagnetic_Power": "W",
        "Terminal_Power": "W",
        "Efficiency": "%",
        "Frequency": "Hz",
        "Id_Peak": "A",
        "Iq_Peak": "A",
        "Id_RMS": "A",
        "Iq_RMS": "A",
        "Vd_Peak": "V",
        "Vq_Peak": "V",
        "Vd_RMS": "V",
        "Vq_RMS": "V",
        "Idc": "A",
        "DC_Bus_Voltage": "V",
        "Flux_Linkage_D": "mVs",
        "Flux_Linkage_Q": "mVs",
        "Drive_Cycle_Speed": "rpm",
        "Drive_Cycle_Torque": "Nm",
        "Drive_Cycle_Power": "W",
        "Drive_Cycle_Time": "secs",
    } | {name: "W" for name in CATEGORIES + ("Total_Loss",)}
    if any(units.get(k) != u for k, u in expected_units.items()):
        raise ValueError("source critical power/torque/current units differ")
    escaped = ("kT_Torque_Constant_Peak", "kT_Torque_Constant_RMS")
    if (
        set(excel_units) != set(units)
        or any(excel_units[k] != units[k] for k in units if k not in escaped)
        or any(units[k] != "Nm\r\n/A" or excel_units[k] != "Nm_x000D_\n/A" for k in escaped)
    ):
        raise ValueError("source unit metadata differs")
    values = 0
    nans = 0
    array_count = 0
    for name in units:
        a = mat[name]
        shape = (1, 22) if name.startswith("Drive_Cycle_") else (171, 50)
        if a.shape != shape or a.dtype.kind != "f":
            raise ValueError("source matrix type/shape differs")
        # Exact source has no missing values. Never impute blank or nonnumeric cells.
        rows = list(wb[name].values)
        if len(rows) != shape[0] or any(
            len(r) != shape[1] or any(type(x) not in (float, int) for x in r) for r in rows
        ):
            raise ValueError("nonnumeric/missing source cell")
        b = np.array(rows, dtype=float)
        if not np.array_equal(a, b, equal_nan=True):
            raise ValueError("S8/S9 matrix paraphrase differs")
        if np.isinf(a).any() or np.isnan(a).any():
            raise ValueError("nonfinite source cell, no imputation")
        values += a.size
        nans += int(np.isnan(a).sum())
        array_count += 1
    if values != 572938 or array_count != 71:
        raise ValueError("source numeric cell count differs")
    return mat, dict(
        arrays=array_count,
        numeric_cells=values,
        nans=nans,
        exact_numeric_equal=True,
        unit_literal_escape_differences=list(escaped),
    )


def powers(nm, shaft_torque, em_torque, vd, vq, id_a, iq_a, bus, idc):
    w = nm * math.tau / 60
    return (w * shaft_torque, w * em_torque, 1.5 * (vd * id_a + vq * iq_a), bus * idc)


def compiled():
    digest = sha(NOTE.encode())
    src = paper_source.verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=COMPANION + " derived S8/S9 port identities",
            source_kind="transcription",
            source_sha256=digest,
            extractor="utf8",
            pages=[dict(page=1, text=NOTE, sha256=digest)],
        )
    )
    anchor = dict(page=1, start=0, end=len(NOTE), sha256=digest)
    terms = {
        "pshaft_signed": "omega*shaft",
        "pem_signed": "omega*em",
        "pdq": "1.5*(vd*id_a+vq*iq_a)",
        "pdc": "bus*idc",
    }
    return algorithm_model.compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="gier-loss-map-port-identities",
            period_s=1.0,
            source_sha256=digest,
            assumptions=["Stateless algebra; period placeholder not actual source timebase."],
            inputs=dict(
                omega="1/s",
                shaft="A*V*s",
                em="A*V*s",
                vd="V",
                vq="V",
                id_a="A",
                iq_a="A",
                bus="V",
                idc="A",
            ),
            parameters={},
            states={},
            equations=[dict(name=k, expr=v, unit="A*V", anchor=anchor) for k, v in terms.items()],
            outputs={k: k for k in terms},
            updates={},
        ),
        src,
    )


def metric(x):
    a = np.asarray(x, dtype=float)
    if not a.size or not np.isfinite(a).all():
        raise ValueError("invalid comparison values")
    return dict(
        count=int(a.size),
        rms=float(np.sqrt(np.mean(a * a))),
        max_abs=float(np.max(abs(a))),
        abs_over_1e_6=int(np.count_nonzero(abs(a) > 1e-6)),
    )


def compare(m):
    speed = m["Speed"]
    w = speed * math.tau / 60
    tq = m["Shaft_Torque"]
    tqem = m["Electromagnetic_Torque"]
    ps = m["Shaft_Power"]
    pe = m["Electromagnetic_Power"]
    pt = m["Terminal_Power"]
    loss = m["Total_Loss"]
    eta = m["Efficiency"]
    pdq = 1.5 * (m["Id_Peak"] * m["Vd_Peak"] + m["Iq_Peak"] * m["Vq_Peak"])
    pdc = m["Idc"] * m["DC_Bus_Voltage"]
    # Require strictly positive motoring numbers before evaluating ratios.
    pos = (w > 0) & (tq > 0) & (pt > 1e-9)
    negative = ~pos
    if not pos.any() or not negative.any() or np.any(ps[pos] + loss[pos] <= 1e-9):
        raise ValueError("unexpected source positive/exception domain")
    res = {
        "shaft_signed_W": ps - w * tq,
        "shaft_nonnegative_hypothesis_W": ps - np.maximum(w * tq, 0),
        "electromagnetic_signed_W": pe - w * tqem,
        "terminal_dq_peak_W": pt - pdq,
        "terminal_dc_W": pt - pdc,
        "terminal_nonnegative_dc_hypothesis_W": pt - np.maximum(pdc, 0),
        "terminal_minus_shaft_and_total_loss_W": pt - ps - loss,
        "total_loss_categories_W": loss - sum(m[k] for k in CATEGORIES),
        "copper_ac_dc_W": m["Stator_Copper_Loss"]
        - m["Stator_Copper_Loss_AC"]
        - m["Stator_Copper_Loss_DC"],
        "iron_stator_rotor_W": m["Iron_Loss"] - m["Iron_Loss_Stator"] - m["Iron_Loss_Rotor"],
        "mechanical_windage_friction_W": m["Mechanical_Loss"]
        - m["Windage_Loss"]
        - m["Friction_Loss"],
        "terminal_minus_em_copper_only_hypothesis_W": pt - pe - m["Stator_Copper_Loss"],
        "em_minus_shaft_remaining_loss_hypothesis_W": pe - ps - (loss - m["Stator_Copper_Loss"]),
        "current_phase_peak_dq_A": m["Stator_Current_Phase_Peak"]
        - np.hypot(m["Id_Peak"], m["Iq_Peak"]),
        "voltage_phase_peak_dq_V": m["Voltage_Phase_Peak"] - np.hypot(m["Vd_Peak"], m["Vq_Peak"]),
        "current_phase_rms_A": m["Stator_Current_Phase_RMS"]
        - m["Stator_Current_Phase_Peak"] / math.sqrt(2),
        "voltage_phase_rms_V": m["Voltage_Phase_RMS"] - m["Voltage_Phase_Peak"] / math.sqrt(2),
        "line_current_equals_phase_peak_hypothesis_A": m["Stator_Current_Line_Peak"]
        - m["Stator_Current_Phase_Peak"],
        "line_voltage_sqrt3_phase_peak_hypothesis_V": m["Voltage_Line_Peak"]
        - math.sqrt(3) * m["Voltage_Phase_Peak"],
        "frequency_p4_with_literal_speed_Hz": m["Frequency"] - 4 * speed / 60,
        "frequency_p4_conditional_one_rpm_floor_Hz": m["Frequency"] - 4 * np.maximum(speed, 1) / 60,
        "wrong_rms_as_peak_terminal_W": pt
        - 1.5 * (m["Id_RMS"] * m["Vd_RMS"] + m["Iq_RMS"] * m["Vq_RMS"]),
        "wrong_electrical_speed_shaft_W": ps - 4 * w * tq,
        "omit_mechanical_loss_W": pt - ps - (loss - m["Mechanical_Loss"]),
        "omit_iron_loss_W": pt - ps - (loss - m["Iron_Loss"]),
        "em_torque_flux_conditional_peak_Wb_Nm": tqem
        - 6e-3 * (m["Flux_Linkage_D"] * m["Iq_Peak"] - m["Flux_Linkage_Q"] * m["Id_Peak"]),
    }
    contrasts = {
        k: dict(all=metric(v), positive=metric(v[pos]), exception=metric(v[negative]))
        for k, v in res.items()
    }
    # Compile existing scalar model DAG; evaluate original static rows only.
    # Independently use native inverse Park/Clarke to compare balanced phase dot.
    model = compiled()
    max_compiled = 0.0
    max_phase = 0.0
    for i, j in np.ndindex(speed.shape):
        id_a, iq_a, vd, vq, bus, idc = (
            float(m[k][i, j])
            for k in ("Id_Peak", "Iq_Peak", "Vd_Peak", "Vq_Peak", "DC_Bus_Voltage", "Idc")
        )
        nm, st, et = float(speed[i, j]), float(tq[i, j]), float(tqem[i, j])
        expected = powers(nm, st, et, vd, vq, id_a, iq_a, bus, idc)
        out = model.step(
            dict(
                omega=nm * math.tau / 60,
                shaft=st,
                em=et,
                vd=vd,
                vq=vq,
                id_a=id_a,
                iq_a=iq_a,
                bus=bus,
                idc=idc,
            )
        )["outputs"]
        max_compiled = max(
            max_compiled,
            *(
                abs(out[k] - v)
                for k, v in zip(
                    ("pshaft_signed", "pem_signed", "pdq", "pdc"), expected, strict=True
                )
            ),
        )
        abc_i = transforms.inverse_clarke(*transforms.inverse_park(id_a, iq_a, 0.37))
        abc_v = transforms.inverse_clarke(*transforms.inverse_park(vd, vq, 0.37))
        max_phase = max(
            max_phase,
            abs(math.fsum(a * b for a, b in zip(abc_i, abc_v, strict=True)) - expected[2]),
        )
    if max_compiled > 1e-8 or max_phase > 1e-8:
        raise ValueError("independent algebra/compiled parity differs")
    ct = m["Drive_Cycle_Time"][0]
    if not np.all(np.diff(ct) > 0):
        raise ValueError("source drive cycle time order differs")
    cp = m["Drive_Cycle_Power"] - m["Drive_Cycle_Speed"] * math.tau / 60 * m["Drive_Cycle_Torque"]
    return dict(
        source_points=int(speed.size),
        positive_domain=int(pos.sum()),
        exception_domain=int(negative.sum()),
        exception_overlap_counts=dict(
            negative_shaft_torque=int((tq < 0).sum()),
            zero_speed=int((speed == 0).sum()),
            nonpositive_terminal=int((pt <= 1e-9).sum()),
            terminal_exact_zero=int((pt == 0).sum()),
            terminal_tiny_positive=int(((pt > 0) & (pt <= 1e-9)).sum()),
            terminal_negative=int((pt < 0).sum()),
            negative_electromagnetic_power=int((pe < 0).sum()),
            negative_idc=int((m["Idc"] < 0).sum()),
        ),
        contrasts=contrasts,
        efficiency_positive_terminal_only_percent=metric(eta[pos] - 100 * ps[pos] / pt[pos]),
        efficiency_positive_loss_only_percent=metric(
            eta[pos] - 100 * ps[pos] / (ps[pos] + loss[pos])
        ),
        source_drive_cycle=dict(
            points=len(ct),
            power_residual_W=metric(cp),
            time_start_s=float(ct[0]),
            time_end_s=float(ct[-1]),
            minimum_label_delta_s=float(np.min(np.diff(ct))),
        ),
        compiled=dict(
            rows=int(speed.size),
            outputs_per_row=4,
            max_scalar_error_W=max_compiled,
            max_balanced_phase_reference_error_W=max_phase,
            description_sha256=ir.document_hash(model.description),
        ),
    )


def replay(pdf, companion):
    check_runtime()
    mat, parity = load_sources(pdf, companion)
    return dict(
        schema="oeal.gier-s8-s9-static-power/1",
        doi=DOI,
        companion_doi=COMPANION,
        base=BASE,
        source_pins=dict(target_pdf=PDF, companion_zip=ZIP, s8=S8, s9=S9),
        runtime_pins={m.__name__: h for m, h in PINS.items()},
        code_sha256=sha(Path(__file__).read_bytes()),
        parity=parity,
        **compare(mat),
        source_same_model_not_independent=True,
        companion_pdf_binary_available=False,
        author_optimizer_reproduced=False,
        dynamic_waveform_reconstructed=False,
        physical_energy_balance_claimed=False,
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--companion", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args()
    out = a.output.absolute()
    if out.parent.resolve() != out.parent or out.exists() or out.is_symlink():
        raise ValueError("fresh exact private output required")
    raw = (
        json.dumps(replay(a.pdf, a.companion), sort_keys=True, indent=2, allow_nan=False) + "\n"
    ).encode()
    with out.open("xb") as f:
        f.write(raw)


if __name__ == "__main__":
    main()
