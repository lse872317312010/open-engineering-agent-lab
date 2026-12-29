"""Hu accepted manuscript, pp. 3–9. Conditional SPMSM reconstruction only."""

import cmath
import math
from collections import deque
from dataclasses import asdict, dataclass, replace

import numpy as np

from benchmarks import reproduce_hu_fscd as hu
from oeal.current_control import (
    CurrentPIParameters,
    CurrentPIState,
    current_control_step,
    radial_limit,
)
from oeal.foc import average_svpwm
from oeal.models import MotorParameters

SOURCE = "https://ira.lib.polyu.edu.hk/bitstream/10397/116302/1/Hu_Digital_Current_Control.pdf"
R, L, BUS, FE = 0.57, 0.00375, 300.0, 125.0
LIMIT = BUS / math.sqrt(3)
INITIAL = 1.6j
# Ts, n, K, alpha_A, t0/Ts, last sample index. Times read off the plots for 12–14.
CLOCKS = {
    12: (100e-6, 2, 0.4, 0.1, 20, 100),
    13: (1e-3, 4, 0.5, 0.1, 25, 42),
    14: (1e-3, 2, 0.3, 0.1, 40, 90),
    15: (200e-6, 4, 0.3, 0.2, 10, 210),
}
# Published numerals only. Table II does not label the units. Columns d, q.
TABLE_II = {
    1.0: [[1.76, 33.67], [6.94, 36.23]],
    1.3: [[1.72, 27.30], [7.21, 28.05]],
    0.7: [[3.72, 45.18], [4.30, 45.95]],
}
FIRST_Q = {1: 2.15, 2: 1.43, 3: 0.82}
# Coarse visual readings from the accepted p. 9 plot. No original signal available.
PEAK_DB = {1: (-15.3, -20.7), 2: (-14.4, -19.8), 3: (-13.3, -18.7), 4: (-11.9, -17.3)}


@dataclass(frozen=True)
class Setup:
    figure: int
    m: int
    mode: str = "dual"
    ratio: float = 1.0
    flux: float = 0.03
    variant: str = "nominal"

    def plant(self):
        ts, n, *_ = CLOCKS[self.figure]
        if not 1 <= self.m <= n or self.mode not in {"dual", "ab", "PI"}:
            raise ValueError("invalid Hu pattern or delay")
        if self.mode == "ab" and self.m == n:
            raise ValueError("constant ab endpoint outside this study")
        return hu.Case(R, L, FE, ts, n, self.m)


def profiles():
    """Freeze the paper conditions before comparing any data. No fit on holdouts."""
    for fig, delays in ((12, (1, 2)), (13, range(1, 5)), (14, (1,)), (15, range(1, 5))):
        for m in delays:
            for ratio in (0.7, 1.0, 1.3) if fig == 14 else (1.0,):
                s = Setup(fig, m, ratio=ratio)
                key = f"f{fig}_m{m}" + (f"_L{int(10 * ratio)}" if fig == 14 else "")
                yield key, s
                yield key + "_PI", replace(s, mode="PI")
                if fig == 14:
                    yield key + "_bw", replace(s, mode="PI", variant="matched")
    ab = Setup(12, 1, "ab")
    yield "f12_ab", ab
    yield "f12_ab_printed_phase", replace(ab, variant="phase_div_n")
    for v in ("alpha_rate", "printed_ar", "eta_zero", "printed_beta"):
        for fig in (12, 14, 15):
            yield f"f{fig}_{v}", Setup(fig, 1, variant=v)
    for flux in (0.08, 0.2):
        yield f"f12_flux{int(flux * 1000)}", Setup(12, 1, flux=flux)
    for alpha in ("alpha_low", "alpha_high"):
        yield "f15_" + alpha, Setup(15, 2, variant=alpha)


def coefficients(case, ab=False, printed_phase=False):
    """Eq. 7. For a stationary hold the elapsed time since projection is j*Th."""
    if not ab:
        if case.n != case.m:
            return hu.paper_parts(case, True)
        g, p1, p2 = case.matrices()
        # No u1 when m=n. Bypass the undefined x in Eq. 16 entirely.
        return g, p1, p2, (0j, 0j, p2.conjugate(), 0j)
    g, h, _ = case.substep()
    step = -1j * case.w * case.h / (case.n if printed_phase else 1)
    parts = [
        g ** (case.n - i - 1) * h * cmath.exp(step * ((i - case.m) % case.n)) for i in range(case.n)
    ]
    p1, p2 = sum(parts[case.m :]), sum(parts[: case.m])
    a, b = p1.conjugate(), p2.conjugate()
    return g**case.n, p1, p2, (a, b, a, b)


