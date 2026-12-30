# ruff: noqa: E501  # Preserve exact digest pins.
"""Zhang fixed24 source lock and current-runtime IP/IPF interface witness.

This is not a revalidation of the historical full Track E archive.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import tempfile
from fractions import Fraction
from pathlib import Path

import numpy as np

import oeal
from benchmarks.track_e import zhang
from benchmarks.track_e.swarm.zhang.closed import drive
from oeal.multiphysics import joint_rhs

DOI = zhang.DOI
SOURCE = (
    "780913d51add32875551285fadb8563d0db3f81d484a407ecbb4157c1d1ab063",
    1054176,
    "a262c014840741530b4a32fa36b09868779ca0865b29c3f045f5a1d9c2a4bb92",
    61121,
)
CORRECTION = (
    "f80060aa067b27296e99fc6a7ffe629e36c98633c7642b4fc68528efec2162b9",
    110545,
    "0cb48d33fa6a96b54ffcd2e1644320cfe531a5b8f31f53a4fadfb54a339c89ce",
    3718,
)
ROOT = Path(oeal.__file__).resolve().parents[2]
BASE = "7880ac6be76eae9461b33c98237bc1bf9f64d452"
OLD_EXPECTED_NATIVE_HASH = "5253c0194016035b8538670abb7103bfcb875c25990f5cd611d53375d1046b81"
OLD_ACTUAL_NATIVE_HASH = "91fba8ec0e8fd2e226da44add9c5383706a1cc289583cab3694cd28165e3120b"
PINS = {
    "benchmarks/track_e/evidence.py": "85a32c1973488819a4b27a263e76f55975d0e87e4537d826078e19fed86e835b",
    "benchmarks/track_e/zhang.py": "463f2dfd5a028278e55fef13e8ff31ebe376fade202648665ee0ff9af85be6ce",
    "benchmarks/track_e/joint.py": "f98752260efc878b76cf4d48e84109dae4a3db4aa1e41c87cf1245d42e43d2d0",
    "benchmarks/track_e/swarm/zhang/closed/drive.py": "8f2777c38df6790a35608b7381355a56fc554e44ad2079fa76f044be9cd3cb07",
    "examples/paper/track_e_zhang.md": "d8ac49d542ede21eb47ffb528804e3794e0b714642410f5a2f0f12662450a526",
    "benchmarks/track_e/swarm/zhang/closed/README.md": "c7e1bb65020e1f007a0cabc2293dc868db8a2c0ad6c4673ac7d328e772ec5752",
    "src/oeal/__init__.py": "c919376461f083fe3128151bba96e468fd115a842f08b2740a824dcb54d148ed",
    "src/oeal/agent_tools.py": "9f20ec66ae574d41f795ca1800579849fdb3c209563667c9bab6aa4db619f1ce",
    "src/oeal/current_control.py": "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2",
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/foc_io.py": "58f08c3c9b58c1452bd275b9f85ae10fb8eced47b035b2006029137d36fe10e5",
    "src/oeal/ir.py": "cd48428285886634162285207235cc74f1ee97beb807a164664359f28302f54b",
    "src/oeal/model_view.py": "a1234a7dd493a6bf59e43db647b50089b5b01fff52509dcb24a0b098bb240432",
    "src/oeal/models/__init__.py": "e2b59295bde93e12b922876d581058f3fa578d72234d1a7ee72aa74938fbe57d",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/paper_pipeline.py": "4e517c93a3de18e58a0d8cc53195eaa4ccc6805dbb43c35316697e168a0bb40f",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/studies.py": "c0c80073b5129969ac97cd3183b1d0db48ccac006130e5cc3c24a4951c194414",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/schemas/ir-0.1.json": "ba9bada2eaade59899c03e3a2a18d4ddd428b8c43e8adecb767e3495fc12dc23",
    "src/oeal/schemas/ir-0.2.json": "060ab048d98abe7d4d0ac46c43199183c8ec4bfa984865af8075fdfd039c6306",
    "src/oeal/schemas/asset-lock.json": "60c2391b4883a9026c5c19b3d88969878274fd172ec2599b2ef1abd7a007a250",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(path, size, digest):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != size:
        raise ValueError("exact unlinked source required")
    raw = p.read_bytes()
    if sha(raw) != digest:
        raise ValueError("exact source digest differs")
    return raw


def verify_source(pdf, correction):
    def read(p, pin):
        digest, size, txt_sha, txt_n = pin
        raw = exact(p, size, digest)
        txt = subprocess.run(
            ["pdftotext", "-layout", "-enc", "UTF-8", "-", "-"],
            input=raw,
            check=True,
            capture_output=True,
            timeout=30,
        ).stdout
        if len(txt) != txt_n or sha(txt) != txt_sha:
            raise ValueError("exact reviewed PDF text extraction differs")
        return " ".join(txt.decode().split())

    article, erratum = read(pdf, SOURCE), read(correction, CORRECTION)
    if not all(
        s in article
        for s in (
            "0.75 0.480 1.150 0.251 0.506 0.521",
            "0.85 0.434 1.150 0.244 0.491 0.521",
            "0.95 0.399 1.150 0.235 0.473 0.521",
            "0.73 1.78 × 10−4 1.3 × 10−4",
            "0.56 2.32 × 10−4 1.3 × 10−4",
            "IP 0.15 0.155 0.16 0.088 0.1 0.11",
            "IPF 0.057 0.062 0.063 0.057 0.078 0.082",
        )
    ):
        raise ValueError("reviewed source table tokens differ")
    if not all(
        s in erratum
        for s in (
            "Original Equation:",
            "Corrected Equation:",
            "2𝜔1 𝜁1 𝑠",
            "2𝜔2 𝜁2 𝑠",
            "Published: 18 December 2026",
        )
    ):
        raise ValueError("reviewed correction differs")


def verify_runtime():
    for name, digest in PINS.items():
        p = ROOT / name
        if p.resolve() != p or sha(p.read_bytes()) != digest:
            raise ValueError("new reviewed runtime dependency differs")
    if (
        Path(zhang.__file__).resolve() != ROOT / "benchmarks/track_e/zhang.py"
        or Path(drive.__file__).resolve() != ROOT / "benchmarks/track_e/swarm/zhang/closed/drive.py"
    ):
        raise ValueError("wrong adapter imported")
    # Do not bypass, rewrite or pretend to migrate the old archive guard.
    from benchmarks.track_e import evidence
    from oeal.ir import document_hash

    native = {"src/oeal/" + f: PINS["src/oeal/" + f] for f in evidence.NATIVE}
    if (
        document_hash(native) != OLD_ACTUAL_NATIVE_HASH
        or evidence.NATIVE_HASH != OLD_EXPECTED_NATIVE_HASH
    ):
        raise ValueError("old runtime guard diagnostic differs")
    try:
        evidence.provenance("zhang")
    except ValueError as exc:
        if str(exc) != "use the pinned OEAL native files on PYTHONPATH=src:.":
            raise
    else:
        raise ValueError("old provenance unexpectedly admitted")
    return dict(
        expected=OLD_EXPECTED_NATIVE_HASH,
        actual=OLD_ACTUAL_NATIVE_HASH,
        old_archive_guard_rejected=True,
        old_archive_revalidated=False,
    )


def designs():
    rows = []
    for a, printed in zhang.TABLE3.items():
        g = zhang.design(0.75, a, 1.0, 1.0, True)
        e = zhang._design_error(
            0.75,
            a,
            g["zeta2"],
            g["radius_rad_s"],
            1.0,
            g["kp_nms_per_rad"],
            g["ki_nm_per_rad"],
            g["td_s"],
            1.0,
        )
        b, w, td, ki, kp = printed
        bad = zhang._design_error(0.75, a, b, w, 1.0, kp, ki, td, 1.0)
        if e > 1e-10 or bad < 0.9 or not Fraction(".5215") ** 4 < Fraction(343, 64):
            raise ValueError("Table3 coefficient witness differs")
        rows.append(
            dict(
                zeta1=a,
                printed_table3=list(printed),
                equation_gains=g,
                coefficient_residual=e,
                literal_table3_residual=bad,
            )
        )
    rejected = []
    for r, a in ((0.0, 0.95), (0.75, 0.59), (1.78, 1.0), (1.0, 1.1)):
        try:
            zhang.design(r, a, 1.0, 1.0, True)
        except ValueError:
            rejected.append([r, a])
        else:
            raise ValueError("inadmissible design accepted")
    motor, joint = zhang.ideal_joint(1.0, 0.75, 0.75)
    x = np.array([2.0, 3.0, 1.0, -4.0])
    right = joint_rhs(x, motor, joint, 2.75, -1.5)
    wrong = joint_rhs(x, motor, joint, 2.75, 1.5)
    expected = np.array([3.0, 2.0, -4.0, 3.0])
    if not np.array_equal(right, expected) or wrong[3] >= 0:
        raise ValueError("paper aiding torque mapping differs")
    return dict(
        table3=rows,
        rejected_designs=rejected,
        native_aiding_torque_correct=right.tolist(),
        reversed_port_counterexample=wrong.tolist(),
    )


def prefix(label, law, count, expected):
    data = drive.run(label, law, stop=count)
    v = dict(zip(drive.COLUMNS, data.T, strict=True))
    h = 50e-6
    if (
        not np.isfinite(data).all()
        or len(data) != count + 1
        or not np.all(v["enabled"][:-1] == 1)
        or v["enabled"][-1] != 0
    ):
        raise ValueError("native prefix inventory differs")
    gains = drive.setup(label, law)[4]
    kp, ki, td = gains["kp_nms_per_rad"], gains["ki_nm_per_rad"], gains["td_s"]
    kt = drive.setup(label, law)[5]
    measured = np.r_[v["motor_angle_rad"][0], np.diff(v["motor_angle_rad"])] / h
    z = np.r_[0.0, np.cumsum(h * ki * (v["reference_rad_s"][:-1] - measured[:-1]))]
    ip = z - kp * measured
    torque = np.zeros(count + 1)
    if td:
        blend = -math.expm1(-h / td)
        for k in range(count):
            torque[k + 1] = torque[k] + blend * (ip[k] - torque[k])
    else:
        torque = ip.copy()
    errs = dict(
        measurement=float(np.max(abs(measured - v["measured_rad_s"]))),
        integral=float(np.max(abs(z - v["integral_nm"]))),
        command=float(np.max(abs(ip[:-1] - v["command_nm"][:-1]))),
        torque=float(np.max(abs(torque[:-1] - v["torque_request_nm"][:-1]))),
        iq=float(np.max(abs(torque[:-1] / kt - v["iq_request_a"][:-1]))),
        latch_alpha=float(np.max(abs(v["held_alpha_v"][1:] - v["command_alpha_v"][:-1]))),
        latch_beta=float(np.max(abs(v["held_beta_v"][1:] - v["command_beta_v"][:-1]))),
    )
    if max(errs.values()) > 1e-10:
        raise ValueError("independent sampled recurrence differs")

    def onset(key):
        a = np.flatnonzero(v[key][:-1])
        return int(a[0]) if len(a) else None

    onsets = {
        k: onset(k)
        for k in ("iq_request_a", "held_beta_v", "iq_a", "current_limited", "voltage_limited")
    }
    if list(onsets.values()) != expected:
        raise ValueError("prior sampled onset/limit witness changed")
    max_ref = float(np.max(abs(v["iq_reference_a"][:-1])))
    max_v = float(np.max(v["voltage_abs_v"]))
    _, _, _, config, _, _, _ = drive.setup(label, law)
    # Independently reconstruct the pre-limit requested q current and radial
    # PI voltage (old integral plus explicit Euler correction plus feed-forward).
    # Exclude terminal command reuse.
    params = drive.setup(label, law)[6]
    requested = v["iq_request_a"][:-1]
    qref = np.clip(requested, -config.current_limit_a, config.current_limit_a)
    ed = -v["id_a"][:-1]
    eq = qref - v["iq_a"][:-1]
    d_raw = (
        v["integral_d_v"][:-1]
        + v["feedforward_d_v"][:-1]
        + (params.kp_d_v_per_a + h * params.ki_d_v_per_as) * ed
    )
    q_raw = (
        v["integral_q_v"][:-1]
        + v["feedforward_q_v"][:-1]
        + (params.kp_q_v_per_a + h * params.ki_q_v_per_as) * eq
    )
    radial = np.hypot(d_raw, q_raw)
    ceiling = config.vdc_v / math.sqrt(3)
    scale = np.maximum(1.0, radial / ceiling)
    errs["reference_clip"] = float(np.max(abs(qref - v["iq_reference_a"][:-1])))
    errs["radial_voltage_clip"] = float(
        np.max(np.hypot(d_raw / scale - v["vd_v"][:-1], q_raw / scale - v["vq_v"][:-1]))
    )
    if (
        not np.array_equal(
            abs(requested) > config.current_limit_a, v["current_limited"][:-1].astype(bool)
        )
        or not np.array_equal(radial > ceiling, v["voltage_limited"][:-1].astype(bool))
        or max(errs.values()) > 1e-10
    ):
        raise ValueError("independent current or voltage limit differs")
    if max_ref > config.current_limit_a + 1e-10 or max_v > config.vdc_v / math.sqrt(3) + 1e-10:
        raise ValueError("native current reference/voltage cap differs")
    return dict(
        label=label,
        law=law,
        control_ticks=count,
        plant_substeps=10 * count,
        first_active_indices=onsets,
        independent_max_abs=errs,
        peak_actual_current_a=float(np.max(np.hypot(v["id_a"], v["iq_a"]))),
        peak_reference_a=max_ref,
        peak_applied_voltage_v=max_v,
        trace_sha256=sha(data.astype("<f8").tobytes()),
        no_settling_metric=True,
    )


def run(pdf, correction):
    verify_source(pdf, correction)
    guard = verify_runtime()
    d = designs()
    prefixes = [
        prefix(*args)
        for args in (
            ("equal", "ip", 16, [1, 2, 3, None, None]),
            ("equal", "ipf", 16, [2, 3, 4, None, None]),
            ("current", "ip", 64, [1, 2, 3, 50, None]),
            ("undervoltage", "ipf", 630, [2, 3, 4, None, 620]),
        )
    ]
    return dict(
        schema="oeal.zhang-ipf-source-lock/1",
        doi=DOI,
        source_pdf_sha256=SOURCE[0],
        correction_doi="10.3390/machines14121507",
        correction_pdf_sha256=CORRECTION[0],
        text_pins=[SOURCE[2], CORRECTION[2]],
        reviewed_base=BASE,
        runner_sha256=sha(Path(__file__).read_bytes()),
        runtime_pins=PINS,
        old_guard=guard,
        original_static_pdf_eq8_missing_s=True,
        separate_correction_applied_in_design=True,
        table3_literal_gain_conflict_retained=True,
        table7_reference_s=[[0.15, 0.155, 0.16], [0.057, 0.062, 0.063]],
        table7_disturbance_s=[[0.088, 0.1, 0.11], [0.057, 0.078, 0.082]],
        source_table6_motor_inertias=[0.000130, 0.000178, 0.000232],
        source_table6_load_inertia=0.000130,
        source_stiffness_approx_nm_per_rad=2.33,
        design_witness=d,
        bounded_native_prefixes=prefixes,
        source_author_electrical_and_load_amplitude_recovered=False,
        source_load_epoch_s=0.3,
        full_old_history_rerun=False,
        source_full_numeric_acceptance=False,
        scientific_acceptance=False,
        hardware_acceptance=False,
    )


def encode(r):
    return (json.dumps(r, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--pdf", type=Path, required=True)
    p.add_argument("--correction", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    raw = encode(run(a.pdf, a.correction))
    out = a.out.absolute()
    if a.verify_only:
        if exact(out, len(raw), sha(raw)) != raw:
            raise ValueError("source lock replay differs")
        return
    if out.exists() or out.is_symlink() or out.parent.resolve() != out.parent:
        raise ValueError("fresh private output required")
    with tempfile.NamedTemporaryFile(dir=out.parent, delete=False) as f:
        temp = Path(f.name)
        f.write(raw)
    try:
        os.link(temp, out)
    finally:
        temp.unlink()


if __name__ == "__main__":
    main()
