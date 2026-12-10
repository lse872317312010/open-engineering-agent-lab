"""Causal, multi-epoch encoder estimator replay. All numerics are simulated."""

import argparse
import csv
import hashlib
import json
import math
import platform
import random
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

TICK_US = 0.005
HALF_TICKS = 1000
READY = 240
VOLTAGE_TARGET = 1500
SAMPLE_TICKS = 6000
FRAME_TICKS = 4800
MAX_AGE = 24000
SETTLE = 80000
END = 1000000
SIGMA = 0.03
R = SIGMA**2
POLE_PAIRS = 10
DENSITIES = (1e-13, 1e-12, 1e-11, 1e-10, 1e-9, 1e-8, 1e-7, 1e-6)
METHODS = ("line", "quadratic", "cv")
EPOCHS = ("park", "voltage")


def wrapped(deg: float) -> float:
    return (deg + 180.0) % 360.0 - 180.0


def line(last: float, prev: float, dt: float, tau: float) -> float:
    return last + (last - prev) * (tau / dt)


def quadratic(
    last: float, prev: float, older: float, h: float, g: float, tau: float,
) -> float:
    slope = (last - prev) / h
    curvature = (slope - (prev - older) / g) / (h + g)
    return last + (slope + curvature * (tau + h)) * tau


def true_d(error_deg: float) -> float:
    return -10.0 * math.sin(math.radians(error_deg))


@dataclass(frozen=True)
class Fixture:
    name: str
    seed: int
    rpm: int
    # (start time in us, change in acceleration in mechanical rpm/s)
    knots: tuple[tuple[int, int], ...] = ()
    ripple_deg: float = 0.0
    transport: bool = False

    def theta(self, tick: int) -> float:
        t = tick * TICK_US
        motion = self.rpm * t * 1e-6 + 0.5e-12 * sum(
            delta * max(0.0, t - epoch)**2 for epoch, delta in self.knots
        )
        return 350.0 + motion * (360.0 * POLE_PAIRS / 60.0)


TRAIN = (
    Fixture("train_steady", 11, 5000),
    Fixture("train_forward", 13, 5500, ((900, 250000), (2800, -500000))),
    Fixture("train_reverse", 17, -5600, ((750, -200000), (2600, 400000))),
)
HOLDOUT = (
    Fixture("forward", 21, 7000),
    Fixture("reverse", 22, -7000),
    Fixture("accel_sign", 23, 5200, ((950, 300000), (2500, -600000))),
    Fixture("accel_fast", 24, 1800, ((1500, 2100000), (2200, -4200000), (2900, 2100000))),
    Fixture("ripple_144", 25, 7000, ripple_deg=0.05),
    Fixture("transport", 26, -6500, transport=True),
)


@dataclass(frozen=True)
class Frame:
    seq: int
    aperture: int
    arrived: int
    measured_deg: float
    crc_ok: bool = True


def generate(case: Fixture) -> list[Frame]:
    rng = random.Random(case.seed)
    frames = []
    for seq, base in enumerate(range(0, END, SAMPLE_TICKS)):
        nd = rng.gauss(0.0, SIGMA)
        if case.transport and (seq == 42 or 80 <= seq <= 84):
            continue
        offset = (seq % 5 - 2) * 150 if case.transport and seq > 0 else 0
        capture = base + offset
        angle = case.theta(capture)
        ripple = case.ripple_deg * math.sin(math.radians(144 * angle / POLE_PAIRS))
        delay = {18: 8200, 55: 14400}.get(seq, FRAME_TICKS) if case.transport else FRAME_TICKS
        f = Frame(seq, capture, capture + delay, (angle + nd + ripple) % 360.0,
                  not (case.transport and seq == 104))
        frames.append(f)
        if case.transport and seq == 28:
            frames.append(Frame(seq, capture, f.arrived + 4000, f.measured_deg))
    return sorted(frames, key=lambda f: (f.arrived, f.seq))