def design(s):
    plant = s.plant()
    case = replace(plant, inductance=L * s.ratio)
    _, n, K, alpha, *_ = CLOCKS[s.figure]
    ab = s.mode == "ab"
    G, p1, p2, parts = coefficients(case, ab, s.variant == "phase_div_n")
    beta = hu.paper_normalizer(p1, p2)
    if s.variant == "printed_beta":
        # Eq. 14 read with ordinary trace, not the OEAL adjugate DC identity.
        beta = abs(p1) ** 2 + abs(p2) ** 2 + 4 * (p1 * p2).real
        if beta <= 0:
            raise ValueError("nonpositive printed beta")
    eta = -s.m if ab else -(n + 2 * s.m - 1) / 2
    if s.variant == "eta_zero":
        eta = 0.0
    alpha = {"alpha_low": 0.1, "alpha_high": 0.3}.get(s.variant, alpha)
    rate = alpha if s.variant == "alpha_rate" else alpha / case.ts
    ra = rate * case.inductance * cmath.exp(1j * eta * case.w * case.h)
    feedback = ra if s.variant == "printed_ar" else ra / case.inductance
    return G, p1, p2, parts, K * case.inductance / beta, ra, feedback, eta, rate, beta


def equilibrium(s):
    case = s.plant()
    G, p1, p2, _ = coefficients(case, s.mode == "ab")
    g, _, emf = case.substep()
    offset = 1j * case.w * s.flux * emf * sum(g**j for j in range(case.n))
    v = (L * (1 - G) * INITIAL + offset) / (p1 + p2)
    if abs(v) >= LIMIT:
        raise ValueError("initial equilibrium outside voltage limit")
    return v


def reference(figure, k):
    if figure == 12:
        return complex(-4.0 if 40 <= k < 80 else 0.0, 6.6 if 20 <= k < 60 else 1.6)
    if figure in (13, 14) and k >= CLOCKS[figure][4]:
        return 6.6j
    return INITIAL


def eq28(samples, t0, ts):
    window = samples[t0 + 1 : t0 + 21]
    if len(window) != 20 or [int(r["k"]) for r in window] != list(range(t0 + 1, t0 + 21)):
        raise ValueError("Eq. 28 requires 20 consecutive post-step samples")
    result = {}
    for axis in "dq":
        total = math.fsum(abs(float(r["i" + axis]) - float(r["ref_" + axis])) for r in window)
        result["iae_" + axis + "_as"] = ts * total
        result["iae_" + axis + "_ams"] = 1000 * ts * total
    return result


def xy(name, value):
    if value is None:
        return {name + "_d": "", name + "_q": ""}
    return {name + "_d": value.real, name + "_q": value.imag}


def stage(s, k, commands):
    """Issue epoch and application angle are independent attributes."""
    c = s.plant()
    for j in range(c.n):
        which = 1 if j < c.n - c.m else 2
        dq = commands[which - 1]
        projection = k * c.n + c.m + (0 if s.mode == "ab" else j)
        stationary = dq * cmath.exp(1j * c.w * c.h * projection)
        yield k, j, which, projection, stationary


def command_reference(s, samples):
    """Matched Eq. 19 reduction. No controller state, issued word or slot drives this path."""
    if (
        s.mode == "PI"
        or s.figure == 15
        or s.ratio != 1.0
        or any(int(r["clip"]) for r in samples)
        or s.variant not in {"nominal", "alpha_rate", "eta_zero"}
    ):
        return None
    c = s.plant()
    _, n, K, _, _, last = CLOCKS[s.figure]
    if s.mode == "ab":
        # Only relative slot weights matter. H1 cancels in these scalar ratios.
        z = math.exp(-R * c.h / L)
        p = sum(z ** (n - 1 - j) for j in range(c.m, n))
        q = cmath.exp(-1j * c.w * c.ts) * sum(z ** (n - 1 - j) for j in range(c.m))
        a, b = abs(p / (p + q)) ** 2, abs(q / (p + q)) ** 2
    else:
        _, p, q = c.matrices()
        a = 0.0 if c.m == n else n / (n - c.m) * abs(p / (p + q)) ** 2
        b = 0.0
    current, old, older = INITIAL, 0j, 0j
    maximum = 0.0
    for k, r in zip(range(last + 1), samples, strict=True):
        maximum = max(maximum, abs(complex(float(r["id"]), float(r["iq"])) - current))
        e = reference(s.figure, k) - current
        current += K * (a * e + (1 - a - b) * old + b * older)
        older, old = old, e
    return maximum


