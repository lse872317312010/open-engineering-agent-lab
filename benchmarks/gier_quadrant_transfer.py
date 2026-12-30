"""Measured Gier quadrant holdout: conditional q-reflection, not author procedure."""
import argparse
import hashlib
import json
import math
import os
import tempfile
from pathlib import Path

from benchmarks import gier_fem_reference as fem
from benchmarks import gierczynski_identification as measured
from oeal.algorithm_model import compile_model
from oeal.paper_source import ingest_source

DOI = measured.DOI
PDF_SHA = "4b31229e5f03aeffc8551ce7b7360a96d178d5d27f0b487a94e32a8aed7e2763"
PDF_SIZE = 3863038
SUP_SIZE = 1506741
FEM_WORKBOOK_SHA = "cced6502d091bf78ba86174d52239891008760cd7d9ebd1632a96f3a7c0ac588"
ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/gierczynski_identification.py":
        "df779cc3cf1e4fe349735a1facf8c89b80ce2ee8c680f99dba62981d41702faf",
    "benchmarks/gier_fem_reference.py":
        "90058b8fe25cc26e5e93e2c22432a3c78ab9ba9654346810a324c4d6e54b1270",
    "examples/paper/gierczynski_identification.md":
        "48ccde2c94957db0d6d51832ef59d59adcc7fc5aefcf00be0f44d2352b88682e",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(path, size, digest):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != size:
        raise ValueError("exact source path/size mismatch")
    if sha(p.read_bytes()) != digest:
        raise ValueError("exact source digest mismatch")
    return p


def exact_fem(path):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != 9556860:
        raise ValueError("exact FEM source path/size mismatch")
    return p  # load_maps validates fixed archive SHA before parsing.


def models():
    for name, digest in PINS.items():
        p = ROOT/name
        if p.resolve() != p or sha(p.read_bytes()) != digest:
            raise ValueError("reviewed OEAL source pin differs")
    source = ingest_source(measured.SOURCE, citation=DOI, source_kind="transcription")
    spec = measured.specification(source)
    model = compile_model(spec, source)
    # Existing Eq4 anchor and exactly its expression, exposed only as a pure torque evaluator.
    eq4 = next(q for q in spec["equations"] if q["name"] == "Te")
    torque_spec = dict(spec)
    torque_spec.update(
        id="gier-q-reflection-torque",
        inputs={"id": "A", "iq": "A", "psi_d": "V*s", "psi_q": "V*s"},
        equations=[eq4], outputs={"torque": "Te"},
        assumptions=["Measured source flux or explicitly conditional reflected flux."],
    )
    return model, compile_model(torque_spec, source)


def flux_value(d, model, use_r=True):
    sample = {k: d[k] for k in ("id", "iq", "ud", "uq", "omega", "R")}
    if not use_r:
        sample["R"] = 0.0
    out = model.step(sample, model.initial_state)["outputs"]
    ref = ((sample["uq"]-sample["R"]*sample["iq"])/sample["omega"],
           (sample["R"]*sample["id"]-sample["ud"])/sample["omega"])
    if max(abs(out["dflux"]-ref[0]), abs(out["qflux"]-ref[1])) > 1e-12:
        raise ValueError("native/independent Eq7 mismatch")
    return float(out["dflux"]), float(out["qflux"])


def torque_value(phi, d, model):
    inp = dict(id=d["id"], iq=d["iq"], psi_d=phi[0], psi_q=phi[1])
    val = float(model.step(inp, model.initial_state)["outputs"]["torque"])
    ref = 6*(phi[0]*d["iq"]-phi[1]*d["id"])
    if abs(val-ref) > 1e-10:
        raise ValueError("native/independent Eq4 mismatch")
    return val


