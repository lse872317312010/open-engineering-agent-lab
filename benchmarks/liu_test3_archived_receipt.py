"""Independent bounded read-only audit of prior Test3 averaged and switched receipts."""

from __future__ import annotations

import argparse
import bisect
import cmath
import csv
import hashlib
import io
import json
import math
import zipfile
from pathlib import Path

DOI = "10.3390/en17122974"
ROOT = Path(__file__).resolve().parents[1]
ZIP = (83049801, "d9350feebc11d9a197aa404a72fc9d0d7c4f9006d361433a12e8288436abcc96")
SOURCE = (2994019, "cb8982487b06e604e4926b0ad479fa68393538f86dea460b061343ad0ae6c925")
DISPLAY = (15433, "6b875d18927a72c8db5856aa39a8b4ccb398825e4c898d5e1d5fdf17159248be")
PDF = "f012e54bd0bfa442a9ab14e9d763180f1430d5ed633da275f14b12cc99b67064"
DISPLAY_RESULT = "57a720b1919bbf9c1078481572cae19a5642689565045b3e7741792610ee055c"
DISPLAY_RECEIPT = "f766ef0bef5e022d7be059bc87c74473c727b0fba9fd820774f1ff723952837b"
PREFIX = "OEAL-Track-E/"
AVG = "587b2e8fc6d503d0cd4b81b03b686927d75bf6b39f61eb27e8004ef4c18f80b4"
SWITCH = "2dffec505186df770e461d46ebec97bf20d8b4d083fe21795ac56087844e3207"
RECORDS = {
    "average": (
        "evidence",
        "evidence/liu",
        AVG,
        "d141a6cd494ec4adca706365d04077cc16e3ff4d40b678f704569a5f9e78a91f",
    ),
    "switched": (
        "liu-switch",
        "liu-switch/liu",
        SWITCH,
        "f798e42b781775dfeec7147d13d121a20c9df27674f78731d67fb92dbb9f5882",
    ),
}
DT, END, EVENT = 5e-6, 3800000, 2600000
CONTROLLERS = ("cta", "standard", "modified")
AVG_BRANCHES = (
    "t3_cta",
    "t3_standard",
    "t3_modified",
    "t3_standard_fig2",
    "t3_modified_fig2",
    "t3_modified_period5",
)
SW_BRANCHES = ("t3_cta", "t3_standard", "t3_modified")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canon(v):
    return sha(
        json.dumps(
            v, sort_keys=True, separators=(",", ":"), ensure_ascii=True, allow_nan=False
        ).encode()
    )


def archive(path, desc):
    p = Path(path).absolute()
    require(
        p.resolve() == p and p.is_file() and p.stat().st_size == desc[0],
        "exact unlinked archive required",
    )
    with p.open("rb") as f:
        raw = f.read(desc[0] + 1)
    require(len(raw) == desc[0] and sha(raw) == desc[1], "exact archive digest differs")
    z = zipfile.ZipFile(io.BytesIO(raw))
    require(len(z.namelist()) == len(set(z.namelist())), "duplicate archive entries")
    return z


def member(z, name, digest, size=None):
    info = z.getinfo(name)
    require(
        (size is None or info.file_size == size) and info.file_size <= 16_000_000,
        "unexpected archive member size",
    )
    raw = z.read(info)
    require(sha(raw) == digest, "archive member identity differs")
    return raw


def reference(t, spacing):
    # Independent analytic convolution of alternating step edges.
    out = [0.0, 0.0, 0.0]
    for n in range(1, math.floor((t + 1e-11) / spacing) + 1):
        lag = max(0.0, t - n * spacing)
        a, b = math.exp(-5 * lag), math.exp(-6 * lag)
        amp = math.tau * (-1) ** (n + 1)
        out[0] += amp * (1 - 6 * a + 5 * b)
        out[1] += 30 * amp * (a - b)
        out[2] += 30 * amp * (6 * b - 5 * a)
    return out


def cpx(v, a, b):
    return complex(v[a], v[b])