def simulate(s, subdivisions=16):
    c = s.plant()
    _, n, K, _, t0, last = CLOCKS[s.figure]
    G, p1, p2, (a, b, y, d), gain, ra, feedback, eta, rate, beta = design(s)
    motor = MotorParameters(R, L, L, s.flux, 5, 0.002)
    g, h, emf = c.substep()
    ff = equilibrium(s)
    queue = deque(list(stage(s, -1, (ff, ff)))[-c.m :])
    z = old = INITIAL
    x = np.array([z.real, z.imag])
    u2 = ff
    e1 = e2 = dv_old = memory = residual = 0j
    disagreement = exact_gap = split = peak = 0.0
    tune = bandwidth()["tune_per_s"] if s.variant == "matched" else K / c.ts
    kp, ki = tune * L * s.ratio, tune * R
    pi = CurrentPIParameters(kp, ki, kp, ki, LIMIT, 20.0, tune)
    state = CurrentPIState()
    clips = 0
    samples, slots = [], []
    for k in range(last + 1):
        i = complex(*x)
        ref = reference(s.figure, k)
        jump = 20j if s.figure == 15 and k >= t0 else 0j
        if s.mode == "PI":
            f = ff + 1j * c.w * L * s.ratio * (i - INITIAL)
            result = current_control_step(
                pi,
                state,
                reference_d_a=ref.real,
                reference_q_a=ref.imag,
                measured_d_a=i.real,
                measured_q_a=i.imag,
                period_s=c.ts,
                feedforward_d_v=f.real,
                feedforward_q_v=f.imag,
            )
            state = result.next_state
            u2 = complex(result.vd_v, result.vq_v)
            u1 = u2 if c.m < n else None
            raw1 = raw2 = None
            clipped = result.voltage_limited
        else:
            error = ref - i
            # Eq. 22a, 24 and 25. The previous *clipped* u2 excludes the injected load.
            dv = gain * (error + (p1 * feedback - G) * e1 + p2 * feedback * e2)
            raw2 = u2 + y * dv + d * dv_old - ra * (i - old)
            raw1 = None if c.m == n else raw2 - (y - a) * dv
            # Independently accumulate Eq. 18 and the saturation residual.
            next_v = memory + gain * (error - G * e1) + gain * feedback * (p1 * e1 + p2 * e2)
            bias = ff + residual - ra * (i - INITIAL)
            disagreement = max(disagreement, abs(raw2 - (bias + y * next_v + d * memory)))
            u1 = None
            if raw1 is not None:
                disagreement = max(disagreement, abs(raw1 - (bias + a * next_v + b * memory)))
                u1 = complex(*radial_limit(raw1.real, raw1.imag, LIMIT))
            u2 = complex(*radial_limit(raw2.real, raw2.imag, LIMIT))
            clipped = raw1 != u1 or raw2 != u2
            residual += u2 - raw2
            old, dv_old, memory, e1, e2 = i, dv, next_v, error, e1
        clips += int(clipped)
        if u1 is not None:
            split = max(split, abs(u1 - u2))
        issued = (None if u1 is None else u1 + jump, u2 + jump)
        peak = max(peak, *(abs(v) for v in issued if v is not None))
        if peak > LIMIT + 1e-9:
            raise ValueError("disturbance voltage exceeds modulation limit")
        samples.append(
            dict(k=k, time_s=k * c.ts, id=i.real, iq=i.imag, clip=int(clipped), load_q_v=jump.imag)
            | xy("ref", ref)
            | xy("raw1", raw1)
            | xy("raw2", raw2)
            | xy("stored2", u2)
            | xy("u1", issued[0])
            | xy("u2", issued[1])
            | xy("exact", z)
        )
        queue.extend(stage(s, k, issued))
        for j in range(n):
            issue, serial, which, projection, word = queue.popleft()
            epoch = k * n + j
            at = epoch * c.h
            alpha, beta_v, _ = average_svpwm(word.real, word.imag, BUS)
            x = hu.advance_electrical(c, motor, x, at, alpha, beta_v, subdivisions)
            # Analytic independent reference receives the same physical stationary voltage.
            dq = complex(alpha, beta_v) * cmath.exp(-1j * c.w * at)
            z = g * z + (h * dq - emf * 1j * c.w * s.flux) / L
            gap = abs(complex(*x) - z)
            exact_gap = max(exact_gap, gap)
            slots.append(
                dict(
                    epoch=epoch,
                    time_s=at,
                    issued_k=issue,
                    serial=serial,
                    word=which,
                    projection_half=projection,
                    alpha_v=alpha,
                    beta_v=beta_v,
                    next_d_a=x[0],
                    next_q_a=x[1],
                    gap_a=gap,
                )
            )
    first = next(r for r in slots if r["issued_k"] == t0)
    response_tick = next(
        k - t0 for k in range(t0, last + 1) if abs(samples[k]["iq"] - INITIAL.imag) > 1e-5
    )
    report = dict(
        **asdict(s),
        L_actual_h=L,
        L_estimated_h=s.ratio * L,
        ts_s=c.ts,
        th_s=c.h,
        n=n,
        K=K,
        step_tick=t0,
        subdivisions=subdivisions,
        peak_v=peak,
        clips=clips,
        first_delta_q_a=samples[t0 + 1]["iq"] - samples[t0]["iq"],
        first_load_offset=first["epoch"] - n * t0,
        response_tick=response_tick,
        max_native_exact_a=exact_gap,
        command_reference_gap_a=command_reference(s, samples),
        split_v=split,
        eq18_vs_24_v=disagreement,
        max_abs_d_a=max(abs(r["id"]) for r in samples),
    )
    if s.mode == "PI":
        radius = pi_radius(s, tune)
        report.update(
            tune_per_s=tune,
            role="conditional PI only, not [25]",
            radius=radius,
            linear_stable=radius < 1,
        )
    else:
        report.update(eta=eta, alpha_per_s=rate, beta_s2=beta, ra_ohm=abs(ra))
    if s.figure == 13 and s.mode == "dual":
        predicted = 0.0 if n == s.m else 5.0 * K * n / (n - s.m) * abs(p1) ** 2 / beta
        report["algebraic_first_q_a"] = predicted
        if s.m < n:
            report.update(
                label_a=FIRST_Q[s.m], delta_from_label_a=report["first_delta_q_a"] - FIRST_Q[s.m]
            )
    if s.figure == 14:
        report.update(eq28(samples, t0, c.ts))
        if s.mode == "dual":
            table, other = TABLE_II[s.ratio]
            report.update(
                table_ii=table,
                table_ii_ref25=other,
                table_q_relative=table[1] / TABLE_II[1.0][0][1],
                residual_if_ams=[
                    report["iae_" + ax + "_ams"] - val for ax, val in zip("dq", table, strict=True)
                ],
            )
    if s.figure == 15:
        error = [abs(complex(r["id"], r["iq"]) - INITIAL) for r in samples[t0:]]
        outside = [k for k, x in enumerate(error) if x > 0.02 * max(error)]
        report.update(
            peak_dq_a=max(error),
            peak_q_a=max(abs(r["iq"] - 1.6) for r in samples),
            settle_2pct_s=(max(outside) + 1) * c.ts if outside[-1] + 1 < len(error) else None,
        )
    return report, samples, slots


