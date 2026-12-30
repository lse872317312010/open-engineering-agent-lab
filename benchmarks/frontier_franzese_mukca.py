"""Franzese MUKCa Panda3 measured encoder socket/FK replay."""

import argparse
import hashlib
import io
import json
import math
from pathlib import Path
from xml.etree import ElementTree

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.1038/s44172-026-00633-4"
PAPER = "https://pmc.ncbi.nlm.nih.gov/articles/PMC13421692/pdf/"
REPO = "https://github.com/platonics-delft/kinematics_calibration"
COMMIT = "58cb04a203d3bd5694677d8e8248ef7240feb343"
PINS = {
    "calibrate_fk/parameter_optimizer.py": (
        "015374b338513b058070c9f9e64e2df502a2b81500f0db213fb9501d792b3d23"
    ),
    "calibrate_fk/utils.py": "0a3ce30123470f3b5fa3411772cbd7793365a8f98aefe8cd44256785717799f0",
    "calibrated_urdf/panda_3/kpis.yaml": (
        "4880e2995fde4ce1333de04a33e52a3b827812933e37e11730aafd4a7ceea81f"
    ),
    "calibrated_urdf/panda_3/panda.urdf": (
        "b9fdd6fba48b5d7b3bbcb503fdaa9c40b4bf7272ac886ac269002b443c961a6b"
    ),
    "data/panda_3/front/hole_0.csv": (
        "dbb3381b9adc320237f65411a4eb99c98cb96f51af8640f6b780d86c77d9a551"
    ),
    "data/panda_3/front/hole_1.csv": (
        "ecb7bce6a2b7689c502d1bf3bb552cac25e894de6056165e7779d5a511ad95c9"
    ),
    "data/panda_3/left/hole_0.csv": (
        "c6dc79e0dd05723245e01a9243e765e0f9e4ee33d424fa99f2378d939875c3b9"
    ),
    "data/panda_3/left/hole_1.csv": (
        "005df07250483e790ac42177eed4135db4b2d61e1f61a9377c21bd93aaaa0dcb"
    ),
    "data/panda_3/right/hole_0.csv": (
        "686695bbf1c544d5738357ed7822fe57b2302549aaa108327072f1f7bcb699a7"
    ),
    "data/panda_3/right/hole_1.csv": (
        "e64978bae469e5798a8546aaebdc8b143d5f95ad1062fc33f55562e82efe3b68"
    ),
    "paper_reproducibility.md": "38d8e167a3ee2ae4718db975f726fcaca9f715641826634c868c796a97e4c096",
    "urdf/panda.urdf": "f8934018be989d95795d5a63ea2762f481cad68bf17bac522f1692b26bfebf32",
}
TRANSCRIPTION_SHA = "1903acfb01ab3c73b8502babcd07329775bdc2b39f2b52ccd245d58a693b764a"
MODEL_SHA = "ab21f2b83253b158162a5484ed2b58460e32f22baa7a4fa03cdb595577dc26f1"
LOCS = ("front", "left", "right")
TEXT = (
    "Source forward kinematics predicts the ball center for each measured joint configuration. "
    "Compose serial rigid transforms from nominal or calibrated URDF. Eq15 pools Euclidean "
    "deviations from each predicted socket mean; Eq14 adds squared mean-distance deviation "
    "from 0.05 m to pooled within-socket squared variance and regularization."
)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def canonical(obj):
    return (json.dumps(obj, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def verified_assets(root):
    root = Path(root).absolute()
    out = {}
    for name, digest in PINS.items():
        p = root / name
        if (
            not p.is_file()
            or p.resolve() != p
            or not p.is_relative_to(root)
            or p.stat().st_size > 1024 * 1024
        ):
            raise ValueError("unavailable or invalid public source asset")
        b = p.read_bytes()
        if sha(b) != digest:
            raise ValueError("reviewed Franzese source bytes differ")
        out[name] = b
    return out


def model():
    h = sha(TEXT.encode())
    source = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=h,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=h)],
        )
    )
    anchor = dict(page=1, start=0, end=len(TEXT), sha256=h)
    names = [f"{p}{i}{j}" for p in ("a", "b") for i in range(3) for j in range(4)]
    eq = []
    for i in range(3):
        for j in range(4):
            expr = "+".join(f"a{i}{k}*b{k}{j}" for k in range(3))
            if j == 3:
                expr += f"+a{i}3"
            eq.append(dict(name=f"p{i}{j}", expr=expr, unit="1", anchor=anchor))
    m = compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="franzese-serial-transform-composition",
            source_sha256=h,
            period_s=1.0,
            assumptions=[
                "Static enumeration clock, not hardware sampling.",
                "Rotation and position scalar coordinates normalized numerically.",
                "External trigonometric rotations; native arithmetic composes rigid transforms.",
                "Panda3 source URDF, fixed base to ball_link, no dynamic plant.",
            ],
            inputs={n: "1" for n in names},
            parameters={},
            states={},
            updates={},
            equations=eq,
            outputs={e["name"]: e["name"] for e in eq},
        ),
        source,
    )
    if h != TRANSCRIPTION_SHA or document_hash(m.description) != MODEL_SHA:
        raise ValueError("source transcription or model identity differs")
    return m, source


