"""RT1-T source-scoped sensing-plane regression, not a new servo/plant solver."""

from __future__ import annotations

import csv
import hashlib
import math
from pathlib import Path

import numpy as np

from oeal.ir import document_hash
from oeal.model_view import _node, _signal
from oeal.paper_source import read_json, verify_source
from oeal.studies import stream

DOI = "10.3389/frobt.2024.1416360"
SOURCE_URL = (
    "https://www.frontiersin.org/journals/robotics-and-ai/articles/10.3389/frobt.2024.1416360/full"
)
SOURCE_TEXT = (
    "Schuller et al., Frontiers in Robotics and AI 11:1416360 (2024), DOI "
    "10.3389/frobt.2024.1416360. Sections 4.3 and 5.1 distinguish gear strain-gauge "
    "torque before the output bearing and link-side reference torque after it. "
    "Eq.4 and discussion: bearing resistance fitted by Coulomb 0.24 Nm and viscous "
    "0.17 Nms/rad. Raw author time series and exact PDF binary not obtained. "
    "Figure 7 nominal angular scale is used only for our synthetic link trajectory, "
    "not the author's manually applied motion.\n"
)
SOURCE_SHA256 = "0cb3a1e5644336b42da98397e792189d8b52ea447aab79183c3b5f7372cd62ca"
N = 4096
PERIOD_S = 4.0
AMPLITUDE_RAD = math.pi / 3
COULOMB_NM = 0.24
VISCOUS_NMS_PER_RAD = 0.17
# Existing stream semantics category. A prescribed midpoint observation, not
# a solver integration step or hardware sample clock; setting below says so.
SEMANTICS = "solver_samples"
BEFORE = "gear_transmitted_before_output_bearing"
AFTER = "link_reference_after_output_bearing"
CASES = ("bearing_only", "split_resistance")
BLOCKERS = ["no physical plant, author measurement, or hardware admission"]
CHECKS = {"conditional_identity": True}
COLUMNS = (
    "time_s",
    "link_angle_rad",
    "link_speed_rad_s",
    "common_inertia_gravity_nm",
    "bearing_drag_nm",
    "external_drag_nm",
    BEFORE + "_nm",
    AFTER + "_nm",
)


def source():
    if hashlib.sha256(SOURCE_TEXT.encode()).hexdigest() != SOURCE_SHA256:
        raise ValueError("reviewed source transcription changed")
    return verify_source(
        {
            "schema": "oeal.paper-source/1",
            "citation": f"Schuller et al. {DOI}, publisher HTML Sections 4.3/5.1; transcription",
            "source_kind": "transcription",
            "source_sha256": SOURCE_SHA256,
            "extractor": "utf8",
            "pages": [{"page": 1, "text": SOURCE_TEXT, "sha256": SOURCE_SHA256}],
        }
    )


def plane_settings():
    """Explicit identity shared by both cases. No motor/gear ratio is inferred."""
    return {
        "source_kind": "transcription",
        "source_sha256": source()["source_sha256"],
        "source_pdf_binary_sha256": None,
        "source_url": SOURCE_URL,
        "source_doi": DOI,
        "scope": "synthetic prescribed motion, ideal torque balance only",
        "sample_epoch": "4096 midpoints of one 4s period; not measured or integrated",
        "coordinate": "link_output_axis; no motor-side gear-ratio conversion",
        "sign": "positive torque demand for positive link motion; resisting demand added",
        "planes": {
            BEFORE: {
                "column": BEFORE + "_nm",
                "unit": "N*m",
                "axis": "link_output_axis",
                "epoch": SEMANTICS,
                "location": "gear transmitted torque before output bearing",
            },
            AFTER: {
                "column": AFTER + "_nm",
                "unit": "N*m",
                "axis": "link_output_axis",
                "epoch": SEMANTICS,
                "location": "link reference after output bearing, before external load",
            },
        },
        "source_coefficients": {
            "coulomb_nm": COULOMB_NM,
            "viscous_nms_per_rad": VISCOUS_NMS_PER_RAD,
        },
        "synthetic_parameters": {
            "amplitude_rad": AMPLITUDE_RAD,
            "period_s": PERIOD_S,
            "samples": N,
            "common_inertia_kg_m2": 0.025,
            "common_gravity_amplitude_nm": 0.1,
        },
    }