def pi_radius(s, tune):
    """Linear delay dynamics in [i, previous command, old integral]."""
    c = s.plant()
    G, p, q = c.matrices()
    b = 1j * c.w * L * s.ratio - tune * (L * s.ratio + R * c.ts)
    matrix = [[G + p * b / L, q / L, p / L], [b, 0, 1], [-tune * R * c.ts, 0, 1]]
    return float(max(abs(np.linalg.eigvals(matrix))))


def numerator(c, z, K):
    # Matched closed-loop reduction from Eq. 6 and 18, excluding inactive u1.
    _, p, q = c.matrices()
    lead = 0.0 if c.n == c.m else c.n / (c.n - c.m) * abs(p / (p + q)) ** 2
    return K * (lead + (1 - lead) / z)


def bandwidth():
    """Frozen before the mismatch sweep, distinct from Huh and Lorenz [25]."""
    c = Setup(14, 1).plant()
    grid = hu.frequency_grid(c.ts)
    z = np.exp(1j * math.tau * c.ts * grid)
    num = numerator(c, z, CLOCKS[14][2])
    target, phase = hu.crossing(grid, num / (z - 1 + num), 2**-0.5)
    tune = hu.match_pi(c, target)
    pi, angle = hu.crossing(grid, hu.closed_pi(c, grid, tune)[:, 1, 1], 2**-0.5)
    return dict(tune_per_s=tune, hu_hz=target, pi_hz=pi, hu_phase_deg=phase, pi_phase_deg=angle)


