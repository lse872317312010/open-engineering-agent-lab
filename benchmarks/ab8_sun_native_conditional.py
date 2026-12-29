"""Sun exact-source conditional current-loop replay on native OEAL (not full VSINC).

Requires the separately admitted ``ab8_sun_source_math`` module and caller's
local exact publisher PDF; no source download, original figures, or datasets.
Reference checkout 10e2db07; native load path and actual byte pins are checked.
The 15 cases/983 periods preserve the conditional dq and stationary alpha-beta
hypotheses with one-sample issued/active voltage delay, Eq14/Fig2 distinct.
RMS fields are *dq vector* error hypot(id, iq-qref) at start of each tick,
not q-only or next-state: poststep k>=40, terminal20 k=140..159 if all present.
VSI is NOT applied: Eq26/31/32 oracle geometry only, synthetic scalar .1 V,
no invented LPF/denominator guard; 15 A sample guard and PI gains are fixtures.
Six cases complete, nine cross the guard; failures retained. No original
experimental curve, overall paper reproduction, or scientific/hardware gate.
Prior run's NumPy int64 JSON serialization failed after all 15 traces emitted;
casting clip flag to int preserved all raw CSV, archived in historical receipt.
"""

import argparse
import csv
import hashlib
import inspect
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import ab8_sun_source_math as primary
from oeal.algorithm_model import compile_model
from oeal.current_control import CurrentPIParameters, CurrentPIState, current_control_step
from oeal.foc import _advance_hold, average_svpwm, decoupling_voltage
from oeal.models import MotorParameters, PMSMState
from oeal.paper_source import ingest_source
from oeal.transforms import clarke, inverse_clarke, inverse_park, park

REPO = Path(__file__).resolve().parents[1]
PRIMARY_SHA = "0156703eb99f5ea55295fb5e0b719b3e2d815e1706e2afff7ba36c520a9dd9c1"
PRIMARY_PATCH_SHA = "fa6e34c0c1061e425dfe88d208bd15befdcb37ac3883b78af3370d6f02a774e8"
PRIOR_ARCHIVE_SHA = "07f8266fdcabec7dbcffcb1e82c1552dc85357cf1020b4726baa5f5f2d94eaa4"
INITIAL_FAILURE_SHA = "1bf0e7b02ba131c77de937e1f00992f6a5f45c53dfefdb45490ecc37ca1fc022"
H = 1e-4
ALPHA = 3500.0
B1 = 10000.0
B2 = 25e6
R = 0.3
L = 0.00029
PSI = 0.1
POLE = 16
J = 0.02
DC = 311.0
MAXV = DC / math.sqrt(3)
MAXI = 15.0
N = 160
STEP = 40
DELTA = 0.5
DT = H / 32
HEAD = "10e2db0705b5af226f26696a48d869e9d37ab7fa"
PDF = "9e562b6b8589a6cb19a5e3810696e619e611f8c278230b65d8c9c73399258d17"
PINS = {
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/current_control.py": (
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2"
    ),
    "src/oeal/algorithm_model.py": (
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984"
    ),
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
CANDIDATE_PINS = {
    "Sun-candidate-note.md": "746c961e1163d2453c815aac6a13e61482d737d7a53b6b635429eabefcab4895",
    "actual-final/sun-compensation-eq31-eq32-conditional.json": (
        "42abb68e3a9ae7c06b6b04414ccbbe583d37cf7801a8f1dcf14656b01b1c46fe"
    ),
    "actual-final/sun-eso-eq14-positive.json": (
        "c8c94f1e4d4e2351dbb3581b9b41a15d34e097e5d94650fe6102c463da28ace4"
    ),
    "actual-final/sun-eso-fig2-negative.json": (
        "f6a63d88df089d9430f2ac2ca62dbe2befcefbc6b063d8fd98b2039d8db39921"
    ),
    "actual-final/sun-predict-eq19.json": (
        "4640e3d89aed2d6160d1d32105d464dc6e469182f334ba291bc0cd06b67b7786"
    ),
    "actual-final/sun-w-basis-eq26.json": (
        "c52bf4f7d290a374b112a1b3ed1d097091455aa375e338701b5411518372679e"
    ),
}