def paired_streams():
    """Same prescribed motion and common torque; two different resistance splits."""
    settings = plane_settings()
    t = (np.arange(N) + 0.5) * PERIOD_S / N
    omega = 2 * math.pi / PERIOD_S
    a = AMPLITUDE_RAD * np.sin(omega * t)
    v = AMPLITUDE_RAD * omega * np.cos(omega * t)
    # Identical synthetic inertia/gravity for both cases, not source parameters.
    common = -0.025 * omega**2 * a + 0.1 * np.sin(a)
    drag = COULOMB_NM * np.sign(v) + VISCOUS_NMS_PER_RAD * v
    result = {}
    for case, fraction in zip(CASES, (1.0, 0.5), strict=True):
        bearing = fraction * drag
        external = (1 - fraction) * drag
        downstream = common + external
        upstream = common + (bearing + external)
        rows = np.column_stack((t, a, v, common, bearing, external, upstream, downstream))
        result[case] = stream(COLUMNS, rows, SEMANTICS)
    return settings, result


def numerical_check(streams):
    """Independent integrals and rank—not inference of actual device behavior."""
    a, b = (np.asarray(streams[name]["samples"], dtype=float) for name in CASES)
    if a.shape != (N, len(COLUMNS)) or b.shape != a.shape:
        raise ValueError("unexpected paired stream shape")
    same = np.array_equal(a[:, (0, 1, 2, 3, 6)], b[:, (0, 1, 2, 3, 6)])
    drag = a[:, 4]
    peak_v = AMPLITUDE_RAD * 2 * math.pi / PERIOD_S
    c, y = COULOMB_NM, VISCOUS_NMS_PER_RAD * peak_v
    analytic = (c + 2 * y / math.pi, math.sqrt(c * c + 4 * c * y / math.pi + y * y / 2), c + y)
    measured = (
        float(np.mean(np.abs(drag))),
        float(np.sqrt(np.mean(drag**2))),
        float(np.max(np.abs(drag))),
    )
    error = max(abs(x - z) for x, z in zip(analytic, measured, strict=True))
    independent = np.sign(a[:, 2]) * COULOMB_NM + a[:, 2] * VISCOUS_NMS_PER_RAD
    # Upstream observes only sums of the paired bearing/external coefficients.
    columns = np.column_stack((np.sign(a[:, 2]), a[:, 2], np.sign(a[:, 2]), a[:, 2]))
    rank = int(np.linalg.matrix_rank(columns))
    downstream = float(np.max(np.abs(a[:, 7] - b[:, 7])))
    if not (
        same
        and rank == 2
        and error < 1e-7
        and np.array_equal(drag, independent)
        and abs(downstream - analytic[2] / 2) < 1e-7
    ):
        raise ValueError("paired sensing-plane negative control differs from reference")
    return {
        "samples_each": N,
        "upstream_exact_equal": same,
        "upstream_max_difference_nm": float(np.max(np.abs(a[:, 6] - b[:, 6]))),
        "downstream_max_difference_nm": downstream,
        "friction_analytic_mean_rms_peak_nm": analytic,
        "friction_midpoint_mean_rms_peak_nm": measured,
        "friction_max_reference_error_nm": error,
        "coefficient_columns": 4,
        "coefficient_rank": rank,
        "one_rad_s_resisting_upstream_nm": COULOMB_NM + VISCOUS_NMS_PER_RAD,
        "one_rad_s_resisting_downstream_case_a_nm": 0.0,
        "one_rad_s_resisting_downstream_case_b_nm": (COULOMB_NM + VISCOUS_NMS_PER_RAD) / 2,
        "scientific_acceptance": "not_evaluated",
        "hardware_acceptance": "not_evaluated",
        "original_paper_reproduction": "not_evaluated",
    }


