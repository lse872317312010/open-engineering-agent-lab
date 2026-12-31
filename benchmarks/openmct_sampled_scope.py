"""Source-indexed OpenMCT scalar sampled recurrence; not measured-data replay."""
import argparse
import hashlib
import json
import math
import os
import platform
import secrets
import stat
from pathlib import Path

import numpy as np

from benchmarks import jakobeit_stratified as atom
from oeal.algorithm_model import compile_model
from oeal.multiphysics import rk4
from oeal.paper_source import ingest_source

ROOT = Path(__file__).resolve().parents[1]
DOI = "10.1016/j.dib.2026.113274"
SOURCE = "benchmarks/openmct_sampled_scope.md"
PINS = {
    SOURCE: "0f781e16c6dfc24b600da04fbbc30c8573b62836b1ee0e1edaea42665fa49930",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
    "src/oeal/multiphysics.py":
        "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
}
PI = (
    (.005, .002, 41.77, 36.49, .303452, 11.3847),
    (.010, .010, 32.22, 28.17, .307647, 10.5781),
    (.020, .020, 25.59, 22.37, .306453, 9.73929),
    (.050, .050, 15.38, 13.33, .310369, 7.95321),
)
DISCRETE = (("A", 0., .0772556), ("B", 0., .26), ("C", .198, -.13068))
DT = .020
PRINTED = (.63929, .41263)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def source():
    for rel, expected in PINS.items():
        p = ROOT / rel
        if p.resolve() != p or digest(p.read_bytes()) != expected:
            raise ValueError("source transcription or reviewed dependency differs")
    return ingest_source(ROOT / SOURCE, citation=DOI, source_kind="transcription")


def zoh(num, pole, ts):
    if not all(math.isfinite(v) and v > 0 for v in (num, pole, ts)):
        raise ValueError("positive finite plant and seconds required")
    return math.exp(-pole*ts), -num/pole*math.expm1(-pole*ts)


def anchor(src, starts):
    text = src["pages"][0]["text"]
    lo = text.index(starts)
    hi = text.index("\n", lo)
    return dict(page=1, start=lo, end=hi, sha256=digest(text[lo:hi].encode()))


def compiled(src, ts, a, b, b0, b1, mode, kind):
    sign = -1 if mode == "feedback_sign" else 1
    held = "uold" if mode == "extra_hold" else "un"
    ctrl_anchor = anchor(src, "Table 6" if kind == "pi" else "Table 7")
    conditional = anchor(src, "Conditional engineering comparison")
    spec = dict(schema="oeal.algorithm-spec/1", id="openmct-sampled-"+kind+"-"+mode,
                source_sha256=src["source_sha256"], period_s=ts,
                assumptions=["normalized scalar source-derived model, not measured RPM/PWM",
                             "conditional sample/hold convention; no clipping"],
                inputs={"ref": "1"},
                parameters={k: {"unit": "1", "value": v} for k, v in
                            dict(a=a,b=b,b0=b0,b1=b1,sgn=sign).items()},
                states={k: {"unit": "1", "initial": 0.} for k in ("y","eold","uold")},
                equations=[
                    dict(name="en",unit="1",expr="ref-y",anchor=conditional),
                    dict(name="un",unit="1",expr="sgn*uold+b0*en+b1*eold",anchor=ctrl_anchor),
                    dict(name="yn",unit="1",expr="a*y+b*"+held,anchor=conditional),
                    dict(name="held",unit="1",expr=held,anchor=conditional),
                ],
                outputs={"y_next":"yn","command":"un","u_applied":"held"},
                updates={"y":"yn","eold":"en","uold":"un"})
    return compile_model(spec, src)


def matrix(a, b, b0, b1, mode):
    # Independently assembled affine map from the z^-1 coefficient ordering.
    sign = -1 if mode == "feedback_sign" else 1
    if mode == "extra_hold":
        row, inp = [a, 0., b], 0.
    else:
        row, inp = [a-b*b0,b*b1,b*sign], b*b0
    return (np.array([row, [-1.,0.,0.],[-b0,b1,sign]]),
            np.array([inp,1.,b0]))