SEALED_OUTPUTS = {
    "1000-ab_negative.csv": ("6ea46742f002f7eb589829d34f8b2c8b2a0cf6c9d2ab525a346313c4bb3561df"),
    "1000-ab_positive.csv": ("4aafd030a4edc61eeaf1771d108c883f69392e8e1d413d8578b00ca3c72a2b9e"),
    "1000-dq_negative.csv": ("373d677017c50479da16ce9628f4583448a41723205590feebe8a4ffc8eabd7c"),
    "1000-dq_positive.csv": ("9b68c8a4be18e799ef0a21493eeb12c1f0c3c583e6419126d49c9b13031aff61"),
    "1000-pi_lead.csv": ("a27be1b01e74ffda1b9ae1aa0d4d802a05aaf7a07d080a2ecd796adac282ed44"),
    "400-ab_negative.csv": ("5838b06689c2e85ebd57b28637a885beb9657555c145c031545890418ee3b933"),
    "400-ab_positive.csv": ("6ca8e9d4513368e9c09b89651669ecb7c8e0b4b3df9ac84b5fef1b1972d45aaa"),
    "400-dq_negative.csv": ("14d4e0c1e43fa5dff2a8f1ccfd686952cdffa2b033577af2152a9c59faa3ebb2"),
    "400-dq_positive.csv": ("bb6971946cd8dabed91269e75fca842b44a07817ef68bbe8f6cc94b07f6928af"),
    "400-pi_lead.csv": ("08015bdab73a036582c6401f6f165cd0c60973a905ee40f0742ee7a0bb6e0e97"),
    "800-ab_negative.csv": ("f68c35aaaabe1f23fc6eb4511bde0a6d7066d53e52a35bfd890cac504ffc82a7"),
    "800-ab_positive.csv": ("9b6ae817f05316228f75b16206b3906964ec6abacf1d9ee03002916fee2379d1"),
    "800-dq_negative.csv": ("df7d7513761ab36d30ee4a81e2e28bd3205a081d8bb25fcfc1e78bfd8a54133b"),
    "800-dq_positive.csv": ("3b6c52a06b9424fae47376d611d861fefe451f9a9de5e038a4c92bf7fe4560d3"),
    "800-pi_lead.csv": ("454eefae74c51bdff8bd0318d48da9a96004b7263753ef646213ae1f0b8d3d71"),
    "summary.json": ("62d7cf8252d5cef70313a56c5d0720dbfa8a3fc9770a086ad6541196edf74125"),
}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require_hash(path, expected):
    if not path.is_file() or path.is_symlink() or sha(path) != expected:
        raise ValueError(f"Missing, linked or changed Sun pinned file: {path.name}")


def verify_inputs(source_pdf):
    if not __debug__:
        raise ValueError("Sun native replay requires assertions enabled")
    require_hash(source_pdf, PDF)
    require_hash(REPO / "benchmarks/ab8_sun_source_math.py", PRIMARY_SHA)
    # Bind actual loaded module, functions and note, not just a convenient file.
    for name, digest in PINS.items():
        require_hash(REPO / name, digest)
    for f, name in [
        (primary, "benchmarks/ab8_sun_source_math.py"),
        (compile_model, "src/oeal/algorithm_model.py"),
        (ingest_source, "src/oeal/paper_source.py"),
        (_advance_hold, "src/oeal/foc.py"),
        (average_svpwm, "src/oeal/foc.py"),
        (decoupling_voltage, "src/oeal/foc.py"),
        (current_control_step, "src/oeal/current_control.py"),
        (CurrentPIParameters, "src/oeal/current_control.py"),
        (CurrentPIState, "src/oeal/current_control.py"),
        (park, "src/oeal/transforms.py"),
        (inverse_park, "src/oeal/transforms.py"),
        (clarke, "src/oeal/transforms.py"),
        (inverse_clarke, "src/oeal/transforms.py"),
        (PMSMState, "src/oeal/models/pmsm.py"),
        (MotorParameters, "src/oeal/models/pmsm.py"),
    ]:
        if Path(inspect.getfile(f)).resolve() != (REPO / name).resolve():
            raise ValueError(f"Sun native actual import path mismatch: {name}")
    primary.verify_inputs(source_pdf)
    require_hash(primary.NOTE, CANDIDATE_PINS["Sun-candidate-note.md"])