def chain(raw):
    root = ElementTree.fromstring(raw)
    by = {}
    for j in root.findall("joint"):
        child = j.find("child").attrib["link"]
        if child in by:
            raise ValueError("duplicate joint child")
        by[child] = j
    current = "ball_link"
    steps = []
    while current in by:
        j = by[current]
        o = j.find("origin")
        if o is None:
            xyz, rpy = np.zeros(3), np.zeros(3)
        else:
            xyz = np.fromstring(o.get("xyz", "0 0 0"), sep=" ")
            rpy = np.fromstring(o.get("rpy", "0 0 0"), sep=" ")
        if xyz.shape != (3,) or rpy.shape != (3,) or not np.isfinite([xyz, rpy]).all():
            raise ValueError("invalid source URDF origin")
        kind = j.attrib["type"]
        axis = np.zeros(3)
        if kind == "revolute":
            axis = np.fromstring(j.find("axis").get("xyz"), sep=" ")
            if not np.array_equal(axis, [0.0, 0.0, 1.0]):
                raise ValueError("unreviewed source axis")
        elif kind != "fixed":
            raise ValueError("unreviewed chain joint type")
        steps.append((j.attrib["name"], xyz, rpy, kind))
        current = j.find("parent").attrib["link"]
        if len(steps) > 11:
            raise ValueError("unreviewed chain length")
    steps.reverse()
    names = [f"panda_joint{i}" for i in range(1, 9)] + [
        "panda_hand_joint",
        "panda_hand_tcp_joint",
        "ball_joint",
    ]
    if current != "panda_link0" or [s[0] for s in steps] != names:
        raise ValueError("source Panda3 chain differs")
    return steps


def rpy_rotation(rpy):
    r, p, y = rpy
    cr, sr = math.cos(r), math.sin(r)
    cp, sp = math.cos(p), math.sin(p)
    cy, sy = math.cos(y), math.sin(y)
    return np.array(
        [
            [cy * cp, cy * sp * sr - sy * cr, cy * sp * cr + sy * sr],
            [sy * cp, sy * sp * sr + cy * cr, sy * sp * cr - cy * sr],
            [-sp, cp * sr, cp * cr],
        ]
    )


def compose_native(m, a, b):
    d = {f"a{i}{j}": float(a[i, j]) for i in range(3) for j in range(4)}
    d.update({f"b{i}{j}": float(b[i, j]) for i in range(3) for j in range(4)})
    out = m.step(d, {})["outputs"]
    z = np.eye(4)
    z[:3, :] = [[out[f"p{i}{j}"] for j in range(4)] for i in range(3)]
    return z


def native_fk(m, steps, q, scale=1.0):
    a = np.eye(4)
    idx = 0
    for _, xyz, rpy, kind in steps:
        b = np.eye(4)
        b[:3, :3] = rpy_rotation(rpy)
        b[:3, 3] = xyz * scale
        if kind == "revolute":
            angle = float(q[idx])
            idx += 1
            c, s = math.cos(angle), math.sin(angle)
            rz = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
            b[:3, :3] = b[:3, :3] @ rz
        a = compose_native(m, a, b)
    if idx != 7:
        raise ValueError("source joint inventory differs")
    return a[:3, 3]


def reference_fk(steps, q):
    from scipy.spatial.transform import Rotation

    a = np.eye(4)
    idx = 0
    for _, xyz, rpy, kind in steps:
        b = np.eye(4)
        b[:3, :3] = Rotation.from_euler("xyz", rpy).as_matrix()
        b[:3, 3] = xyz
        a = a @ b
        if kind == "revolute":
            r = np.eye(4)
            r[:3, :3] = Rotation.from_rotvec([0.0, 0.0, q[idx]]).as_matrix()
            idx += 1
            a = a @ r
    return a[:3, 3]


def load_q(raw):
    data = np.loadtxt(io.BytesIO(raw), delimiter=",")
    if (
        data.ndim != 2
        or data.shape[1] != 7
        or not np.isfinite(data).all()
        or len(data) < 10
        or len(data) > 100
        or np.max(np.abs(data)) > 4
    ):
        raise ValueError("unexpected source encoder configurations")
    return data


def metrics(points):
    mu = [p.mean(axis=0) for p in points]
    e = np.concatenate([np.linalg.norm(p - m, axis=1) for p, m in zip(points, mu, strict=True)])
    dist = float(np.linalg.norm(mu[0] - mu[1]))
    return dict(
        mean_absolute_consistency_m=float(e.mean()),
        rms_consistency_m=float(np.sqrt(np.mean(e**2))),
        predicted_socket_distance_m=dist,
        distance_distortion_m=abs(dist - 0.05),
    )