def independent_bilinear(a, id_a, iq_a):
    if not (-280 <= id_a <= 280 and -280 <= iq_a <= 280):
        raise ValueError("outside source FEM table")
    i = min(math.floor((id_a+280)/10), 55)
    j = min(math.floor((iq_a+280)/10), 55)
    u, v = (id_a-fem.AXIS[i])/10, (iq_a-fem.AXIS[j])/10
    return float(math.fsum(
        float(a[i+r, j+s])*(u if r else 1-u)*(v if s else 1-v)
        for r in (0,1) for s in (0,1)
    ))


def metric(values):
    return {"rms": math.sqrt(math.fsum(x*x for x in values)/len(values)),
            "mean": math.fsum(values)/len(values), "maximum_abs": max(map(abs, values))}


def analyze(pdf, supplement, fem_archive):
    exact(pdf, PDF_SIZE, PDF_SHA)
    source_zip = exact(supplement, SUP_SIZE, measured.SUPPLEMENT_SHA256)
    model, torque_model = models()
    rows, _ = measured.observations(source_zip)
    maps, workbook = fem.load_maps(exact_fem(fem_archive))
    if workbook != FEM_WORKBOOK_SHA:
        raise ValueError("exact S5 workbook differs")
    grids = {}
    for quadrant, _, d in rows:
        i,j = round(d["id"]/10), round(d["iq"]/10)
        key = quadrant, i, j
        if key in grids or max(abs(d["id"]-10*i), abs(d["iq"]-10*j)) > .1:
            raise ValueError("ambiguous nominal current identity")
        grids[key] = d
    result = []
    for train, hold in ((1,4),(2,3)):
        pairs = sorted((i,j,d,grids[hold,i,-j])
                       for (q,i,j),d in grids.items() if q == train and j > 0
                       and (hold,i,-j) in grids)
        if (len(pairs) != 495
                or sum(q == hold and j < 0 for q,i,j in grids) != 495
                or sum(i*i+j*j > 625 for i,j,_,_ in pairs) != 5
                or any(sum(q == k and j == 0 for q,i,j in grids) != 26
                       for k in (train, hold))):
            raise ValueError("unexpected complete paired grid")
        errors = {n: [] for n in (
            "reflection", "wrong_q_parity", "reflection_train_no_R",
            "target_full_FEM", "target_own_Eq7_reference",
        )}
        confounds = {k: [] for k in ("target_minus_train_omega_rad_s",
                                     "target_minus_train_R_ohm",
                                     "d_current_mismatch_A", "q_reflected_current_mismatch_A")}
        parity_fem = []
        parity_fem_torque = []
        map_gap = 0.0
        over_disk = 0
        nominal_out = 0
        inside = []
        for i,j,t,h in pairs:
            # Predictor consumes training flux and heldout current only, never heldout voltage/R.
            tp = flux_value(t, model)
            no_r = flux_value(t, model, use_r=False)
            # Holdout flux is derived from its own voltage/R; torque independently measured.
            hp = flux_value(h, model)
            f = tuple(float(fem.lookup(maps[k], h["id"],h["iq"]))
                      for k in ("FluxD","FluxQ"))
            ref = tuple(independent_bilinear(maps[k],h["id"],h["iq"])
                        for k in ("FluxD","FluxQ"))
            map_gap = max(map_gap, *(abs(x-y) for x,y in zip(f,ref,strict=True)))
            parity_pos = tuple(float(fem.lookup(maps[k], 10*i, 10*j))
                               for k in ("FluxD","FluxQ"))
            parity_neg = tuple(float(fem.lookup(maps[k], 10*i, -10*j))
                               for k in ("FluxD","FluxQ"))
            parity_fem.append((parity_pos[0]-parity_neg[0],
                               -parity_pos[1]-parity_neg[1]))
            parity_fem_torque.append(
                torque_value((parity_pos[0],-parity_pos[1]), {"id":10*i,"iq":-10*j},
                             torque_model)
                - torque_value(parity_neg, {"id":10*i,"iq":-10*j}, torque_model)
            )
            for name, p in (
                ("reflection",(tp[0],-tp[1])), ("wrong_q_parity",tp),
                ("reflection_train_no_R",(no_r[0],-no_r[1])), ("target_full_FEM",f),
                ("target_own_Eq7_reference",hp),
            ):
                torque = torque_value(p,h,torque_model)
                errors[name].append((p[0]-hp[0],p[1]-hp[1],torque-h["corrected_torque"]))
            confounds["target_minus_train_omega_rad_s"].append(h["omega"]-t["omega"])
            confounds["target_minus_train_R_ohm"].append(h["R"]-t["R"])
            confounds["d_current_mismatch_A"].append(h["id"]-t["id"])
            confounds["q_reflected_current_mismatch_A"].append(h["iq"]+t["iq"])
            nominal = i*i+j*j > 625
            actual = math.hypot(h["id"],h["iq"]) > 250
            nominal_out += int(nominal)
            over_disk += int(actual)
            inside.append(not nominal and not actual)
        modes = {}
        for name,v in errors.items():
            modes[name] = {
                "dflux_vs_target_derived_Wb": metric([x[0] for x in v]),
                "qflux_vs_target_derived_Wb": metric([x[1] for x in v]),
                "torque_vs_target_measured_Nm": metric([x[2] for x in v]),
            }
        if map_gap > 1e-12:
            raise ValueError("native/independent FEM interpolation mismatch")
        if modes["wrong_q_parity"]["qflux_vs_target_derived_Wb"]["rms"] <= (
            modes["reflection"]["qflux_vs_target_derived_Wb"]["rms"]
        ):
            raise ValueError("wrong q parity negative not distinguished")
        result.append({
            "train_quadrant": train, "holdout_quadrant": hold, "paired_count":len(pairs),
            "excluded_q_zero_per_quadrant":26,
            "target_nominal_outside_250A_count":nominal_out,
            "target_actual_outside_250A_count":over_disk,
            "target_both_inside_250A_count":sum(inside),
            "inside_both_disk_torque_vs_measured_Nm":{
                name:metric([x[2] for x, keep in zip(v,inside,strict=True) if keep])
                for name,v in errors.items()
            },
            "modes":modes, "confounds":{k:metric(v) for k,v in confounds.items()},
            "FEM_nominal_q_parity_d_Wb":metric([x[0] for x in parity_fem]),
            "FEM_nominal_q_parity_q_Wb":metric([x[1] for x in parity_fem]),
            "FEM_nominal_q_parity_torque_Nm":metric(parity_fem_torque),
            "native_independent_FEM_max_gap_Wb":map_gap,
        })
    return {
        "doi":DOI, "source_pdf_sha256":PDF_SHA,
        "source_measurement_supplement_sha256":measured.SUPPLEMENT_SHA256,
        "companion_FEM_supplement_sha256":fem.FEM_SHA,
        "companion_FEM_workbook_sha256":workbook, "source_measurement_rows":len(rows),
        "source_paper_license":"CC BY 4.0", "conditional_pairs":result,
        "target_flux_is_direct_measured_truth":False,
        "reflection_is_author_identification_procedure":False,
        "author_dynamic_voltage_or_speed_trajectory_recovered":False,
        "physical_cause_identified":False, "full_paper_acceptance":False,
        "hardware_acceptance":False,
        "runner_sha256":sha(Path(__file__).read_bytes()),
    }


def encode(r):
    return (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def publish(path,raw,verify):
    p = Path(path).absolute()
    if p.parent.resolve() != p.parent or p.is_symlink():
        raise ValueError("unsafe output path")
    if verify:
        if not p.is_file() or p.read_bytes() != raw:
            raise ValueError("reviewed result differs")
        return
    if p.exists():
        raise ValueError("fresh output required")
    fd,temp=tempfile.mkstemp(dir=p.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        os.link(temp,p)
    finally:
        os.unlink(temp)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("source-pdf","experiment","fem","out"):
        p.add_argument("--"+name,required=True,type=Path)
    p.add_argument("--verify-only",action="store_true")
    a=p.parse_args()
    publish(a.out,encode(analyze(a.source_pdf,a.experiment,a.fem)),a.verify_only)