def evaluate(src, ts, num, pole, b0, b1, kind, mode="matched", printed=False):
    a,b = PRINTED if printed else zoh(num,pole,ts)
    A,B = matrix(a,b,b0,b1,mode)
    poles = np.linalg.eigvals(A)
    radius = float(max(abs(poles)))
    base = dict(period_s=ts, plant_num=num, plant_pole_per_s=pole, a=a,b=b,
                b0=b0,b1=b1,mode=mode,printed_rounded_plant=printed,
                pole_radius=radius,poles=[[float(v.real),float(v.imag)] for v in poles])
    if radius >= 1.:
        return dict(base,status="linear_guard",holds=0,rk4_substeps=0)
    n = round(3./ts)
    model = compiled(src,ts,a,b,b0,b1,mode,kind)
    s=model.initial_state
    state_ref=np.zeros(3)
    independent_y=0.
    end=[]
    commands=[]
    err=0.
    rk_err=0.
    for k in range(n):
        old=s["y"]
        v = model.step({"ref":1.},s)
        s,vout=v["state"],v["outputs"]
        state_ref=A@state_ref+B
        err=max(err,float(max(abs(np.array([s["y"],s["eold"],s["uold"]])-state_ref))))
        if not printed:
            held=vout["u_applied"]
            # Integrate the same held command from the independent accumulated previous state.
            for p in range(32):
                independent_y = rk4(lambda _,y,h=held: num*h-pole*y,
                                    k*ts+p*ts/32, independent_y, ts/32)
            rk_err=max(rk_err,abs(independent_y-s["y"]))
            if abs(old) > 100. or abs(independent_y)>100.:
                raise ValueError("conditional numeric domain exceeded")
        end.append(s["y"])
        commands.append(vout["command"])
    if err>1e-10 or rk_err>1e-7:
        raise ValueError("independent reference disagrees")
    beyond=[i+1 for i,y in enumerate(end) if abs(y-1.)>.02]
    settle=(max(beyond, default=0)+1)*ts if not beyond or max(beyond)<n else None
    return dict(base,status="complete",holds=n,rk4_substeps=0 if printed else 32*n,
                independent_matrix_error=err,
                same_hold_rk4_error=None if printed else rk_err,
                normalized_final=end[-1],normalized_peak=max(end),
                normalized_overshoot_percent=100*max(0.,max(end)-1.),
                normalized_2pct_finite_3s_suffix_s=settle,max_abs_normalized_command=max(map(abs,commands)))


def replay():
    src=source()
    rows=[]
    for ts,idts,num,pole,kp,ki in PI:
        b0,b1=kp+ki*ts/2,-kp+ki*ts/2
        for mode in ("matched","extra_hold","feedback_sign"):
            rows.append(dict(family="table6_pi",reported_ID_period_s=idts,
                             reported_Kp=kp,reported_Ki=ki,
                             **evaluate(src,ts,num,pole,b0,b1,"pi",mode)))
    ts,idts,num,pole,kp,ki=PI[0]
    rows.append(dict(family="table6_wrong_ID_clock_gain",
                     reported_ID_period_s=idts,reported_Kp=kp,reported_Ki=ki,
                     **evaluate(src,ts,num,pole,kp+ki*idts/2,-kp+ki*idts/2,"pi")))
    for name,b0,b1 in DISCRETE:
        for printed in (False,True):
            for mode in ("matched","extra_hold","feedback_sign"):
                rows.append(dict(family="table7",source_case=name,
                                 **evaluate(src,DT,25.59,22.37,b0,b1,
                                            "discrete",mode,printed)))
    a,b=zoh(25.59,22.37,DT)
    return dict(doi=DOI,source_kind="indexed_published_full_text_numerical_transcription",
                source_original_binary_verified=False,source_raw_logs_recovered=False,
                source_actual_sample_clock_verified=False,source_hardware_reproduced=False,
                source_measured_comparison_verified=False,scientific_acceptance=False,
                independent_hardware=False,source_transcription_sha256=src["source_sha256"],
                runner_sha256=digest(Path(__file__).read_bytes()),code_pins=PINS,
                exact_table7_ZOH=[a,b],printed_table7_ZOH=list(PRINTED),
                printed_table7_abs_difference=[abs(a-PRINTED[0]),abs(b-PRINTED[1])],
                exact_rounds_to_printed=[round(a,5)==PRINTED[0],round(b,5)==PRINTED[1]],
                stored_clock_resolution_ms=.001,chirp_clock_resolution_ms=1,
                source_reported_cadence_count=14,raw_rows_read=0,
                runtime={"python":platform.python_version(),"numpy":np.__version__},
                results=rows,cases=len(rows),
                complete=sum(r["status"]=="complete" for r in rows),
                native_compiler_holds=sum(r["holds"] for r in rows),
                normalized_scalar_rk4_substeps=sum(r["rk4_substeps"] for r in rows))


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--verify-only",action="store_true")
    args=p.parse_args(argv)
    path=atom.checked_output(args.output,ROOT,args.verify_only)
    with atom.output_directory(path) as fd:
        raw=(json.dumps(replay(),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        atom.checked_output(path,ROOT,args.verify_only)
        atom.same_parent(path,fd)
        if args.verify_only:
            f=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
            with os.fdopen(f,"rb") as stream:
                info=os.fstat(stream.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_size!=len(raw)
                        or stream.read(len(raw)+1)!=raw):
                    raise ValueError("exact existing result differs")
        else:
            name=".openmct-stage-"+secrets.token_hex(16)
            stage=os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
            try:
                atom.write_stage(stage,raw)
                atom.checked_output(path,ROOT,False)
                atom.same_parent(path,fd)
                os.link(name,path.name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
            finally:
                os.unlink(name,dir_fd=fd)


if __name__=="__main__":
    main()
