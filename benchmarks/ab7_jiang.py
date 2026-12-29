"""Jiang Eqs. 2–13. Isolate the inverse resistance term and rotor saliency."""

import cmath
import math
from functools import cache

import numpy as np

from benchmarks import ab4_jiang as old
from benchmarks import jiang_inverse_binding as j
from benchmarks.ab4_verify import require
from oeal.foc import average_svpwm

W = old.OMEGA
R, LD, LQ, PSI = j.R, j.LD, j.LQ, j.PSI
D = np.diag([LD, LQ])
J = np.array([[0.0, -1.0], [1.0, 0.0]])
E = np.eye(2)
PM = np.array([PSI, 0.0])
# Fig. 11(b) blue references rounded and shared by the four branches.
Q = {10_000: 12.0, 2_000: 12.5, 1_000: 13.3}
MODES = ("standard", "printed", "corrected", "flux")
BUS, MONITOR = old.BUS, 17.0


def rotate(a):
    return E * math.cos(a) + J * math.sin(a)


def flow(h):
    """Analytic continuous dq solution for fixed alpha/beta voltage over one slot."""
    A = np.linalg.solve(D, -R * E - W * J @ D)
    g = np.trace(A) / 2
    f = math.sqrt(np.linalg.det(A) - g * g)
    F = math.exp(g * h) * (math.cos(f * h) * E + math.sin(f * h) / f * (A - g * E))
    # A particular solution K u(t) has K(-wJ)-AK=D^-1. Stack rows.
    K = np.linalg.solve(np.kron(E, W * J) - np.kron(A, E), np.linalg.inv(D).ravel()).reshape(2, 2)
    B = K @ rotate(-W * h) - F @ K
    d = np.linalg.solve(A, (F - E) @ np.linalg.solve(D, -W * J @ PM))
    return F, B, d


def affine(h, mode):
    """One-step forward model in the next frame. Its inverse defines the next word."""
    require(mode in MODES, "unknown prediction mode")
    P = rotate(-W * h)
    if mode == "standard":
        V = h * np.linalg.inv(D)
        U = E - V @ (R * E + W * J @ D)
        e = -V @ (W * J @ PM)
    elif mode == "flux":
        V = h * np.linalg.solve(D, P)
        U = V @ (D / h - R * E)
        e = np.linalg.solve(D, (P - E) @ PM)
    else:
        V = h * P @ np.linalg.inv(D)
        U = V @ (D / h - R * E)
        e = V @ (E - P.T) @ PM / h
    H = -np.linalg.solve(V, U)
    if mode == "printed":
        H[1] += np.array([R, -R])
    return U, V, e, H


@cache
def binding(fs):
    require(type(fs) is int and fs in Q, "unreviewed clock")
    source = j.ingest_source(j.SOURCE, citation=j.DOI, source_kind="transcription")
    spec = j.specification(source)
    spec["period_s"] = spec["parameters"]["h"]["value"] = 1 / fs
    spec["id"] = f"ab7-jiang-{fs}"
    return j.compile_model(spec, source)


def flux(i):
    return complex(i.real * LD, i.imag * LQ)


def amps(x):
    return complex(x.real / LD, x.imag / LQ)


def issue(mode, fs, i, loaded, ref):
    require(mode in MODES, "unreviewed inverse")
    model = binding(fs)
    h = 1 / fs
    turn = cmath.exp(1j * W * h)
    emf = PSI * (turn - 1) / h
    inc = h * (loaded - R * i - emf)
    frozen = (i + amps(inc)) / turn
    linked = amps((flux(i) + inc) / turn)
    if mode == "standard":
        pred = i + h * amps(loaded - R * i - 1j * W * (flux(i) + PSI))
        target = ref
        emf = 1j * W * (flux(pred) + PSI)
    elif mode == "flux":
        pred = linked
        target = amps(turn * flux(ref))
    else:
        pred = frozen
        target = turn * ref
    ports = dict(
        id=pred.real, iq=pred.imag, td=target.real, tq=target.imag, ed=emf.real, eq=emf.imag
    )
    out = model.step(ports, model.initial_state)["outputs"]
    raw = complex(out["ud"], out["uq"])
    if mode == "printed":
        raw += 1j * R * (pred.real - pred.imag)
    return pred, raw, frozen - linked


