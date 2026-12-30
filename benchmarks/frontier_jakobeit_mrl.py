"""Exact author MRL checkpoint/context reproduction; bounded fixed-reference native replay."""

import argparse
import hashlib
import io
import json
import math
import pickletools
import zipfile
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.1109/TPEL.2023.3256424"
REPO = "https://github.com/upb-lea/meta_RL_PMSM"
COMMIT = "4750663e3c9c6883976ae98c1a9e902067101c05"
TS = 1e-4
PINS = {
    "Code/Auxillary/GEM_envs.py": [
        10846,
        "6122a97521d99957a3cd1edc9f8a9e4476ea9bfef1c615ad984dbcccad2d88ff",
        "c81eb392aadc1b9351644e046d1ff687a0eca70f",
    ],
    "Code/Auxillary/Networks.py": [
        3127,
        "4f7030a8519a7b1ac16d06a20ad20e012a29aa42e9789a9b883bd88ca943a4ea",
        "e37b11b7a5cd1cc57c7c46ce7fe461f352b0100e",
    ],
    "Code/Auxillary/Policies.py": [
        7937,
        "0592ecbbe35ab0b4751c61e6aa27fa02c5e80e8f8ea2b75f0967a1bc941edc28",
        "619ba5f47a2ec2d8d320aac369091524cf02ab75",
    ],
    "Code/Auxillary/Reward_Functions.py": [
        424,
        "3ff5d639a74571aebee0ecf7d9d163a3a374f47a94e5fa21c35add64fa4c0389",
        "cc2e0240ab05524e52ad1d6dc93df133c4cbb57a",
    ],
    "Code/Auxillary/Rollouts.py": [
        2843,
        "233b4cfef56540a4110c6f7190ddc62aa40f2dea8003d4b66ea5b5ba4f304c68",
        "94034b051e6b1a0515a9ca5c20a70274e6ec3972",
    ],
    "Code/Auxillary/Test_Routines.py": [
        1927,
        "bb1270720afdfa5466ce10aee6b8ea27c06962a469cbca366b3b0d64b5ef15ce",
        "35a5bb3e856f340dbab8380575c135e2ee9c0370",
    ],
    "Code/Evaluation/Generate_Context.py": [
        2910,
        "60f9886e3bdd99219b0a1052eca25251b22d096efe4e6a7bc62996885ba37344",
        "89ea36dc1add046e0c562d02d0c481d90994d636",
    ],
    "Code/Routines/meta_test.py": [
        3152,
        "9a4659e7b57e549ce4e0421166d24d805a414a536d62b88383fb2ec0512ee757",
        "f7e79d46f20f10e9a5fc171df9a23f2adaca0e50",
    ],
    "LICENSE": [
        35149,
        "3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986",
        "f288702d2fa16d3cdf0035b15a9fcbc552cd88e7",
    ],
    "MotorDB/ODETest.xlsx": [
        9190,
        "4ea0b6e7a0a1c116113d46bd20921bdf64c59c45935a476ada2e66861959530d",
        "4b0037f5b7a48feed8d85d23090ad15a93666969",
    ],
    "MotorDB/ODETraining.xlsx": [
        13034,
        "6100a19471ad83b031ac3029e6e423c8326a221993cece47800026d3d2da3381",
        "4f4a54e8ef04bd48fd8a35f7de2847f7bdb9ec3d",
    ],
    "MotorDB/Test.xlsx": [
        8419,
        "7263df57f00146d68f0d25ee7d34a4b77301ef6b96a4ab230b6e00ac35908554",
        "24b96ce6da7c0789aafc5f946f51b9d1a1ac35b4",
    ],
    "MotorDB/Training.xlsx": [
        11190,
        "4568dc097daff417d83895f0d08709a3e601ca3630a86deae245c3efbc86cfee",
        "afae9fff8c744c5d874b847f68ea84bfd957f220",
    ],
    "README.md": [
        6620,
        "76f48b68822f2c2abfc60f521532179a49c90841ecbef6fa29508f5510b8ed8f",
        "aa7fd9bfde39c15dcf5fbb8227e96b684a369cc2",
    ],
    "Save/DESSCA_Samples/context_samples_test.npy": [
        2400128,
        "03435aebdc686d9b57ad9fc34044b51cd21c7921a2604e1b90c8686b94a1b6f9",
        "1a908d84a0d8346152354cd6d4b01d16fef4c470",
    ],
    "Save/DESSCA_Samples/test_routine_samples.npy": [
        800128,
        "a9397c4db09947f6ef82699caeb7b575ba6153cdb5729f1db5bac1925a57191a",
        "1a170acb6fef336b2684579ef8761538de0d211f",
    ],
    "Save/Trainings/MRL/2800000/Contexts/TestContexts.xlsx": [
        10359,
        "984af6426afb4ac01ec81d04da55165670eaa4d708efffb628939461c45337d8",
        "fc8df4014614861e0335a97457c88b4caa031de9",
    ],
    "Save/Trainings/MRL/2800000/actor.pt": [
        50071,
        "7942a7e5573e6deb2b79ae14024515205a8f6a67f09980235aece1dec40a7d3b",
        "114924624a6fc44d73b925a2afdc2beb50235cde",
    ],
    "Save/Trainings/MRL/2800000/context.pt": [
        5335,
        "2960d0c9d6fff02b528f5a78de68a3fce00c08e40a3367f495231892f4b930f3",
        "560a5b32d1f643926ff4a7f283afdc596efcfa11",
    ],
    "Save/Trainings/MRL/hyperparams.json": [
        383,
        "20f22191e40f33aebc6e39cdc280d17a3a6fa18310135a8fe5f10a4de3b3f9c5",
        "464bf3ff6b85ac22be274e4160539bcf8e9a5f71",
    ],
    "Save/Trainings/RL_AM/4800000/actor.pt": [
        46871,
        "cbd9b98ba0eea65fadf2497b9a6a52a29da148414988efd7922da442bfe64abc",
        "31a4076ba020e5ce0547809971eac14ff7950337",
    ],
    "Save/Trainings/RL_AM/hyperparams.json": [
        383,
        "793451d4e9bb59fab0745532d6fbbe7fbf93e8277653475dd560eaa3a40901cd",
        "31a984ae90c88734801c4654daef46027627c0eb",
    ],
    "gym_electric_motor-0.3.1-py3-none-any.whl": [
        162696,
        "84e359f1f42bacade607b94034b01fd63b1b656d6d9c2ce90c618724c04c5b34",
        None,
    ],
    "requirements.txt": [
        82,
        "4cb128f3d28886caa1c3d8a88961549fd7c416fd4c3eb596132a9470b3bfedc8",
        "84bc70f115fa7549b9f06caef9aeb5a214f2f04c",
    ],
}
MRL = "Save/Trainings/MRL/2800000/"
AM = "Save/Trainings/RL_AM/4800000/"
MOTOR_FIELDS = ("Ld", "Lq", "Rs", "p", "Psip", "UDC", "In", "Omegan")
TEXT = (
    "Jakobeit et al. DOI 10.1109/TPEL.2023.3256424; "
    "Eq1, Eq13, Table II and independently normalized dq model. "
    "dd=p1*ud+p2*omega*iq+p3*id, dq=p4*uq+p5*omega*id+p6*omega+p7*iq. "
    "Last q damping uses iq consistent with Eq1; indexed Eq14 last var appears id."
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source_bytes(root):
    root = Path(root)
    if not root.is_dir() or root.is_symlink():
        raise ValueError("wrong source root")
    raw = {}
    for name, (size, digest, blob) in PINS.items():
        path = root / name
        if not path.is_file() or path.resolve() != root.resolve() / name or path.is_symlink():
            raise ValueError(f"wrong source identity: {name}")
        with path.open("rb") as stream:
            data = stream.read(size + 1)
        if len(data) != size or sha(data) != digest:
            raise ValueError(f"wrong source identity: {name}")
        if (
            blob is not None
            and hashlib.sha1(b"blob " + str(size).encode() + b"\0" + data).hexdigest() != blob
        ):
            raise ValueError(f"wrong Git blob: {name}")
        raw[name] = data
    return raw


def tensor_archive(raw, dims):
    """Read pinned float32 storages only; never execute pickle or author code."""
    if dims not in ((16, 100, 100, 2), (8, 100, 100, 2), (11, 25, 15, 8)):
        raise ValueError("unsupported reviewed tensor architecture")
    import numpy as np

    shapes = [shape for n, m in zip(dims[:-1], dims[1:], strict=True) for shape in ((m, n), (m,))]
    keys = [f"layers.{i}.{kind}" for i in (0, 2, 4) for kind in ("weight", "bias")]
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = ["archive/data.pkl", *(f"archive/data/{i}" for i in range(6)), "archive/version"]
        if archive.namelist() != names:
            raise ValueError("wrong checkpoint member inventory")
        if archive.getinfo("archive/data.pkl").file_size > 4096:
            raise ValueError("oversized checkpoint metadata")
        ops = [(op.name, v) for op, v, _ in pickletools.genops(archive.read("archive/data.pkl"))]
        if {v for op, v in ops if op == "GLOBAL"} != {
            "collections OrderedDict",
            "torch._utils _rebuild_tensor_v2",
            "torch FloatStorage",
        }:
            raise ValueError("wrong reviewed tensor metadata globals")
        positions = [i for i, (op, v) in enumerate(ops) if op == "BINUNICODE" and v in keys]
        if [ops[i][1] for i in positions] != keys:
            raise ValueError("wrong checkpoint tensor key order")
        out = []
        for i, (shape, key, pos) in enumerate(zip(shapes, keys, positions, strict=True)):
            segment = ops[pos : positions[i + 1] if i < 5 else len(ops)]
            at = next(j for j, (op, v) in enumerate(segment) if op == "BINPERSID")
            metadata = [v for op, v in segment[:at] if op == "BINUNICODE"]
            before = [v for op, v in segment[:at] if op in ("BININT1", "BININT2", "BININT")]
            tail = [v for op, v in segment[at + 1 :] if op in ("BININT1", "BININT2", "BININT")]
            stride = (shape[1], 1) if len(shape) == 2 else (1,)
            if (
                key != metadata[0]
                or str(i) not in metadata
                or before[-1] != math.prod(shape)
                or tail[: 1 + 2 * len(shape)] != [0, *shape, *stride]
            ):
                raise ValueError("wrong checkpoint tensor shape/stride")
            if archive.getinfo(f"archive/data/{i}").file_size != 4 * math.prod(shape):
                raise ValueError("wrong checkpoint storage size")
            buf = archive.read(f"archive/data/{i}")
            if len(buf) != 4 * math.prod(shape):
                raise ValueError("wrong checkpoint storage size")
            ar = np.frombuffer(buf, dtype="<f4").reshape(shape)
            if not np.all(np.isfinite(ar)):
                raise ValueError("nonfinite storage")
            out.append(ar)
    return out


def xlsx(raw, fields, count):
    import numpy as np
    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    try:
        rows = list(wb.active.values)
    finally:
        wb.close()
    if tuple(rows[0]) != tuple(fields) or len(rows) != count + 1:
        raise ValueError("wrong source table schema")
    a = np.asarray(rows[1:], dtype=float)
    if a.shape != (count, len(fields)) or not np.all(np.isfinite(a)):
        raise ValueError("wrong source numeric table")
    return a


def coeff(row):
    ld, lq, r, pp, psi, bus, cur, omega = map(float, row)
    if any(x <= 0 or not math.isfinite(x) for x in row) or pp != int(pp):
        raise ValueError("invalid motor domain")
    su, si = bus / 2, 1.5 * cur
    return (
        su / (ld * si),
        pp * omega * lq / ld,
        -r / ld,
        su / (lq * si),
        -pp * omega * ld / lq,
        -pp * omega * psi / (lq * si),
        -r / lq,
    )


def compile_ode(row):
    digest = sha(TEXT.encode())
    source = verify_source(
        dict(
            schema="oeal.paper-source/1",
            citation=DOI,
            source_kind="transcription",
            source_sha256=digest,
            extractor="utf8",
            pages=[dict(page=1, text=TEXT, sha256=digest)],
        )
    )
    anchor = dict(page=1, start=0, end=len(TEXT), sha256=digest)
    return compile_model(
        dict(
            schema="oeal.algorithm-spec/1",
            id="jakobeit-normalized-pmsm",
            period_s=TS,
            source_sha256=digest,
            assumptions=["Normalized source Eq1; q damping on iq."],
            inputs={k: "1" for k in ("id", "iq", "ud", "uq", "omega")},
            states={},
            parameters={f"p{i + 1}": dict(value=x, unit="1/s") for i, x in enumerate(coeff(row))},
            equations=[
                dict(name="dd", expr="p1*ud+p2*omega*iq+p3*id", unit="1/s", anchor=anchor),
                dict(name="dq", expr="p4*uq+p5*omega*id+p6*omega+p7*iq", unit="1/s", anchor=anchor),
            ],
            outputs=dict(dd="dd", dq="dq"),
            updates={},
        ),
        source,
    )


def network(x, weights):
    import numpy as np

    v = np.asarray(x, dtype=np.float32)
    for i in (0, 2, 4):
        v = v @ weights[i].T + weights[i + 1]
        if i < 4:
            v = np.maximum(v, 0)
    return v


def scalar_network(x, weights):
    # Independent scalar accumulation and activation, no BLAS, known same weights.
    v = list(map(float, x))
    for i in (0, 2, 4):
        v = [
            math.fsum(float(a) * b for a, b in zip(row, v, strict=True)) + float(bias)
            for row, bias in zip(weights[i], weights[i + 1], strict=True)
        ]
        if i < 4:
            v = [max(0.0, q) for q in v]
    return v


def physical_voltage(ad, aq, angle):
    import numpy as np

    angles = np.asarray(angle)[..., None] - np.array([0.0, math.tau / 3, -math.tau / 3])
    ph = np.asarray(ad)[..., None] * np.cos(angles) - np.asarray(aq)[..., None] * np.sin(angles)
    limited = np.clip(ph, -1, 1)
    return (
        (2 / 3) * np.sum(limited * np.cos(angles), axis=-1),
        -(2 / 3) * np.sum(limited * np.sin(angles), axis=-1),
    )


def next_normalized(row, id, iq, w, ad, aq, angle):
    p1, p2, p3, p4, p5, p6, p7 = coeff(row)
    vd, vq = physical_voltage(ad, aq, angle)
    return (
        id + TS * (p1 * vd + p2 * w * iq + p3 * id),
        iq + TS * (p4 * vq + p5 * w * id + p6 * w + p7 * iq),
    )


def native_next(row, id, iq, w, ad, aq, angle):
    from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
    from oeal.transforms import clarke, inverse_clarke, inverse_park, park

    ld, lq, r, pp, psi, bus, cur, omega = map(float, row)
    si = 1.5 * cur
    motor = MotorParameters(r, ld, lq, psi, int(pp), 0.001)  # fixed speed; inertia inactive
    x = PMSMState(id * si, iq * si, w * omega, angle / pp)
    ab = inverse_park(ad, aq, angle)
    phases = [max(-1.0, min(1.0, v)) * bus / 2 for v in inverse_clarke(*ab)]
    volt = park(*clarke(*phases)[:2], angle)
    dx = state_derivative(x, PMSMInput(*volt), motor)
    return id + TS * dx.id_a / si, iq + TS * dx.iq_a / si


def rebuild_context(row, samples, weights, angle_mode):
    import numpy as np

    id, iq, w, phi, ad, aq = samples.T
    angle = phi * math.pi
    nd, nq = next_normalized(row, id, iq, w, ad, aq, angle)
    next_angle = angle + float(row[3] * row[7]) * w * TS
    initial = phi if angle_mode == "repository" else angle
    x = np.column_stack(
        (
            w,
            id,
            iq,
            np.cos(initial),
            np.sin(initial),
            ad,
            aq,
            nd,
            nq,
            np.cos(next_angle),
            np.sin(next_angle),
        )
    ).astype("f4")
    return np.tanh(network(x, weights).mean(axis=0)), x


def context_audit(rows, samples, saved, weights):
    import numpy as np

    actual = []
    alternate = []
    native_error = 0.0
    scalar_error = 0.0
    compiled_error = 0.0
    bad_damping_error = 0.0
    hashes = []
    for row, s in zip(rows, samples, strict=True):
        a, features = rebuild_context(row, s, weights, "repository")
        b, _ = rebuild_context(row, s, weights, "paper_angle")
        actual.append(a)
        alternate.append(b)
        compiler = compile_ode(row)
        hashes.append(document_hash(compiler.description))
        for vals, feat in zip(s[::40], features[::40], strict=True):
            id, iq, w, phi, ad, aq = map(float, vals)
            angle = phi * math.pi
            nd, nq = native_next(row, id, iq, w, ad, aq, angle)
            d, q = next_normalized(row, id, iq, w, ad, aq, angle)
            native_error = max(native_error, abs(d - nd), abs(q - nq))
            vd, vq = physical_voltage(ad, aq, angle)
            enc = compiler.step(dict(id=id, iq=iq, omega=w, ud=float(vd), uq=float(vq)))["outputs"]
            compiled_error = max(
                compiled_error, abs(id + TS * enc["dd"] - nd), abs(iq + TS * enc["dq"] - nq)
            )
            bad_damping_error = max(bad_damping_error, abs(TS * coeff(row)[-1] * (id - iq)))
            ss = np.array(scalar_network(feat, weights))
            scalar_error = max(scalar_error, float(np.max(np.abs(ss - network(feat, weights)))))
    a, b = np.asarray(actual), np.asarray(alternate)

    def error(p):
        return dict(
            max_abs=float(np.max(np.abs(p - saved))), rms=float(np.sqrt(np.mean((p - saved) ** 2)))
        )

    return dict(
        actual_context_rows=50,
        actual_saved_values=400,
        transitions=50000,
        repository_initial_angle=error(a),
        paper_physical_angle_negative=error(b),
        native_transition_probes=1250,
        native_max_abs=native_error,
        compiler_normalized_step_max_abs=compiled_error,
        indexed_eq14_literal_damping_max_abs=bad_damping_error,
        scalar_vs_float32_pre_mean_max_abs=scalar_error,
        model_hashes=hashes,
    )


def obs(id, iq, w, rd, rq, angle, order):
    if order == "paper_order":
        return [id, iq, w, math.cos(angle), math.sin(angle), rd, rq, id * id + iq * iq]
    return [w, id, iq, rq, rd, math.cos(angle), math.sin(angle), id * id + iq * iq]


def actor_replay(rows, contexts, initial, meta, am):
    import numpy as np

    records = []
    scalar_error = 0.0
    modes = ("mrl", "rl_am", "mrl_zero_context", "mrl_paper_order")
    for index, (row, context) in enumerate(zip(rows, contexts, strict=True)):
        for sample_index in (0, 1, 2, 3):
            start = initial[sample_index]
            for mode in modes:
                id, iq, w, rd, rq = map(float, start)
                # Author test initializer scales initial currents by In, observed by 1.5 In.
                id /= 1.5
                iq /= 1.5
                angle = 0.0  # independent fixed phase; no claim to reproduce RNG
                normmax = 0.0
                reward = 0.0
                errors = []
                violated = False
                for k in range(50):
                    x = obs(
                        id,
                        iq,
                        w,
                        rd,
                        rq,
                        angle,
                        "paper_order" if mode == "mrl_paper_order" else "repo",
                    )
                    weights = am if mode == "rl_am" else meta
                    if mode != "rl_am":
                        x.extend(np.zeros(8) if mode == "mrl_zero_context" else context)
                    a = np.tanh(network(x, weights))
                    if k == 0:
                        b = np.tanh(scalar_network(np.asarray(x, dtype="f4"), weights))
                        scalar_error = max(scalar_error, float(np.max(np.abs(a - b))))
                    id, iq = native_next(row, id, iq, w, float(a[0]), float(a[1]), angle)
                    angle += float(row[3] * row[7]) * w * TS
                    norm = id * id + iq * iq
                    normmax = max(normmax, norm)
                    errors.append(abs(rd - id) + abs(rq - iq))
                    if norm > 1:
                        reward += (1 - norm) * 0.1 / 16
                        violated = True
                        break
                    reward += (1 - errors[-1] / 4) * 0.1
                records.append(
                    dict(
                        test_row=index,
                        sample_index=sample_index,
                        mode=mode,
                        ticks=len(errors),
                        violated=violated,
                        max_norm_squared=normmax,
                        mean_l1_normalized=float(np.mean(errors)),
                        reward_fixed_horizon=reward / 50,
                    )
                )
    return dict(
        records=records,
        scalar_actor_output_max_abs=scalar_error,
        summary={
            m: dict(
                episodes=sum(r["mode"] == m for r in records),
                ticks=sum(r["ticks"] for r in records if r["mode"] == m),
                violations=sum(r["violated"] for r in records if r["mode"] == m),
                mean_reward_fixed_horizon=float(
                    np.mean([r["reward_fixed_horizon"] for r in records if r["mode"] == m])
                ),
            )
            for m in modes
        },
    )


def replay(root):
    raw = source_bytes(root)  # no optional import before exact asset identity check
    import numpy as np

    train = xlsx(raw["MotorDB/Training.xlsx"], MOTOR_FIELDS, 100)
    test = xlsx(raw["MotorDB/Test.xlsx"], MOTOR_FIELDS, 50)
    names = [f"p{i}" for i in range(1, 8)]
    ode_train = xlsx(raw["MotorDB/ODETraining.xlsx"], names, 100)
    ode_test = xlsx(raw["MotorDB/ODETest.xlsx"], names, 50)
    saved = xlsx(raw[MRL + "Contexts/TestContexts.xlsx"], [f"context{i}" for i in range(8)], 50)
    if np.max(np.abs(saved)) > 1:
        raise ValueError("context outside tanh domain")
    cs = np.load(
        io.BytesIO(raw["Save/DESSCA_Samples/context_samples_test.npy"]), allow_pickle=False
    )
    initial = np.load(
        io.BytesIO(raw["Save/DESSCA_Samples/test_routine_samples.npy"]), allow_pickle=False
    )
    if (
        cs.shape != (50, 1000, 6)
        or initial.shape != (20000, 5)
        or not (np.all(np.isfinite(cs)) and np.all(np.isfinite(initial)))
    ):
        raise ValueError("wrong source sample domain")
    if not (
        np.max(np.abs(cs)) <= 1
        and np.max(np.abs(initial)) <= 1
        and np.max(np.sum(cs[:, :, :2] ** 2, axis=-1)) <= 1
        and np.max(np.sum(initial[:, :2] ** 2, axis=-1)) <= 1
        and np.max(np.sum(initial[:, 3:] ** 2, axis=-1)) <= 1
        and np.max(initial[:, 3]) <= 0
    ):
        raise ValueError("source normalized sample constraint differs")
    meta = tensor_archive(raw[MRL + "actor.pt"], (16, 100, 100, 2))
    am = tensor_archive(raw[AM + "actor.pt"], (8, 100, 100, 2))
    context = tensor_archive(raw[MRL + "context.pt"], (11, 25, 15, 8))
    train_error = float(np.max(np.abs(np.array([coeff(r) for r in train]) - ode_train)))
    test_error = float(np.max(np.abs(np.array([coeff(r) for r in test]) - ode_test)))
    audit = context_audit(test, cs, saved, context)
    actor = actor_replay(test, saved, initial, meta, am)
    return dict(
        doi=DOI,
        repository=REPO,
        commit=COMMIT,
        source_pdf_sha256=None,
        asset_sha256={n: v[1] for n, v in PINS.items()},
        ode_rows=dict(training=100, test=50, max_abs_train=train_error, max_abs_test=test_error),
        context=audit,
        actor=actor,
        checkpoint_tensor_counts=dict(
            MRL_actor=sum(x.size for x in meta),
            RL_AM_actor=sum(x.size for x in am),
            context=sum(x.size for x in context),
        ),
        source_table6_test_mean_reward=dict(RL_SM=0.0922, MRL=0.0817, RL_AM=0.0709),
        independent_hardware_acceptance=False,
        original_full_training_test_acceptance=False,
        scope="Exact author test context reconstruction, fixed-reference native Euler subsets; "
        "not the 20,000-episode stochastic reference test or IEEE VOR.",
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source_root", type=Path)
    args = p.parse_args(argv)
    print(json.dumps(replay(args.source_root), sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
