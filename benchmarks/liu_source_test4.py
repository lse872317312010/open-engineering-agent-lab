"""Source-bound Test4 full-history control replay, with an aggregate-only metric tap."""

import argparse

# ruff: noqa: E501  # Keep reviewed digest pins intact.
import hashlib
import math
from pathlib import Path

DOI = "10.3390/en17122974"
PDF_SHA = "f012e54bd0bfa442a9ab14e9d763180f1430d5ed633da275f14b12cc99b67064"
PDF_BYTES = 3120671
ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/track_e/liu.py": "f869512f541ee16260be2b42709fa1ef8edf6f468a127016f6f15a9885e4e41a",
    "benchmarks/liu_source_test1.py": "d922cb4670da367f18f58cdc23c62b16225c8fb632c14d2cc91bd603b27e29b4",
    "benchmarks/liu_source_test234_metrics.py": "772018e0ad8cad925ee1b34360ef57f9fe3cf82d27474b5636d1ddaa07a94409",
    "benchmarks/li_acsmdo_mismatch_completion.py": "5e66c867a9eb381ba11fd81b9ba73db95ae281b4c27bce547457aae869f098db",
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/current_control.py": "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
HZ, START, EDGE, END = 200000, 2600000, 3000000, 3800000
BAND = math.radians(0.1)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_source(pdf):
    p = Path(pdf).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact local Liu PDF required")
    if sha(p.read_bytes()) != PDF_SHA:
        raise ValueError("source identity differs")
    for name, digest in PINS.items():
        q = ROOT / name
        if q.resolve() != q or sha(q.read_bytes()) != digest:
            raise ValueError("reviewed native core differs")
    from benchmarks.liu_source_test1 import verify_source as verify_previous
    from benchmarks.track_e import liu

    verify_previous(p)
    if (
        liu.MULTIPLIERS[1] != (3.0, 1.1, 6.0)
        or liu.TABLES[3] != ((3.96, 1.06), (3.72, 0.69), (3.38, 0.53))
        or liu.OBS["modified"] != (100.0, 30.0, 300.0, 50.0)
        or liu.HZ != HZ
    ):
        raise ValueError("source Test4 conditions differ")


class Window:
    def __init__(self, start, stop):
        self.start, self.stop = start, stop
        self.count, self.peak, self.last, self.next = 0, None, None, None

    def add(self, tick, err):
        if not self.start <= tick < self.stop:
            return
        self.count += 1
        e = abs(err)
        if self.peak is None or e > self.peak[1]:
            self.peak = (tick, e)
        if e > BAND:
            self.last, self.next = (tick, e), None
        elif self.last is not None and self.next is None:
            self.next = (tick, e)

    def summary(self):
        if self.count != self.stop - self.start:
            raise ValueError("incomplete metric window")
        return {
            "ticks": self.count,
            "peak_deg": math.degrees(self.peak[1]),
            "peak_time_s": self.peak[0] / HZ,
            "settling_s": (self.next[0] - self.start) / HZ
            if self.next
            else (None if self.last else 0.0),
            "last_outside_time_s": self.last[0] / HZ if self.last else None,
            "last_outside_deg": math.degrees(self.last[1]) if self.last else None,
            "first_inside_time_s": self.next[0] / HZ if self.next else None,
            "first_inside_deg": math.degrees(self.next[1]) if self.next else None,
        }


class MetricTap:
    """Serial-only pass-through to the exact original digest packer."""

    def __init__(self, pack, columns, start=START, edge=EDGE, end=END):
        self.pack = pack
        self.time_column = columns.index("time_s")
        self.error_column = columns.index("position_error_rad")
        self.count = 0
        self.local = Window(start, edge)
        self.suffix = Window(start, end)

    def __call__(self, *row):
        # Return exact original bytes unchanged; do not modify native state or inputs.
        raw = self.pack(*row)
        tick = round(row[self.time_column] * HZ)
        if tick != self.count:
            raise ValueError("noncontiguous native full-history tick")
        self.count += 1
        if tick >= self.local.start:
            e = row[self.error_column]
            self.local.add(tick, e)
            self.suffix.add(tick, e)
        return raw


