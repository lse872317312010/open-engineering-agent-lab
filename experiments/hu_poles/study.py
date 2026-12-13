"""Replay fixed spectra and the two observed PWM schedules with existing providers."""

import argparse
import hashlib
import itertools
import json
import platform
from pathlib import Path

import numpy as np
import scipy
from inputs import CONTRACT_HASH, MEMBERS_HASH, Sources, config, read_inputs, require
from poles import Coefficients, classification, compare, pair, upper_gain
from schedule import measured_map, product_by_runs, product_by_steps, reference_map


def grid(plan):
    return itertools.product(plan["electrical_hz"], plan["inductance_scale"], plan["paper_gain"])


def static_rows(src):
    plan = src.cfg["spectra"]
    probes = [complex(*p) for p in plan["determinant_probes_re_im"]]
    for hz, scale in itertools.product(plan["electrical_hz"], plan["inductance_scale"]):
        matched = scale == 1
        first, _ = src.loop(hz, scale, src.base["paper_gain"])
        coefs = Coefficients.from_holds(first)
        edge = upper_gain(coefs.a) if matched else None
        extra = plan["extra_matched_gain_factors"] if matched else []
        for gain, factor in [(g, None) for g in plan["paper_gain"]] + [
            (edge * f, f) for f in extra
        ]:
            loop, ref = src.loop(hz, scale, gain)
            measured = loop.jacobian()
            matrices = (measured, ref.local_A)
            values = compare(matrices, coefs, gain, probes, matched)
            key = src.fixture.key(hz, scale, plan["mode"])
            original_error = None
            if gain == src.base["paper_gain"] and key in src.original:
                original_error = float(np.max(abs(measured - src.original[key])))
            row = dict(
                hz=hz,
                scale=scale,
                gain=gain,
                edge_factor=factor,
                upper=edge,
                matched=matched,
                a=coefs.a if matched else None,
                coefficient_error=coefs.matched_error() if matched else None,
                original_error=original_error,
                classification=classification(values["rho_expm"], plan["accept"]["unit_band"]),
                **values,
            )
            pars = [pair(v) for v in coefs.parameters(gain)]
            yield row, matrices, pars


def clock_rows(src, schedules):
    plan = src.cfg["clocks"]
    require(plan["norm_units"] == [1] * 5, "expected 1 A and 1 V perturbations")
    horizons = plan["horizon_ticks"]
    for hz, scale, gain in grid(plan):
        loop, ref = src.loop(hz, scale, gain)
        pairs = list(itertools.product((False, True), repeat=2))
        measured = [measured_map(loop, old, late) for old, late in pairs]
        reference = [reference_map(ref, hz, old, late) for old, late in pairs]
        drift = [
            float(np.max(abs(src.verifier.real_blocks(b) - a)))
            for a, b in zip(measured, reference, strict=True)
        ]
        startup = float(np.max(abs(measured[0][:8, :8] - loop.jacobian())))
        rows = []
        for age, profile in itertools.product(plan["sample_age_ns"], plan["profiles"]):
            base = 0 if age == 0 else 2
            missed = schedules[profile]
            direct = product_by_steps(
                measured[0], measured[base], measured[base + 1], missed, horizons
            )
            segment = product_by_runs(
                reference[0], reference[base], reference[base + 1], missed, horizons
            )
            gap = np.abs(np.subtract(direct, segment)) / horizons
            rows.append(
                dict(
                    hz=hz,
                    scale=scale,
                    gain=gain,
                    profile=profile,
                    age_ns=age,
                    log10_centered=direct,
                    log10_expm=segment,
                    log10_gap_per_tick=float(gap.max()),
                    startup_error=startup,
                    matrix_error=max(drift),
                )
            )
        yield rows, measured, reference


def write_json(path, obj):
    path.write_text(
        json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def run(out, extracted):
    cfg = config()
    src = Sources(cfg, read_inputs(cfg, extracted))
    out.mkdir(parents=True, exist_ok=False)
    full = []
    coeffs = []
    rows = []
    for row, matrices, pars in static_rows(src):
        full.append(matrices)
        coeffs.append(pars)
        rows.append(row)
    write_json(out / "poles.json", rows)
    print(f"{len(rows)} spectra recorded", flush=True)
    seq, summary = {}, {}
    for name in cfg["clocks"]["profiles"]:
        seq[name], summary[name] = src.sequence(name)
    ticks, measured, reference = [], [], []
    for block, a, b in clock_rows(src, seq):
        ticks.extend(block)
        measured.append(a)
        reference.append(b)
        if len(ticks) % 80 == 0:
            print(f"{len(ticks)} finite products recorded", flush=True)
    write_json(out / "clocks.json", ticks)
    np.savez_compressed(
        out / "matrices.npz",
        full=np.array(full),
        coefficients=np.array(coeffs),
        measured=np.array(measured),
        reference=np.array(reference),
        fixed=seq["fixed"],
        late=seq["late"],
    )
    manifest = dict(
        schema=cfg["schema"],
        evidence_level=cfg["evidence_level"],
        contract=CONTRACT_HASH,
        members=MEMBERS_HASH,
        versions=dict(
            python=platform.python_version(), numpy=np.__version__, scipy=scipy.__version__
        ),
        schedules=summary,
        files={name: digest(out / name) for name in ("poles.json", "clocks.json", "matrices.npz")},
    )
    write_json(out / "manifest.json", manifest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--members", type=Path, help="Exact member directory inside a compact offline kit"
    )
    args = parser.parse_args()
    run(args.output, args.members)