def check_stream(z, sums, folder, name, receipt, full):
    trace, desc = full["trace"], receipt["trace"]
    expected = desc["csv_sha256"]
    rel = f"{folder}/{name}.csv"
    require(
        sums[rel] == expected and canon(trace) == desc["trace_sha256"],
        "stream receipt identity differs",
    )
    raw = member(z, PREFIX + rel, expected)
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8"))))
    require(
        rows[0] == trace["columns"] and desc["rows"] == len(rows) - 1,
        "CSV columns/row count differs",
    )
    require(
        all(list(map(float, a)) == b for a, b in zip(rows[1:], trace["samples"], strict=True)),
        "CSV and ledger rows differ",
    )
    return [dict(zip(trace["columns"], v, strict=True)) for v in trace["samples"]]


def signs(v):
    return (v > 0) - (v < 0)


def checks(rows, record, gate_rows=None):
    ticks = [round(v["time_s"] / DT) for v in rows]
    require(
        ticks[0] == 0
        and ticks[-1] == END - 1
        and ticks == sorted(set(ticks))
        and all(abs(v["time_s"] - k / 200000) < 1e-12 for k, v in zip(ticks, rows, strict=True)),
        "retained sample clock differs",
    )
    require(
        all(v["load_nm"] == (3.0 if k < EVENT else 0.5) for k, v in zip(ticks, rows, strict=True)),
        "retained load epoch differs",
    )
    require(
        all(
            rows[0][k] == 0.0
            for k in (
                "id_a",
                "iq_a",
                "speed_rad_s",
                "angle_rad",
                "integral_d_v",
                "integral_q_v",
                "z_rad_s2",
                "speed_hat_rad_s",
                "rho_hat_rad_s2",
            )
        ),
        "initial state differs",
    )
    motor = record["motor"]
    rs, L, psi, inertia, drag = (
        motor[k]
        for k in (
            "stator_resistance_ohm",
            "d_inductance_h",
            "flux_linkage_wb",
            "inertia_kg_m2",
            "viscous_friction_nms",
        )
    )
    require(
        motor["pole_pairs"] == 2
        and L == motor["q_inductance_h"]
        and (rs, L, psi, drag) == (1.5, 0.05, 0.2826, 0.0018)
        and abs(inertia - 0.0045) < 1e-15,
        "test3 motor differs",
    )
    spacing = 2.5 if record["reference"] == "5 s period" else 5.0
    errors = {
        k: 0.0
        for k in (
            "reference",
            "cta_command",
            "rho",
            "dq_request",
            "z_update",
            "observer_h",
            "observer_r",
            "pi_update",
            "flux_V",
            "momentum_Nm",
            "angle_rate",
            "gate_voltage",
            "carrier_mean",
        )
    }
    kp, ki = 0.05 * math.tau * 500, 1.5 * math.tau * 500
    gate_times = [g["time_s"] for g in gate_rows] if gate_rows is not None else []
    if gate_rows is not None:
        require(gate_times == sorted(set(gate_times)), "gate start epoch differs")
        for i, g in enumerate(gate_rows):
            if i + 1 < len(gate_rows):
                require(
                    g["time_s"] + g["duration_s"] <= gate_times[i + 1] + 1e-11,
                    "retained gate intervals overlap",
                )
            bits = [g[k] for k in ("qa", "qb", "qc")]
            require(all(b in (0, 1) for b in bits) and g["duration_s"] > 0.0, "gate domain differs")
            a, b, c = bits
            volt = 300 * complex((2 * a - b - c) / 3, (b - c) / math.sqrt(3))
            errors["gate_voltage"] = max(
                errors["gate_voltage"], abs(volt - cpx(g, "edge_alpha_v", "edge_beta_v"))
            )

    def applied(t, end):
        # Use only complete saved gate coverage; gaps remain unassessed.
        i = max(0, bisect.bisect_right(gate_times, t) - 1)
        covered = 0.0
        volt = 0j
        while i < len(gate_times) and gate_times[i] < end:
            g = gate_rows[i]
            span = max(0.0, min(end, g["time_s"] + g["duration_s"]) - max(t, g["time_s"]))
            volt += span * cpx(g, "edge_alpha_v", "edge_beta_v")
            covered += span
            i += 1
        return volt / (end - t) if abs(covered - (end - t)) < 1e-12 else None

    peak = max(
        (v for k, v in zip(ticks, rows, strict=True) if k >= EVENT),
        key=lambda v: abs(v["position_error_rad"]),
    )
    require(
        abs(math.degrees(abs(peak["position_error_rad"])) - record["post_event_peak_deg"]) < 1e-10
        and peak["time_s"] == record["peak_time_s"],
        "stored peak witness differs",
    )
    outside = max(
        k
        for k, v in zip(ticks, rows, strict=True)
        if k >= EVENT and abs(v["position_error_rad"]) > math.radians(0.1)
    )
    ksettle = outside + 1
    require(
        ksettle in ticks and abs((ksettle - EVENT) / 200000 - record["settling_s"]) < 1e-12,
        "stored settling witness differs",
    )
    pairs = covered_pairs = full_carriers = 0
    for idx, (tick, v) in enumerate(zip(ticks, rows, strict=True)):
        t = v["time_s"]
        ref = reference(t, spacing)
        errors["reference"] = max(
            errors["reference"],
            *(
                abs(a - v[b])
                for a, b in zip(ref, ("ref_rad", "ref_rad_s", "ref_rad_s2"), strict=True)
            ),
        )
        e = v["ref_rad"] - v["angle_rad"]
        speed = v["speed_rad_s"]
        speed_err = v["ref_rad_s"] - speed
        i = cpx(v, "id_a", "iq_a")
        iq = (
            25 * 400 ** (2 / 3) * math.copysign(abs(e) ** (1 / 3), e)
            + 300 * math.copysign(math.sqrt(abs(speed_err)), speed_err)
            + v["z_rad_s2"]
            + v["ref_rad_s2"]
            + 0.3 * speed
            - v["rho_hat_rad_s2"]
        ) / 314
        errors["cta_command"] = max(errors["cta_command"], abs(iq - v["iq_ref_a"]))
        rho = (
            (3 * psi / inertia - 314) * i.imag
            - (drag / inertia - 0.3) * speed
            - v["load_nm"] / inertia
        )
        errors["rho"] = max(errors["rho"], abs(rho - v["rho_rad_s2"]))
        integral = cpx(v, "integral_d_v", "integral_q_v")
        er = 1j * v["iq_ref_a"] - i
        demand = integral + (kp + ki * DT) * er + 2j * speed * (L * i + 0.314)
        dq = cpx(v, "vd_v", "vq_v")
        errors["dq_request"] = max(errors["dq_request"], abs(demand - dq))
        if gate_rows is not None and tick % 20 == 0:
            av = applied(t, t + 20 * DT)
            if av is not None:
                full_carriers += 1
                errors["carrier_mean"] = max(
                    errors["carrier_mean"], abs(av - cpx(v, "average_alpha_v", "average_beta_v"))
                )
        if idx + 1 >= len(rows) or ticks[idx + 1] != tick + 1:
            continue
        pairs += 1
        n = rows[idx + 1]
        z_next = v["z_rad_s2"] + DT * 400 * (2.3 * signs(e) + 1.1 * signs(speed_err))
        errors["z_update"] = max(errors["z_update"], abs(n["z_rad_s2"] - z_next))
        h, r = v["speed_hat_rad_s"], v["rho_hat_rad_s2"]
        if record["controller"] != "cta":
            d = speed - h
            a2, a4 = (0.0, 0.0) if record["controller"] == "standard" else (30.0, 50.0)
            actual_iq = v["iq_ref_a"] if record["observer_iq"] == "Fig 2 command" else i.imag
            dh = (
                314 * actual_iq
                - 0.3 * speed
                + r
                + 100 * math.copysign(math.sqrt(abs(d)), d)
                + a2 * d
            )
            dr = 300 * signs(d) + a4 * d
            errors["observer_h"] = max(
                errors["observer_h"], abs(n["speed_hat_rad_s"] - h - DT * dh)
            )
            errors["observer_r"] = max(errors["observer_r"], abs(n["rho_hat_rad_s2"] - r - DT * dr))
        errors["pi_update"] = max(
            errors["pi_update"],
            abs(cpx(n, "integral_d_v", "integral_q_v") - integral - DT * ki * er),
        )
        i_next = cpx(n, "id_a", "iq_a")
        w_next = n["speed_rad_s"]
        ang0 = cmath.exp(2j * v["angle_rad"])
        ang1 = cmath.exp(2j * n["angle_rad"])
        voltage = cpx(v, "alpha_v", "beta_v") if gate_rows is None else applied(t, n["time_s"])
        if voltage is not None:
            covered_pairs += 1
            flux = ((L * i_next + psi) * ang1 - (L * i + psi) * ang0) / DT
            errors["flux_V"] = max(
                errors["flux_V"], abs(flux + rs * (i * ang0 + i_next * ang1) / 2 - voltage)
            )
        torque = 3 * psi * (i.imag + i_next.imag) / 2
        errors["momentum_Nm"] = max(
            errors["momentum_Nm"],
            abs(
                inertia * (w_next - speed) / DT
                - torque
                + drag * (speed + w_next) / 2
                + v["load_nm"]
            ),
        )
        errors["angle_rate"] = max(
            errors["angle_rate"], abs((n["angle_rad"] - v["angle_rad"]) / DT - (speed + w_next) / 2)
        )
    require(
        max(
            errors[k]
            for k in (
                "reference",
                "cta_command",
                "rho",
                "dq_request",
                "z_update",
                "observer_h",
                "observer_r",
                "pi_update",
                "gate_voltage",
            )
        )
        < 1e-8,
        "retained algebraic identity differs",
    )
    require(errors["carrier_mean"] < 1e-7, "retained carrier-average identity differs")
    # Flux/momentum use trapezoidal terms, not exact continuous trajectory recovery.
    return dict(
        retained_rows=len(rows),
        adjacent_pairs=pairs,
        fully_covered_flux_pairs=covered_pairs,
        gate_rows=len(gate_times),
        complete_sampled_carriers=full_carriers,
        max_residual=errors,
        stored_peak_witness_deg=math.degrees(abs(peak["position_error_rad"])),
        stored_settling_witness_s=(ksettle - EVENT) / 200000,
        full_sample_digest_recorded_not_recomputed=record["full_samples_f64le_sha256"],
    )