def audit_saved(run):
    import numpy as np

    raw = run["trace"]
    a = np.asarray(raw["samples"], dtype=float)
    x = dict(zip(raw["columns"], a.T, strict=True))
    t = x["time_s"]
    if not np.isfinite(a).all() or not np.all(np.diff(t) > 0):
        raise ValueError("invalid saved trace")
    if run["ticks"] != END or t[0] != 0 or abs(t[-1] - 18.999995) > 1e-12:
        raise ValueError("not complete Test4 zero-state history")
    for n in (
        "id_a",
        "iq_a",
        "angle_rad",
        "speed_rad_s",
        "z_rad_s2",
        "integral_d_v",
        "integral_q_v",
        "rho_hat_rad_s2",
        "speed_hat_rad_s",
    ):
        if x[n][0] != 0:
            raise ValueError("nonzero initial state")
    k = np.flatnonzero(np.isclose(np.diff(t), 5e-6, rtol=0.0, atol=2e-14))
    step = np.flatnonzero(t == 13.0)
    if (
        len(k) < 239
        or len(step) != 1
        or x["load_nm"][step[0] - 1] != 3.0
        or x["load_nm"][step[0]] != 0.5
    ):
        raise ValueError("source event witness differs")

    def rate(z):
        return (z[k + 1] - z[k]) * HZ

    def mean(z):
        return (z[k + 1] + z[k]) / 2

    q, w, theta = x["iq_a"], x["speed_rad_s"], x["angle_rad"]
    rotor = np.exp(2j * theta)
    dq = x["id_a"] + 1j * q
    current = rotor * dq
    voltage = x["alpha_v"] + 1j * x["beta_v"]
    flux = 0.05 * current + 0.3454 * rotor
    residuals = {
        "stationary_flux_v": rate(flux) + 1.5 * mean(current) - voltage[k],
        "momentum_nm": 0.009 * rate(w) + 0.0054 * mean(w) + x["load_nm"][k] - 1.0362 * mean(q),
        "angle_rate": rate(theta) - mean(w),
    }
    e = x["ref_rad"] - theta
    v = x["ref_rad_s"] - w
    old = x["integral_d_v"] + 1j * x["integral_q_v"]
    error = 1j * x["iq_ref_a"] - dq
    trial = old + 1500 * math.pi / HZ * error
    raw_v = trial + 50 * math.pi * error + 2j * w * (0.05 * dq + 0.314)
    limited = raw_v / np.maximum(1.0, abs(raw_v) * math.sqrt(3) / 300)
    restored = trial + (1 - math.exp(-30 / HZ)) * (limited - raw_v)
    z, rho = x["z_rad_s2"], x["rho_hat_rad_s2"]
    residuals.update(
        pi_voltage_v=limited - x["vd_v"] - 1j * x["vq_v"],
        pi_state_v=restored[k] - old[k + 1],
        hold_v=rotor * limited - voltage,
        cta_cmd_rad_s2=314 * x["iq_ref_a"]
        + rho
        - x["ref_rad_s2"]
        - 0.3 * w
        - z
        - 25 * np.cbrt(160000 * e)
        - 300 * np.sign(v) * np.sqrt(abs(v)),
        integral_rad_s3=rate(z) - 920 * np.sign(e[k]) - 440 * np.sign(v[k]),
    )
    if run["controller"] != "cta":
        d = (w - x["speed_hat_rad_s"])[k]
        linear = run["controller"] == "modified"
        residuals.update(
            observer_speed_rad_s2=rate(x["speed_hat_rad_s"])
            - 314 * q[k]
            + 0.3 * w[k]
            - rho[k]
            - 100 * np.sign(d) * np.sqrt(abs(d))
            - 30 * linear * d,
            observer_rho_rad_s3=rate(rho) - 300 * np.sign(d) - 50 * linear * d,
        )
    maximum = {n: float(np.max(abs(value))) for n, value in residuals.items()}
    if any(v > 1e-5 for v in maximum.values()):
        raise ValueError(f"independent sampled balance differs: {maximum}")
    return {
        "retained_rows": len(t),
        "contiguous_pairs": len(k),
        "residual_maxima": maximum,
        "not_independent_replay_of_omitted_samples": True,
    }


def run(pdf, law):
    verify_source(pdf)
    from benchmarks.track_e import liu

    if law not in liu.OBS:
        raise ValueError("unknown source controller")
    pack = liu.PACK
    tap = MetricTap(pack, list(liu.OWNERS))
    # Serial isolated process, original _run function and original byte packing.
    # Always restore the digest packer, even on guard failures.
    liu.PACK = tap
    try:
        n = liu._run((4, law, False, False, True))
    finally:
        liu.PACK = pack
    local, suffix = tap.local.summary(), tap.suffix.summary()
    if (
        tap.count != END
        or abs(suffix["peak_deg"] - n["post_event_peak_deg"]) > 1e-12
        or suffix["peak_time_s"] != n["peak_time_s"]
        or suffix["settling_s"] != n["settling_s"]
    ):
        raise ValueError("independent metric tap and existing full-suffix summary differ")
    return {
        "schema": "oeal.liu-test4-source-native/1",
        "doi": DOI,
        "source_sha256": PDF_SHA,
        "core_sha256": PINS,
        "code_sha256": sha(Path(__file__).read_bytes()),
        "source_table7": list(liu.TABLES[3][list(liu.OBS).index(law)]),
        "local_pre_edge": local,
        "full_suffix": suffix,
        "independent_retained_trace": audit_saved(n),
        "native": {k: v for k, v in n.items() if k != "trace"},
        "full_acceptance": False,
        "independent_hardware": False,
    }


def main():
    from benchmarks.li_acsmdo_mismatch_completion import publish

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf", required=True)
    p.add_argument("--controller", choices=("cta", "standard", "modified"), required=True)
    p.add_argument("--output", required=True)
    a = p.parse_args()
    # Existing atomic publication helper.
    publish(a, lambda: run(a.pdf, a.controller))


if __name__ == "__main__":
    main()