def trial(fs, mode, ref_q=None):
    require(type(fs) is int and fs in Q and mode in MODES, "unreviewed case")
    h = 1 / fs
    case = j.Case(R, LD, W / math.tau, h, 1, 1)
    sub = {10_000: 6, 2_000: 24, 1_000: 48}[fs]
    if ref_q is None:
        ref_q = Q[fs]
    require(abs(ref_q - Q[fs]) <= 0.5, "outside reference bracket")
    target = np.array([0.0, ref_q])
    F, B, d = flow(h)
    U, V, e, H = affine(h, mode)
    mat = np.block([[F, B], [H @ U, H @ V]])
    radius = float(max(abs(np.linalg.eigvals(mat))))
    feed = np.linalg.solve(V, target - e)
    # Warm start at the physical target. Same initial holding word for all branches.
    x = target.copy()
    initial = np.linalg.solve(B, (E - F) @ target - d)
    held = complex(*initial)
    y, u = x.copy(), initial.copy()
    warm = fs // 50
    previous = None
    rows = []
    for k in range(warm + fs):
        angle = W * k * h
        i = complex(*x)
        loaded = held * cmath.exp(-1j * angle)
        pred, raw, diff = issue(mode, fs, i, loaded, complex(*target))
        # The analytic loop evolves independently, including its own voltage cap.
        forecast = U @ y + V @ u + e
        command = H @ forecast + feed
        y = F @ y + B @ u + d
        u = command / max(1.0, math.sqrt(3) * np.linalg.norm(command) / BUS)
        vec = raw * cmath.exp(1j * (angle + W * h))
        stage = complex(*average_svpwm(vec.real, vec.imag, BUS)[:2])
        x = j.advance_electrical(case, j.MOTOR, x, k * h, held.real, held.imag, sub)
        endpoint = complex(*x)
        extra = flux(i) + h * (loaded - R * i) - PSI * (cmath.exp(1j * W * h) - 1)
        cross = math.sin(W * h) * (1 / LQ - 1 / LD) * complex(extra.imag, extra.real)
        require(abs(diff - cross) < 1e-11, "saliency commutator")
        residual = amps(extra / cmath.exp(1j * W * h)) - endpoint
        if mode != "standard":
            reconstructed = residual if mode == "flux" else residual + cross
            require(abs(pred - endpoint - reconstructed) < 1e-11, "synchronized split")
        err = previous - i if previous is not None else 0j
        gap_a = max(abs(endpoint - complex(*y)), abs(pred - complex(*forecast)))
        gap_v = abs(raw - complex(*command))
        require(gap_a < 1e-7 and gap_v < 1e-5, "independent Jiang recurrence")
        rows.append(
            dict(
                k=k,
                time_s=k * h,
                theta_rad=angle,
                loaded_from=k - 1,
                score=int(k >= warm),
                ref_q_a=ref_q,
                d_a=i.real,
                q_a=i.imag,
                held_alpha_v=held.real,
                held_beta_v=held.imag,
                pred_d_a=pred.real,
                pred_q_a=pred.imag,
                valid_err=int(previous is not None),
                err_d_a=err.real,
                err_q_a=err.imag,
                comm_d_a=diff.real,
                comm_q_a=diff.imag,
                flux_residual_d_a=residual.real,
                flux_residual_q_a=residual.imag,
                raw_d_v=raw.real,
                raw_q_v=raw.imag,
                stage_alpha_v=stage.real,
                stage_beta_v=stage.imag,
                clip=int(abs(raw) > BUS / math.sqrt(3)),
                applied_clip=rows[-1]["clip"] if rows else 0,
                endpoint_a=abs(endpoint),
                monitor_a=MONITOR,
                next_d_a=endpoint.real,
                next_q_a=endpoint.imag,
                exact_d_a=float(y[0]),
                exact_q_a=float(y[1]),
                gap_a=float(gap_a),
                gap_v=float(gap_v),
            )
        )
        previous, held = pred, stage
        if abs(endpoint) > MONITOR:
            break
    stats = summary(fs, rows)
    if stats["window"] and mode != "standard":
        info = stats["window"]
        split = "linked" if mode == "flux" else "frozen"
        require(abs(info["forecast_rms_a"] - info[split + "_rms_a"]) < 1e-10, "forecast window")
    return dict(
        fs_hz=fs,
        ref_q_a=ref_q,
        mode=mode,
        cr=math.tau * fs / W,
        radius=radius,
        spec=binding(fs).description["spec_sha256"],
        steps=sub,
        **stats,
    ), rows


