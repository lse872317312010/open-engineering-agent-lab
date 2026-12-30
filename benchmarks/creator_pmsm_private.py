"""CREATOR PMSM private, noncommercial no-load measurement/model diagnostic.

Operator provides exact local CC BY-NC 4.0 files. No raw or fitted tables,
network, author code, JMAG, FEA or equipment control. Aggregate results only;
not a grant of commercial rights. Trusted checkout/private output required.
"""

import argparse
import csv
import hashlib
import io
import json
import math
import stat
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

import numpy as np

from oeal import transforms
from oeal.models import pmsm

BASE = "6fa721e0b65d97e465d37c390f553f6ec1617ab6"
REPO = Path(__file__).resolve().parents[1]
DOI = "10.3217/sns1d-77m43"
PAPER_DOI = "10.1108/COMPEL-11-2024-0462"
LICENSE_ID = "cc-by-nc-4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by-nc/4.0/"
PINS = {
    pmsm: (
        "src/oeal/models/pmsm.py",
        "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    ),
    transforms: (
        "src/oeal/transforms.py",
        "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    ),
}
ARCHIVE = "PM_synchronous_motor.zip"
PAPER = "CREATOR_Machine_Data_2024-11-04.pdf"
README = "README.md"
METADATA = "metadata.json"
SOURCES = {
    ARCHIVE: (
        12555471,
        "04bf59f344a04b76a7c3907ee032ab9f",
        "dc4b98c0f787d61008d3ef9fa17617c800eeb9fd9409301ad0cc1b8aa74f00ef",
    ),
    PAPER: (
        2088845,
        "8323104b23febb59d3c514c7bc46270e",
        "9b39065969b80c87a3605cd56a860ae70e5a9e747f405fb9b37dc8e83dd25003",
    ),
    README: (
        892,
        "bcd3ad71aaa3a8c3b12aa8dc67946909",
        "b8e378d815dbe6fe566907216d06a90e63b6fc014588e16e52afa5a936629f3a",
    ),
}
ZIP_ROOT = "PM_synchronous_motor/"
NOLOAD = "Measurement_results/No_load_tests/"
GENERAL = "PMSM_general_specification.csv"
ELECTRICAL = "Design_parameters/Electrical_parameters/Electrical_properties_of_PMSM.csv"
EQUIVALENT = (
    "Measurement_results/Equivalent_circuit_parameters/Equivalent_circuit_parameters_PMSM.csv"
)
MEMBERS_USED = (
    "README.md",
    GENERAL,
    ELECTRICAL,
    EQUIVALENT,
    NOLOAD + "Back_emf.csv",
    NOLOAD + "Cogging_torque.csv",
    NOLOAD + "M20231005.csv",
    NOLOAD + "M20231017.csv",
    NOLOAD + "M20231018.csv",
    NOLOAD + "No_load_iron_losses.csv",
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def md5(raw):
    return hashlib.md5(raw).hexdigest()


def validate_metadata(raw):
    """Metadata counters may vary, but the record, rights and file pins may not."""
    m = json.loads(raw)
    try:
        version = str(m["metadata"]["version"])
        right = m["metadata"]["rights"]
        rights_ok = len(right) == 1 and right[0]["id"] == LICENSE_ID
        rights_ok = rights_ok and right[0]["props"]["url"] == LICENSE_URL
        ok = (
            m["id"] == "sns1d-77m43"
            and m["pids"]["doi"]["identifier"] == DOI
            and version == "1"
            and m["metadata"]["publication_date"] == "2024-11-04"
            and rights_ok
            and m["access"]["files"] == "public"
            and m["is_published"] is True
        )
        entries = m["files"]["entries"]
        ok = ok and set(entries) == set(SOURCES)
        for name, (length, checksum, _) in SOURCES.items():
            ok = ok and entries[name]["checksum"] == "md5:" + checksum
            ok = ok and entries[name]["size"] == length
    except (KeyError, TypeError, IndexError):
        ok = False
    if not ok:
        raise ValueError("Official metadata record, rights or file identity mismatch")
    return {
        "metadata_sha256": sha(raw),
        "license_id": LICENSE_ID,
        "version": "1",
        "rights_url": LICENSE_URL,
        "publication_date": "2024-11-04",
    }


def read_sources(source_root):
    for module, (relative, digest) in PINS.items():
        path = REPO / relative
        if Path(module.__file__).resolve() != path.resolve() or sha(path.read_bytes()) != digest:
            raise ValueError(f"OEAL native module pin mismatch: {module.__name__}")
    root = Path(source_root)
    result = {}
    for name, identity in SOURCES.items():
        p = root / name
        if not p.is_file() or p.is_symlink() or p.stat().st_size != identity[0]:
            raise ValueError(f"Missing, linked or wrong size exact CREATOR source: {name}")
        raw = p.read_bytes()
        if (len(raw), md5(raw), sha(raw)) != identity:
            raise ValueError(f"CREATOR source digest mismatch: {name}")
        result[name] = raw
    m = root / METADATA
    if not m.is_file() or m.is_symlink() or m.stat().st_size > 2_000_000:
        raise ValueError("Missing, linked or unbounded official metadata")
    meta = validate_metadata(m.read_bytes())
    if b"CC BY-NC 4.0" not in result[README]:
        raise ValueError("Outer license mismatch")
    return result, meta


def validate_archive(z):
    info = z.infolist()
    names = [i.filename for i in info]
    if len(names) != 132 or len(set(names)) != 132:
        raise ValueError("Wrong ZIP member inventory")
    if sum(i.file_size for i in info) != 18055887 or max(i.file_size for i in info) > 4300000:
        raise ValueError("Wrong ZIP size inventory")
    for i in info:
        name = PurePosixPath(i.filename)
        if (
            name.is_absolute()
            or ".." in name.parts
            or "\\" in i.filename
            or stat.S_ISLNK(i.external_attr >> 16)
            or i.flag_bits & 1
            or not i.filename.startswith(ZIP_ROOT)
        ):
            raise ValueError("Unsafe ZIP member")
    if z.testzip() is not None:
        raise ValueError("Archive CRC mismatch")
    for name in MEMBERS_USED:
        if ZIP_ROOT + name not in names:
            raise ValueError(f"Missing required ZIP member: {name}")
    if b"CC BY-NC 4.0" not in z.read(ZIP_ROOT + "README.md"):
        raise ValueError("Inner license mismatch")
    return {
        "archive_members": len(info),
        "uncompressed_bytes": sum(i.file_size for i in info),
        "safe_inventory_crc_ok": True,
        "used_members": {
            n: {"bytes": len(z.read(ZIP_ROOT + n)), "sha256": sha(z.read(ZIP_ROOT + n))}
            for n in MEMBERS_USED
        },
    }


def table(z, name):
    v = np.genfromtxt(io.BytesIO(z.read(ZIP_ROOT + name)), delimiter=",", skip_header=1)
    if not np.isfinite(v).all():
        raise ValueError(f"Nonfinite measured table: {name}")
    return v


def parameters(z, name):
    rows = csv.DictReader(io.StringIO(z.read(ZIP_ROOT + name).decode()))
    return {r["Parameter"]: r["Value"] for r in rows if r["Parameter"]}


def metric(err):
    err = np.asarray(err)
    return {
        "rmse": float(np.sqrt(np.mean(err**2))),
        "mae": float(np.mean(abs(err))),
        "max_abs": float(np.max(abs(err))),
    }


def fundamental_peak(angle, y):
    coef = np.linalg.lstsq(np.c_[np.cos(angle), np.sin(angle), np.ones(len(angle))], y, rcond=None)[
        0
    ]
    return np.hypot(coef[0], coef[1]).tolist()


def phase_order(angle_train, abc_train, amp, phi):
    """Select phase sequence on training vectors only; no held-out observations."""
    shifts = np.array([0.0, -2 * math.pi / 3, 2 * math.pi / 3])
    errors = {
        str(d): metric(amp * np.cos(angle_train[:, None] - phi + d * shifts) - abc_train)
        for d in (1, -1)
    }
    return min((1, -1), key=lambda d: errors[str(d)]["rmse"]), errors


def native_fundamental(angle, amplitude, phi, order):
    """OEAL native transform vs independent analytic phase projection."""
    shifts = np.array([0.0, -2 * math.pi / 3, 2 * math.pi / 3])
    native = np.asarray(
        [
            transforms.inverse_clarke(
                *transforms.inverse_park(0.0, amplitude, float(order * (theta - phi) - math.pi / 2))
            )
            for theta in angle
        ]
    )
    independent = amplitude * np.cos(order * (angle[:, None] - phi) + shifts)
    return native, independent


def back_emf(z, motor, source_peak):
    n = 2000.0
    wm = n * 2 * math.pi / 60
    we = motor.pole_pairs * wm
    # No-load electrical consistency only; not actual converter/drive simulation.
    eq = pmsm.state_derivative(
        pmsm.PMSMState(0.0, 0.0, wm, 0.0),
        pmsm.PMSMInput(0.0, we * motor.flux_linkage_wb, 0.0),
        motor,
    )
    if abs(eq.id_a) > 1e-12 or abs(eq.iq_a) > 1e-12:
        raise RuntimeError("Open circuit equilibrium regression")
    x = table(z, NOLOAD + "Back_emf.csv")
    if x.shape != (7681, 4) or not np.all(np.diff(x[:, 0]) > 0):
        raise ValueError("Wrong back-EMF sample inventory or angle order")
    angle = x[:, 0] * math.pi / 180 * motor.pole_pairs
    abc = x[:, 1:]
    train = x[:, 0] < 180
    test = ~train
    if sum(train) != 3840 or sum(test) != 3841:
        raise ValueError("Wrong train/holdout angle split")
    u = abc[train, 0]
    m = np.c_[np.cos(angle[train]), np.sin(angle[train]), np.ones(sum(train))]
    c = np.linalg.lstsq(m, u, rcond=None)[0]
    amp = float(math.hypot(c[0], c[1]))
    phi = math.atan2(c[1], c[0])
    direction, train_errors = phase_order(angle[train], abc[train], amp, phi)
    results = {}
    for name, amplitude in {
        "table_psi": we * motor.flux_linkage_wb,
        "table_e0": source_peak,
        "train_u_only_fit": amp,
    }.items():
        for order in (1, -1):
            native, ref = native_fundamental(angle[test], amplitude, phi, order)
            delta = float(np.max(abs(native - ref)))
            if delta > 1e-10:
                raise RuntimeError("Native transform parity regression")
            results[name + f"_order_{order:+d}"] = {
                "phase_order_selected_using_train": order == direction,
                "holdout_voltage_error_V": metric(native - abc[test]),
                "rmse_per_phase_V": np.sqrt(np.mean((native - abc[test]) ** 2, axis=0)).tolist(),
                "native_vs_independent_max_V": delta,
            }
    # Independent 6k±1 harmonic diagnostic only; fitted coefficient table stays in memory.
    orders = (1, 5, 7, 11, 13, 17, 19)
    shifts = np.array([0.0, -2 * math.pi / 3, 2 * math.pi / 3])

    def harmonics(q):
        return np.column_stack([f(k * q) for k in orders for f in (np.cos, np.sin)])

    h = np.linalg.lstsq(harmonics(angle[train]), u, rcond=None)[0]
    harm = np.column_stack([harmonics(angle[test] + direction * s) @ h for s in shifts])
    harm_metric = metric(harm - abc[test])
    if (
        direction != -1
        or abs(results["table_psi_order_-1"]["holdout_voltage_error_V"]["rmse"] - 6.954075815681538)
        > 1e-8
        or abs(harm_metric["rmse"] - 0.5584890393128575) > 1e-8
    ):
        raise RuntimeError("Scoped measured source replay regression")
    return {
        "rows": len(x),
        "train_u_rows": int(train.sum()),
        "holdout_rows": int(test.sum()),
        "holdout_kind": "second electrical cycle of same measured recording, not new experiment",
        "table_e0_peak_V": source_peak,
        "table_psi_predicted_peak_V": we * motor.flux_linkage_wb,
        "paper_prose_peak_V": 47.5,
        "training_fundamental_peak_V_by_phase": fundamental_peak(angle[train], abc[train]),
        "holdout_fundamental_peak_V_by_phase": fundamental_peak(angle[test], abc[test]),
        "phase_order_selected_on_training": direction,
        "phase_order_training_error_V": train_errors,
        "native_fundamental_variants": results,
        "harmonic_diagnostic": {
            "orders": list(orders),
            "holdout_voltage_error_V": harm_metric,
            "rmse_per_phase_V": np.sqrt(np.mean((harm - abc[test]) ** 2, axis=0)).tolist(),
            "not_native_flux_map": True,
        },
        "open_circuit_did_diq_A_s": [eq.id_a, eq.iq_a],
    }


def no_load_audit(z):
    outside05 = table(z, NOLOAD + "M20231005.csv")
    outside17 = table(z, NOLOAD + "M20231017.csv")
    inside = table(z, NOLOAD + "M20231018.csv")
    iron = table(z, NOLOAD + "No_load_iron_losses.csv")
    if not all(q.shape == (16, 2) for q in (outside05, outside17, inside, iron)):
        raise ValueError("Wrong no-load test inventory")
    if (
        np.max(abs(inside[:, 0] - outside05[:, 0])) >= 0.2
        or np.max(abs(inside[:, 0] - outside17[:, 0])) >= 0.2
        or np.max(abs(iron[:, 0] * 30 - inside[::-1, 0])) >= 0.2
    ):
        raise ValueError("No-load speed rows not aligned")
    loss = {}
    for name, friction in {
        "outside05": outside05[:, 1],
        "outside17": outside17[:, 1],
        "outside_mean": 0.5 * (outside05[:, 1] + outside17[:, 1]),
    }.items():
        pred = ((inside[:, 1] - friction) * inside[:, 0] * 2 * math.pi / 60)[::-1]
        loss[name] = {"error_to_author_calculated_W": metric(pred - iron[:, 1])}
    cog = table(z, NOLOAD + "Cogging_torque.csv")
    if cog.shape != (240001, 2):
        raise ValueError("Wrong cogging sample inventory")
    return {
        "iron_loss_rows": 16,
        "iron_loss_calculated_not_measured": True,
        "author_processing_unresolved_variants": loss,
        "cogging": {
            "rows": len(cog),
            "half_peak_to_peak_Nm": float(np.ptp(cog[:, 1]) / 2),
            "min_Nm": float(min(cog[:, 1])),
            "max_Nm": float(max(cog[:, 1])),
            "table_peak_Nm": 0.0357,
        },
    }


def render(source_root):
    sources, metadata = read_sources(source_root)
    with zipfile.ZipFile(io.BytesIO(sources[ARCHIVE])) as z:
        inventory = validate_archive(z)
        g = parameters(z, GENERAL)
        e = parameters(z, ELECTRICAL)
        p = parameters(z, EQUIVALENT)
        pairs = round(float(e["Nominal frequency"]) * 60 / float(g["Rated speed"]))
        if pairs != 2:
            raise ValueError("Wrong pole-pair mapping")
        motor = pmsm.MotorParameters(
            float(p["Stator phase resistance (Rs)"]),
            float(p["Stator inductance d-axis (Ld)"]),
            float(p["Stator inductance q-axis (Lq)"]),
            float(p["Magnet flux linkage (?_pm)"]),
            pairs,
            float(g["Moment of inertia"]),
            0.0,
        )
        emf = back_emf(z, motor, float(p["Fundamental back emf at 2000 rpm (E0)"]))
        loss = no_load_audit(z)
    return {
        "schema": "oeal.creator-private-no-load-diagnostic/1",
        "reference_oeal_commit": BASE,
        "paper_doi": PAPER_DOI,
        "dataset_doi": DOI,
        "rights": metadata,
        "scope": "Private noncommercial research, aggregate diagnostic only.",
        "paper_version": "Exact deposited 2024-11-04 author manuscript, 17 pages; not VOR.",
        "source_hashes": {k: dict(bytes=n, md5=m, sha256=s) for k, (n, m, s) in SOURCES.items()},
        "archive": inventory,
        "model_mapping": {
            "pole_pairs": pairs,
            "Rs": "LCR measurement",
            "Ld_Lq": "JMAG FEA",
            "psi": "author equivalent-circuit table",
            "J": "author general specification",
            "viscous_friction": "omitted; open-circuit electrical check only",
        },
        "back_emf": emf,
        "no_load_audit": loss,
        "raw_or_fitted_tables_exported": False,
        "flux_map_present": False,
        "author_JMAG_executed": False,
        "native_closed_loop_verified": False,
        "independent_hardware_verified": False,
        "scientific_acceptance": False,
        "commercial_use_authorized": False,
    }


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def run(source_root, out, *, noncommercial_research=False, verify_only=False):
    if not noncommercial_research:
        raise ValueError("Explicit private noncommercial research acknowledgement required")
    target = Path(out)
    if not verify_only and (target.exists() or target.is_symlink()):
        raise ValueError("Output directory already exists")
    if verify_only and (not target.is_dir() or target.is_symlink()):
        raise ValueError("Missing or linked output directory")
    report = render(source_root)
    result = json_bytes(report)
    receipt = json_bytes(
        {
            "schema": "oeal.creator-private-receipt/1",
            "source_doi": DOI,
            "reference_oeal_commit": BASE,
            "private_noncommercial_research_only": True,
            "artifacts": {"result.json": {"bytes": len(result), "sha256": sha(result)}},
        }
    )
    files = {"result.json": result, "receipt.json": receipt}
    if verify_only:
        if {p.name for p in target.iterdir()} != set(files):
            raise ValueError("Unexpected receipt inventory")
        for name, data in files.items():
            p = target / name
            if not p.is_file() or p.is_symlink() or p.read_bytes() != data:
                raise ValueError(f"Receipt replay mismatch: {name}")
    else:
        with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
            stage = Path(tmp) / "result"
            stage.mkdir()
            for name, data in files.items():
                (stage / name).write_bytes(data)
            if target.exists() or target.is_symlink():
                raise ValueError("Output directory already exists")
            stage.rename(target)
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--noncommercial-research", action="store_true", required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    try:
        run(
            args.source_root,
            args.out,
            noncommercial_research=args.noncommercial_research,
            verify_only=args.verify_only,
        )
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