def run(assets):
    import yaml

    m, s = model()
    kpi = yaml.safe_load(assets["calibrated_urdf/panda_3/kpis.yaml"])["front"]
    steps = {
        "nominal": chain(assets["urdf/panda.urdf"]),
        "calibrated": chain(assets["calibrated_urdf/panda_3/panda.urdf"]),
    }
    datasets = {
        loc: [load_q(assets[f"data/panda_3/{loc}/hole_{i}.csv"]) for i in (0, 1)] for loc in LOCS
    }
    maxerr = 0.0
    results = []
    allpoints = {}
    native_products = 0
    trace = []
    for kind, st in steps.items():
        for loc, q in datasets.items():
            p = []
            for x in q:
                native = np.stack([native_fk(m, st, v) for v in x])
                ref = np.stack([reference_fk(st, v) for v in x])
                err = float(np.max(np.abs(native - ref)))
                maxerr = max(maxerr, err)
                if err > 1e-12:
                    raise ValueError("native FK reference differs")
                p.append(native)
                native_products += len(x) * 11
            allpoints[(kind, loc)] = p
            for skip in (0, 1):
                v = metrics([x[skip:] for x in p])
                results.append(
                    dict(
                        model=kind,
                        location=loc,
                        row_policy="all" if skip == 0 else "source_skip1",
                        sample_counts=[len(x) - skip for x in p],
                        **v,
                    )
                )
                trace.append(
                    (kind, loc, skip, v["mean_absolute_consistency_m"], v["distance_distortion_m"])
                )
    p = allpoints[("calibrated", "front")]
    saved = [np.asarray(kpi[f"fks_{i}"]) for i in (1, 2)]
    saved_match = max(float(np.max(np.abs(x[1:] - y))) for x, y in zip(p, saved, strict=True))
    wrong_match = max(float(np.max(np.abs(x[:-1] - y))) for x, y in zip(p, saved, strict=True))
    if not saved_match < 1e-12 or not wrong_match > 1e-4:
        raise ValueError("source KPI row binding differs")
    # Source objective has no independent global absolute Cartesian anchor.
    base = metrics(p)
    shift = np.array([0.1, -0.2, 0.3])
    translated = metrics([x + shift for x in p])
    # Scaling all link translations compresses the scatter while destroying distance.
    q = datasets["front"]
    collapsed = [np.stack([native_fk(m, steps["calibrated"], v, scale=0.01) for v in x]) for x in q]
    native_products += sum(len(x) for x in q) * 11
    scale = metrics(collapsed)
    if (
        abs(translated["mean_absolute_consistency_m"] - base["mean_absolute_consistency_m"]) > 1e-14
        or abs(translated["distance_distortion_m"] - base["distance_distortion_m"]) > 1e-14
        or abs(scale["mean_absolute_consistency_m"] / base["mean_absolute_consistency_m"] - 0.01)
        > 1e-12
        or scale["distance_distortion_m"] < 0.049
    ):
        raise ValueError("calibration gauge negative differs")
    return dict(
        paper_doi=DOI,
        paper_source=PAPER,
        author_repository=REPO,
        author_commit=COMMIT,
        source_status=("publisher VOR indexed PDF and original public "
                       "author code/data bytes reviewed"),
        source_asset_hashes=PINS,
        source_transcription_sha256=s["source_sha256"],
        model_description_sha256=document_hash(m.description),
        derived_trace_sha256=sha(canonical(trace)),
        source_recorded_joint_rows=sum(len(x) for q in datasets.values() for x in q),
        native_transform_products=native_products,
        native_vs_independent_max_m=maxerr,
        source_data_kind=(
            "original recorded ball-in-socket joint configurations, no external Cartesian truth"
        ),
        source_socket_distance_m=0.05,
        source_robot="Panda3",
        source_calibrated_saved_FK_rows=60,
        saved_source_skip1_coordinate_max_m=saved_match,
        wrong_first_rows_coordinate_max_m=wrong_match,
        source_saved_kpi_MAE_m=float(kpi["mean_absolute_error"]),
        source_saved_kpi_distortion_m=float(kpi["distance_error"]),
        source_printed_table1_training_calibrated_MAE_m=0.000184,
        source_printed_table1_test_calibrated_MAE_m=0.000262,
        cases=results,
        translation_gauge_offset_m=shift.tolist(),
        translation_gauge_base=base,
        translation_gauge_shifted=translated,
        uniformly_scaled_model_factor=0.01,
        uniformly_scaled_model_metrics=scale,
        source_optimizer_rerun=False,
        independent_external_pose_rows=0,
        full_paper_acceptance=False,
        hardware_acceptance=False,
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args(argv)
    raw = canonical(run(verified_assets(a.source_root)))
    if a.verify_only:
        if a.out.read_bytes() != raw:
            raise ValueError("result replay differs")
    else:
        with a.out.open("xb") as f:
            f.write(raw)
    print(sha(raw))


if __name__ == "__main__":
    main()
