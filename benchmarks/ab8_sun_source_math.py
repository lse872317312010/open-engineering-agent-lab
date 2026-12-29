"""Exact-source Sun 2025 scalar equation replay, not an admitted native controller."""

import argparse
import hashlib
import json
import math
import tempfile
from pathlib import Path

import numpy as np

from oeal import algorithm_model, multiphysics, paper_source
from oeal.algorithm_model import compile_model
from oeal.paper_source import ingest_source

REPO = Path(__file__).resolve().parents[1]
NOTE = REPO / "examples/paper/sun_scoped_math.md"
SOURCE = "9e562b6b8589a6cb19a5e3810696e619e611f8c278230b65d8c9c73399258d17"
NOTE_SHA = "746c961e1163d2453c815aac6a13e61482d737d7a53b6b635429eabefcab4895"
REFERENCE_NATIVE_COMMIT = "10e2db0705b5af226f26696a48d869e9d37ab7fa"
pins = {
    algorithm_model: "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    paper_source: "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    multiphysics: "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
}
# Independent sealed historical candidate, never learned from a new output.
SEALED_OUTPUTS = {
    "scoped-witness.json": "b3aa950d9d2bec726d97dc344d8a63e591637c5dac3013d968c9cfe702227b78",
    "sun-compensation-eq31-eq32-conditional.json": (
        "42abb68e3a9ae7c06b6b04414ccbbe583d37cf7801a8f1dcf14656b01b1c46fe"
    ),
    "sun-eso-eq14-positive.json": (
        "c8c94f1e4d4e2351dbb3581b9b41a15d34e097e5d94650fe6102c463da28ace4"
    ),
    "sun-eso-fig2-negative.json": (
        "f6a63d88df089d9430f2ac2ca62dbe2befcefbc6b063d8fd98b2039d8db39921"
    ),
    "sun-predict-eq19.json": "4640e3d89aed2d6160d1d32105d464dc6e469182f334ba291bc0cd06b67b7786",
    "sun-w-basis-eq26.json": "c52bf4f7d290a374b112a1b3ed1d097091455aa375e338701b5411518372679e",
}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require_hash(path, expected):
    if not path.is_file() or path.is_symlink() or sha(path) != expected:
        raise ValueError(f"Missing, linked or changed Sun pinned source: {path.name}")


def verify_inputs(source_pdf):
    if not __debug__:
        raise ValueError("Sun replay requires assertions enabled")
    require_hash(source_pdf, SOURCE)
    require_hash(NOTE, NOTE_SHA)
    for m, hsh in pins.items():
        expected = REPO / "src/oeal" / (m.__name__.split(".")[-1] + ".py")
        if Path(m.__file__).resolve() != expected.resolve():
            raise ValueError(f"Sun native import path mismatch: {m.__name__}")
        require_hash(expected, hsh)


def verify_output(out):
    if (
        out.is_symlink()
        or not out.is_dir()
        or {p.name for p in out.iterdir()} != set(SEALED_OUTPUTS)
    ):
        raise ValueError("Missing or unexpected Sun evidence inventory")
    for name, expected in SEALED_OUTPUTS.items():
        require_hash(out / name, expected)


