"""Turlapati torque compensation source regression identifiability audit."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.3390/s24237465"
URL = "https://www.mdpi.com/1424-8220/24/23/7465"
TRANS_SHA = "f0d47a9f73e55a1c79cafc7cd7b374888927d104a7ea7aaca84d0febdaff252d"
MODEL_SHA = "ce552c36a92e2c37004b953db2568b786c0761ddffc3fd36700b3028cf52ba6e"
TEXT = (
    "Source equations 7, 9 and 16 sum complementary logistic Coulomb bases "
    "with viscous, inertial, angular Fourier terms and constant offset from "
    "equation 14. Equation 8 also describes a piecewise velocity-sign gate "
    "with zero Coulomb at zero speed. Equation 2 subtracts intrinsic torque "
    "from sensed torque in the simplified single-joint setup."
)
# Explicit synthetic example, not fitted author values. Offset shares the
# reported numerical value solely to aid the gauge witness.
W = np.array([.02,.1,-.3,.001,.15,-.04,.03,.02,-.1189])
GAUGE = np.array([0.,1.,1.,0.,0.,0.,0.,0.,-1.])
NAMES = ("viscous","coulomb_plus","coulomb_minus","inertia",
         "cos1","cos2","sin1","sin2","offset")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def canonical(obj):
    return (json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def model():
    digest=sha(TEXT.encode())
    if digest != TRANS_SHA:
        raise ValueError("reviewed source transcription differs")
    source=verify_source(dict(
        schema="oeal.paper-source/1",citation=DOI,source_kind="transcription",
        source_sha256=digest,extractor="utf8",pages=[dict(page=1,text=TEXT,sha256=digest)],
    ))
    anchor=dict(page=1,start=0,end=len(TEXT),sha256=digest)
    names=["b"+str(i) for i in range(9)]
    weights=["w"+str(i) for i in range(9)]
    m=compile_model(dict(
        schema="oeal.algorithm-spec/1",id="turlapati-intrinsic-torque-regression",
        source_sha256=digest,period_s=.01,
        assumptions=[
            "Synthetic state enumeration, not source hardware sampling.",
            "Normalized scalar SI numeric coordinates; external logistic "
            "and trigonometric features.",
            "Two Fourier harmonics chosen for demonstration; source count and alpha unknown.",
            "Weights are runtime inputs so the same compiled DAG exposes gauge ambiguity.",
        ],
        inputs={n:"1" for n in names+weights+["sensed"]},
        parameters={},states={},updates={},
        outputs=dict(intrinsic="intrinsic",external="external"),
        equations=[
            dict(name="intrinsic",
                 expr="+".join(f"{b}*{w}" for b,w in zip(names,weights,strict=True)),
                 unit="1",anchor=anchor),
            dict(name="external",expr="sensed-intrinsic",unit="1",anchor=anchor),
        ],
    ),source)
    if document_hash(m.description) != MODEL_SHA:
        raise ValueError("reviewed model identity differs")
    return m,source


def states(kind):
    t=np.arange(3001)*.01
    if kind=="constant_positive":
        return np.column_stack((1.2*t,np.full(len(t),1.2),np.zeros(len(t))))
    if kind=="alternating":
        q=1.1*np.sin(1.2*t)+.3*np.sin(2.3*t)
        v=1.1*1.2*np.cos(1.2*t)+.3*2.3*np.cos(2.3*t)
        a=-1.1*1.2**2*np.sin(1.2*t)-.3*2.3**2*np.sin(2.3*t)
    elif kind=="holdout":
        q=.7*np.sin(.9*t)+.5*np.sin(1.7*t)
        v=.7*.9*np.cos(.9*t)+.5*1.7*np.cos(1.7*t)
        a=-.7*.9**2*np.sin(.9*t)-.5*1.7**2*np.sin(1.7*t)
    elif kind=="rest_and_alternating":
        base=states("alternating")
        # Explicit additional stationary states, not continuous trajectory.
        rest=np.column_stack((np.linspace(-1,1,100),np.zeros(100),np.zeros(100)))
        return np.vstack((base,rest))
    else:
        raise ValueError("unreviewed state family")
    return np.column_stack((q,v,a))


def design(x,alpha,mode):
    if (mode not in ("literal_sum","piecewise_gated") or not math.isfinite(alpha)
            or alpha<=0 or alpha>1000 or x.ndim!=2 or x.shape[1]!=3
            or not np.isfinite(x).all()):
        raise ValueError("unreviewed feature conditions")
    q,v,a=x.T
    t=alpha*v
    # Stable logistic forms, independently evaluated complementary columns.
    p=np.exp(-np.logaddexp(0.,-t))
    n=np.exp(-np.logaddexp(0.,t))
    if mode=="piecewise_gated":
        p=np.where(v>0,p,0.)
        n=np.where(v<0,n,0.)
    return np.column_stack((v,p,n,a,np.cos(q),np.cos(2*q),np.sin(q),np.sin(2*q),np.ones(len(x))))


def native_eval(m,b,w,sensed):
    inputs={f"b{i}":float(v) for i,v in enumerate(b)}
    inputs.update({f"w{i}":float(v) for i,v in enumerate(w)})
    inputs["sensed"]=float(sensed)
    return m.step(inputs,{})["outputs"]


def run():
    m,src=model()
    cases=[]
    traces=[]
    for name in ("constant_positive","alternating","rest_and_alternating"):
        for alpha in (1.5,6.,100.):
            for mode in ("literal_sum","piecewise_gated"):
                b=design(states(name),alpha,mode)
                singular=np.linalg.svd(b,compute_uv=False)
                rank=int(np.linalg.matrix_rank(b))
                target=b@W
                fit=np.linalg.lstsq(b,target,rcond=None)[0]
                gauge=b@GAUGE
                cases.append(dict(
                    state_family=name,alpha=alpha,mode=mode,samples=len(b),rank=rank,
                    singular_values=singular.tolist(),
                    gauge_max=float(np.max(np.abs(gauge))),
                    residual_rms_Nm=float(np.sqrt(np.mean((b@fit-target)**2))),
                    synthetic_fit_offset_Nm=float(fit[-1]),
                ))
                if mode=="literal_sum" and (rank>=9 or np.max(np.abs(gauge))>1e-13):
                    raise ValueError("complementary basis null witness failed")
    # Train under alternating motion, validate on different kinematic family.
    b=design(states("alternating"),6.,"literal_sum")
    fit=np.linalg.lstsq(b,b@W,rcond=None)[0]
    hold=design(states("holdout"),6.,"literal_sum")
    count=0
    max_ref=0.
    max_gauge=0.
    max_external=0.
    # Different offsets and Coulomb terms with identical prediction.
    for i,feature in enumerate(hold):
        ext=.2*math.sin(.017*i)+.15
        true=float(feature@W)
        sensed=true+ext
        native=native_eval(m,feature,fit,sensed)
        shifted=native_eval(m,feature,fit+.7*GAUGE,sensed)
        max_ref=max(max_ref,abs(native["intrinsic"]-float(feature@fit)))
        max_gauge=max(max_gauge,abs(native["intrinsic"]-shifted["intrinsic"]))
        max_external=max(max_external,abs(native["external"]-ext))
        count+=2
        traces.append((i,native["intrinsic"],native["external"],shifted["intrinsic"]))
    # Contaminating nominally no-load training with constant external torque
    # is algebraically indistinguishable from offset and erases that load.
    bad=np.linalg.lstsq(b,b@W+.15,rcond=None)[0]
    erased=(hold@W+.15)-(hold@bad)
    zero=np.array([[.2,0.,0.]])
    gate_zero=design(zero,6.,"piecewise_gated")[0]
    sum_zero=design(zero,6.,"literal_sum")[0]
    if max(max_ref,max_gauge,max_external)>1e-12:
        raise ValueError("native/reference/gauge discrepancy")
    return dict(
        paper_doi=DOI,source_url=URL,
        source_status="publisher exact full text reviewed; no local PDF or author dataset bytes",
        source_transcription_sha256=src["source_sha256"],model_description_sha256=document_hash(m.description),
        synthetic_trace_sha256=sha(canonical(traces)),
        source_reported=dict(
            robot="Kinova Gen3 joint7",no_load_duration_s=30,command_torque_range_Nm=[1,3],
            no_load_filter_Hz=1,reported_offset_Nm=-.1189,
            reported_ripple_amplitude_Nm=.2,reported_friction_extrema_Nm=[-.3,.1],
            benchmark_RMS_before_percent=27,benchmark_RMS_after_percent=11,
            source_data_code="publisher link points to institutional private URL; CAPTCHA blocked",
        ),
        assumptions=dict(two_harmonics=True,synthetic_weights=W.tolist(),basis_names=NAMES,
                         gauge_vector=GAUGE.tolist(),synthetic_alpha=[1.5,6.,100.]),
        cases=cases,native_holdout_evaluations=count,max_native_vs_reference_Nm=max_ref,
        max_gauge_prediction_difference_Nm=max_gauge,max_external_residual_Nm=max_external,
        fitted_offset_Nm=float(fit[-1]),shifted_offset_Nm=float((fit+.7*GAUGE)[-1]),
        synthetic_load_contamination_residual_max_Nm=float(np.max(np.abs(erased))),
        synthetic_load_contamination_Nm=.15,
        zero_velocity_literal_coulomb_Nm=float(sum_zero[1:3]@W[1:3]),
        zero_velocity_piecewise_coulomb_Nm=float(gate_zero[1:3]@W[1:3]),
        author_basis_count_alpha_and_gate_unverified=True,source_measured_raw_rows=0,
        full_paper_acceptance=False,hardware_acceptance=False,
    )


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--verify-only",action="store_true")
    a=p.parse_args(argv)
    raw=canonical(run())
    if a.verify_only:
        if a.out.read_bytes()!=raw:
            raise ValueError("result replay differs")
    else:
        with a.out.open("xb") as f:
            f.write(raw)
    print(sha(raw))


if __name__=="__main__":
    main()