def summary(fs, rows):
    """Eq. 13 is a signed mean, using the previous synchronized prediction."""
    warm = fs // 50
    peak = max(math.hypot(r["next_d_a"], r["next_q_a"]) for r in rows)
    clips = sum(r["clip"] for r in rows)
    stats = dict(
        ticks=len(rows),
        warm=warm,
        peak_a=peak,
        clips=clips,
        applied_clips=sum(r["applied_clip"] for r in rows),
        raw_bus_v=math.sqrt(3) * max(math.hypot(r["raw_d_v"], r["raw_q_v"]) for r in rows),
        gap_a=max(r["gap_a"] for r in rows),
        gap_v=max(r["gap_v"] for r in rows),
    )
    require(
        all(
            r["k"] == k
            and r["loaded_from"] == k - 1
            and r["applied_clip"] == (rows[k - 1]["clip"] if k else 0)
            for k, r in enumerate(rows)
        ),
        "load epoch",
    )
    if peak > MONITOR:
        require(
            all(math.hypot(r["next_d_a"], r["next_q_a"]) <= MONITOR for r in rows[:-1]),
            "continued after stop",
        )
        return dict(status="monitor_stop", window=None, **stats)
    require(len(rows) == fs + warm, "no full second")
    block = rows[warm:]
    issued = rows[warm - 1 : -1]
    require(
        all(
            b["err_" + axis + "_a"] == a["pred_" + axis + "_a"] - b[axis + "_a"]
            for a, b in zip(issued, block, strict=True)
            for axis in "dq"
        ),
        "forecast alignment",
    )
    require(all(r["valid_err"] and r["score"] for r in block), "forecast epoch")

    def mean(key):
        return math.fsum(row[key] for row in block) / fs

    def rms(prefix, source, plus=None):
        def value(row, axis):
            key = "_" + axis + "_a"
            return row[prefix + key] + (row[plus + key] if plus else 0)

        return math.sqrt(math.fsum(value(r, axis) ** 2 for r in source for axis in "dq") / fs)

    window = dict(
        signed_d_a=mean("err_d_a"),
        signed_q_a=mean("err_q_a"),
        forecast_rms_a=rms("err", block),
        commutator_rms_a=rms("comm", issued),
        linked_rms_a=rms("flux_residual", issued),
        frozen_rms_a=rms("flux_residual", issued, "comm"),
        current_d_a=mean("d_a"),
        current_q_a=mean("q_a"),
        tracking_rms_a=math.sqrt(
            math.fsum(r["d_a"] ** 2 + (r["q_a"] - r["ref_q_a"]) ** 2 for r in block) / fs
        ),
    )
    window["max_drift_a"] = max(
        math.hypot(r["d_a"] - window["current_d_a"], r["q_a"] - window["current_q_a"])
        for r in block
    )
    return dict(status="complete", window=window, **stats)


