"""Cyclic leg and mean-voltage checks on a hypothetical integer Wang comparator."""

import argparse
import math
from dataclasses import asdict
from pathlib import Path

import numpy as np

from benchmarks import cd3_wang as m
from benchmarks.paper_replay_evidence import archive_stream, publish, replay, reviewed
from oeal.algorithm_model import compile_model

P, v = m.P, m.v
N, TICK_NS, MIN_NS = 625, 160, 1000
MIN = (MIN_NS + TICK_NS - 1) // TICK_NS
RPM, PHASE = 9200.0, -1.96
X, Y = (619, 311), (623, 311)
WORDS = {
    "control": [(500, 180)] * 2,
    "threshold": [(309, 7)] * 2,
    "narrow": [(308, 6.4)] * 2,
    "low_gap": [(621.7, 310)] * 2,
    "radius": [(578.6, 85.4)] * 2,
    "first": [X, Y],
    "second": [Y, X],
    "joined": [X, Y, Y, X],
}


def inside(on):
    """Three per-half leg on-counts. Exact comparison with Vdc/sqrt(3)."""
    if len(on) != 3 or any(type(k) is not int or not 0 <= k <= N for k in on):
        raise ValueError("invalid on counts")
    low, mid, high = sorted(on)
    a, b = high - low, mid - low
    return 4 * (a * a + b * b - a * b) <= 3 * N * N


