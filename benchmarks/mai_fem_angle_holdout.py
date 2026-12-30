"""Mai author FEM flux/torque angular holdout; not ILC/NN or hardware reproduction.

Requires four exact CC BY 4.0 local author files and optional SciPy MAT reader.
Native OEAL transform, linear nominal torque comparator and compiled flux
voltage algebra are reused; no full angle-dependent native plant is claimed.
"""

import argparse
import csv
import hashlib
import io
import json
import math
import tempfile
from pathlib import Path

import numpy as np

from oeal import algorithm_model, paper_source, transforms
from oeal.models import pmsm

BASE = "46b511415fd904e5054ecfff65e4a0d7566b7e4e"
MAT = "Flux_Toruqe_Maps_Matlab.mat"
GAMMA = "GammaDefinition.pdf"
README = "ReadMeData.txt"
CSV = "Psi_d.csv"
SOURCES = {
    MAT: (
        9702772,
        "cc4d954788fe7115684fc0cef4a985cb52573a7ae91ca9bc98e15da1dafd09b1",
        "ba3a4a1cdf55de5abbd78fcdec54aa04",
    ),
    GAMMA: (
        46819,
        "4ce0aa070c88979896ded994f13dcabb72d4aca8909694e078aebfea14fdfb72",
        "785496e5af841fdd80f0adfe1c67e62d",
    ),
    README: (
        796,
        "95ee207918104f85055fef037b77381e690dce52b6d58876edfc77414a07d116",
        "f63824c01642da1c1149586e9189f324",
    ),
    CSV: (
        2793620,
        "d38ddf6d46168557745f476835e435fa1cc80e2f5a197c086d577442195af2ad",
        "d26793b10cd687fcb9c4e48adefe748a",
    ),
}
PINS = {
    "src/oeal/transforms.py": (
        transforms,
        "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    ),
    "src/oeal/algorithm_model.py": (
        algorithm_model,
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    ),
    "src/oeal/paper_source.py": (
        paper_source,
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    ),
    "src/oeal/models/pmsm.py": (
        pmsm,
        "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    ),
}
NOTE = (
    "Mai et al.; Machines 2023,11,784 DOI 10.3390/machines11080784. Derived "
    "transcription of exact online source, PDF binary not acquired.\n"
    "Eq3 and Eq4 state flux derivatives: dpsi_d/dt = ud - Rs*id + we*psi_q; "
    "dpsi_q/dt = uq - Rs*iq - we*psi_d. At fixed dq current and constant "
    "electrical speed, flux is a function of rotor angle, so dpsi/dt=we*dpsi/dtheta. "
    "Rearrange for required voltage. Table 1 Rs=.02 ohm, 8 pole pairs, "
    "nominal bus 330V, max phase current 360A peak.\n"
)
R, POLES, CURRENT_LIMIT = 0.02, 8, 360.0
FIELDS = ("Psid_mat", "Psiq_mat", "Torque_mat")
POINT_FIELDS = ("Gamma_Iphase", "Id", "Iq")
THETA = np.arange(61) * math.tau / 60.0


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_native():
    root = Path(__file__).resolve().parents[1]
    for name, (module, pin) in PINS.items():
        p = root / name
        if Path(module.__file__).resolve() != p or sha(p.read_bytes()) != pin:
            raise ValueError(f"Native source identity mismatch: {name}")


def read_sources(root):
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Missing or linked author source root")
    output = {}
    for k, identity in SOURCES.items():
        p = root / k
        if p.is_symlink() or not p.is_file():
            raise ValueError(f"Missing or linked author source: {k}")
        raw = p.read_bytes()
        if (len(raw), sha(raw), hashlib.md5(raw).hexdigest()) != identity:
            raise ValueError(f"Author file identity mismatch: {k}")
        output[k] = raw
    return output


def get_arrays(files):
    # Select only named numeric arrays. MATLAB table object metadata is not decoded.
    from scipy.io import loadmat

    names = [*POINT_FIELDS, *FIELDS]
    names += [name + "_noDuplicates" for name in names]
    mat = loadmat(
        io.BytesIO(files[MAT]), variable_names=names, verify_compressed_data_integrity=True
    )
    for name in names:
        a = mat[name]
        n = 2295 if name.endswith("_noDuplicates") else 2331
        width = 61 if name.startswith(("Psi", "Torque")) else 2 if name.startswith("Gamma") else 1
        if a.shape != (n, width) or a.dtype.kind != "f" or not np.isfinite(a).all():
            raise ValueError(f"Invalid author numeric matrix: {name}")
    g = mat["Gamma_Iphase"]
    expected = np.array([(a, i) for a in range(-180, 181, 10) for i in range(0, 621, 10)])
    if not np.array_equal(g, expected):
        raise ValueError("Author operating point order differs")
    gamma, im = g.T
    idq = np.column_stack([mat["Id"][:, 0], mat["Iq"][:, 0]])
    converted = np.column_stack([-im * np.sin(np.deg2rad(gamma)), im * np.cos(np.deg2rad(gamma))])
    if np.max(abs(idq - converted)) > 1e-9:
        raise ValueError("Author GammaDefinition axis mismatch")
    # Author drops repeated zero-current points only. Keep raw endpoints and +/-180 duplicates.
    unique_zero = (im != 0) | (np.arange(len(im)) == 0)
    for name in (*POINT_FIELDS, *FIELDS):
        if not np.array_equal(mat[name][unique_zero], mat[name + "_noDuplicates"]):
            raise ValueError(f"Author zero-duplicate representation differs: {name}")
    reader = csv.reader(io.StringIO(files[CSV].decode("utf-8-sig")))
    hdr = next(reader)
    expected_header = ["Time [ms]"] + [
        f"Psi_d [Wb] - Gamma='{int(a)}' im='{int(i)}A'" for a, i in g
    ]
    table = np.asarray(list(reader), dtype=float)
    if hdr != expected_header or table.shape != (61, 2332) or not np.isfinite(table).all():
        raise ValueError("Author CSV format mismatch")
    if not np.allclose(table[:, 0], np.arange(61) * 2.5 / 60, rtol=0, atol=1e-10):
        raise ValueError("Author angular sample time labels mismatch")
    if not np.array_equal(table[:, 1:].T, mat["Psid_mat"]):
        raise ValueError("Author CSV/MAT flux mismatch")
    return mat, idq


def current_guard(magnitude):
    if not math.isfinite(magnitude) or not 0 <= magnitude <= CURRENT_LIMIT:
        raise ValueError("Outside source rated phase-current peak domain")


def basis(theta, derivative=False):
    # Predeclared harmonic order: inspect source 5/7 and 11/13 phase harmonics.
    angle = np.asarray(theta)
    if derivative:
        return np.column_stack(
            [
                np.zeros_like(angle),
                -6 * np.sin(6 * angle),
                6 * np.cos(6 * angle),
                -12 * np.sin(12 * angle),
                12 * np.cos(12 * angle),
            ]
        )
    return np.column_stack(
        [
            np.ones_like(angle),
            np.cos(6 * angle),
            np.sin(6 * angle),
            np.cos(12 * angle),
            np.sin(12 * angle),
        ]
    )


def metrics(error):
    return {"rmse": float(np.sqrt(np.mean(error**2))), "max_abs": float(np.max(abs(error)))}


def compile_voltage():
    digest = sha(NOTE.encode())
    src = paper_source.verify_source(
        {
            "schema": "oeal.paper-source/1",
            "citation": "Mai et al. 2023 "
            "DOI10.3390/machines11080784 Eqs3/4, Table1; derived source transcription",
            "source_kind": "transcription",
            "source_sha256": digest,
            "extractor": "utf8",
            "pages": [{"page": 1, "text": NOTE, "sha256": digest}],
        }
    )
    start = NOTE.index("Eq3")
    anchor = {"page": 1, "start": start, "end": len(NOTE), "sha256": sha(NOTE[start:].encode())}
    spec = {
        "schema": "oeal.algorithm-spec/1",
        "id": "mai-2023-fixed-current-flux-voltage",
        "source_sha256": digest,
        "period_s": 1.0,
        "assumptions": [
            "Stateless voltage algebra; period 1s is compiler convention, not control cadence.",
            "Angle derivative per dimensionless radian, flux units V*s.",
            "Fixed current and specified speed only; no current inversion or plant.",
        ],
        "inputs": {
            "id_a": "A",
            "iq_a": "A",
            "psi_d": "V*s",
            "psi_q": "V*s",
            "dpsi_d": "V*s",
            "dpsi_q": "V*s",
            "omega_e": "1/s",
        },
        "parameters": {"rs": {"unit": "V/A", "value": R}},
        "states": {},
        "equations": [
            {"name": "ud", "unit": "V", "expr": "rs*id_a+omega_e*(dpsi_d-psi_q)", "anchor": anchor},
            {"name": "uq", "unit": "V", "expr": "rs*iq_a+omega_e*(dpsi_q+psi_d)", "anchor": anchor},
        ],
        "outputs": {"ud": "ud", "uq": "uq"},
        "updates": {},
    }
    return algorithm_model.compile_model(spec, src), spec


def replay(files):
    mat, idq = get_arrays(files)
    gamma, im = mat["Gamma_Iphase"].T
    # A phase-angle holdout, not a current operating-point holdout. Canonicalize
    # duplicate operating points only after auditing discrepancies independently.
    canonical = ((gamma < 180) & (im > 0)) | (np.arange(len(im)) == 0)
    use = canonical & (im <= CURRENT_LIMIT)
    rejected = canonical & (im > CURRENT_LIMIT)
    for mag in im[use]:
        current_guard(float(mag))
    for mag in im[rejected]:
        try:
            current_guard(float(mag))
        except ValueError:
            pass
        else:
            raise RuntimeError("Rated-domain negative control failed")
    train = np.arange(0, 60, 2)
    hold = np.arange(1, 60, 2)
    assert not set(train) & set(hold)
    x = basis(THETA[train])
    xt = basis(THETA[hold])
    dx = basis(THETA[hold], True)
    # Closed form orthogonal coefficients independently of least squares.
    gram = x.T @ x
    if max(abs(gram - np.diag(np.diag(gram))).flatten()) > 1e-12:
        raise RuntimeError("Harmonic design not orthogonal")
    y = np.stack([mat[name][use] for name in FIELDS], axis=-1)
    targets = y[:, hold, :]
    fits = {}
    coefficients = []
    parity = 0.0
    endpoints = {}
    for j, name in enumerate(FIELDS):
        a = mat[name]
        z = a[im == 0]
        endpoints[name] = {
            "gamma_duplicate_max": float(np.max(abs(a[gamma == -180] - a[gamma == 180]))),
            "zero_duplicate_max": float(np.max(abs(z - z[0]))),
            "rotor_endpoint_max_all": float(np.max(abs(a[:, 60] - a[:, 0]))),
            "rotor_endpoint_max_rated": float(np.max(abs(a[use, 60] - a[use, 0]))),
        }
        v = y[:, train, j]
        coef = np.linalg.lstsq(x, v.T, rcond=None)[0].T
        ref = (v @ x) / np.diag(gram)
        parity = max(parity, float(np.max(abs(coef - ref))))
        coefficients.append(coef)
        # Last held sample 59 uses author actual endpoint60, not wrap-corrected data.
        interp = (y[:, hold - 1, j] + y[:, hold + 1, j]) / 2.0
        f = coef @ xt.T
        mean = v.mean(axis=1)[:, None]
        target = targets[:, :, j]
        fits[name] = {
            "mean_only": metrics(mean - target),
            "linear": metrics(interp - target),
            "harmonic_6_12": metrics(f - target),
            "harmonic_improves_mean_rows": int(
                np.sum(np.mean((f - target) ** 2, axis=1) < np.mean((mean - target) ** 2, axis=1))
            ),
        }
    pd, pq = (coefficients[j] @ xt.T for j in (0, 1))
    d_pd, d_pq = (coefficients[j] @ dx.T for j in (0, 1))
    # All rated source points and held phases, fixed-speed voltage reconstruction.
    model, spec = compile_voltage()
    theta = THETA[hold]
    w = POLES * 820 * math.tau / 60.0
    native_max = 0.0
    phase_max = 0.0
    peak = 0.0
    violation = 0
    for ap, (di, qi) in enumerate(idq[use]):
        for k, angle in enumerate(theta):
            inp = dict(
                id_a=float(di),
                iq_a=float(qi),
                psi_d=float(pd[ap, k]),
                psi_q=float(pq[ap, k]),
                dpsi_d=float(d_pd[ap, k]),
                dpsi_q=float(d_pq[ap, k]),
                omega_e=w,
            )
            v = model.step(inp)["outputs"]
            vdq = np.array([v["ud"], v["uq"]])
            # Independent complex derivative of stationary flux, native Park.
            flux = complex(inp["psi_d"], inp["psi_q"])
            flux_derivative = complex(inp["dpsi_d"], inp["dpsi_q"])
            stat = (R * complex(di, qi) + w * (flux_derivative + 1j * flux)) * np.exp(1j * angle)
            ref = transforms.park(stat.real, stat.imag, float(angle))
            native_max = max(native_max, float(np.max(abs(vdq - np.asarray(ref)))))
            native_stat = transforms.inverse_park(*vdq, float(angle))
            phase_max = max(phase_max, abs(complex(*native_stat) - stat))
            V = float(np.linalg.norm(vdq))
            peak = max(peak, V)
            violation += int(V > 330 / math.sqrt(3))
    if native_max > 1e-10 or phase_max > 1e-10 or parity > 1e-9:
        raise RuntimeError("Independent arithmetic parity regression")
    # Native nominal constant-L torque only, no angular flux-map state dynamics.
    nominal = pmsm.MotorParameters(R, 106.83e-6, 127.76e-6, 0.0468, POLES, 1.0)
    tq = np.array(
        [
            pmsm.electromagnetic_torque(pmsm.PMSMState(float(d), float(q)), nominal)
            for d, q in idq[use]
        ]
    )
    exact_torque = y[:, :60, 2].mean(axis=1)
    zidx = 0
    return {
        "schema": "oeal.mai.fem-angle-holdout/1",
        "reference_oeal_commit": BASE,
        "doi": "10.3390/machines11080784",
        "dataset_doi": "10.5281/zenodo.7866449",
        "dataset_version": "v1",
        "dataset_license": "CC BY 4.0",
        "source_hashes": {
            k: {"bytes": n, "sha256": h, "md5": m} for k, (n, h, m) in SOURCES.items()
        },
        "native_pins": {k: h for k, (_, h) in PINS.items()},
        "source_html_verified": True,
        "source_pdf_binary_verified": False,
        "source_arrays": {
            "original_operating_points": len(im),
            "author_zero_dedup": 2295,
            "canonical_operating_points": int(canonical.sum()),
            "rated_points": int(use.sum()),
            "out_of_rated_rejected": int(rejected.sum()),
            "angle_samples_with_endpoint": 61,
        },
        "source_time_unit_conflict": (
            "CSV Time [ms] 0..2.5; README says 2.5 seconds; normalize by endpoint only"
        ),
        "coordinate_convention": "Id=-Im*sin(gamma), Iq=Im*cos(gamma); peak current",
        "endpoints_unmodified": endpoints,
        "training_angle_count": len(train),
        "held_angle_count": len(hold),
        "held_points_per_channel": int(use.sum() * len(hold)),
        "angular_holdout": fits,
        "harmonic_fit_independent_parity": parity,
        "compiled_voltage_points": int(use.sum() * len(hold)),
        "compiler_vs_independent_stationary_inverse_max_V": native_max,
        "native_inverse_park_max_V": phase_max,
        "diagnostic_speed_rpm": 820,
        "peak_required_voltage_V": peak,
        "voltage_circle_exceeded_points": violation,
        "nominal_constant_L_torque_vs_source_mean_Nm": metrics(tq - exact_torque),
        "zero_current_source_torque_peak_to_peak_Nm": float(np.ptp(y[zidx, :60, 2])),
        "zero_current_native_nominal_torque_Nm": float(tq[zidx]),
        "voltage_spec": spec,
        "compiler_description": model.description,
        "actual_author_fem_data": True,
        "source_is_measurement": False,
        "author_ilc_nn_reproduced": False,
        "native_closed_loop_verified": False,
        "independent_hardware_verified": False,
        "scientific_acceptance": False,
        "scope": "Angular interpolation holdout at same source current points. "
        "No current-map holdout. "
        "No full angular native flux inversion (existing local models incompatible), "
        "Eq3/4 compiler plus native transforms only; static nominal torque comparator.",
    }


def json_bytes(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def run(source_root, out, verify_only=False):
    target = Path(out)
    if not verify_only and (target.exists() or target.is_symlink()):
        raise ValueError("Output directory must be fresh")
    verify_native()
    result = json_bytes(replay(read_sources(source_root)))
    receipt = json_bytes(
        {
            "schema": "oeal.mai.fem-angle-receipt/1",
            "artifacts": {"result.json": {"bytes": len(result), "sha256": sha(result)}},
        }
    )
    files = {"result.json": result, "receipt.json": receipt}
    if verify_only:
        if target.is_symlink() or not target.is_dir():
            raise ValueError("Missing or linked output directory")
        if {p.name for p in target.iterdir()} != set(files):
            raise ValueError("Unexpected receipt inventory")
        for name, expected in files.items():
            p = target / name
            if p.is_symlink() or not p.is_file() or p.read_bytes() != expected:
                raise ValueError(f"Receipt replay mismatch: {name}")
    else:
        with tempfile.TemporaryDirectory(dir=target.parent) as temp:
            stage = Path(temp) / "result"
            stage.mkdir()
            for name, raw in files.items():
                p = stage / name
                p.write_bytes(raw)
                if p.read_bytes() != raw:
                    raise RuntimeError("Staged bytes differ")
            if target.exists() or target.is_symlink():
                raise ValueError("Output directory must remain fresh")
            stage.rename(target)
    return json.loads(result)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args(argv)
    try:
        run(args.source_root, args.out, args.verify_only)
    except (ImportError, OSError, ValueError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