def load_models(source_pdf, candidate_dir):
    # Reuse the source-math admission exactly; no alternate source or new transcription.
    primary.run(source_pdf, candidate_dir)
    source = ingest_source(
        primary.NOTE,
        citation=(
            "Sun et al 2025, DOI10.1109/TIE.2025.3552258; derived scoped technical transcription"
        ),
        source_kind="transcription",
    )
    models = {}
    for name, digest in CANDIDATE_PINS.items():
        if name.endswith(".json"):
            p = candidate_dir / Path(name).name
            require_hash(p, digest)
            spec = json.loads(p.read_text(encoding="utf-8"))
            models[spec["id"]] = compile_model(spec, source)
    return models


def local_git_identity(root):
    """Observe a local ordinary Git checkout with trusted git on PATH.

    Do not inherit external Git bindings, use network object lookup, replace
    commits, or count untracked files. No Git or ambiguous metadata is unknown.
    This is not a signed attestation; assumes no concurrent metadata tampering.
    Linked worktrees and external object stores are conservatively unknown.
    """
    unknown = ("unknown", "unknown")
    root = root.resolve()
    git_dir = root / ".git"
    object_dir = git_dir / "objects"
    if (
        not git_dir.is_dir()
        or git_dir.is_symlink()
        or not object_dir.is_dir()
        or object_dir.is_symlink()
    ):
        return unknown
    if any(
        (object_dir / "info" / n).exists() or (object_dir / "info" / n).is_symlink()
        for n in ("alternates", "http-alternates")
    ):
        return unknown
    # In particular GIT_DIR, GIT_WORK_TREE, GIT_COMMON_DIR, GIT_INDEX_FILE,
    # GIT_OBJECT_DIRECTORY, GIT_ALTERNATE_OBJECT_DIRECTORIES, and injected
    # configuration are untrusted ambient bindings. Strip ALL GIT_* keys.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(
        GIT_NO_REPLACE_OBJECTS="1",
        GIT_NO_LAZY_FETCH="1",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_ALLOW_PROTOCOL="",
        GIT_TERMINAL_PROMPT="0",
    )

    def git(*args):
        return subprocess.run(
            [
                "git",
                "--no-optional-locks",
                "-c",
                "core.fsmonitor=false",
                "-c",
                "core.untrackedCache=false",
                "-c",
                "protocol.allow=never",
                *args,
            ],
            cwd=root,
            env=env,
            check=True,
            capture_output=True,
        ).stdout

    def local_path(*args):
        return (root / os.fsdecode(git(*args).strip())).resolve()

    try:
        if (
            local_path("rev-parse", "--show-toplevel") != root
            or local_path("rev-parse", "--absolute-git-dir") != git_dir
            or local_path("rev-parse", "--git-common-dir") != git_dir
            or local_path("rev-parse", "--git-path", "objects") != object_dir
        ):
            return unknown
        grafts = local_path("rev-parse", "--git-path", "info/grafts")
        if git("for-each-ref", "refs/replace").strip() or grafts.exists():
            return unknown
        head = git("rev-parse", "--verify", "HEAD^{commit}").decode("ascii").strip()
        if (
            len(head) not in (40, 64)
            or any(c not in "0123456789abcdef" for c in head)
            or head == "0" * len(head)
            or git("rev-parse", "--verify", "HEAD").decode("ascii").strip() != head
            or git("cat-file", "-t", head).strip() != b"commit"
        ):
            return unknown
        # Hash the actual commit object's bytes, not just the rev-parse string.
        body = git("cat-file", "commit", head)
        header = f"commit {len(body)}\0".encode("ascii")
        actual_hash = hashlib.new("sha1" if len(head) == 40 else "sha256", header + body)
        if actual_hash.hexdigest() != head:
            return unknown
        dirty = bool(git("status", "--porcelain", "--untracked-files=no").strip())
    except (OSError, subprocess.CalledProcessError, UnicodeError, ValueError):
        return unknown
    return head, dirty


