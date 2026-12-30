"""Bacha inverter/PMSM measured-data integrity and derived-feature audit.

Local exact CC BY 4.0 dataset archive only. No author code execution, hardware
control, fault injection, raw-data redistribution or dynamic plant simulation.
"""

import argparse
import csv
import hashlib
import io
import json
import math
import tempfile
import zipfile
from datetime import datetime
from pathlib import Path, PurePosixPath

import numpy as np

from oeal import algorithm_model, paper_source

BASE = "46b511415fd904e5054ecfff65e4a0d7566b7e4e"
REPO = Path(__file__).resolve().parents[1]
DOI = "10.1016/j.dib.2025.111286"
DATASET = "10.5281/zenodo.14482932"
ARCHIVE_SHA = "88d8940ef9606fbb2aaec888e5b08596fe618600e83879fbaf7dfe8763cd6e83"
ARCHIVE_MD5 = "828b25aa7fc9247614634d501956a16b"
ARCHIVE_BYTES = 1058798
ROOT = "PMSM-inverter-fault-diagnosis-3.0/"
SOURCE_PINS = {
    "raw_data/dataset_CSV.csv": (
        392143, "acfd0f89d4589db103ae8cc0af5b64726196fb49460da90e9054d042b642736b"
    ),
    "processed_data/converted_dataset.csv": (
        4155310, "134d1e0abbcdbabcaf2fc7c02f95b4bf8d90bb8c3d1b7f97f66b7c807318288f"
    ),
    "metadata/fault_definitions.csv": (
        390, "f2dad78baf972bb9cbd2234e9a7dce868682512603dc1b47177f746b7dd83d27"
    ),
    "metadata/sensor_specs.csv": (
        832, "53d6c5d9f807fc60b8ae553b16cc90a536bb32d43983afd21d5fa3f640642af4"
    ),
    "README.md": (
        4513, "3c5332139977f51009712e97550f8beae739f40020a618e7bff42deb3dd9950f"
    ),
    "code/data_conversion_script_v4.py": (
        5299, "30c916565529851f483bbed5842c5ffbae3d04b3623d16eec1a0afe622cfcff1"
    ),
}
# The original individual acquisition logs retain wall-clock strings.
SCENARIO_MEMBERS = (
    ("normal_operation/NORMAL_OP", 249109,
     "b85cb598c069b08795459728d10a5b294f56b9033b748d0dfcf71ad320e86146"),
    ("fault_scenarios/HB2_HIGH_SIDE_OC", 40135,
     "daf09471ef2ca0374b9041cf4af02b2379fd4335c0708938739b01487ac61b63"),
    ("fault_scenarios/HB3_LOW_SIDE_OC", 65075,
     "355286e7cb480a8aa23ff5cad7722b8eacaad545328ceea965012b73630be216"),
    ("fault_scenarios/HB1_LOW_SIDE_SC", 23603,
     "e827ab496623b7486c67a6a4f922dc0cdddb5bcff3cf5eea3b64826a77e9c5ef"),
    ("fault_scenarios/HB2_HIGH_SIDE_SC", 19777,
     "82d35f81cb65a318793748fe7addcf205e8dacd3cd200639c6fac3cb41d11a21"),
    ("fault_scenarios/HB3_HIGH_SIDE_SC", 23895,
     "d38c3e91baf04a2cc63db3d1239c20948e89a882a0d5cc802a9df581e4b43379"),
    ("fault_scenarios/HB1_OVER_TEMP", 49531,
     "e4103969fda756f15699deedf7113886d2bdc06a60e13100768462f3d62c8022"),
    ("fault_scenarios/HB1&2_OVER_TEMP", 100629,
     "a3dd1a10450add407dd6fb0b0f9151fa0e5344a910693437158589f5989e0846"),
    ("fault_scenarios/HB3_OVER_TEMP", 59971,
     "ce3529400801924d4700e6353479749f12a67e8c4a142254c53263c2b2df16a9"),
)
SCENARIO_PINS = {"raw_data/" + n + ".csv": (size, digest)
                 for n, size, digest in SCENARIO_MEMBERS}