def run(track, source, display):
    with archive(source, SOURCE) as s:
        member(s, "source.pdf", PDF, 3120671)
    with archive(display, DISPLAY) as d:
        dr = json.loads(member(d, "liu-test234-reviewed-1.json", DISPLAY_RESULT, 21303))
        receipt = json.loads(member(d, "liu-test234-reviewed-1.receipt.json", DISPLAY_RECEIPT, 522))
    require(
        dr["source_pdf_sha256"] == PDF
        and receipt["source_sha256"] == PDF
        and receipt["result_sha256"] == DISPLAY_RESULT
        and receipt["code_pins"] == dr["code_pins"]
        and receipt["entry_sha256"] == dr["entry_sha256"],
        "source display receipt differs",
    )
    selected = {v["controller"]: v for v in dr["rows"] if v["test"] == 3}
    require(set(selected) == set(CONTROLLERS), "source Test3 inventory differs")
    result = []
    with archive(track, ZIP) as z:
        sums = {
            v.split("  ", 1)[1]: v.split("  ", 1)[0]
            for v in z.read(PREFIX + "SHA256SUMS").decode().splitlines()
        }
        trans = "source/examples/paper/track_e_liu.md"
        runner = "source/benchmarks/track_e/liu.py"
        switch = "audit/liu_switch.py"
        source_members = {k: sha(member(z, PREFIX + k, sums[k])) for k in (trans, runner, switch)}
        identities = {}
        for mode, (folder, sub, ledger_id, result_sha) in RECORDS.items():
            path = f"{folder}/ledger/{ledger_id}.json"
            raw = member(z, PREFIX + path, sums[path])
            ledger = json.loads(raw)
            require(
                canon(ledger) == ledger_id
                and ledger["doi"] == DOI
                and canon(ledger["settings"]) == ledger["settings_sha256"]
                and canon({k: v["trace"] for k, v in ledger["runs"].items()})
                == ledger["raw_sha256"]
                and ledger["settings"]["control_period_s"] == DT
                and ledger["settings"]["integration_step_s"] == DT
                and ledger["scientific_acceptance"] == "not_evaluated"
                and ledger["provenance"]["base"] == "2afcdca77f75e93babd9d613a26ef5111f49a2e3"
                and ledger["provenance"]["transcription"]["source_sha256"] == source_members[trans]
                and ledger["provenance"]["adapter_sha256"]["benchmarks/track_e/liu.py"]
                == source_members[runner],
                "historic ledger identity/scope differs",
            )
            path_result = f"{sub}/result.json"
            require(sums[path_result] == result_sha, "historic aggregate SHA differs")
            agg = json.loads(member(z, PREFIX + path_result, result_sha))
            require(
                agg["ledger_object_sha256"] == ledger_id
                and agg["settings"] == ledger["settings"]
                and agg["raw_sha256"] == ledger["raw_sha256"],
                "aggregate ledger binding differs",
            )
            if mode == "switched":
                require(
                    ledger["settings"]["implementation"]["packer_sha256"] == source_members[switch]
                    and ledger["settings"]["parent_averaged_sha256"] == AVG
                    and ledger["settings"]["carrier_period_s"] == 0.0001,
                    "switched input/parent identity differs",
                )
            identities[mode] = dict(
                ledger_id=ledger_id,
                ledger_file_sha256=sha(raw),
                result_sha256=result_sha,
                raw_streams_sha256=ledger["raw_sha256"],
                settings_sha256=ledger["settings_sha256"],
            )
            names = AVG_BRANCHES if mode == "average" else SW_BRANCHES
            for name in names:
                r = agg["runs"][name]
                full = ledger["runs"][name]
                require(
                    all(v == full[k] for k, v in r.items() if k != "trace")
                    and r["case"] == 3
                    and r["ticks"] == END
                    and r["start_s"] == 0
                    and r["stop_exclusive_s"] == 19,
                    "historic run configuration differs",
                )
                rows = check_stream(z, sums, sub, name, r, full)
                gate_rows = None
                if mode == "switched":
                    gn = name + "_gates"
                    gate_rows = check_stream(z, sums, sub, gn, agg["runs"][gn], ledger["runs"][gn])
                diagnostics = checks(rows, r, gate_rows)
                target = selected[r["controller"]]
                comparisons = []
                for g in target["guards"]:
                    peak = r["post_event_peak_deg"]
                    settle = r["settling_s"]
                    comparisons.append(
                        dict(
                            guard_pt=g["guard_pt"],
                            peak_interval_deg=g["visible_peak_deg"],
                            settling_interval_s=g["full_last_excursion_s"],
                            peak_in_display=g["visible_peak_deg"][0]
                            <= peak
                            <= g["visible_peak_deg"][1],
                            settling_in_display=g["full_last_excursion_s"][0]
                            <= settle
                            <= g["full_last_excursion_s"][1],
                        )
                    )
                result.append(
                    dict(
                        mode=mode,
                        branch=name,
                        stored_ticks=r["ticks"],
                        primary=r["reference"] == "5 s edge spacing"
                        and r["observer_iq"] != "Fig 2 command",
                        recorded_peak_deg=r["post_event_peak_deg"],
                        recorded_settle_s=r["settling_s"],
                        displayed_table_peak_deg=target["source_peak_deg"],
                        displayed_table_settle_s=target["source_settle_s"],
                        peak_rounding_match=abs(
                            r["post_event_peak_deg"] - target["source_peak_deg"]
                        )
                        <= 0.005,
                        settle_rounding_match=abs(r["settling_s"] - target["source_settle_s"])
                        <= 0.005,
                        recorded_peak_current_a=r["peak_current_a"],
                        recorded_dq_magnitude_gt4_ticks=r["above_nominal_current_ticks"],
                        display_comparisons=comparisons,
                        diagnostics=diagnostics,
                        historic_ledger_id=ledger_id,
                    )
                )
    return dict(
        doi=DOI,
        archive_sha256=ZIP[1],
        source_wrapper_sha256=SOURCE[1],
        source_pdf_sha256=PDF,
        display_wrapper_sha256=DISPLAY[1],
        display_result_sha256=DISPLAY_RESULT,
        display_receipt_sha256=DISPLAY_RECEIPT,
        runner_sha256=sha(Path(__file__).read_bytes()),
        rows=result,
        archived_source_members=source_members,
        ledger_identities=identities,
        full_grid_digest_recomputed=False,
        new_native_steps=0,
        original_numerical_acceptance=False,
        independent_hardware=False,
        prior_archive_code_executed=False,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--track", type=Path, required=True)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--display", type=Path, required=True)
    a = p.parse_args()
    print(json.dumps(run(a.track, a.source, a.display), sort_keys=True, indent=2, allow_nan=False))
