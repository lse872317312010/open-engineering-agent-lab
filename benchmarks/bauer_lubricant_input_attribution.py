"""Two measured Bauer heat-up logs: initial state and measured input attribution."""

import argparse
import hashlib
import json
import os
import secrets
import stat
import zipfile
from pathlib import Path

import numpy as np

from benchmarks import bauer_lubricant_validation as v
from benchmarks import jakobeit_stratified as atom

ROOT = Path(__file__).resolve().parents[1]
DOI = v.DOI
ARCHIVE = (54423318, "961f22a78d30058f9d30b98b89320833f680d818be81b5aeaaeb1221a4e94497")
PREFIX = "wave100-bauer-observer-source/"
IDS = (381729, 381730)
PINS = {
    "docs/bauer-lubricant-input-attribution.md":
        "0b1bbd6eb1430bc511d3f42881432b90a4dfc7a6aaeeb0c256d373523dc9a5fa",
    "benchmarks/bauer_lubricant_validation.py":
        "14ebbdad11c2c97b348257c8a03b61eb0efca29c9d20aef4c18c7cefadca0a87",
    "benchmarks/bauer_lubricant_observer.py":
        "894624c1eb407e5cc86fe17b8fa8e70f8c1065d5a47374f0eaf661d5ede79fb0",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def read_selected(archive):
    for rel, pin in PINS.items():
        p = ROOT / rel
        if p.resolve() != p or sha(p.read_bytes()) != pin:
            raise ValueError("reviewed input attribution dependency differs")
    v.base.verify_native()
    raw = v.exact(archive, *ARCHIVE)
    import io

    with zipfile.ZipFile(io.BytesIO(raw)) as z:

        def read_member(name, size, digest):
            q = [x for x in z.infolist() if x.filename == PREFIX + name]
            if len(q) != 1 or q[0].file_size != size:
                raise ValueError("exact reviewed member required")
            b = z.read(q[0])
            if sha(b) != digest:
                raise ValueError("original member identity differs")
            return b

        registry = read_member("registry.json", 24681, v.REGISTRY_SHA)
        j = json.loads(registry)["data"]["latestVersion"]
        if (
            (j["versionNumber"], j["versionMinorNumber"]) != (1, 0)
            or j["datasetPersistentId"] != "doi:10.18419/DARUS-5015"
            or j["license"]["name"] != "CC BY 4.0"
        ):
            raise ValueError("source registry version differs")
        entries = [x for x in j["files"] if x.get("directoryLabel", "").startswith("validation/")]
        if len(entries) != 8 or {x["dataFile"]["id"] for x in entries} != set(v.FILES):
            raise ValueError("original registry validation inventory differs")
        out = {}
        for fid in IDS:
            group, name, size, md5, digest, rows, dt = v.FILES[fid]
            e = next(x for x in entries if x["dataFile"]["id"] == fid)
            d = e["dataFile"]
            if (
                e["directoryLabel"],
                d["originalFileName"],
                d["originalFileSize"],
                d["checksum"],
            ) != ("validation/" + group, name, size, {"type": "MD5", "value": md5}):
                raise ValueError("selected registry source identity differs")
            if dt != 0.025 or group != "heat-up":
                raise ValueError("only matched heat-up cadence admitted")
            b = read_member(f"{fid}.csv", size, digest)
            if hashlib.md5(b).hexdigest() != md5:
                raise ValueError("source registry MD5 differs")
            out[fid] = v.base.parse_csv(b, rows)
    return out


def metric(x):
    return dict(
        end_K=x[-1].tolist(),
        max_abs_K=np.max(abs(x), axis=0).tolist(),
        rms_K=np.sqrt(np.mean(x * x, axis=0)).tolist(),
        samples=[dict(time_s=j * 0.025, offset_K=x[j].tolist()) for j in (0, 2400, 24000, 86400)],
    )


def attribution(a, observer):
    dt = 0.025
    if a.shape != (86401, 6) or not np.isfinite(a).all():
        raise ValueError("matched source dimensions mismatch")
    _, power = v.base.heat_power(a)
    # Relative C temperatures: homogeneous origin is actual initial ambient,
    # not absolute zero C. Each contribution is a temperature increment K.
    ref = float(a[0, 3])
    truth = a[:, 1:3]
    x0 = truth[0] - ref
    u = np.c_[power, a[:, 3] - ref, a[:, 2] - ref] if observer else np.c_[power, a[:, 3] - ref]
    f, g = v.matrices(observer, dt)
    z, h = v.exact_zoh(observer, dt)
    flags = ["measured_heat", "ambient_delta"] + (["housing_measurement_delta"] if observer else [])
    zero = np.zeros_like(u)
    components = {"initial": v.propagate(f, g, zero, x0)}
    for j, k in enumerate(flags):
        q = zero.copy()
        q[:, j] = u[:, j]
        components[k] = v.propagate(f, g, q, np.zeros(2))
    full = sum(components.values()) + ref
    omit = full - components["measured_heat"]
    # Separate exact ZOH all-input and omitted-input references, no old wrong-init trajectories.
    full_z = v.propagate(z, h, u, x0) + ref
    no_heat = u.copy()
    no_heat[:, 0] = 0
    omit_z = v.propagate(z, h, no_heat, x0) + ref
    parity = max(float(np.max(abs(full - full_z))), float(np.max(abs(omit - omit_z))))
    # Direct native actual-state left-hold probes at fixed anchors, not entire old runs.
    anchors = np.linspace(0, len(a) - 2, 16, dtype=int)
    abs_u = u.copy()
    abs_u[:, 1:] += ref
    no_abs = abs_u.copy()
    no_abs[:, 0] = 0
    direct = max(
        float(np.max(abs(v.step(x[i], inp[i], observer, dt) - x[i + 1])))
        for x, inp in ((full, abs_u), (omit, no_abs))
        for i in anchors
    )
    component_reference = float(np.max(abs(
        np.linalg.matrix_power(z,len(a)-1) @ x0 - components["initial"][-1]
    )))
    for k,x in components.items():
        j = flags.index(k) if k!="initial" else None
        for i in anchors:
            q = np.zeros(u.shape[1])
            if j is not None:
                q[j]=u[i,j]
            component_reference=max(component_reference,float(np.max(abs(
                z@x[i]+h@q-x[i+1]
            ))))
    if parity > 1e-6 or direct > 1e-8 or component_reference > 1e-6:
        raise ValueError("native affine decomposition or exact ZOH discrepancy")
    return dict(
        mode="luenberger" if observer else "model",
        reference_initial_ambient_C=ref,
        initial_state_delta_K=x0.tolist(),
        component_contributions={k: metric(x) for k, x in components.items()},
        full_measured_input_metrics=v.metrics(full, truth),
        heat_omitted_same_other_inputs_metrics=v.metrics(omit, truth),
        native_affine_component_advances=(len(a) - 1) * len(components),
        exact_zoh_reference_advances=2 * (len(a) - 1),
        direct_native_actual_state_probes=2 * len(anchors),
        max_exact_zoh_parity_K=parity,
        max_direct_native_parity_K=direct,
        exact_zoh_component_anchor_and_initial_endpoint_max_K=component_reference,
    )


def replay(archive):
    data = read_selected(archive)
    rows = []
    for fid, a in data.items():
        _, power = v.base.heat_power(a)
        rows.append(
            dict(
                file_id=fid,
                source_sha256=v.FILES[fid][4],
                period_s=0.025,
                rows=len(a),
                measured_intervals=len(a) - 1,
                measured_abs_power_left_hold_J=float(np.sum(power[:-1]) * 0.025),
                measured_final_temperature_C=a[-1, 1:3].tolist(),
                modes=[attribution(a, False), attribution(a, True)],
            )
        )
    return dict(
        doi=DOI,
        schema="oeal.bauer-lubricant-input-attribution/1",
        dataset_doi="10.18419/DARUS-5015",
        dataset_version="1.0",
        dataset_license="CC BY 4.0",
        archive_pin=ARCHIVE,
        registry_sha256=v.REGISTRY_SHA,
        runtime_pins=PINS,
        runner_sha256=sha(Path(__file__).read_bytes()),
        records=rows,
        selected_heatup_file_count=2,
        full_eight_log_replayed=False,
        original_table_II_reproduced=False,
        actual_friction_law_recovered=False,
        measured_housing_is_observer_input=True,
        original_kalman_reproduced=False,
        independent_hardware=False,
    )


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--verify-only", action="store_true")
    a = p.parse_args(argv)
    path = atom.checked_output(a.output, ROOT, a.verify_only)
    if path == a.archive.resolve() or (path.exists() and path.samefile(a.archive)):
        raise ValueError("source output alias")
    with atom.output_directory(path) as fd:
        raw = (
            json.dumps(replay(a.archive), sort_keys=True, indent=2, allow_nan=False) + "\n"
        ).encode()
        atom.checked_output(path, ROOT, a.verify_only)
        atom.same_parent(path, fd)
        if a.verify_only:
            f = os.open(path.name, os.O_NOFOLLOW | os.O_NONBLOCK | os.O_RDONLY, dir_fd=fd)
            with os.fdopen(f, "rb") as stream:
                info = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_size != len(raw)
                    or stream.read(len(raw) + 1) != raw
                ):
                    raise ValueError("exact existing result differs")
            return
        name = ".bauer-input-stage-" + secrets.token_hex(16)
        stage = os.open(
            name, os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW, 0o600, dir_fd=fd
        )
        try:
            atom.write_stage(stage, raw)
            atom.checked_output(path, ROOT, False)
            atom.same_parent(path, fd)
            os.link(name, path.name, src_dir_fd=fd, dst_dir_fd=fd, follow_symlinks=False)
        finally:
            os.unlink(name, dir_fd=fd)


if __name__ == "__main__":
    main()
