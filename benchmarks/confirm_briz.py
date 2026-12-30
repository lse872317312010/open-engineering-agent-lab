"""Publish source Briz complex PI and exact archived native component replay."""

import argparse
import cmath
import csv
import hashlib
import io
import json
import math
import tempfile
import zipfile
from pathlib import Path

from oeal.agent_tools import record_ledger_object
from oeal.algorithm_model import compile_model
from oeal.briz_confirmation import MANIFEST, MODEL, PDF, PERIOD, L, R, confirm
from oeal.ir import document_hash
from oeal.paper_pipeline import _write_json, generate_algorithm
from oeal.paper_source import ingest_source, read_json

ROOT = Path(__file__).resolve().parents[1]
PDF_BYTES = 255219
ARCHIVE_BYTES = 4021591
ARCHIVE = "35e45a4ea4e2ba0443d1276966e66e86f16478477101ce0c08c3d77bdd480ba9"
TRACE = "cc725804fafbab982afb284c4b577760be6e770d33376a9c9b137e370fc81cd7"
RESULT = "de8fe57d713993bbdee8b56cb0ef619873eb4b00c9df912d100c63c06f896242"
CASE = "fig12b_dq_0.0001_False"


def reviewed():
    notes = ROOT / "examples/paper"
    source = ingest_source(
        notes / "classic_briz.md",
        citation="Classic paper briz; derived transcription",
        source_kind="transcription",
    )
    document = generate_algorithm(read_json(notes / "classic_briz.json"), source)
    return document, source


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _file_bytes(path, size, digest):
    p = Path(path).absolute()
    if not p.is_file() or p.resolve() != p or p.stat().st_size != size:
        raise ValueError("exact unlinked Briz source/archive required")
    raw = p.read_bytes()
    if _sha(raw) != digest:
        raise ValueError("Briz source/archive bytes differ")
    return raw


def archived_replay(document, source, path):
    if document_hash(document) != MODEL or document_hash(source) != MANIFEST:
        raise ValueError("wrong reviewed Briz model/source for native archive")
    raw = _file_bytes(path, ARCHIVE_BYTES, ARCHIVE)
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        if set(archive.namelist()) != {
            "reproduce.py",
            "independent_summary.py",
            "native_trace.csv",
            "results.json",
            "independent_summary.json",
            "README.md",
            "SHA256SUMS",
        }:
            raise ValueError("Briz exact archive inventory differs")
        trace = archive.read("native_trace.csv")
        result = archive.read("results.json")
    if _sha(trace) != TRACE or _sha(result) != RESULT:
        raise ValueError("Briz archived member identity differs")
    data = json.loads(result)
    if (
        data["source_pdf_sha256"] != PDF
        or data["native_sha256"] != _sha((ROOT / "src/oeal/models/pmsm.py").read_bytes())
        or data["conditions"]["fig12b"] != [200.0, 1.0, "complex"]
        or data["r_ohm"] != R
        or data["l_h"] != L
    ):
        raise ValueError("Briz archived native/source identity differs")
    chosen = next(
        r for r in data["results"]["fig12b"] if r["frame"] == "dq" and r["dt_s"] == PERIOD
    )
    if (
        chosen["one_tick_latency"]
        or chosen["dip_in_two_pixel_band"]
        or chosen["peak_in_two_pixel_band"]
    ):
        raise ValueError("Briz selected archived figure comparison differs")
    rows = [r for r in csv.DictReader(io.StringIO(trace.decode("utf-8"))) if r["case"] == CASE]
    if len(rows) != 1001:
        raise ValueError("Briz native archived sample count differs")
    model = compile_model(document["specification"], source)
    omega = math.tau * 200
    f = -R / L - 1j * omega
    a = cmath.exp(f * PERIOD)
    b = (a - 1) / (f * L)
    max_u = max_z = max_i = 0.0
    checks = []
    original_initial = None
    for k, r in enumerate(rows):
        if (
            r["hold_frame"] != "dq"
            or r["one_tick_latency"] != "0"
            or float(r["clock_s"]) != PERIOD
            or float(r["time_s"]) != k * PERIOD
        ):
            raise ValueError("Briz archive sample clock differs")
        vals = {n: float(v) for n, v in r.items() if n not in ("case", "hold_frame")}
        if not all(math.isfinite(v) for v in vals.values()):
            raise ValueError("Briz nonfinite native sample")
        e = complex(
            vals["reference_d_A"] - vals["native_id_A"], vals["reference_q_A"] - vals["native_iq_A"]
        )
        state = dict(zd=vals["native_integrator_d_V"], zq=vals["native_integrator_q_V"])
        if k == 0:
            original_initial = state.copy()
            if abs(complex(*state.values())) < 1.0:
                raise ValueError("Briz nonzero equilibrium initial state missing")
        out = model.step(dict(ed=e.real, eq=e.imag, omega=omega), state)
        cmd = complex(out["outputs"]["vd"], out["outputs"]["vq"])
        c = complex(vals["requested_vd_V"], vals["requested_vq_V"])
        accepted = complex(vals["accepted_vd_V"], vals["accepted_vq_V"])
        uerr = abs(cmd - c)
        if c != accepted:
            raise ValueError("Briz undelayed held-command archive differs")
        max_u = max(max_u, uerr)
        if k + 1 < len(rows):
            nxt = rows[k + 1]
            zerr = abs(
                complex(out["state"]["zd"], out["state"]["zq"])
                - complex(float(nxt["native_integrator_d_V"]), float(nxt["native_integrator_q_V"]))
            )
            i = complex(vals["native_id_A"], vals["native_iq_A"])
            ierr = abs(
                a * i + b * accepted - complex(float(nxt["native_id_A"]), float(nxt["native_iq_A"]))
            )
            max_z = max(max_z, zerr)
            max_i = max(max_i, ierr)
        else:
            zerr = ierr = None  # terminal sample has no subsequent physical interval
        checks.append([k, vals["time_s"], uerr, zerr, ierr])
    if max_u > 1e-10 or max_z > 1e-10 or max_i > 1e-7:
        raise ValueError("Briz archived actual native recurrence mismatch")
    summary = dict(
        case=CASE,
        archive_sha256=ARCHIVE,
        trace_member_sha256=TRACE,
        result_member_sha256=RESULT,
        recorded_samples=len(rows),
        recorded_active_intervals=len(rows) - 1,
        initial_integrator_V=original_initial,
        clock_s=PERIOD,
        hold_frame="dq",
        one_tick_latency=False,
        generated_command_max_error_V=max_u,
        generated_state_max_error_V=max_z,
        independent_rl_hold_max_error_A=max_i,
        phase_dip_model_A=chosen["min_after_phase_step_A"],
        phase_dip_source_raster_A=data["source"]["readings"]["fig12b"]["phase_dip"]["nominal_A"],
        phase_dip_two_pixel_band_A=data["source"]["readings"]["fig12b"]["phase_dip"]["two_px_A"],
        phase_dip_inside_band=False,
        amplitude_peak_inside_band=False,
        scope=(
            "archived synthetic native replay, preloaded equilibrium; "
            "not author hardware or new native run"
        ),
    )
    return summary, checks


