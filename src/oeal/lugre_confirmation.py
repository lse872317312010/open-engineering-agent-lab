"""Fixed normalized LuGre held-velocity source component confirmation."""

import hashlib
import math
from decimal import Decimal, localcontext
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_pipeline import generate_algorithm, run_generated

PROFILE = "lugre-held-normalized-coherent-features"
MODEL = "7c8b6e8ff091184b8fbb6c8c9e264d1ba3d8c4fecc2879d6040479912d274514"
MANIFEST = "707ea1e418a0439f4cf88b0de6fabdaae0eb8816c8c00fdcd21799b9b665a525"
SOURCE = "ac431e36e6560673d5c52dd609e8730f0182ee7ac6d75a85e6e20cb39c38e320"
PDF = "f9916aa030348ae2eb2a42b29b05b179f9a89a8eda47881f7ef26136fe5cfc7a"
REVIEWED_INPUT_SEQUENCE = "1cecea97e2cedfea617565941c4a76a71daf242eb70f56679160de892efd308b"
PERIOD = 0.0001
VELOCITIES = (
    0.0,
    1e-14,
    -1e-14,
    1e-9,
    -1e-9,
    0.0001,
    -0.0001,
    0.0005,
    -0.0005,
    0.001,
    -0.001,
    0.003,
    -0.003,
    0.01,
    -0.01,
    0.1,
    -0.1,
    0.4,
    -0.4,
    0.0,
)
FIELDS = {"drive_rate", "lambda_rate", "vn", "gain", "target"}


def _reference(v, old):
    """60-digit physical reference, independent source Eq1/3/4 held solution."""
    with localcontext() as ctx:
        ctx.prec = 60
        D = Decimal
        sigma0, sigma1, sigma2 = D(100000), D(100000).sqrt(), D("0.4")
        fc, fs, vs = D(1), D("1.5"), D(".001")
        Z = fs / sigma0
        velocity = D(str(v))
        z = D(str(old)) * Z
        T = D(".0001")
        g = (fc + (fs - fc) * (-((velocity / vs) ** 2)).exp()) / sigma0
        rate = abs(velocity) / g
        target = g.copy_sign(velocity) if velocity else D(0)
        gain = 1 - (-rate * T).exp() if velocity else D(0)
        dz = velocity - rate * z
        nxt = z + gain * (target - z)
        force = sigma0 * z + sigma1 * dz + sigma2 * velocity
        wrong = sigma0 * nxt + sigma1 * (velocity - rate * nxt) + sigma2 * velocity
        # Paper Property 2 is v -> z dissipativity, not full F*v. Exact
        # integrated supply for held v, using analytical integral of z.
        intz = target * T + (z - target) * gain / rate if velocity else z * T
        dissip = velocity * intz - (nxt * nxt - z * z) / 2
        if abs(z) <= Z and abs(nxt) > Z + D("1e-58"):
            raise ValueError("LuGre held-state invariant violated")
        if dissip < D("-1e-55"):
            raise ValueError("LuGre v-to-z dissipativity violated")
        features = dict(
            drive_rate=velocity / Z,
            lambda_rate=rate,
            vn=velocity / vs,
            gain=gain,
            target=target / Z,
        )
        return (
            {k: float(x) for k, x in features.items()},
            dict(slope=float(dz / Z), force_n=float(force / fs), zn_next=float(nxt / Z)),
            float(abs(wrong - force)),
            float(dissip),
        )


def _features(sample, v, reference):
    if set(sample) != FIELDS or not all(
        type(x) in (int, float) and math.isfinite(x) for x in sample.values()
    ):
        raise ValueError("invalid LuGre feature ports")
    if not math.isfinite(v) or abs(v) > 0.5:
        raise ValueError("invalid LuGre velocity domain")
    for k, x in reference.items():
        # Protect the coherent feature relation even at tiny velocity/gain.
        if not math.isclose(sample[k], x, rel_tol=2e-13, abs_tol=1e-30):
            raise ValueError("incoherent LuGre feature: " + k)


def _check(actual, expected, unit):
    error = abs(actual - expected)
    if not math.isfinite(error) or error > (3e-10 if unit == "slope" else 1e-11):
        raise ValueError("LuGre held recurrence differs")
    return float(error)