@dataclass
class CV:
    deg: float
    velocity: float
    p00: float
    p01: float
    p11: float

    @classmethod
    def start(cls, latest: float, previous: float, dt: float):
        return cls(latest, (latest - previous) / dt, R, R / dt, 2.0 * R / dt**2)

    def update(self, z: float, h: float, density: float) -> None:
        # F = [[1,h],[0,1]], Q = density * [[h^3/3,h^2/2],[h^2/2,h]].
        a = self.p00 + 2 * h * self.p01 + h**2 * self.p11 + density * h**3 / 3
        b = self.p01 + h * self.p11 + density * h**2 / 2
        c = self.p11 + density * h
        k0, k1 = a / (a + R), b / (a + R)
        self.deg += h * self.velocity
        residual = z - self.deg
        self.deg += k0 * residual
        self.velocity += k1 * residual
        # Joseph covariance update (H = [1, 0]).
        m = 1 - k0
        self.p00 = m**2 * a + k0**2 * R
        self.p01 = m * (b - k1 * a) + k0 * k1 * R
        self.p11 = c - 2 * k1 * b + k1**2 * (a + R)


@dataclass
class Observer:
    density: float
    recent: list[tuple[Frame, float]] = field(default_factory=list)
    cv: CV | None = None

    def accept(self, f: Frame) -> str:
        if not f.crc_ok:
            return "crc"
        if (f.seq < 0 or f.aperture < 0 or f.arrived < f.aperture
                or not 0 <= f.measured_deg < 360):
            return "invalid"
        reset = False
        z = f.measured_deg
        if self.recent:
            old, old_z = self.recent[-1]
            if f.seq == old.seq and f.aperture == old.aperture:
                return "duplicate"
            if f.seq <= old.seq or f.aperture <= old.aperture:
                return "ordered_reject"
            gap = f.aperture - old.aperture
            if gap > MAX_AGE:
                self.recent.clear()
                self.cv = None
                reset = True
            else:
                z = old_z + wrapped(f.measured_deg - old.measured_deg)
                h = gap * TICK_US
                if self.cv is None:
                    self.cv = CV.start(z, old_z, h)
                else:
                    self.cv.update(z, h, self.density)
        self.recent.append((f, z))
        self.recent = self.recent[-3:]
        return "reset" if reset else "accepted"

    def predict(self, target: int) -> tuple[str, tuple[float, ...]]:
        if not self.recent:
            return "bootstrap", ()
        f0, z0 = self.recent[-1]
        age = target - f0.aperture
        if age > MAX_AGE or age < 0:
            return "stale", ()
        if self.cv is None or len(self.recent) < 3:
            return "bootstrap", ()
        (f2, z2), (f1, z1), _ = self.recent
        h, g, tau = ((f0.aperture - f1.aperture) * TICK_US,
                     (f1.aperture - f2.aperture) * TICK_US, age * TICK_US)
        return "ok", (
            line(z0, z1, h, tau),
            quadratic(z0, z1, z2, h, g, tau),
            self.cv.deg + self.cv.velocity * tau,
        )