def publish(source_pdf, source_archive, output):
    if not _file_bytes(source_pdf, PDF_BYTES, PDF).startswith(b"%PDF-"):
        raise ValueError("Briz source not PDF")
    out = Path(output).absolute()
    if (
        out.exists()
        or out.is_symlink()
        or not out.parent.is_dir()
        or out.parent.resolve() != out.parent
    ):
        raise ValueError("fresh unlinked confirmation output required")
    document, source = reviewed()
    report, witnesses, columns, rows = confirm(document, source)
    summary, native = archived_replay(document, source, source_archive)
    report.update(
        pdf_identity_checked_by_wrapper=True,
        publication_wrapper_sha256=_sha(Path(__file__).read_bytes()),
        native_archived_replay=summary,
    )
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "confirmation"
        stage.mkdir()
        _write_json(stage / "model.json", document)
        report["model_file_sha256"] = _sha((stage / "model.json").read_bytes())
        for name, fields, records in (
            ("independent-cases", list(witnesses[0]), [list(v.values()) for v in witnesses]),
            ("trace", columns, rows),
            (
                "native-checks",
                ["tick", "time_s", "command_error_V", "state_error_V", "rl_hold_error_A"],
                native,
            ),
        ):
            path = stage / (name + ".csv")
            with path.open("x", encoding="utf-8", newline="") as stream:
                writer = csv.writer(stream)
                writer.writerow(fields)
                writer.writerows(records)
            report[name + "_sha256"] = _sha(path.read_bytes())
        ledger = stage / "ledger"
        ledger.mkdir()
        digest = record_ledger_object(ledger, {"algorithm_confirmation": report})
        if (
            record_ledger_object(ledger, {"algorithm_confirmation": report}, verify_existing=True)
            != digest
        ):
            raise ValueError("Briz staged ledger differs")
        report["ledger_object_sha256"] = digest
        _write_json(stage / "confirmation.json", report)
        if read_json(stage / "confirmation.json") != report or out.exists() or out.is_symlink():
            raise ValueError("Briz staged output differs or destination no longer fresh")
        stage.rename(out)
    return out / "confirmation.json"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--source-archive", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        print(publish(args.source_pdf, args.source_archive, args.output))
    except (ValueError, OSError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