SOURCE_PINS.update(SCENARIO_PINS)
TABLE4 = {
    "Ia": [350, 651, 503.61, 72.87], "Ib": [355, 647, 489.44, 79.99],
    "VDC": [-85.53, 31.77, -19.76, 5.97], "IDC": [488, 517, 506.52, 1.36],
    "T1": [7.39, 32.67, 14.71, 5.95], "T2": [8.37, 24.54, 13.58, 2.88],
    "T3": [9.1, 28.64, 14.59, 2.85], "VD": [-85.53, 56.21, -10.58, 5.71],
}
DEPS = {
    algorithm_model: (
        "src/oeal/algorithm_model.py",
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    ),
    paper_source: (
        "src/oeal/paper_source.py",
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    ),
}
CLASS_COUNTS = dict(zip(
    (f"F{i}" for i in range(9)), (4295, 692, 1122, 407, 341, 412, 854, 1735, 1034),
    strict=True,
))
RAW_FIELDS = ("Ia", "Ib", "VDC", "IDC", "T1", "T2", "T3", "VD")
ANCHOR = (
    "Data article Table 3, original conversion script in the pinned dataset: ADC 10-bit "
    "5 V full scale; current standard sensitivity 0.1 V/A with 2.5 V offset, "
    "alternative Arduino current slope 0.074 A/count and zero 512; voltage "
    "from standard current conversion times 100 ohms. NTC log resistance from "
    "10k divider and Steinhart-Hart coefficients A 0.0012666, B 0.00023661, "
    "C 0.000000096094. Features: DC voltage times alternate DC current, "
    "author AC surrogate driver voltage times phase-current sum, signed-denominator "
    "phase imbalance, normalization by alternate DC current, maximum temperature spread. "
    "Host log/absolute-value/sorting operations remain outside the scalar compiler."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_bytes(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected exact regular author archive")
    with path.open("rb") as reader:
        raw = reader.read(ARCHIVE_BYTES + 1)
    if (
        len(raw) != ARCHIVE_BYTES or sha(raw) != ARCHIVE_SHA
        or hashlib.md5(raw).hexdigest() != ARCHIVE_MD5
    ):
        raise ValueError("Archive identity mismatch")
    return raw


def archive_members(raw):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        members = z.infolist()
        names = [m.filename for m in members]
        if len(members) != 34 or len(set(names)) != len(names):
            raise ValueError("Unexpected archive inventory")
        if sum(m.file_size for m in members) != 5684647:
            raise ValueError("Uncompressed byte count mismatch")
        for m in members:
            p = PurePosixPath(m.filename)
            if p.is_absolute() or ".." in p.parts or not m.filename.startswith(ROOT):
                raise ValueError("Unsafe archive member")
        if z.testzip() is not None:
            raise ValueError("Archive CRC mismatch")
        data = {}
        for name, (size, digest) in SOURCE_PINS.items():
            member = z.getinfo(ROOT + name)
            if member.is_dir() or member.file_size != size:
                raise ValueError("Archive member size mismatch")
            b = z.read(member)
            if sha(b) != digest:
                raise ValueError("Archive member hash mismatch")
            data[name] = b
        return data


def build_model(name, inputs, equations, parameters=None):
    for mod, (rel, digest) in DEPS.items():
        p = REPO / rel
        if Path(mod.__file__).resolve() != p.resolve() or sha(p.read_bytes()) != digest:
            raise ValueError("OEAL source pin mismatch")
    raw = ANCHOR.encode()
    anchor = {"page": 1, "start": 0, "end": len(ANCHOR), "sha256": sha(raw)}
    source = {
        "schema": "oeal.paper-source/1",
        "citation": DOI + "; Table3 and exact author archive conversion-script transcription",
        "source_kind": "transcription",
        "source_sha256": sha(raw), "extractor": "utf8",
        "pages": [{"page": 1, "text": ANCHOR, "sha256": sha(raw)}],
    }
    spec = {
        "schema": "oeal.algorithm-spec/1", "id": name, "source_sha256": sha(raw),
        "period_s": 0.1, "assumptions": [
            "Static feature replay, not control or plant simulation.",
            "All ports normalized to one unit of the relevant count/current/voltage/temp/power.",
            "Nominal 10 Hz index only; raw file has no measurement timestamp.",
            "Host checks domain, calculates log resistance/absolute numerator and extrema.",
        ],
        "inputs": {i: "1" for i in inputs},
        "parameters": {
            k: {"unit": "1", "value": v} for k, v in (parameters or {}).items()
        },
        "states": {},
        "equations": [
            {"name": k, "unit": "1", "expr": expr, "anchor": anchor}
            for k, expr in equations
        ],
        "outputs": {k: k for k, _ in equations}, "updates": {},
    }
    return algorithm_model.compile_model(spec, source)


def build_models():
    axes = ("ia", "ib", "idc")
    eq = [(i + "_std", f"({i}*5/1023-2.5)/0.1") for i in axes]
    eq += [(i + "_alt", f"0.074*({i}-512)") for i in axes]
    eq += [("vdc_out", "(vdc*5/1023-2.5)/0.1*100"),
           ("vd_out", "(vd*5/1023-2.5)/0.1*100")]
    eq += [(f"temp{i}", f"1/(c0+c1*l{i}+c3*l{i}**3)-273.15") for i in range(1, 4)]
    eq += [("power_dc", "vdc_out*idc_alt"), ("power_ac", "vd_out*(ia_alt+ib_alt)")]
    base = build_model("bacha-raw-conversion", ["ia", "ib", "idc", "vdc", "vd", "l1", "l2", "l3"],
                       eq, {"c0": .0012666, "c1": .00023661, "c3": .000000096094})
    ratios = build_model(
        "bacha-current-ratios", ["numer", "denom"], [("ratio", "numer/denom")]
    )
    spread = build_model(
        "bacha-temperature-spread", ["hi", "lo"], [("spread", "hi-lo")]
    )
    return base, ratios, spread


def guard_adc(values):
    if len(values) != 8 or any(not math.isfinite(v) or int(v) != v for v in values):
        raise ValueError("Noninteger or nonfinite ADC code")
    if any(not 0 <= v <= 1023 for v in values):
        raise ValueError("ADC range violation")
    if any(not 0 < v < 1023 for v in values[4:7]):
        raise ValueError("NTC endpoint has undefined logarithm")


def ratio_or_none(model, numer, denom):
    if not math.isfinite(numer) or not math.isfinite(denom):
        raise ValueError("Nonfinite ratio input")
    if denom == 0:
        return None
    return model.step({"numer": numer, "denom": denom})["outputs"]["ratio"]


def read_csv(b):
    r = csv.DictReader(io.StringIO(b.decode("utf-8")))
    if r.fieldnames is None or len(r.fieldnames) != len(set(r.fieldnames)):
        raise ValueError("Missing or duplicate CSV headers")
    return list(r)


def raw_matrix(rows, processed_rows):
    if len(rows) != 10892 or len(processed_rows) != len(rows):
        raise ValueError("Unexpected data row count")
    vals, labels = [], []
    for r, p in zip(rows, processed_rows, strict=True):
        v = [int(r[k]) for k in RAW_FIELDS]
        guard_adc(v)
        if r["FDD"] != p["FDD"] or any(float(r[k]) != float(p[k]) for k in ("Ia", "Ib", "IDC")):
            raise ValueError("Raw/processed row identity discrepancy")
        vals.append(v)
        labels.append(r["FDD"])
    if {k: labels.count(k) for k in set(labels)} != CLASS_COUNTS:
        raise ValueError("Publication class count mismatch")
    return np.asarray(vals, dtype=float), np.asarray(labels)


def acquisition_time_audit(members, a, labels):
    result = {}
    for i, path in enumerate(SCENARIO_PINS):
        millis, adc = [], []
        for line in members[path].decode("ascii").splitlines():
            stamp, values = line.split(" -> ")
            t = datetime.strptime(stamp, "%H:%M:%S.%f")
            millis.append(1000*(3600*t.hour+60*t.minute+t.second)+t.microsecond//1000)
            adc.append([int(x) for x in values.split()])
        klass = f"F{i}"
        if not np.array_equal(a[labels == klass], np.asarray(adc)):
            raise ValueError("Original acquisition log does not match combined ADC rows")
        dt = np.diff(millis)
        result[klass] = {
            "rows": len(adc), "sample_intervals": len(dt), "min_interval_ms": int(dt.min()),
            "max_interval_ms": int(dt.max()), "median_interval_ms": float(np.median(dt)),
            "duplicate_intervals": int((dt == 0).sum()), "reverse_intervals": int((dt < 0).sum()),
            "outside_90_to_110_ms": int(((dt < 90) | (dt > 110)).sum()),
            "raw_adc_exact_match_to_combined": True,
        }
    return result


def native_features(a, base, ratio, spread):
    keys = (
        "Ia_original", "Ia_arduino", "Ib_original", "Ib_arduino",
        "IDC_original", "IDC_arduino", "VDC", "VD", "T1", "T2", "T3",
        "Power_DC", "Power_AC", "Current_Imbalance", "Ia_Normalized", "Ib_Normalized",
        "Temp_Diff_Max",
    )
    outputs = {k: [] for k in keys}
    invalid = {k: 0 for k in ("Current_Imbalance", "Ia_Normalized", "Ib_Normalized")}
    for v in a:
        guard_adc(v)
        ia, ib, vdcb, idc, t1, t2, t3, vdb = map(float, v)
        l1, l2, l3 = [math.log(10000 / (1023/t - 1)) for t in (t1, t2, t3)]
        o = base.step(dict(ia=ia, ib=ib, idc=idc, vdc=vdcb, vd=vdb,
                           l1=l1, l2=l2, l3=l3))["outputs"]
        i, j, d = o["ia_alt"], o["ib_alt"], o["idc_alt"]
        t = [o["temp1"], o["temp2"], o["temp3"]]
        derived = {
            "Current_Imbalance": ratio_or_none(ratio, abs(i-j), (i+j)/2),
            "Ia_Normalized": ratio_or_none(ratio, i, d),
            "Ib_Normalized": ratio_or_none(ratio, j, d),
        }
        for key, val in derived.items():
            if val is None:
                invalid[key] += 1
                derived[key] = math.nan
        array = (
            o["ia_std"], i, o["ib_std"], j, o["idc_std"], d, o["vdc_out"], o["vd_out"],
            *t, o["power_dc"], o["power_ac"], *derived.values(),
            spread.step({"hi": max(t), "lo": min(t)})["outputs"]["spread"],
        )
        for key, val in zip(keys, array, strict=True):
            outputs[key].append(val)
    return {k: np.asarray(v) for k, v in outputs.items()}, invalid


def independent_features(a):
    ia, ib, vdc, idc, t1, t2, t3, vd = a.T
    def standard(x):
        return (x/1023*5-2.5)*10
    def alt(x):
        return (x-512)*.074
    def temp(x):
        log_r = np.log(1e4*x/(1023-x))
        return 1/(.0012666+.00023661*log_r+.000000096094*log_r**3)-273.15
    i, j, d = alt(ia), alt(ib), alt(idc)
    v, driver = standard(vdc)*100, standard(vd)*100
    t = np.stack([temp(t1), temp(t2), temp(t3)])
    with np.errstate(divide="ignore", invalid="ignore"):
        return {
            "Ia_original": standard(ia), "Ia_arduino": i, "Ib_original": standard(ib),
            "Ib_arduino": j, "IDC_original": standard(idc), "IDC_arduino": d,
            "VDC": v, "VD": driver, "T1": t[0], "T2": t[1], "T3": t[2],
            "Power_DC": v*d, "Power_AC": driver*(i+j),
            "Current_Imbalance": np.abs(i-j)/((i+j)/2),
            "Ia_Normalized": i/d, "Ib_Normalized": j/d, "Temp_Diff_Max": np.ptp(t, axis=0),
        }


def compare(a, b, label):
    fa, fb = np.isfinite(a), np.isfinite(b)
    if not np.array_equal(fa, fb):
        raise ValueError(f"Finite-domain mismatch: {label}")
    delta = float(np.max(np.abs(a[fa]-b[fa]))) if np.any(fa) else 0.0
    if delta > 1e-8:
        raise ValueError(f"Numerical mismatch: {label}: {delta}")
    return {"finite_rows": int(fa.sum()), "nonfinite_rows": int((~fa).sum()),
            "max_abs_delta": delta}


def processed_col(rows, k):
    return np.asarray([float(p[k]) if p[k] else math.nan for p in rows])


def time_features(c, labels, rows):
    boundary = np.flatnonzero(labels[1:] != labels[:-1])+1
    result = {}
    for voltage, prefix in ((c["VDC"], "VDC"), (c["IDC_arduino"], "IDC")):
        delta = np.r_[np.nan, np.diff(voltage)/.1]
        avg = np.r_[np.full(9, np.nan), np.convolve(voltage, np.ones(10)/10, mode="valid")]
        result[prefix] = {
            "rate": compare(delta, processed_col(rows, prefix+"_RateOfChange"), prefix+" rate"),
            "moving_average": compare(
                avg, processed_col(rows, prefix+"_MovingAvg"), prefix+" rolling"
            ),
            "class_boundary_rate_rows": int(len(boundary)),
            "cross_class_moving_average_rows": int(sum(
                any(labels[i-9:i+1] != labels[i]) for i in range(9, len(labels))
            )),
        }
    ts = np.arange(len(labels))*.1
    result["timestamp"] = compare(ts, processed_col(rows, "Timestamp"), "timestamp")
    return result


def render(path):
    members = archive_members(source_bytes(path))
    rows = read_csv(members["raw_data/dataset_CSV.csv"])
    processed = read_csv(members["processed_data/converted_dataset.csv"])
    a, labels = raw_matrix(rows, processed)
    models = build_models()
    c, invalid = native_features(a, *models)
    numeric = independent_features(a)
    compar = {}
    for k, y in c.items():
        p = processed_col(processed, k)
        for classifier in (np.isposinf, np.isneginf, np.isnan):
            if not np.array_equal(classifier(p), classifier(numeric[k])):
                raise ValueError("Author/reference nonfinite class mismatch")
        compar[k] = {
            "independent": compare(y, numeric[k], k+" independent"),
            "author_processed": compare(y, p, k+" published"),
        }
    v = c["VDC"]
    stats = {}
    for k in ("Ia", "Ib", "VDC", "IDC", "T1", "T2", "T3", "VD"):
        p = processed_col(processed, k)
        stats[k] = [float(np.min(p)), float(np.max(p)), float(np.mean(p)), float(np.std(p, ddof=1))]
    if any([round(x, 2) for x in stats[k]] != TABLE4[k] for k in TABLE4):
        raise ValueError("Paper Table4 rounded summary mismatch")
    # Preserve scientific and safety boundaries: no fitted detector, no inferred calibration.
    return {
        "schema": "oeal.bacha-inverter-data-diagnostic/1", "reference_oeal_commit": BASE,
        "paper_doi": DOI, "dataset_doi": DATASET,
        "dataset_license": "CC BY 4.0", "paper_license": "CC BY-NC 4.0",
        "paper_edition": "VOR HTML Table2-4; PDF binary unverified",
        "source_archive": {"bytes": ARCHIVE_BYTES, "sha256": ARCHIVE_SHA, "md5": ARCHIVE_MD5,
                           "member_count": 34},
        "used_source_members": {k: {"bytes": n, "sha256": h} for k, (n, h) in SOURCE_PINS.items()},
        "rows": len(rows), "class_counts": CLASS_COUNTS,
        "compiler_descriptions": [m.description for m in models],
        "feature_comparison": compar, "invalid_ratio_rows": invalid,
        "time_features": time_features(c, labels, processed),
        "original_acquisition_timestamps": acquisition_time_audit(members, a, labels),
        "table4_statistics_min_max_mean_sample_std": stats,
        "table4_rounded_summary_matches": True,
        "physical_scope": {
            "negative_dc_voltage_rows": int((v < 0).sum()),
            "nominal_14_to_16_v_rows": int(((v >= 14) & (v <= 16)).sum()),
            "negative_dc_power_rows": int((c["Power_DC"] < 0).sum()),
            "negative_signed_imbalance_rows": int((c["Current_Imbalance"] < 0).sum()),
            "nominal_dc_bus_V": 15,
            "dc_voltage_calibration_confirmed": False,
            "ntc_metadata_conflict": "sensor_specs.csv says 1k; paper and conversion use 10k",
            "ac_power_is_author_surrogate_not_three_phase_power": True,
            "current_calibration_two_inconsistent_scales": True,
            "processed_timestamps_are_synthesized_from_row_index": True,
            "original_acquisition_time_of_day_available": True,
            "one_contiguous_block_per_class": bool(np.sum(labels[1:] != labels[:-1]) == 8),
            "independent_run_holdout_available": False,
        },
        "raw_data_exported": False, "author_code_executed": False,
        "native_dynamic_simulation_verified": False, "independent_hardware_verified": False,
        "full_scientific_acceptance": False,
    }


def json_bytes(x):
    return (json.dumps(x, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()


def run(archive, out, *, verify_only=False):
    target = Path(out)
    if verify_only:
        if not target.is_dir() or target.is_symlink():
            raise ValueError("Missing or linked output directory")
    elif target.exists() or target.is_symlink():
        raise ValueError("Output exists")
    result = json_bytes(render(Path(archive)))
    receipt = json_bytes({"schema": "oeal.bacha-data-receipt/1", "source_doi": DATASET,
                          "reference_oeal_commit": BASE,
                          "artifacts": {"result.json": {
                              "bytes": len(result), "sha256": sha(result)}}
                          })
    files = {"result.json": result, "receipt.json": receipt}
    if verify_only:
        if set(files) != {p.name for p in target.iterdir()}:
            raise ValueError("Unexpected receipt inventory")
        for name, data in files.items():
            p = target/name
            if not p.is_file() or p.is_symlink() or p.read_bytes() != data:
                raise ValueError("Receipt replay mismatch")
    else:
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            stage = Path(tmp)/"result"
            stage.mkdir()
            for name, data in files.items():
                (stage/name).write_bytes(data)
            if target.exists() or target.is_symlink():
                raise ValueError("Output exists")
            stage.rename(target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    try:
        run(args.archive, args.out, verify_only=args.verify_only)
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
