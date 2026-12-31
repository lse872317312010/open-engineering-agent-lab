"""Leggate fixed source-transcription edge replay: common-carrier spectral projection."""
# ruff: noqa: E501  # Exact source pins and scoped text.

from __future__ import annotations

import argparse
import cmath
import hashlib
import json
import math
import os
import secrets
import stat
from pathlib import Path

from benchmarks import leggate_pbdtc as prior
from benchmarks.qu_source_feedforward import _same_parent, output_directory

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/leggate_pbdtc.py": "e333a2d5c3638ac0a8e9dc07459a4797bb386125b829ae26adfdae217b0329c5",
    "benchmarks/qu_source_feedforward.py": "e54dd452146c21cf77391500a41438ceff096d27b6c843752ce54e33d6501d3f",
    "src/oeal/algorithm_model.py": "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/paper_source.py": "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
ORDERS = (1, -1, -5, 5, 7, -7)
T = 1 / prior.FUNDAMENTAL_HZ
WEIGHTS = tuple(cmath.exp(2j * math.pi * j / 3) for j in range(3))


def sha(b):
    return hashlib.sha256(b).hexdigest()


def gate():
    for name, digest in PINS.items():
        p = ROOT / name
        if p.resolve() != p or not p.is_file() or sha(p.read_bytes()) != digest:
            raise ValueError("reviewed Leggate dependency differs")
    if sha(prior.SOURCE_TEXT.encode()) != prior.SOURCE_SHA256:
        raise ValueError("reviewed journal/draft transcription differs")


class Rows:
    def __init__(self):
        self.rows = {}

    def writerow(self, row):
        r = dict(zip(prior.FIELDS, row, strict=True))
        key = (r["cycle"], r["phase_index"])
        if key in self.rows:
            raise ValueError("duplicate pulse identity")
        self.rows[key] = r


def admitted_carriers(rows, count):
    expected = {(k, j) for k in range(count) for j in range(3)}
    if set(rows) != expected:
        raise ValueError("incomplete pulse ledger")
    return {k for k in range(count) if all(rows[(k, j)]["status"] == "admitted" for j in range(3))}


def pulse_integral(a, b, order):
    if not (math.isfinite(a) and math.isfinite(b) and 0 <= a < b <= T + 1e-12 and order in ORDERS):
        raise ValueError("invalid admitted pulse")
    w = order * prior.W
    x = w * (b - a) / 2
    return (b - a) * (math.sin(x) / x) * cmath.exp(-1j * w * (a + b) / 2)


def reference_integral(a, b, order):
    w = order * prior.W
    return (cmath.exp(-1j * w * a) - cmath.exp(-1j * w * b)) / (1j * w)


def projection(rows, mask):
    """Only complete three-phase carrier windows; coefficient normalized by full period T."""
    if not mask:
        raise ValueError("no common full carrier support")
    if any(
        (k, j) not in rows or rows[(k, j)]["status"] != "admitted" for k in mask for j in range(3)
    ):
        raise ValueError("nonadmitted carrier in projection")
    actual, ideal, parity = {}, {}, 0.0
    for h in ORDERS:
        aa, ii = [], []
        for k in sorted(mask):
            for j in range(3):
                r = rows[(k, j)]
                if r["status"] != "admitted":
                    raise ValueError("nonadmitted carrier in projection")
                a, b = r["actual_rise_s"], r["actual_fall_s"]
                c, d = r["ideal_rise_s"], r["ideal_fall_s"]
                v, u = pulse_integral(a, b, h), pulse_integral(c, d, h)
                parity = max(
                    parity,
                    abs(v - reference_integral(a, b, h)),
                    abs(u - reference_integral(c, d, h)),
                )
                aa.append(WEIGHTS[j] * v)
                ii.append(WEIGHTS[j] * u)
        actual[h] = (
            complex(math.fsum(z.real for z in aa), math.fsum(z.imag for z in aa)) * 2 / (3 * T)
        )
        ideal[h] = (
            complex(math.fsum(z.real for z in ii), math.fsum(z.imag for z in ii)) * 2 / (3 * T)
        )
    if parity > 1e-14 or abs(ideal[1]) < 1e-12:
        raise ValueError("independent integral or common fundamental differs")
    return actual, ideal, parity


def measures(rows, mask, count):
    if not mask:
        return dict(
            carriers=0,
            missing_carriers=count,
            independent_edge_integral_max_s=None,
            full_period_omitted_error_bound_normalized=2.0,
            fundamental_amplitude_ratio_on_mask=None,
            fundamental_phase_error_rad_on_mask=None,
            projections=None,
            status="no_complete_carrier_support",
        )
    actual, ideal, parity = projection(rows, mask)
    missing = 1 - len(mask) / count
    # If the omitted voltage output is merely bounded [0,1] per leg, the missing
    # complex error coefficient is bounded by triangle inequality (not its value).
    omitted = 2 * missing
    out = []
    for h in ORDERS:
        err = abs(actual[h] - ideal[h])
        out.append(
            dict(
                order=h,
                actual_magnitude_normalized=abs(actual[h]),
                ideal_magnitude_normalized=abs(ideal[h]),
                residual_magnitude_normalized=err,
                full_period_error_possible_magnitude=[max(0.0, err - omitted), err + omitted],
            )
        )
    return dict(
        carriers=len(mask),
        missing_carriers=count - len(mask),
        independent_edge_integral_max_s=parity,
        full_period_omitted_error_bound_normalized=omitted,
        fundamental_amplitude_ratio_on_mask=abs(actual[1] / ideal[1]),
        fundamental_phase_error_rad_on_mask=cmath.phase(actual[1] / ideal[1]),
        projections=out,
        status="complete_support" if len(mask) == count else "partial_support",
    )


