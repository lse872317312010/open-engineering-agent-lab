"""Reuse published companion FEM maps to compare actual static identification data."""

import argparse
import hashlib
import io
import json
import math
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import numpy as np

from benchmarks.gierczynski_identification import observations
from oeal.algorithm_model import compile_model
from oeal.paper_pipeline import generate_algorithm, run_generated
from oeal.paper_source import ingest_source

SOURCE = Path(__file__).resolve().parents[1] / "examples/paper/gier_fem_reference.md"
DOI = "10.3390/en17236096"
FEM_SHA = "d1d1df8c2da700e2536567fbd2ea1d05bb8bba72e7dead7308c66ad37589b35a"
EXPERIMENT_SHA = "5eb81626c8d7eb80063eaa0421496d849a9c4ad49902457a7e28d9686c5c9649"
FEM_URL = "https://www.mdpi.com/article/10.3390/en17194796/s1"
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
MAPS = ("FluxD", "FluxQ", "Ldd", "Lqq", "Ldq,Lqd", "Trq")
AXIS = tuple(range(-280, 281, 10))


def col(n):
    """One-based spreadsheet column index."""
    out = ""
    while n:
        n, r = divmod(n-1, 26)
        out = chr(65+r)+out
    return out


def load_maps(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != FEM_SHA:
        raise ValueError("unexpected FEM supplement")
    with zipfile.ZipFile(io.BytesIO(raw)) as source:
        workbook = source.read("File S5.xlsx")
    with zipfile.ZipFile(io.BytesIO(workbook)) as book:
        info = ET.fromstring(book.read("xl/workbook.xml"))
        names = tuple(e.get("name") for e in info.findall("m:sheets/m:sheet", NS))
        if names != MAPS:
            raise ValueError("unexpected FEM sheet mapping")
        strings = ET.fromstring(book.read("xl/sharedStrings.xml"))
        strs = ["".join(t.text or "" for t in s.findall(".//m:t", NS))
                for s in strings.findall("m:si", NS)]
        maps = {}
        for j, name in enumerate(names, 1):
            root = ET.fromstring(book.read(f"xl/worksheets/sheet{j}.xml"))
            cells = {}
            for c in root.findall(".//m:c", NS):
                v = c.find("m:v", NS)
                if v is not None:
                    cells[c.get("r")] = strs[int(v.text)] if c.get("t") == "s" else v.text
            if cells["C5"] != "-280" or cells["D4"] != "-280":
                raise ValueError("unexpected FEM axis")
            if cells["D3"] != "q-axis current [A]" or cells["B5"] != "d-axis current [A]":
                raise ValueError("unexpected current axes")
            if tuple(int(cells[f"C{r}"]) for r in range(5, 62)) != AXIS:
                raise ValueError("d current axis mismatch")
            if tuple(int(cells[f"{col(c)}4"]) for c in range(4, 61)) != AXIS:
                raise ValueError("q current axis mismatch")
            a = np.array([[float(cells[f"{col(c)}{r}"]) for c in range(4, 61)]
                          for r in range(5, 62)])
            if a.shape != (57, 57) or not np.isfinite(a).all():
                raise ValueError("invalid FEM map")
            maps[name] = a
    return maps, hashlib.sha256(workbook).hexdigest()


def lookup(a, id_a, iq_a):
    """Bilinear; fail closed outside the published map, never clip."""
    if not all(-280 <= v <= 280 for v in (id_a, iq_a)):
        raise ValueError("current outside FEM map")
    x, y = (id_a+280)/10, (iq_a+280)/10
    i, j = min(int(x), 55), min(int(y), 55)
    u, v = x-i, y-j
    return ((1-u)*(1-v)*a[i, j]+u*(1-v)*a[i+1, j]
            +(1-u)*v*a[i, j+1]+u*v*a[i+1, j+1])


def specification(source):
    text = source["pages"][0]["text"]
    eqs = []
    for name, unit, prefix, expr in (
        ("fd", "V", "In the rotor dq frame, Eq3a", "ud-R*id+omega*psi_q"),
        ("fq", "V", "In the rotor dq frame, Eq3b", "uq-R*iq-omega*psi_d"),
        ("det", "(V*s/A)**2", "Eq3c", "Ldd*Lqq-Ldq*Lqd"),
        ("dd", "A/s", "Current derivative d:", "(Lqq*fd-Ldq*fq)/det"),
        ("dq", "A/s", "Current derivative q:", "(Ldd*fq-Lqd*fd)/det"),
        ("Te", "V*s*A", "Equation 4", "1.5*p*(psi_d*iq-psi_q*id)"),
    ):
        start = text.index(prefix)
        end = text.index("\n", start)
        eqs.append(dict(name=name, unit=unit, expr=expr, anchor=dict(
            page=1, start=start, end=end,
            sha256=hashlib.sha256(text[start:end].encode()).hexdigest())))
    inputs = dict(id="A", iq="A", ud="V", uq="V", R="V/A", omega="1/s",
                  psi_d="V*s", psi_q="V*s")
    inputs.update({n: "V*s/A" for n in ("Ldd", "Lqq", "Ldq", "Lqd")})
    return dict(schema="oeal.algorithm-spec/1", id="gier-fem-current-state",
                source_sha256=source["source_sha256"], period_s=.00001,
                assumptions=["FEM map lookup by guarded host, independently interpolated.",
                             "Static rows are observation indexes, not elapsed time."],
                inputs=inputs, parameters={"p": {"unit": "1", "value": 4}}, states={},
                equations=eqs, outputs={n: n for n in ("dd", "dq", "Te", "det")}, updates={})


def sample(maps, id_a, iq_a, omega, resistance, ud, uq):
    v = {k: lookup(a, id_a, iq_a) for k, a in maps.items()}
    d = dict(id=id_a, iq=iq_a, R=resistance, omega=omega, ud=ud, uq=uq,
             psi_d=v["FluxD"], psi_q=v["FluxQ"], Ldd=v["Ldd"], Lqq=v["Lqq"],
             Ldq=v["Ldq,Lqd"], Lqd=v["Ldq,Lqd"])
    if d["Ldd"] <= 0 or d["Ldd"]*d["Lqq"]-d["Ldq"]*d["Lqd"] <= 0:
        raise ValueError("inductance matrix not positive definite")
    return {k: float(x) for k, x in d.items()}


def independent_derivative(x):
    matrix = [[x["Ldd"], x["Ldq"]], [x["Lqd"], x["Lqq"]]]
    rhs = [x["ud"]-x["R"]*x["id"]+x["omega"]*x["psi_q"],
           x["uq"]-x["R"]*x["iq"]-x["omega"]*x["psi_d"]]
    return np.linalg.solve(matrix, rhs)


def motion(model, maps, reference=False, h=1e-5):
    omega = 4*550*math.tau/60
    r = .073
    initial = np.array([-100., 100.])
    q = lookup(maps["FluxQ"], *initial)
    d = lookup(maps["FluxD"], *initial)
    voltage = r*initial + np.array([-omega*q, omega*d]) + np.array([3., -3.])

    def f(current):
        x = sample(maps, *current, omega, r, *voltage)
        if reference:
            return independent_derivative(x)
        y = model.step(x, model.initial_state)["outputs"]
        return np.array([y["dd"], y["dq"]])

    trace = [initial.tolist()]
    i = initial
    for _ in range(round(.005/h)):
        a = f(i)
        b = f(i+h*a/2)
        c = f(i+h*b/2)
        d = f(i+h*c)
        i = i+h*(a+2*b+2*c+d)/6
        if np.linalg.norm(i) > 250:
            raise ValueError("outside experimental rated current disk")
        trace.append(i.tolist())
    return trace


def summarize(values):
    a = np.asarray(values)
    return dict(rms=float(np.sqrt(np.mean(a*a))), max_abs=float(np.max(abs(a))))


def probe(fem, experiment):
    maps, workbook_sha = load_maps(fem)
    rows, _ = observations(experiment)
    source = ingest_source(SOURCE, citation=DOI, source_kind="transcription")
    spec = specification(source)
    generated = generate_algorithm(spec, source)
    models = compile_model(spec, source)
    samples = [sample(maps, d["id"], d["iq"], d["omega"], d["R"], d["ud"], d["uq"])
               for _, _, d in rows]
    cols, output, receipt = run_generated(generated, source, {"inputs": samples})
    names = [cols.index("output."+n) for n in ("dd", "dq", "Te", "det")]
    residual = max(math.hypot(r[names[0]]-v[0], r[names[1]]-v[1])
                   for r, x in zip(output, samples, strict=True)
                   for v in (independent_derivative(x),))
    d_errors = [d["dflux"]-x["psi_d"] for (_, _, d), x in zip(rows, samples, strict=True)]
    q_errors = [d["qflux"]-x["psi_q"] for (_, _, d), x in zip(rows, samples, strict=True)]
    t_errors = [d["torque"]-r[names[2]] for (_, _, d), r in zip(rows, output, strict=True)]
    measured_errors = [d["torque"]-d["corrected_torque"] for _, _, d in rows]
    table_t_errors = [d["torque"]-lookup(maps["Trq"], d["id"], d["iq"]) for _, _, d in rows]
    measured_disk = [math.hypot(d["id"], d["iq"]) <= 250 for _, _, d in rows]
    nominal_disk = [math.hypot(round(d["id"]/10)*10, round(d["iq"]/10)*10) <= 250
                    for _, _, d in rows]
    grid_d, grid_q = np.meshgrid(AXIS, AXIS, indexing="ij")
    disk = grid_d**2+grid_q**2 <= 250**2
    # Percentage uses a named denominator, not each near-zero flux value.
    metrics = dict()
    for name, values in (("FluxD", d_errors), ("FluxQ", q_errors)):
        m = summarize(values)
        for scope, denom in (("disk", float(np.max(abs(maps[name][disk])))),
                             ("full_grid", float(np.max(abs(maps[name]))))):
            m[scope+"_denominator_wb"] = denom
            m[scope+"_max_percent"] = m["max_abs"]/denom*100
        metrics[name+"_error_wb"] = m
    metrics["torque_vs_fem_flux_derived_nm"] = summarize(t_errors)
    metrics["torque_vs_fem_interpolated_torque_nm"] = summarize(table_t_errors)
    for key, mask in (("measured_disk", measured_disk), ("nominal_disk", nominal_disk)):
        metrics[key] = dict(count=sum(mask), torque_vs_measured_nm=summarize(
            [e for e, keep in zip(measured_errors, mask, strict=True) if keep]))
        metrics[key]["torque_vs_measured_max_percent_of_163_nm"] = (
            metrics[key]["torque_vs_measured_nm"]["max_abs"]/163*100)
        for n, values in (("FluxD", d_errors), ("FluxQ", q_errors)):
            m = summarize([e for e, keep in zip(values, mask, strict=True) if keep])
            m["disk_max_percent"] = m["max_abs"]/metrics[n+"_error_wb"]["disk_denominator_wb"]*100
            metrics[key][n+"_error_wb"] = m
    metrics["torque_vs_measured_nm"] = summarize(measured_errors)
    metrics["torque_vs_measured_max_percent_of_163_nm"] = (
        metrics["torque_vs_measured_nm"]["max_abs"]/163*100)
    metrics["measured_above_2_5_percent_count"] = sum(abs(v) > .025*163
                                                       for v in measured_errors)
    j = int(np.argmax(np.abs(measured_errors)))
    q, row, d = rows[j]
    metrics["max_measured_source_row"] = dict(quadrant=q, row=row, id_a=d["id"], iq_a=d["iq"],
                                              calculated_nm=d["torque"],
                                              measured_nm=d["corrected_torque"])
    torque_identity = 6*(maps["FluxD"]*grid_q-maps["FluxQ"]*grid_d)-maps["Trq"]
    metrics["fem_node_torque_identity_max_nm"] = float(np.max(np.abs(torque_identity)))
    metrics["native_derivative_reference_max_a_per_s"] = residual
    det = maps["Ldd"]*maps["Lqq"]-maps["Ldq,Lqd"]**2
    metrics["minimum_fem_grid_determinant_h2"] = float(det.min())
    metrics["experimental_current_magnitude_max_a"] = max(math.hypot(d["id"], d["iq"])
                                                             for _, _, d in rows)
    metrics["experimental_current_exactly_over_250_a_count"] = sum(
        math.hypot(d["id"], d["iq"]) > 250 for _, _, d in rows)
    trajectory = motion(models, maps)
    independent = motion(models, maps, reference=True)
    fine = motion(models, maps, reference=True, h=5e-6)[::2]
    metrics["synthetic_trajectory_native_reference_max_a"] = float(
        np.max(np.linalg.norm(np.asarray(trajectory)-independent, axis=1)))
    metrics["synthetic_step_halving_max_a"] = float(
        np.max(np.linalg.norm(np.asarray(independent)-fine, axis=1)))
    assert metrics["synthetic_step_halving_max_a"] < 1e-5
    assert residual < 1e-7
    assert metrics["synthetic_trajectory_native_reference_max_a"] < 1e-9
    assert metrics["fem_node_torque_identity_max_nm"] < 1e-8
    assert metrics["minimum_fem_grid_determinant_h2"] > 0
    return dict(schema="oeal.gier-fem-reference/1", doi=DOI, fem_reference_doi="10.3390/en17194796",
                fem_zip_sha256=FEM_SHA, experiment_zip_sha256=EXPERIMENT_SHA,
                fem_workbook_sha256=workbook_sha, fem_url=FEM_URL,
                fem_grid=dict(points_per_axis=57, lower_a=-280, upper_a=280, spacing_a=10),
                experimental_rows=len(rows), generated=generated, pipeline_receipt=receipt,
                metrics=metrics, synthetic_trajectory=dict(dt_s=1e-5, current_dq_a=trajectory,
                                                           reference_dq_a=independent),
                evidence_level="model_simulated", input_provenance="author_fem_and_experimental",
                scientific_acceptance="not_evaluated", closed_loop_admission="blocked",
                scope="complete static rows vs published FEM; synthetic current dynamic only")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fem", type=Path)
    parser.add_argument("experiment", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = probe(args.fem, args.experiment)
    with args.output.open("x") as out:
        json.dump(result, out, indent=2, allow_nan=False)
    print(json.dumps(result["metrics"], indent=2))