def confirm(document, source, sequence):
    if (
        document_hash(document) != MODEL
        or document_hash(source) != MANIFEST
        or source["source_sha256"] != SOURCE
        or document_hash(generate_algorithm(document["specification"], source)) != MODEL
    ):
        raise ValueError("wrong LuGre fixed generated model/source")
    if document_hash(sequence) != REVIEWED_INPUT_SEQUENCE:
        raise ValueError("wrong exact reviewed LuGre publication input sequence")
    spec = document["specification"]
    if spec["period_s"] != PERIOD or len(spec["equations"]) != 3 or len(spec["states"]) != 1:
        raise ValueError("LuGre period/model dimensions differ")
    if set(sequence) != {"inputs"} or len(sequence["inputs"]) != 240:
        raise ValueError("LuGre reviewed 240 held velocities required")
    model = compile_model(spec, source)
    # Every source input is an existing adapter result; independently derive
    # its full physical feature tuple, not five arbitrary caller values.
    velocities = list(VELOCITIES) * 12
    for sample, v in zip(sequence["inputs"], velocities, strict=True):
        features, _, _, _ = _reference(v, 0.0)
        _features(sample, v, features)
    arbitrary_errors = {k: 0.0 for k in ("slope", "force_n", "zn_next")}
    witnesses = []
    wrong = 0.0
    for sample, v in zip(sequence["inputs"][:20], VELOCITIES, strict=True):
        for old in (-1.0, -0.5, 0.0, 0.5, 1.0):
            features, ref, negative, dissip = _reference(v, old)
            _features(sample, v, features)
            actual = model.step(sample, {"zn": old})
            for name, val in ref.items():
                arbitrary_errors[name] = max(
                    arbitrary_errors[name], _check(actual["signals"][name], val, name)
                )
            wrong = max(wrong, negative)
            witness = sample | dict(old_zn=old, v_m_s=v, dissipativity_m2=dissip)
            for name, val in ref.items():
                witness[name], witness["reference_" + name] = actual["signals"][name], val
            witnesses.append(witness)
    columns, rows, receipt = run_generated(document, source, sequence)
    old = 0.0
    max_seq = {k: 0.0 for k in arbitrary_errors}
    max_z = 0.0
    min_dissip = math.inf
    cumulative_dissip = 0.0
    zero = 0
    for k, (sample, v, row) in enumerate(zip(sequence["inputs"], velocities, rows, strict=True)):
        features, ref, negative, dissip = _reference(v, old)
        _features(sample, v, features)
        obs = dict(zip(columns, row, strict=True))
        if obs["tick"] != k or obs["time_s"] != k * PERIOD:
            raise ValueError("LuGre sample clock differs")
        for name, val in ref.items():
            max_seq[name] = max(max_seq[name], _check(obs["equation." + name], val, name))
        if (
            obs["state_after.zn"] != obs["equation.zn_next"]
            or obs["output.force_norm"] != obs["equation.force_n"]
        ):
            raise ValueError("LuGre state/signal mapping differs")
        max_seq["zn_next"] = max(max_seq["zn_next"], _check(obs["state_before.zn"], old, "zn_next"))
        if v == 0.0:
            zero += 1
            if obs["state_after.zn"] != obs["state_before.zn"]:
                raise ValueError("LuGre zero velocity memory changed")
        old = ref["zn_next"]
        max_z = max(max_z, abs(obs["state_after.zn"]))
        min_dissip = min(min_dissip, dissip)
        cumulative_dissip += dissip
        wrong = max(wrong, negative)
    if max_z > 1 + 1e-12 or zero != 24 or wrong < 0.1:
        raise ValueError("LuGre invariant/epoch negative scope differs")
    report = dict(
        schema="oeal.algorithm-confirmation/1",
        profile=PROFILE,
        model_sha256=MODEL,
        source_manifest_sha256=MANIFEST,
        source_sha256=SOURCE,
        reviewed_pdf_sha256=PDF,
        source_kind="reviewed_transcription_not_original_pdf",
        source_pdf_reverified_by_this_profile=False,
        verifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        compiler_sha256=hashlib.sha256(
            Path(__file__).with_name("algorithm_model.py").read_bytes()
        ).hexdigest(),
        input_sequence_sha256=document_hash(sequence),
        model_confirmation="confirmed_scoped_recurrence",
        scope=dict(
            period_s=PERIOD,
            source="Table I Eqs1/3/4; held-velocity exact update",
            feature_coherence_checked=True,
            force_epoch="old bristle state",
            property2="v-to-z only; not a proof of total friction force passivity",
            continuous_velocity_equivalence_confirmed=False,
            author_observer_firmware_confirmed=False,
            plant="none; held scalar host samples",
        ),
        checks=dict(
            independent_decimal_digits=60,
            covered_equations=3,
            arbitrary_states=len(witnesses),
            arbitrary_max_error_by_signal=arbitrary_errors,
            sequential_ticks=len(rows),
            sequential_max_error_by_signal=max_seq,
            zero_velocity_frozen_ticks=zero,
            max_abs_normalized_z=max_z,
            min_v_to_z_dissipativity_m2=min_dissip,
            cumulative_v_to_z_dissipativity_m2=cumulative_dissip,
            wrong_new_state_force_max_N=wrong,
            lean="not_executed; high precision sampled reference is not a general theorem",
        ),
        existing_replay_receipt=receipt,
        closed_loop_admission="blocked_experimental_binding_only",
        scientific_acceptance="not_evaluated",
    )
    return report, witnesses, columns, rows