def validate_projection(evidence, view, raw_streams):
    """Validate this scoped physical-port projection before any port lookup.

    Reuse the existing paper evidence publication's run.column IDs and exact
    raw stream hashes. This does not modify the generic view schema or allow
    remapping by equal dimension/epoch. A semantic manifest is pinned here
    independently from the mutable view, not inferred from the values.
    """
    settings, trusted = paired_streams()
    record = {key: value for key, value in evidence.items() if key != "ledger_object_sha256"}
    if (
        evidence.get("ledger_object_sha256") != document_hash(record)
        or record["doi"] != DOI
        or record["settings"] != settings
        or record["scientific_acceptance"] != "not_evaluated"
        or record["closed_loop_admission"] != "blocked"
        or record["full_paper_admission"] != "blocked"
        or record["evidence_level"] != "model_simulated"
        or record["models"] != {}
        or record["checks"] != CHECKS
        or record["blockers"] != BLOCKERS
        or record["runs"] != {}
    ):
        raise ValueError("unbound synthetic evidence or invalid admission")
    if set(record["streams"]) != set(CASES) or set(raw_streams) != set(CASES):
        raise ValueError("missing or unexpected sensing-plane stream")
    nodes, signals = [], []
    for case, info in record["streams"].items():
        raw = raw_streams[case]
        if (
            raw != trusted[case]
            or document_hash(raw) != info["raw_sha256"]
            or info["columns"] != raw["columns"]
            or info["units"] != raw["units"]
            or info["rows"] != N
            or info["sample_semantics"] != SEMANTICS
            or info["csv"] != "streams/" + case + ".csv"
        ):
            raise ValueError("wrong raw stream identity or timestamp")
        keys = []
        nodes.append(_node(case, None, case, info["csv"], SEMANTICS, [], keys))
        for col, unit in zip(info["columns"], info["units"], strict=True):
            key = case + "." + col
            keys.append(key)
            signals.append(_signal(key, case, col, unit, SEMANTICS) | {"column": col, "run": case})
    expected = dict(
        ledger_object_sha256=evidence["ledger_object_sha256"],
        nodes=nodes,
        signals=signals,
        settings=settings,
        models={},
        experiment={
            key: evidence[key]
            for key in (
                "streams",
                "runs",
                "checks",
                "blockers",
                "scientific_acceptance",
                "closed_loop_admission",
            )
        },
    )
    if view != expected:
        raise ValueError("altered physical-port view binding")
    numerical_check(raw_streams)
    return view


def select_plane(evidence, view, raw_streams, *, case, plane, signal_id):
    """Resolve an explicit plane ID; a same-unit or same-epoch channel never substitutes."""
    valid = validate_projection(evidence, view, raw_streams)
    if case not in CASES or plane not in (BEFORE, AFTER):
        raise ValueError("unknown physical plane or case")
    port = valid["settings"]["planes"][plane]
    key = case + "." + port["column"]
    if signal_id != key:
        raise ValueError("requested sensing plane differs from selected signal")
    signal = next(s for s in valid["signals"] if s["id"] == key)
    if (
        signal["run"] != case
        or signal["unit"] != port["unit"]
        or signal["epoch"] != port["epoch"]
        or signal["column"] != port["column"]
    ):
        raise ValueError("wrong sensing-plane signal identity")
    return signal


def verify_bundle(root):
    """Read-only check of the actual existing evidence publisher's output."""
    from benchmarks import paper_replay_evidence as archive
    from oeal.agent_tools import record_ledger_object

    root = Path(root)
    if root.is_symlink() or any(p.is_symlink() for p in root.rglob("*")):
        raise ValueError("linked evidence bundle")
    evidence = read_json(root / "evidence.json")
    view = read_json(root / "view.json")
    record = {key: value for key, value in evidence.items() if key != "ledger_object_sha256"}
    if (record.get("binding_sha256") != archive.digest(__file__)
            or record.get("replay_binding_sha256") != archive.digest(archive.__file__)
            or record.get("status") != "component_checks_passed"):
        raise ValueError("changed publisher or fixture identity")
    identifier = record_ledger_object(root / "ledger", record, verify_existing=True)
    if identifier != evidence["ledger_object_sha256"]:
        raise ValueError("invalid evidence ledger identity")
    if set(record["streams"]) != set(CASES):
        raise ValueError("unexpected stream identity")
    raw = {}
    for case in CASES:
        metadata = record["streams"][case]
        path = root / "streams" / (case + ".csv")
        if (path.is_symlink() or not path.is_file()
                or archive.digest(path) != metadata["csv_sha256"]):
            raise ValueError("changed raw stream CSV")
        with path.open("r", encoding="utf-8", newline="") as handle:
            reader = csv.reader(handle)
            columns = next(reader)
            rows = [[float(x) for x in row] for row in reader]
        raw[case] = stream(columns, rows, metadata["sample_semantics"])
    validate_projection(evidence, view, raw)
    return evidence, view, raw