def render(output):
    source = ingest_source(
        NOTE,
        citation=(
            "Sun et al 2025, DOI10.1109/TIE.2025.3552258; derived scoped technical transcription"
        ),
        source_kind="transcription",
    )
    text = source["pages"][0]["text"]
    h = 0.0001
    alpha = 3500.0
    b1 = 10000.0
    b2 = 25e6

    def par(unit, value):
        return {"unit": unit, "value": value}

    def state(unit, initial):
        return {"unit": unit, "initial": initial}

    def build(name, inp, params, st, eq, outputs, updates, assumptions):
        es = []
        for k, expr, unit in eq:
            line = f"{k} = {expr}"
            offset = text.index(line)
            es.append(
                dict(
                    name=k,
                    expr=expr,
                    unit=unit,
                    anchor=dict(
                        page=1,
                        start=offset,
                        end=offset + len(line),
                        sha256=hashlib.sha256(line.encode()).hexdigest(),
                    ),
                )
            )
        spec = dict(
            schema="oeal.algorithm-spec/1",
            id=name,
            source_sha256=source["source_sha256"],
            period_s=h,
            assumptions=assumptions,
            inputs=inp,
            parameters=params,
            states=st,
            equations=es,
            outputs=outputs,
            updates=updates,
        )
        model = compile_model(spec, source)
        (output / f"{name}.json").write_text(json.dumps(spec, indent=2) + "\n")
        return model

    param = {
        "h": par("s", h),
        "alpha": par("A/(V*s)", alpha),
        "beta1": par("1/s", b1),
        "beta2": par("1/s**2", b2),
    }
    st = {"ihat": state("A", 0.0), "fhat": state("A/s", 0.0)}

    def observer(sign):
        name = "i_next" if sign == 1 else "i_next_fig"
        expr = (
            "ihat+h*(fhat+alpha*voltage-beta1*err)"
            if sign == 1
            else "ihat+h*(fhat-alpha*voltage-beta1*err)"
        )
        return build(
            "sun-eso-eq14-positive" if sign == 1 else "sun-eso-fig2-negative",
            {"measured_i": "A", "voltage": "V"},
            param,
            st,
            [
                ("err", "ihat-measured_i", "A"),
                (name, expr, "A"),
                ("f_next", "fhat-h*beta2*err", "A/s"),
            ],
            {"i_est_next": name, "f_est_next": "f_next"},
            {"ihat": name, "fhat": "f_next"},
            [
                (
                    "Eq14 positive / Fig2 negative diagram alternative; "
                    "opposite input port convention not established"
                ),
                "scalar per-axis old-state Euler; no paper closed-loop timing admission",
            ],
        )

    pos, neg = observer(1), observer(-1)
    pred = build(
        "sun-predict-eq19",
        {"i_target": "A", "i_pred": "A", "f_pred": "A/s"},
        {"alpha": par("A/(V*s)", alpha), "h": par("s", h)},
        {},
        [("u_next", "(i_target-i_pred)/(alpha*h)-f_pred/alpha", "V")],
        {"u": "u_next"},
        {},
        ["Caller supplies k+1 current/disturbance and k+2 target; no coordinate/epoch inference"],
    )
    basis = build(
        "sun-w-basis-eq26",
        {k: "1" for k in ["ca", "cb", "cc", "ta", "tb", "tc", "sa", "sb", "sc"]},
        {},
        {},
        [("wd", "2*(ca*sa+cb*sb+cc*sc)", "1"), ("wq", "-2*(ta*sa+tb*sb+tc*sc)", "1")],
        {"wd": "wd", "wq": "wq"},
        {},
        ["Host trigonometry and sign inputs; source printed unscaled 2A, not normalized Park"],
    )
    comp = build(
        "sun-compensation-eq31-eq32-conditional",
        {"lowpass_d": "V", "u_observed_d": "V", "wd": "1", "wq": "1", "ud_ref": "V", "uq_ref": "V"},
        {},
        {},
        [
            ("v_est", "(lowpass_d-u_observed_d)/wd", "V"),
            ("ud_comp", "ud_ref+wd*v_est", "V"),
            ("uq_comp", "uq_ref+wq*v_est", "V"),
        ],
        {"v": "v_est", "d": "ud_comp", "q": "uq_comp"},
        {},
        [
            (
                "Fig4 LPF minus input, divide by nonzero wd; "
                "q uses same scalar solely conditional hypothesis"
            ),
            (
                "No source cutoff, denominator or modulation policy; "
                "exact singular rejection by arithmetic interpreter is not author guard"
            ),
        ],
    )
    # Independent matrix formulation of each declared observer branch.
    A = np.array([[1 - h * b1, h], [-h * b2, 1]])
    ev = np.linalg.eigvals(A)
    assert np.max(abs(ev - 0.5)) < 1e-7
    observations = []
    for name in ("zero", "step", "sinusoidal", "constant_voltage_positive"):
        states = [
            dict(ihat=0.04, fhat=-12.0),
            dict(ihat=0.04, fhat=-12.0),
            dict(ihat=0.04, fhat=-12.0),
        ]
        ref = [np.array([0.04, -12.0]), np.array([0.04, -12.0]), np.array([0.04, -12.0])]
        worst = 0.0
        port_equiv = 0.0
        alias = 0.0
        for k in range(600):
            t = k * h
            if name == "zero":
                i, u = 0.0, 0.0
            elif name == "step":
                i, u = (0.6 if k >= 100 else 0.1), (1.5 if k >= 300 else 0.0)
            elif name == "sinusoidal":
                i, u = 0.8 * math.sin(math.tau * 100 * t), 0.5 * math.cos(math.tau * 100 * t)
            else:
                i, u = 1.0, 2.0
            for ix, (model, sign, volt) in enumerate([(pos, 1, u), (neg, -1, u), (neg, -1, -u)]):
                out = model.step({"measured_i": i, "voltage": volt}, states[ix])
                ref[ix] = A @ ref[ix] + np.array([h * b1 * i + h * alpha * sign * volt, h * b2 * i])
                states[ix] = out["state"]
                worst = max(
                    worst, float(np.max(abs(ref[ix] - [states[ix]["ihat"], states[ix]["fhat"]])))
                )
            port_equiv = max(port_equiv, max(abs(states[0][q] - states[2][q]) for q in states[0]))
            alias = max(alias, abs(states[0]["fhat"] - states[1]["fhat"]))
        assert worst < 1e-8 and port_equiv == 0.0
        observations.append(
            dict(
                case=name,
                ticks=600,
                max_matrix_error=worst,
                opposite_port_equivalence=port_equiv,
                same_port_f_est_max_difference_A_per_s=alias,
            )
        )
    # Eq19 reference: direct solution of the current endpoint relation, not actual delayed plant.
    max_pred = 0.0
    for target, ip, fp in ((2, 1.1, 300), (0, -0.2, -18), (-3, 4, 1800), (1, 1, 0)):
        u = pred.step({"i_target": target, "i_pred": ip, "f_pred": fp})["outputs"]["u"]
        max_pred = max(max_pred, abs(ip + h * (fp + alpha * u) - target))
    assert max_pred < 1e-12
    # Eq26 balanced id=0 with conventional external inverse Park/phase currents.
    centers = []
    near = []
    max_basis = 0.0
    for n in range(6):
        center = math.pi / 6 + n * math.pi / 3
        for delta in (-0.001, 0.0, 0.001):
            angle = center + delta
            phases = np.array([angle, angle - 2 * math.pi / 3, angle + 2 * math.pi / 3])
            c = np.cos(phases)
            ss = np.sin(phases)
            sign = np.where(-2 * ss >= 0, 1.0, -1.0)
            inp = dict(
                zip(
                    ["ca", "cb", "cc", "ta", "tb", "tc", "sa", "sb", "sc"],
                    [*c, *ss, *sign],
                    strict=True,
                )
            )
            w = basis.step({k: float(v) for k, v in inp.items()})["outputs"]
            reference = 2 * np.array([c, -ss]) @ sign
            max_basis = max(max_basis, float(np.max(abs(reference - [w["wd"], w["wq"]]))))
            if delta == 0:
                centers.append(
                    dict(
                        sector=n,
                        theta_rad=angle,
                        wd_float=w["wd"],
                        wq_float=w["wq"],
                        symbolic_wd=0,
                        condition="singular; do not evaluate inverse using floating leakage",
                    )
                )
                assert abs(w["wd"]) < 1e-12
                continue
            ideal = comp.step(
                {
                    "lowpass_d": 2.0 + 1.2 * w["wd"],
                    "u_observed_d": 2.0,
                    "wd": w["wd"],
                    "wq": w["wq"],
                    "ud_ref": -1.0,
                    "uq_ref": 3.0,
                }
            )["outputs"]
            pert = comp.step(
                {
                    "lowpass_d": 2.0 + 1.2 * w["wd"] + 0.001,
                    "u_observed_d": 2.0,
                    "wd": w["wd"],
                    "wq": w["wq"],
                    "ud_ref": -1.0,
                    "uq_ref": 3.0,
                }
            )["outputs"]
            assert abs(ideal["v"] - 1.2) < 1e-10
            near.append(
                dict(
                    sector=n,
                    delta_rad=delta,
                    wd=w["wd"],
                    ideal_scalar_V=ideal["v"],
                    perturbed_scalar_V=pert["v"],
                    scalar_error_V=pert["v"] - ideal["v"],
                )
            )
    # Guard is interpreter singular rejection only, not source algorithm.
    try:
        comp.step(
            {
                "lowpass_d": 2.0,
                "u_observed_d": 2.0,
                "wd": 0.0,
                "wq": 4.0,
                "ud_ref": -1.0,
                "uq_ref": 3.0,
            }
        )
    except ValueError as exc:
        singular = str(exc)
    else:
        raise AssertionError("zero division must not be admitted")
    # Constant speed, small current ripple: HP(omega*iq)=omega0*HP(iq), product HP(omega)*HP(iq)=0.
    omega = 400 * 2 * math.pi / 60 * 16
    ls = 0.00029
    hp_ripple = 0.1
    neglected = ls * omega * hp_ripple
    # Eq20 rotating a constant rotor-frame reference to a stationary frame is not equivalent
    # to feeding the rotated pair as rotor-frame currents.
    rotated = [-4 * math.sin(math.pi / 3), 4 * math.cos(math.pi / 3)]
    result = dict(
        native_head=REFERENCE_NATIVE_COMMIT,
        source_sha256=SOURCE,
        derived_note_sha256=sha(NOTE),
        native_pins={m.__name__: v for m, v in pins.items()},
        observer_eigenvalues=[[float(x.real), float(x.imag)] for x in ev],
        observer_cases=observations,
        predictor_independent_endpoint_residual_A=max_pred,
        basis_independent_error=max_basis,
        balanced_sector_center_singular_wd=centers,
        arithmetic_singular_rejection=singular,
        near_sector_examples=near,
        highpass_product_counterexample=dict(
            omega_e_rad_s=omega,
            iq_highpass_A=hp_ripple,
            omega_highpass=0.0,
            cross_voltage_term_V=neglected,
            printed_product_term_V=0.0,
            scope=(
                "conditional mathematical counterexample no author measured waveform/source filter"
            ),
        ),
        frame_example=dict(
            dq_reference_A=[0.0, 4.0],
            theta_rad=math.pi / 3,
            stationary_rotated_A=rotated,
            dq_if_mislabeled_A=rotated,
            scope="fixed hypothetical rotor frame vs stationary coordinate not source timing",
        ),
        scientific_acceptance="not_evaluated",
        native_closed_loop="not_admitted",
        scope=(
            "Native scalar compiler evaluation with independent reference and "
            "explicit candidate assumptions; "
            "synthetic inputs only, no native PMSM closed loop, "
            "no author numerical/hardware reproduction."
        ),
    )
    (output / "scoped-witness.json").write_text(json.dumps(result, indent=2) + "\n")


def run(source_pdf, out, *, verify_only=False):
    verify_inputs(source_pdf)
    if verify_only:
        verify_output(out)
        return
    if out.exists() or out.is_symlink():
        raise ValueError("Sun output directory must be fresh")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".sun-replay-", dir=out.parent) as td:
        stage = Path(td) / "output"
        stage.mkdir()
        render(stage)
        verify_output(stage)
        verify_inputs(source_pdf)
        stage.rename(out)
    verify_output(out)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-pdf", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        run(args.source_pdf, args.output_dir, verify_only=args.verify_only)
    except (OSError, ValueError, AssertionError) as exc:
        parser.exit(1, f"Sun source replay blocked: {exc}\n")
    print(
        json.dumps(
            {
                "reference_native_commit": REFERENCE_NATIVE_COMMIT,
                "source_pdf_sha256": SOURCE,
                "output_sha256": SEALED_OUTPUTS,
                "scope": (
                    "scoped mathematical compiled only; not author numerical or hardware acceptance"
                ),
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