def execution_provenance():
    # Git identity is a local observation, not the historical byte trust anchor.
    actual_head, dirty = local_git_identity(REPO)
    return dict(
        reference_native_commit=HEAD,
        actual_checked_git_head=actual_head,
        tracked_tree_dirty=dirty,
        untracked_tree_status="not_checked",
        benchmark_sha256=sha(Path(__file__)),
        primary_module_sha256=PRIMARY_SHA,
        primary_patch_sha256=PRIMARY_PATCH_SHA,
        primary_note_sha256=CANDIDATE_PINS["Sun-candidate-note.md"],
        source_pdf_sha256=PDF,
        native_source_pins=PINS,
        candidate_pins=CANDIDATE_PINS,
        historical_archive_sha256=PRIOR_ARCHIVE_SHA,
        historical_output_sha256=SEALED_OUTPUTS,
        initial_failure_receipt_sha256=INITIAL_FAILURE_SHA,
        scope=(
            "local checked execution identity with trusted Git PATH/no concurrent "
            "tampering, not signed attestation or hardware proof"
        ),
        scientific_acceptance="not_evaluated",
        hardware_acceptance="not_evaluated",
    )


def verify_output(output):
    # The immutable 16 historical identities, not a mutable self-sealed sidecar.
    expected_names = {*SEALED_OUTPUTS, "execution-provenance.json"}
    if (
        output.is_symlink()
        or not output.is_dir()
        or {p.name for p in output.iterdir()} != expected_names
    ):
        raise ValueError("Missing or unexpected Sun native output inventory")
    for name, digest in SEALED_OUTPUTS.items():
        require_hash(output / name, digest)
    sidecar = output / "execution-provenance.json"
    if (
        sidecar.is_symlink()
        or not sidecar.is_file()
        or json.loads(sidecar.read_text(encoding="utf-8")) != execution_provenance()
    ):
        raise ValueError("Sun native local execution provenance mismatch")


def ref_hold(x0, ab, load):
    from scipy.integrate import solve_ivp

    # Independent continuous SI model; stationary voltage is constant, Park
    # rotates continuously at the evolving actual mechanical angle.
    a, b = ab

    def rhs(_, x):
        d, q, w, t = x
        c = math.cos(POLE * t)
        s = math.sin(POLE * t)
        ud = a * c + b * s
        uq = -a * s + b * c
        we = POLE * w
        return [
            (ud - R * d + we * L * q) / L,
            (uq - R * q - we * (L * d + PSI)) / L,
            (1.5 * POLE * PSI * q - load) / J,
            w,
        ]

    sol = solve_ivp(rhs, (0, H), x0, method="DOP853", rtol=2e-13, atol=2e-14, t_eval=[H])
    if not sol.success:
        raise ValueError("reference solver failed")
    return sol.y[:, -1]


def transform(dq, theta):
    return np.asarray(inverse_park(*dq, theta))


def limit_ab(v):
    a, b, duties = average_svpwm(*v, DC)
    ab = np.array([a, b])
    expected = np.asarray(clarke(*duties)[:2]) * DC
    if np.max(abs(ab - expected)) > 1e-11:
        raise ValueError("native duty epoch mismatch")
    return ab, np.asarray(duties), np.linalg.norm(v) > MAXV + 1e-10


def compensation_oracle(models, theta, actual_dq):
    basis = models["sun-w-basis-eq26"]
    comp = models["sun-compensation-eq31-eq32-conditional"]
    abc = inverse_clarke(*inverse_park(*actual_dq, theta))
    ang = theta - np.array([0.0, 2 * math.pi / 3, -2 * math.pi / 3])
    c = np.cos(ang)
    s = np.sin(ang)
    signs = np.where(np.array(abc) >= 0.0, 1.0, -1.0)
    inp = dict(
        zip(
            ("ca", "cb", "cc", "ta", "tb", "tc", "sa", "sb", "sc"),
            map(float, [*c, *s, *signs]),
            strict=True,
        )
    )
    w = basis.step(inp)["outputs"]
    wd, wq = w["wd"], w["wq"]
    err = float(np.max(abs(np.array([wd, wq]) - 2 * np.array([c, -s]) @ signs)))
    if abs(wd) < 1e-10:
        # Domain detection only, no replacement guard. No actuator uses this branch.
        return wd, wq, False, err, 0.0, 0.0
    # Synthetic scalar only; no claim this numerator is obtained by source LPF.
    out = comp.step(
        dict(lowpass_d=wd * 0.1, u_observed_d=0.0, wd=wd, wq=wq, ud_ref=0.0, uq_ref=0.0)
    )["outputs"]
    scalar_err = abs(out["v"] - 0.1)
    gain = abs(wq / wd)
    return wd, wq, True, err, scalar_err, gain