def quadratic_range(coeff):
    # Mean square of e0+t*de on 0 <= t <= 1. Also works for a difference.
    a, b, c = coeff
    vals = [c, a + b + c]
    if a and 0 < -b / (2 * a) < 1:
        vals.append(c - b * b / (4 * a))
    return [float(min(vals)), float(max(vals))]


def bracket(fs, mode):
    """Two affine endpoints enclose the entire constant reference interval."""
    h = 1 / fs
    F, B, d = flow(h)
    U, V, e, H = affine(h, mode)
    q = Q[fs]
    x = np.array([[0.0, 0.0], [q - 0.5, q + 0.5]])
    feed = np.linalg.solve(V, x - e[:, None])
    u = np.linalg.solve(B, (E - F) @ x - d[:, None])
    peak, bus = 0.0, float(np.max(np.linalg.norm(u, axis=0)) * math.sqrt(3))
    errors, delta = [], []
    upper, at = 1.0, None
    for k in range(fs + fs // 50):
        pred = U @ x + V @ u + e[:, None]
        x = F @ x + B @ u + d[:, None]
        u = H @ pred + feed
        peak = max(peak, float(np.max(np.linalg.norm(x, axis=0))))
        bus = max(bus, math.sqrt(3) * float(np.max(np.linalg.norm(u, axis=0))))
        require(bus < BUS, "reference bracket clipped")
        if mode == "standard" and np.linalg.norm(x[:, 1]) > MONITOR:
            # Continue analytically past the high endpoint's stop only to
            # bound the lower, still admissible part of the interval.
            v, w = x[:, 0], x[:, 1] - x[:, 0]
            a, b, c = w @ w, w @ v, v @ v - MONITOR**2
            require(c < 0 and a > 0, "missing safe endpoint")
            root = (-b + math.sqrt(b * b - a * c)) / a
            if root < upper:
                upper, at = float(root), k + 1
        if fs // 50 - 1 <= k < fs + fs // 50 - 1:
            errors.append(pred - x)
            if mode in ("printed", "corrected"):
                dv = R * (pred[0] - pred[1])
                other = u.copy()
                other[1] += dv if mode == "corrected" else -dv
                require(
                    math.sqrt(3) * np.max(np.linalg.norm(other, axis=0)) < BUS,
                    "paired word clipped",
                )
                delta.extend(dv.tolist())
    if mode == "standard":
        require(at is not None, "missing current boundary")
        return dict(ceiling_q_a=q - 0.5 + upper, endpoint=at, bus_v=bus)
    require(peak < MONITOR, "uncertainty reaches monitor")
    err = np.array(errors)
    left = err[:, :, 0]
    diff = err[:, :, 1] - left
    coeff = [float(np.sum(item) / fs) for item in (diff**2, 2 * left * diff, left**2)]
    return dict(
        peak_a=peak,
        bus_v=bus,
        mean_square_coeff=coeff,
        rms_a=[math.sqrt(v) for v in quadratic_range(coeff)],
        delta_q_v=[min(delta), max(delta)] if delta else None,
    )


def run():
    cases, raw, bands = {}, {}, {}
    for fs in Q:
        for mode in MODES:
            key = f"f{fs}_{mode}"
            cases[key], raw[key] = trial(fs, mode)
        group = {name: bracket(fs, name) for name in MODES[1:]}
        for label, hi, lo in (("inverse", "corrected", "printed"), ("saliency", "printed", "flux")):
            coeff = np.subtract(group[hi]["mean_square_coeff"], group[lo]["mean_square_coeff"])
            group[label + "_difference_a2"] = quadratic_range(coeff)
        bands[str(fs)] = group
    boundary = bracket(2000, "standard")
    require(12.84 < boundary["ceiling_q_a"] < 12.85, "boundary bracket")
    for q in (12.84, 12.85):
        key = f"f2000_standard_{round(100 * q)}"
        cases[key], raw[key] = trial(2000, "standard", q)
    return dict(
        omega_rad_s=W, bus_v=BUS, monitor_a=MONITOR, cases=cases, bands=bands, standard_2k=boundary
    ), raw