def disturbance(s, samples):
    """Fig. 15 signed-frequency trace vs DFT of the native q-step increments.

    For this linear isotropic machine, a complex dq voltage-to-current impulse
    response is obtained from the q-step difference divided by 20j.
    """
    if s.figure != 15 or s.mode != "dual" or s.variant != "nominal":
        raise ValueError("matched nominal disturbance branch required")
    if any(int(r["clip"]) for r in samples):
        raise ValueError("nonlinear disturbance record")
    c = s.plant()
    G, p1, p2 = c.matrices()
    ts, _, K, alpha, t0, _ = CLOCKS[15]
    ra = L * alpha / ts * cmath.exp(-0.5j * (c.n + 2 * c.m - 1) * c.w * c.h)
    response = np.array([complex(float(r["id"]), float(r["iq"])) for r in samples[t0:]])
    impulse = np.diff(response) / 20j
    # Δi[1] is at one Ts, not at zero.
    grid = np.arange(-1500, 1501, 10)
    z = np.exp(1j * math.tau * ts * grid)
    measured = np.polynomial.polynomial.polyval(1 / z, np.r_[0j, impulse])
    num = numerator(c, z, K)
    ports = p1 + p2 / z
    theory = ports / (L * (z - G) + ra * ports) * (z - 1) / (z - 1 + num)
    rows = [
        dict(
            hz=int(f),
            native_a_v=abs(a),
            analytic_a_v=abs(b),
            complex_error_a_v=abs(a - b),
            db_a_v=20 * math.log10(abs(a)) if f else "",
        )
        for f, a, b in zip(grid, measured, theory, strict=True)
    ]
    peaks = {}
    for key, sign in (("negative", -1), ("positive", 1)):
        top = max((r for r in rows if r["hz"] * sign > 0), key=lambda r: r["native_a_v"])
        visual = PEAK_DB[s.m][int(sign > 0)]
        peaks[key] = dict(
            hz=top["hz"],
            db_a_v=top["db_a_v"],
            visual_db=visual,
            delta_visual_db=top["db_a_v"] - visual,
        )
    return rows, dict(max_complex_error_a_v=float(max(abs(measured - theory))), **peaks)


def run():
    traces, metrics = {}, {}
    for key, s in profiles():
        m, samples, slots = simulate(s, 32 if s.figure == 14 else 16)
        metrics[key] = m
        traces[key] = samples
        traces[key + "_slots"] = slots
        if s.figure == 15 and s.mode == "dual" and s.variant == "nominal":
            traces[key + "_frequency"], m["spectrum"] = disturbance(s, samples)
    for key, m in metrics.items():
        if key.startswith("f14_m1_L") and m["mode"] == "dual":
            m["observed_q_relative"] = m["iae_q_as"] / metrics["f14_m1_L10"]["iae_q_as"]
    return dict(
        doi=hu.DOI,
        source=SOURCE,
        source_pages="3–9, 11",
        metrics=metrics,
        traces=traces,
        method="固定速 SPMSM。原生 RK4 与闭式保持并行。双指令、恒 αβ、同条件 PI 分开。",
        parameters=dict(
            bus_v=BUS,
            R_ohm=R,
            L_h=L,
            pole_pairs=5,
            rpm=1500,
            fe_hz=FE,
            bandwidth=bandwidth(),
            ref25_doi="10.1109/07IAS.2007.312",
            table_ii_unit="unlabeled",
            holdout="F13 labels, F14 mismatch, F15 peaks",
        ),
        pending="磁链、双更新 η、α 的时间尺度和单位、表 II 单位、[25] 原法和同带宽调参未核。"
        "图 15 正文阶跃与图示频响分别核对。无作者原始轨迹。",
    )