def experiment(models, rpm, load, branch):
    motor = MotorParameters(R, L, L, PSI, POLE, J)
    w = rpm * math.tau / 60
    theta0 = math.pi / 6
    iq0 = load / (1.5 * POLE * PSI)
    theta = theta0
    state = PMSMState(0.0, iq0, w, theta / POLE)
    vd0 = -POLE * w * L * iq0
    vq0 = R * iq0 + POLE * w * PSI
    if math.hypot(vd0, vq0) > MAXV or iq0 + DELTA > MAXI:
        raise ValueError("infeasible initial/references")
    active, duties, _ = limit_ab(transform([vd0, vq0], theta))
    # Warm start using known steady-plant fixture; source initialization unknown.
    # All branches start with same state/active voltage, not same hidden observer frame.
    stationary = branch.startswith("ab")
    negative = branch.endswith("negative")
    sgn = -1.0 if negative else 1.0
    if stationary:
        z = transform([0.0, iq0], theta)
        f = POLE * w * np.array([-z[1], z[0]]) - ALPHA * active
    else:
        z = np.array([0.0, iq0])
        f = -ALPHA * np.array([vd0, vq0])
    pi = CurrentPIState(0.0, R * iq0)
    pip = CurrentPIParameters(L * 2000, R * 2000, L * 2000, R * 2000, MAXV, MAXI, 2000.0)
    obs = models["sun-eso-fig2-negative" if negative else "sun-eso-eq14-positive"]
    pred = models["sun-predict-eq19"]
    rows = []
    clips = 0
    stop = None
    maxima = dict(
        local_current_A=0.0,
        local_speed_rad_s=0.0,
        local_angle_rad=0.0,
        observer_current_A=0.0,
        observer_disturbance_A_per_s=0.0,
        predictor_voltage_V=0.0,
        geometry_error=0.0,
        oracle_comp_scalar_V=0.0,
    )
    for k in range(N):
        theta = POLE * state.mechanical_angle_rad
        we = POLE * state.mechanical_speed_rad_s
        theta1 = theta + we * H
        theta2 = theta + 2 * we * H
        measured = np.array([state.id_a, state.iq_a])
        actdq = np.asarray(park(*active, theta))
        iref_now = iq0 + (DELTA if k >= STEP else 0.0)
        # No advance knowledge of reference events; source Eq20 extrapolates present reference.
        # k+2 is phase-predicted if stationary, but amplitude at current tick remains held.
        target = np.array([0.0, iref_now])
        target_frame = transform(target, theta2) if stationary else target
        volt = active if stationary else actdq
        sens = transform(measured, theta) if stationary else measured
        if branch == "pi_lead":
            ff = decoupling_voltage(motor, state)
            cmd = current_control_step(
                pip,
                pi,
                reference_d_a=0.0,
                reference_q_a=iref_now,
                measured_d_a=state.id_a,
                measured_q_a=state.iq_a,
                period_s=H,
                feedforward_d_v=ff[0],
                feedforward_q_v=ff[1],
            )
            pi = cmd.next_state
            raw = transform([cmd.vd_v, cmd.vq_v], theta1)
            pi_limited = bool(cmd.voltage_limited)
            z1 = f1 = np.zeros(2)
            u_frame = np.asarray([cmd.vd_v, cmd.vq_v])
        else:
            pi_limited = False
            z1 = []
            f1 = []
            u_frame = []
            # Source-bound old-state Eq14 models + independently formed matrix reference.
            M = np.array([[1 - H * B1, H], [-H * B2, 1.0]])
            for j in range(2):
                ret = obs.step(
                    {"measured_i": float(sens[j]), "voltage": float(volt[j])},
                    {"ihat": float(z[j]), "fhat": float(f[j])},
                )["outputs"]
                nz, nf = ret["i_est_next"], ret["f_est_next"]
                expect = M @ np.array([z[j], f[j]]) + np.array(
                    [H * B1 * sens[j] + H * ALPHA * sgn * volt[j], H * B2 * sens[j]]
                )
                maxima["observer_current_A"] = max(
                    maxima["observer_current_A"], abs(nz - expect[0])
                )
                maxima["observer_disturbance_A_per_s"] = max(
                    maxima["observer_disturbance_A_per_s"], abs(nf - expect[1])
                )
                u = pred.step({"i_target": float(target_frame[j]), "i_pred": nz, "f_pred": nf})[
                    "outputs"
                ]["u"]
                maxima["predictor_voltage_V"] = max(
                    maxima["predictor_voltage_V"],
                    abs(u - (target_frame[j] - nz - H * nf) / (H * ALPHA)),
                )
                z1.append(nz)
                f1.append(nf)
                u_frame.append(u)
            z, f = np.asarray(z1), np.asarray(f1)
            u_frame = np.asarray(u_frame)
            raw = u_frame if stationary else transform(u_frame, theta1)
        staged, pending_duty, limited = limit_ab(raw)
        limited = limited or pi_limited
        clips += int(limited)
        # Native active is the previously issued/limited command, held throughout current period.
        previous = state
        state = _advance_hold(motor, state, active, load, H, DT)
        independent = ref_hold(previous.as_array(), active, load)
        diff = abs(state.as_array() - independent)
        for name, v in zip(
            ("local_current_A", "local_speed_rad_s", "local_angle_rad"),
            (max(diff[:2]), diff[2], diff[3]),
            strict=True,
        ):
            maxima[name] = max(maxima[name], float(v))
        wd, wq, defined, geoerr, scalarerr, gain = compensation_oracle(models, theta, measured)
        maxima["geometry_error"] = max(maxima["geometry_error"], geoerr)
        maxima["oracle_comp_scalar_V"] = max(maxima["oracle_comp_scalar_V"], scalarerr)
        rows.append(
            dict(
                k=k,
                theta=theta,
                theta1=theta1,
                theta2=theta2,
                speed=previous.mechanical_speed_rad_s,
                id=measured[0],
                iq=measured[1],
                qref=iref_now,
                active_alpha=active[0],
                active_beta=active[1],
                active_a=duties[0],
                active_b=duties[1],
                active_c=duties[2],
                observer_voltage_1=volt[0],
                observer_voltage_2=volt[1],
                staged_raw_alpha=raw[0],
                staged_raw_beta=raw[1],
                staged_alpha=staged[0],
                staged_beta=staged[1],
                staged_a=pending_duty[0],
                staged_b=pending_duty[1],
                staged_c=pending_duty[2],
                clipped=int(limited),
                z1=z1[0],
                z2=z1[1],
                f1=f1[0],
                f2=f1[1],
                u_frame1=u_frame[0],
                u_frame2=u_frame[1],
                next_id=state.id_a,
                next_iq=state.iq_a,
                next_speed=state.mechanical_speed_rad_s,
                next_theta=POLE * state.mechanical_angle_rad,
                oracle_wd=wd,
                oracle_wq=wq,
                oracle_defined=int(defined),
                oracle_q_numerator_gain=gain,
            )
        )
        active, duties = staged, pending_duty
        if math.hypot(state.id_a, state.iq_a) > MAXI:
            stop = (
                "sampled actual current exceeded declared 15 A safety envelope; retained crossing"
            )
            break
    error = [math.hypot(r["id"], r["iq"] - r["qref"]) for r in rows]
    tail = [e for r, e in zip(rows, error, strict=True) if r["k"] >= N - 20]
    post = [e for r, e in zip(rows, error, strict=True) if r["k"] >= STEP]
    assert (
        maxima["local_current_A"] < 1e-7
        and maxima["observer_current_A"] < 1e-9
        and maxima["observer_disturbance_A_per_s"] < 1e-6
    )
    assert (
        maxima["predictor_voltage_V"] < 1e-8
        and maxima["geometry_error"] < 1e-12
        and maxima["oracle_comp_scalar_V"] < 1e-9
    )
    for a, b in zip(rows[:-1], rows[1:], strict=True):
        assert (a["staged_alpha"], a["staged_beta"]) == (b["active_alpha"], b["active_beta"])
    return rows, dict(
        branch=branch,
        rpm=rpm,
        load_Nm=load,
        periods=len(rows),
        stop=stop,
        clips=clips,
        initial_voltage_V=math.hypot(vd0, vq0),
        initial_ideal_circle_margin_V=MAXV - math.hypot(vd0, vq0),
        peak_active_voltage_V=max(math.hypot(r["active_alpha"], r["active_beta"]) for r in rows),
        peak_current_sample_A=max(math.hypot(r["next_id"], r["next_iq"]) for r in rows),
        poststep_RMS_A=math.sqrt(sum(e * e for e in post) / len(post)) if post else None,
        terminal20_RMS_A=math.sqrt(sum(e * e for e in tail) / len(tail))
        if len(tail) == 20
        else None,
        final_rpm=state.mechanical_speed_rad_s * 60 / math.tau,
        oracle_only_defined=sum(r["oracle_defined"] for r in rows),
        oracle_only_invalid=sum(not r["oracle_defined"] for r in rows),
        oracle_only_peak_q_numerator_gain=max(r["oracle_q_numerator_gain"] for r in rows),
        max_errors=maxima,
    )