def case(fc, amp, phase):
    count = round(fc / prior.FUNDAMENTAL_HZ)
    runs, masks = {}, {}
    for method in prior.METHODS:
        for epoch in prior.SIGN_EPOCHS:
            writer = Rows()
            native = prior.run_case(fc, amp, phase, method, epoch, writer=writer)
            key = f"{method}/{epoch}"
            runs[key] = native, writer.rows
            masks[key] = admitted_carriers(writer.rows, count)
    common = set.intersection(*masks.values())
    reference = next(iter(runs.values()))[1]
    for _, rows in runs.values():
        if any(
            (rows[k]["ideal_rise_s"], rows[k]["ideal_fall_s"])
            != (reference[k]["ideal_rise_s"], reference[k]["ideal_fall_s"])
            for k in reference
        ):
            raise ValueError("ideal pulse support differs between variants")
    out = []
    for key, (native, rows) in runs.items():
        full = measures(rows, common, count)
        own = measures(rows, masks[key], count)
        out.append(
            dict(
                method=key,
                prior_pulse_mask_ratio=native["voltage_fundamental_ratio"],
                prior_pulse_mask_admitted=native["admitted_pulses"],
                prior_rejected=native["rejected_pulses"],
                prior_uncertain=native["uncertain_crossing_pulses"],
                prior_sign_mismatches=native["sample_sign_mismatches"],
                common=full,
                own_full_carrier=own,
                own_minus_common_fundamental_ratio=(
                    None
                    if own["fundamental_amplitude_ratio_on_mask"] is None
                    or full["fundamental_amplitude_ratio_on_mask"] is None
                    else own["fundamental_amplitude_ratio_on_mask"]
                    - full["fundamental_amplitude_ratio_on_mask"]
                ),
            )
        )
    return dict(
        carrier_hz=fc,
        modulation_normalized=amp,
        imposed_current_phase_rad=phase,
        total_carriers=count,
        native_attempted_pulses=count * 3 * len(runs),
        common_carriers=len(common),
        branches=out,
    )


def report():
    gate()
    cases = [
        case(fc, a, phase)
        for fc in prior.CARRIERS_HZ
        for a in prior.AMPLITUDES
        for phase in prior.CURRENT_PHASES
    ]
    branches = [b for c in cases for b in c["branches"]]
    return dict(
        doi=prior.DOI,
        exact_pdf_binary_available=False,
        source_transcription_sha256=prior.SOURCE_SHA256,
        code_pins=PINS,
        runner_sha256=sha(Path(__file__).read_bytes()),
        cases=cases,
        total_native_attempted_pulses=sum(c["native_attempted_pulses"] for c in cases),
        complete_common_support_cases=sum(
            c["common_carriers"] == c["total_carriers"] for c in cases
        ),
        empty_common_support_cases=sum(c["common_carriers"] == 0 for c in cases),
        limited_common_support_cases=sum(
            0 < c["common_carriers"] < c["total_carriers"] for c in cases
        ),
        maximum_own_minus_common_fundamental_ratio=max(
            abs(b["own_minus_common_fundamental_ratio"])
            for b in branches
            if b["own_minus_common_fundamental_ratio"] is not None
        ),
        independent_edge_integral_max_s=max(
            b[k]["independent_edge_integral_max_s"]
            for b in branches
            for k in ("common", "own_full_carrier")
            if b[k]["independent_edge_integral_max_s"] is not None
        ),
        scope=(
            "Existing source-transcribed TCR and distinct draft CR; synthetic normalized SVPWM and imposed current. "
            "Common complete three-phase carrier support across all six branches. Signed alpha-beta Fourier "
            "projection normalized by entire fundamental period, not extrapolated gaps. Missing coefficient "
            "error triangle bound assumes only pole output 0..1, not a measured or inferred missing waveform. "
            "Own carrier and prior per-pulse masks differ. No author harmonic spectrum, physical bridge, "
            "closed loop, measured current sign detector, raw waveform or hardware."
        ),
        original_scientific_acceptance=False,
        hardware_acceptance=False,
        execution_trust_scope="Trusted interpreter and pinned nonconcurrently modified checkout.",
    )


def publish(out, verify_only=False):
    with output_directory(out) as (p, fd):
        try:
            existing = os.stat(p.name, dir_fd=fd, follow_symlinks=False)
        except FileNotFoundError:
            existing = None
        if verify_only:
            if (
                existing is None
                or not stat.S_ISREG(existing.st_mode)
                or existing.st_size > 1024 * 1024
            ):
                raise ValueError("bounded existing regular result required")
        elif existing is not None:
            raise FileExistsError("output already exists")
        raw = (json.dumps(report(), sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
        _same_parent(p, fd)
        if verify_only:
            rfd = os.open(p.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            with os.fdopen(rfd, "rb") as stream:
                st = os.fstat(stream.fileno())
                if not (
                    stat.S_ISREG(st.st_mode)
                    and st.st_size == len(raw)
                    and (st.st_dev, st.st_ino) == (existing.st_dev, existing.st_ino)
                    and stream.read(len(raw) + 1) == raw
                ):
                    raise ValueError("result differs")
            _same_parent(p, fd)
            return
        tmp = ".leggate-common-stage-" + secrets.token_hex(16)
        stage = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd)
        try:
            with os.fdopen(stage, "wb") as stream:
                if stream.write(raw) != len(raw):
                    raise OSError("short write")
                stream.flush()
                os.fsync(stream.fileno())
            _same_parent(p, fd)
            os.link(tmp, p.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(tmp, dir_fd=fd)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args()
    publish(a.output, a.verify_only)


if __name__ == "__main__":
    main()
