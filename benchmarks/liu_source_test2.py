"""Source-bound Test2 full-history control replay, with an aggregate-only metric tap."""

import argparse

# ruff: noqa: E501  # Keep reviewed digest pins intact.
import hashlib
import json
import math
import os
import secrets
import stat
from pathlib import Path

DOI = "10.3390/en17122974"
PDF_SHA = "f012e54bd0bfa442a9ab14e9d763180f1430d5ed633da275f14b12cc99b67064"
PDF_BYTES = 3120671
ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/liu_source_test4.py": "ffda63f75126094c57e108774e464df00c5d736876fd930ad521ab580f20d886",
    "benchmarks/jakobeit_stratified.py": "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
    "benchmarks/track_e/liu.py": "f869512f541ee16260be2b42709fa1ef8edf6f468a127016f6f15a9885e4e41a",
    "benchmarks/liu_source_test1.py": "d922cb4670da367f18f58cdc23c62b16225c8fb632c14d2cc91bd603b27e29b4",
    "benchmarks/liu_source_test234_metrics.py": "772018e0ad8cad925ee1b34360ef57f9fe3cf82d27474b5636d1ddaa07a94409",
    "benchmarks/li_acsmdo_mismatch_completion.py": "5e66c867a9eb381ba11fd81b9ba73db95ae281b4c27bce547457aae869f098db",
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/current_control.py": "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
HZ, START, END = 200000, 1600000, 2000000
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
        or liu.TABLES[1] != ((6.85, 1.35), (6.44, 0.88), (5.71, 0.65))
        or liu.OBS["modified"] != (100.0, 30.0, 300.0, 50.0)
        or liu.HZ != HZ
    ):
        raise ValueError("source Test2 conditions differ")



class MetricTap:
    """Observe every full-grid error without modifying the native packed bytes."""

    def __init__(self, pack, columns, start=START, end=END):
        from benchmarks.liu_source_test4 import Window
        self.pack = pack
        self.time_col = columns.index("time_s")
        self.err_col = columns.index("position_error_rad")
        self.count = 0
        self.window = Window(start, end)

    def __call__(self, *row):
        raw = self.pack(*row)
        tick = round(row[self.time_col] * HZ)
        if tick != self.count:
            raise ValueError("noncontiguous native Test2 full-history tick")
        self.count += 1
        self.window.add(tick, row[self.err_col])
        return raw


def audit_saved(run):
    import numpy as np

    raw = run["trace"]
    a = np.asarray(raw["samples"], dtype=float)
    x = dict(zip(raw["columns"], a.T, strict=True))
    t = x["time_s"]
    if not np.isfinite(a).all() or not np.all(np.diff(t) > 0):
        raise ValueError("invalid saved trace")
    if run["ticks"] != END or t[0] != 0 or abs(t[-1] - 9.999995) > 1e-12:
        raise ValueError("not complete Test2 zero-state history")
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
    step = np.flatnonzero(t == 8.0)
    if (
        len(k) < 239
        or len(step) != 1
        or x["load_nm"][step[0] - 1] != 0.0
        or x["load_nm"][step[0]] != 3.0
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
    liu.PACK = tap
    try:
        n = liu._run((2, law, False, False, True))
    finally:
        liu.PACK = pack
    observed = tap.window.summary()
    if (tap.count != END or observed["ticks"] != END - START
            or abs(observed["peak_deg"] - n["post_event_peak_deg"]) > 1e-12
            or observed["peak_time_s"] != n["peak_time_s"]
            or observed["settling_s"] != n["settling_s"]):
        raise ValueError("independent metric tap and native full suffix differ")
    source_peak, source_settle = liu.TABLES[1][list(liu.OBS).index(law)]
    result = {
        "schema": "oeal.liu-test2-source-native/1",
        "doi": DOI,
        "source_sha256": PDF_SHA,
        "source_license": "CC BY 4.0",
        "core_sha256": PINS,
        "code_sha256": sha(Path(__file__).read_bytes()),
        "source_table5": [source_peak, source_settle],
        "source_reported_pwm_hz": 10000,
        "source_reported_sample_period_s": 5e-6,
        "conditional_native_control_integration_tick_s": 5e-6,
        "inferred_pwm_command_update_epoch": False,
        "author_switching_model_reproduced": False,
        "author_current_limit_confirmed": False,
        "source_sufficient_a4_bound_fails": True,
        "source_load_step_bounded_derivative_assumption_fails": True,
        "full_suffix": observed,
        "printed_rounding_peak_overlap": abs(observed["peak_deg"] - source_peak) <= .005,
        "printed_rounding_settling_overlap": observed["settling_s"] is not None
        and abs(observed["settling_s"] - source_settle) <= .005,
        "independent_retained_trace": audit_saved(n),
        "native": {k: v for k, v in n.items() if k != "trace"},
        "full_acceptance": False,
        "independent_hardware": False,
    }
    return result


def encode(r):
    return (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def validate_frozen(pdf, raw, digest, law):
    verify_source(pdf)
    if sha(raw) != digest:
        raise ValueError("reviewed Test2 result identity differs")
    r = json.loads(raw)
    if (encode(r) != raw or r["schema"] != "oeal.liu-test2-source-native/1"
            or r["core_sha256"] != PINS or r["doi"] != DOI
            or r["source_sha256"] != PDF_SHA
            or r["code_sha256"] != sha(Path(__file__).read_bytes())
            or r["native"]["controller"] != law
            or r["native"]["case"] != 2 or r["native"]["ticks"] != END
            or r["full_suffix"]["ticks"] != END - START
            or r["full_acceptance"] is not False or r["independent_hardware"] is not False):
        raise ValueError("Test2 frozen result scope differs")
    return r


def main(argv=None):
    from benchmarks import jakobeit_stratified as atom

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",required=True,type=Path)
    p.add_argument("--controller",choices=("cta","standard","modified"),required=True)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--reviewed-sha")
    a = p.parse_args(argv)
    verify = a.reviewed_sha is not None
    path = atom.checked_output(a.output,a.pdf.parent,verify)
    with atom.output_directory(path) as fd:
        if verify:
            atom.same_parent(path,fd)
            item=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
            with os.fdopen(item,"rb") as stream:
                info=os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_size > 50000:
                    raise ValueError("not a bounded regular Test2 result")
                raw=stream.read(50001)
            validate_frozen(a.pdf,raw,a.reviewed_sha,a.controller)
            return
        raw=encode(run(a.pdf,a.controller))
        atom.checked_output(path,a.pdf.parent,False)
        atom.same_parent(path,fd)
        name=".liu-test2-stage-"+secrets.token_hex(16)
        stage=os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            atom.write_stage(stage,raw)
            atom.checked_output(path,a.pdf.parent,False)
            atom.same_parent(path,fd)
            os.link(name,path.name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
        finally:
            os.unlink(name,dir_fd=fd)


if __name__ == "__main__":
    main()