def render(models, output):
    results = []
    for rpm, load in ((400, 10), (800, 10), (1000, 20)):
        for branch in ("ab_positive", "dq_positive", "ab_negative", "dq_negative", "pi_lead"):
            rows, summary = experiment(models, rpm, load, branch)
            results.append(summary)
            with (output / f"{rpm}-{branch}.csv").open("w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=rows[0].keys())
                w.writeheader()
                w.writerows(rows)
    result = dict(
        source_sha256=PDF,
        native_head=HEAD,
        source_code_pins=PINS,
        candidate_pins=CANDIDATE_PINS,
        period_s=H,
        integration_substep_s=DT,
        inverter=(
            "OEAL native average SVPWM, fixed DC and circular voltage limit; "
            "no nonlinear deadtime applied"
        ),
        sample_current_guard_A=MAXI,
        current_guard_scope="hypothesized fixture, not source; stop on sample crossing",
        iq_step_A=DELTA,
        step_tick=STEP,
        periods_expected=N,
        source_params=dict(R=R, L=L, psi=PSI, pole_pairs=POLE, J=J, Vdc=DC),
        total_native_periods=sum(r["periods"] for r in results),
        results=results,
        scientific_acceptance="not_evaluated",
        hardware_acceptance="not_evaluated",
        scope=(
            "conditional current loop only, no source LPF/deadtime/PI speed loop or "
            "measured waveform; no full combined controller admission"
        ),
    )
    (output / "summary.json").write_text(
        json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


def run(source_pdf, output, *, verify_only=False):
    verify_inputs(source_pdf)
    if verify_only:
        verify_output(output)
        return
    if output.exists() or output.is_symlink():
        raise ValueError("Sun native output directory must be fresh")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".sun-native-replay-", dir=output.parent) as td:
        temporary = Path(td)
        models = load_models(source_pdf, temporary / "candidate")
        stage = temporary / "output"
        stage.mkdir()
        render(models, stage)
        (stage / "execution-provenance.json").write_text(
            json.dumps(execution_provenance(), indent=2) + "\n", encoding="utf-8"
        )
        verify_output(stage)
        verify_inputs(source_pdf)
        if output.exists() or output.is_symlink():
            raise ValueError("Sun native output directory must remain fresh")
        stage.rename(output)
    verify_output(output)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    args = p.parse_args(argv)
    try:
        run(args.source_pdf, args.output_dir, verify_only=args.verify_only)
    except (OSError, ValueError, AssertionError) as exc:
        p.exit(1, f"Sun native replay blocked: {exc}\n")
    print(
        json.dumps(
            dict(
                reference_native_commit=HEAD,
                source_pdf_sha256=PDF,
                primary_patch_sha256=PRIMARY_PATCH_SHA,
                prior_archive_sha256=PRIOR_ARCHIVE_SHA,
                initial_failure_receipt_sha256=INITIAL_FAILURE_SHA,
                output_sha256=SEALED_OUTPUTS,
                rms_definition="dq vector error at sample start; not q-axis only or next-state",
                scope=(
                    "conditional native current loop only; no VSI composition "
                    "or full author experiment"
                ),
                scientific_acceptance="not_evaluated",
                hardware_acceptance="not_evaluated",
            ),
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