def audit(halves):
    """Periodic carriers. Boundary transitions belong to the new carrier."""
    if not halves or len(halves) % 2 or any(not half for half in halves):
        raise ValueError("whole carriers only")
    edges = [[0] * 3 for _ in range(len(halves) // 2)]
    stamps = [[], [], []]
    counts = []
    prev = halves[-1][-1][1]
    for k, half in enumerate(halves):
        t, on = 0, [0] * 3
        for dt, bits in half:
            if type(dt) is not int or dt <= 0 or len(bits) != 3 or not set(bits) <= {0, 1}:
                raise ValueError("invalid integer dwell or gate")
            for j, bit in enumerate(bits):
                on[j] += dt * bit
                if bit != prev[j]:
                    stamps[j].append((k * N + t, bit))
                    edges[k // 2][j] += 1
            t += dt
            prev = bits
        if t != N:
            raise ValueError("incomplete half")
        counts.append(on)
    width = [[[], [], []], [[], [], []]]
    for j, leg in enumerate(stamps):
        for i, (start, bit) in enumerate(leg):
            width[bit][j].append((leg[(i + 1) % len(leg)][0] - start) % (len(halves) * N))
    ok = all(e == [2, 2, 2] for e in edges) and all(min(w) >= MIN for side in width for w in side)
    return dict(
        on_ticks=counts,
        edges=edges,
        high_ticks=width[1],
        low_ticks=width[0],
        timing_ok=ok,
        voltage_ok=all(map(inside, counts)),
    )


def run(root):
    root.mkdir(parents=True, exist_ok=False)
    src = reviewed(v.TEXT, P.DOI, v.SHA)
    spec = v.spec(src)
    eqs = spec["equations"][4:]
    spec.update(
        id="wang-vfs-counts",
        parameters={},
        inputs=dict(H="1", M="1", L="1"),
        equations=eqs,
        outputs={e["name"]: e["name"] for e in eqs},
        assumptions=["Interior sorted inputs. Complement branch before timer rounding."],
    )
    model = compile_model(spec, src)
    seq, ref, cases, streams = [], [], {}, {}
    for key, words in WORDS.items():
        halves, rows, means = [], [], []
        current, last = 1 + 2j, None
        peak, err = 0.0, 0.0
        for k, (a, b) in enumerate(words):
            low = (1 - a / N) / 2
            duty = [low + a / N, low + b / N, low]
            if k % 2:
                duty[1:] = duty[:0:-1]
            seq.append(m.inputs(duty))
            out = model.step(seq[-1], model.initial_state)["outputs"]
            names = ("h", "lo", "hi")
            ideal = np.array([a, (a - b) / 2, (a + b) / 2])
            ref.append([*ideal, *[out[n] * N for n in names]])
            ticks = [math.floor(out[n] * N + 0.5) for n in names]
            adjusted = {n: c / N for n, c in zip(names, ticks, strict=True)}
            segments = v.gates(duty, adjusted, "complement", bool(k % 2))
            halves.append([(round(dt / v.T * N), bits) for dt, bits in segments])
            angle = PHASE + k * v.T * RPM * math.tau * P.P / 60
            current, trace, _, delta, _, amp, last = v.switched(current, segments, RPM, angle, last)
            peak, err = max(peak, amp), max(err, delta)
            rows.extend([[r[0] + k * v.T, *r[1:]] for r in trace])
            target, actual = P.voltage(duty), P.average(segments)
            means.append(
                [
                    k * v.T,
                    *m.vec(target),
                    *m.vec(actual),
                    abs(target),
                    abs(actual),
                    abs(target - actual),
                    int(abs(actual) > P.BUS / math.sqrt(3)),
                ]
            )
        record = audit(halves)
        gap = max(
            abs(P.voltage(np.array(d) / N) - complex(*r[3:5]))
            for d, r in zip(record["on_ticks"], means, strict=True)
        )
        cases[key] = dict(
            **record,
            peak_a=peak,
            rk4_error_a=err,
            count_error_v=gap,
            max_target_v=max(r[5] for r in means),
            max_mean_v=max(r[6] for r in means),
            max_vector_error_v=max(r[7] for r in means),
        )
        streams[key] = archive_stream(
            root,
            key,
            v.SEGMENTS,
            rows,
            "Start, dwell, gates, entering changes, rail vector, native and exact end current. "
            "Independent initial state per word train. No edge at unobserved start.",
        )
        streams[key + "_mean"] = archive_stream(
            root,
            key + "_mean",
            "time_s target_alpha_v target_beta_v mean_alpha_v mean_beta_v "
            "target_v mean_v diff_v voltage_limited",
            means,
            "100 us half mean in stationary axes. Flag records radius violation, no clipping.",
        )
    path = root / "comparator"
    rec, cols, rows = replay(path, v.TEXT, src, spec, seq)
    np.savetxt(
        path / "independent.csv",
        ref,
        delimiter=",",
        comments="",
        header="h_ticks,lo_ticks,hi_ticks,model_h_ticks,model_lo_ticks,model_hi_ticks",
    )
    trace = np.array(rows)[:, [cols.index("output." + n) for n in names]] * N
    checks = dict(
        comparator=bool(np.max(abs(np.array(ref)[:, :3] - trace)) < 1e-10),
        tick=abs(TICK_NS * 1e-9 * N - v.T) < 1e-16,
        physical=all(
            c["rk4_error_a"] < 1e-8 and c["count_error_v"] < 1e-10 and c["peak_a"] < m.B.stop_a
            for c in cases.values()
        ),
        narrow_only={k for k, c in cases.items() if not c["timing_ok"]}
        == {"narrow", "low_gap", "joined"},
        cap_only={k for k, c in cases.items() if not c["voltage_ok"]} == {"radius"},
        targets=all(c["max_target_v"] < P.BUS / math.sqrt(3) for c in cases.values()),
    )
    return publish(
        root,
        __file__,
        P.DOI,
        {"comparator": dict(receipt=rec)},
        streams,
        dict(
            base="49dafac73faeb7696aafa45c1ff489c4a3182b41",
            layers=[
                "complement thresholds and hypothetical timer",
                "limited native electrical simulation only",
                "paper metrics unverified",
                "hardware unverified",
            ],
            source="WEVJ 14 (2023) 64 Sec3.2 Eqs22–23, Fig7. Complement candidate.",
            motor=asdict(P.MOTOR),
            rpm=RPM,
            angle0_rad=PHASE,
            initial_ab_a=[1, 2],
            bus_v=P.BUS,
            cap_v=P.BUS / math.sqrt(3),
            monitor_a=m.B.stop_a,
            half_s=v.T,
            tick_ns=TICK_NS,
            min_ns=MIN_NS,
            min_ticks=MIN,
            words_ticks=WORDS,
            cases=cases,
        ),
        [
            "Assumed timer, pulse and voltage limits. No hardware or author timing.",
            "Independent cyclic words. Not a controller replacement or harmonics result.",
        ],
        checks,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("output", type=Path)
    raise SystemExit(run(p.parse_args().output))