def replay(case: Fixture, density: float, frames: list[Frame] | None = None):
    """Consume frames in arrival order; retain unread inputs without applying them."""
    source = generate(case) if frames is None else frames
    if any(a.arrived > b.arrived for a, b in zip(source[:-1], source[1:], strict=True)):
        raise ValueError("frames must be in arrival order")
    ob = Observer(density)
    idx = 0
    ledger = []
    decisions = []
    for adc in range(0, END, HALF_TICKS):
        defer = case.transport and adc // HALF_TICKS % 131 == 0
        requests = (
            ("park", adc, adc),
            ("voltage", adc + READY, adc + VOLTAGE_TARGET + (HALF_TICKS if defer else 0)),
        )
        for epoch, deadline, target in requests:
            while idx < len(source) and source[idx].arrived <= deadline:
                f = source[idx]
                ledger.append(asdict(f) | {"disposition": ob.accept(f)})
                idx += 1
            status, angles = ob.predict(target)
            f = ob.recent[-1][0] if ob.recent else None
            truth = case.theta(target)
            record = {
                "adc_tick": adc, "epoch": epoch, "deadline_tick": deadline, "target_tick": target,
                "source_seq": f.seq if f else None, "aperture_tick": f.aperture if f else None,
                "frame_arrived": f.arrived if f else None, "status": status,
                "target_age_us": (target - f.aperture) * TICK_US if f else None,
                "true_deg_el": truth % 360.0, "deferred": epoch == "voltage" and defer,
            }
            for j, key in enumerate(METHODS):
                residual = wrapped(angles[j] - truth) if angles else None
                record[f"{key}_residual_deg"] = residual
                record[f"{key}_true_d_a"] = true_d(residual) if residual is not None else None
            decisions.append(record)
    ledger.extend(asdict(f) | {"disposition": "not_seen"} for f in source[idx:])
    return decisions, ledger


def choose_density():
    scores = {}
    for q in DENSITIES:
        residuals = [row["cv_residual_deg"] for case in TRAIN for row in replay(case, q)[0]
                     if row["status"] == "ok" and row["adc_tick"] >= SETTLE]
        scores[q] = math.fsum(r**2 for r in residuals) / len(residuals)
    return min(scores, key=lambda q: (scores[q], q)), scores


def p95(values: list[float]) -> float:
    return sorted(values)[math.ceil(0.95 * len(values)) - 1]


def metrics(rows: list[dict]) -> dict:
    result = {}
    for epoch in EPOCHS:
        scored = [r for r in rows if r["epoch"] == epoch and r["adc_tick"] >= SETTLE]
        valid = [r for r in scored if r["status"] == "ok"]
        entry = {"availability": dict(Counter(r["status"] for r in scored))}
        for method in METHODS:
            err = [abs(r[f"{method}_residual_deg"]) for r in valid]
            d = [abs(r[f"{method}_true_d_a"]) for r in valid]
            entry[method] = {
                "p95_deg": p95(err), "max_deg": max(err),
                "rms_deg": math.sqrt(math.fsum(v**2 for v in err) / len(err)),
                "p95_true_d_a": p95(d), "max_true_d_a": max(d),
            }
        result[epoch] = entry
    return result


def save_rows(path: Path, records: list[dict]) -> str:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(records[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(records)
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    path = parser.parse_args().output
    path.mkdir(parents=True, exist_ok=True)
    density, scores = choose_density()
    summary = {
        "evidence": "causal numerical replay; no physical timing",
        "python": platform.python_version(),
        "clock": {
            "tick_us": TICK_US, "half_ticks": HALF_TICKS, "voltage_deadline_ticks": READY,
            "voltage_target_ticks": VOLTAGE_TARGET, "encoder_spacing_ticks": SAMPLE_TICKS,
            "nominal_frame_ticks": FRAME_TICKS, "max_age_ticks": MAX_AGE, "settle_ticks": SETTLE,
        },
        "sample_sigma_deg": SIGMA, "pole_pairs": POLE_PAIRS,
        "density_deg2_us3": density, "training_mse_deg2": scores,
        "fixtures": {c.name: asdict(c) for c in TRAIN + HOLDOUT}, "results": {},
    }
    for c in TRAIN + HOLDOUT:
        trace, frames = replay(c, density)
        stem = c.name
        summary["results"][stem] = {
            "trace_sha256": save_rows(path / f"{stem}-angle.csv", trace),
            "frames_sha256": save_rows(path / f"{stem}-frames.csv", frames),
            "frames": dict(Counter(r["disposition"] for r in frames)),
            "epochs": metrics(trace),
            "phase": "train" if c in TRAIN else "holdout",
        }
    (path / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
