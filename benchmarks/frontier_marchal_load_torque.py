"""Marchal author calibration logs: source-bound sensorless load torque audit."""

import argparse
import hashlib
import io
import json
import math
from pathlib import Path

import numpy as np

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.1177/17298806241228371"
PAPER = (
    "https://backoffice.biblio.ugent.be/download/"
    "01HQJ8GBT51K01SHCQF1BD3C85/01HQJ8MC6Q85DGAGHNG89KPFQV"
)
REPO = "https://github.com/Co-Evolve/elastic-actuation-arm"
COMMIT = "673965f712ba8a03d75bab8d1db84c50e60c94d0"
TRANS_SHA = "96cfd9eb79a2bb045ecc833a60cd3a48ce6ed06eb26263460e656ef33ddf4849"
MODEL_SHA = "9a80e5902f698f5ceaefaa546dd2d24ece489eb6f272d238dc97976eedbbbb04"
BASE = "elastic_actuation_arm/calibration/environment/"
DATA = BASE + "real_world_data/version2/"
PARSER = BASE + "experiment_configuration_handler.py"
TORQUE_CODE = "elastic_actuation_arm/entities/manipulator/elastic_actuation.py"
PINS = {
    PARSER: "4fdf2f05b68101fa5abcb2b03e8337ae380d9f970558b79d4a70407166ebdcfa",
    TORQUE_CODE: "441428715f4ef2df4fad5688df7bc7ed4d19506aa7fda62f09487f0abf9139db",
}
DATA_PINS = {
    DATA + "data_file_2_Exp1.txt":
        "0cdfe6733bb36bc7bda1301429de9772ac79fa59c59bae4540b8a342952573b4",
    DATA + "data_file_2_Exp10.txt":
        "83b0d9b9c3ed69b31ad62d1e379d753d3bac764be3d07a3cae98085153e9a653",
    DATA + "data_file_2_Exp12.txt":
        "3c60d914854374b07b17dd3780847b041b28e060ad88be117c157b5a1924df88",
    DATA + "data_file_2_Exp3.txt":
        "33f62e51303bd3c16f5602e6c72ff3682c06368296f232e49336f6b3e3f315d0",
    DATA + "data_file_2_Exp4.txt":
        "746e5a4624924e0000765b9779aaf77bf90f9dcff77353768ae182ba751dc32e",
    DATA + "data_file_2_Exp6.txt":
        "ff51af6fda85df856c3d5cf82baf62e3e869ac093b85bba69d827309d2141473",
    DATA + "data_file_2_Exp7.txt":
        "c2bbdad9cb220a82811154ec2c145cf4c62980b6371c7e749bb26509e801e8c9",
    DATA + "data_file_2_Exp9.txt":
        "1b9ac30907d03680ff9686b504ff2fb836efba9665ea8784437a3f00868bf929",
    DATA + "data_file_3_Exp1.txt":
        "750281b348eb832b0890ec4fe22bfdfcf5af3c512d840bc7fd0339433175cf73",
    DATA + "data_file_3_Exp10.txt":
        "0c03e6a3e08e72febd022599218e8c8be2bf20a22de5dbc07b372ce9a0829e77",
    DATA + "data_file_3_Exp12.txt":
        "520396c7e9d0e6195effd215b661b0131bb2074fa52471a194582db86666af8e",
    DATA + "data_file_3_Exp3.txt":
        "154187649b1371001f1a08049be5b4727cd8113f9c8bb482c660b4106ee2fea9",
    DATA + "data_file_3_Exp4.txt":
        "a57531a5c2a67bd49fb22ff91df83d376c6754ada940b875e2746822a8d138e5",
    DATA + "data_file_3_Exp6.txt":
        "5cbd1bd6b23d2fedda7fb85abd6c80b41343b047d486f9e1a7d5d65e0dbcf11c",
    DATA + "data_file_3_Exp7.txt":
        "bb8c68efbb2dfaea2e3a87785bb4566e25c34a5d55c3ce0128a9b483cb78352f",
    DATA + "data_file_3_Exp9.txt":
        "aebec3e37ad7cde88aaf39c25bb096500dc25d75b4a863819fce0500f58dbcd1",
}
EXPS = (1,3,4,6,7,9,10,12)
# Source code coefficient conventions (shoulder/elbow) in current-equivalent
# coordinates; do not apply as general servo or physical motor parameters.
PARAMS = {
    2: (12.34,.7080,-1.2718,3.3084,.082,.0559,.011,1.),
    3: (10.89,.5085,-.5508,2.1345,.098,.0034,.005,-1.),
}
TEXT = (
    "Reviewed equations 7, 9, 10: subtract damping, inertia and friction terms "
    "from actuator input and divide by the load-dependent coefficient. "
    "The public author code converts logged torque into current-equivalent "
    "input, uses tanh(20*velocity) and a reversed elbow load frame; "
    "source calibration parser converts angular columns from degrees to radians. "
    "The printed sign-function and code convention are compared separately."
)


def sha(b):
    return hashlib.sha256(b).hexdigest()


def canonical(obj):
    return (json.dumps(obj,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def verified_assets(root):
    root=Path(root).absolute()
    out={}
    for key,digest in {**PINS,**DATA_PINS}.items():
        path=root/key
        if (not path.is_relative_to(root) or path.resolve()!=path or not path.is_file()
                or path.stat().st_size>4*1024*1024):
            raise ValueError("missing, linked or oversized Marchal source asset")
        raw=path.read_bytes()
        if sha(raw)!=digest:
            raise ValueError("Marchal source identity differs")
        out[key]=raw
    if len(out)!=18:
        raise ValueError("expected sixteen data files and two code sources")
    return out


def model():
    h=sha(TEXT.encode())
    if h!=TRANS_SHA:
        raise ValueError("reviewed source transcription differs")
    source=verify_source(dict(
        schema="oeal.paper-source/1",citation=DOI,source_kind="transcription",
        source_sha256=h,extractor="utf8",pages=[dict(page=1,text=TEXT,sha256=h)],
    ))
    anchor=dict(page=1,start=0,end=len(TEXT),sha256=h)
    eqs=(
        ("drive","torque/torque_to_current"),
        ("nom","drive-(c0*s+nu*v+jm*a+cv2*s*v**2)"),
        ("den","cl+cl2*axis*s"),
        ("load_estimate","axis*nom/den"),
    )
    m=compile_model(dict(
        schema="oeal.algorithm-spec/1",id="marchal-sensorless-load-torque",
        source_sha256=h,period_s=.006,
        assumptions=[
            "Static sample enumeration, not a fixed-rate plant: actual timestamps retained.",
            "Normalized numeric coordinates per public author implementation.",
            "External tanh(20*v) or sign basis, native source-bound arithmetic.",
            "Shoulder and elbow frames explicitly distinct; source data are actuator torque.",
        ],
        inputs={n:"1" for n in ("torque","torque_to_current","c0","cv2","nu","cl",
                                 "jm","cl2","axis","s","v","a")},
        parameters={},states={},updates={},outputs=dict(load_estimate="load_estimate",den="den"),
        equations=[dict(name=n,expr=e,unit="1",anchor=anchor) for n,e in eqs],
    ),source)
    if document_hash(m.description)!=MODEL_SHA:
        raise ValueError("reviewed model identity differs")
    return m,source


def native(m,joint,torque,v,a,shape):
    if joint not in PARAMS or not all(math.isfinite(x) for x in (torque,v,a,shape)):
        raise ValueError("invalid joint condition")
    gain,c0,cv2,nu,cl,jm,cl2,axis=PARAMS[joint]
    if not -1.<=shape<=1.:
        raise ValueError("unreviewed sign feature")
    o=m.step(dict(torque=torque,torque_to_current=gain,c0=c0,cv2=cv2,nu=nu,cl=cl,
                  jm=jm,cl2=cl2,axis=axis,s=shape,v=v,a=a),{})["outputs"]
    if o["den"]<.06:
        raise ValueError("unsafe denominator")
    return o["load_estimate"]


def reference(joint,torque,v,a,shape=None,wrong_frame=False):
    """Independent vectorized implementation of reviewed source convention."""
    gain,c0,cv2,nu,cl,jm,cl2,axis=PARAMS[joint]
    s=np.tanh(20*v) if shape is None else shape
    q=torque/gain-(c0*s+nu*v+jm*a+cv2*s*v*v)
    if joint==3 and not wrong_frame:
        return -q/(cl-cl2*s)
    return q/(cl+cl2*s)


def load(raw):
    a=np.loadtxt(io.BytesIO(raw))
    if (a.ndim!=2 or a.shape[1]!=7 or not np.isfinite(a).all()
            or len(a)<9000 or len(a)>10000 or not (np.diff(a[:,0])>0).all()
            or not 59.9<a[-1,0]-a[0,0]<60.1):
        raise ValueError("unexpected source calibration record")
    return a


def rms(a):
    return float(np.sqrt(np.mean(a*a)))


def energy(t,x):
    return float(np.sum((x[1:]**2+x[:-1]**2)*.5*np.diff(t)))


def run(assets):
    m,s=model()
    results=[]
    audit=[]
    rows=0
    for exp in EXPS:
        a2=load(assets[DATA+f"data_file_2_Exp{exp}.txt"])
        a3=load(assets[DATA+f"data_file_3_Exp{exp}.txt"])
        if len(a2)!=len(a3):
            raise ValueError("source row-pair count differs")
        skew=np.abs(a2[:,0]-a3[:,0])
        for j,a in ((2,a2),(3,a3)):
            t,q,v,acc,_,tau,_=a.T
            q=q/180*np.pi
            v_rad=v/180*np.pi
            a_rad=acc/180*np.pi
            g=np.tanh(20*v_rad)
            gsign=np.sign(v_rad)
            base=reference(j,tau,v_rad,a_rad)
            literal=reference(j,tau,v_rad,a_rad,gsign)
            got=np.array([native(m,j,float(x),float(y),float(z),float(g0))
                          for x,y,z,g0 in zip(tau,v_rad,a_rad,g,strict=True)])
            got_sign=np.array([native(m,j,float(x),float(y),float(z),float(g0))
                               for x,y,z,g0 in zip(tau,v_rad,a_rad,gsign,strict=True)])
            e=float(np.max(np.abs(got-base)))
            es=float(np.max(np.abs(got_sign-literal)))
            if max(e,es)>1e-10:
                raise ValueError("native load torque reference mismatch")
            unit_negative=reference(j,tau,v,acc)
            frame_negative=reference(j,tau,v_rad,a_rad,wrong_frame=True)
            # Source paper discards the first and last 0.1s and additionally uses
            # smoothing; this diagnostic reports unsmoothed samplewise costs only.
            trim=(t>=t[0]+.1)&(t<=t[-1]-.1)
            near=np.abs(v_rad)<.05
            if not np.any(near):
                raise ValueError("source zero-speed neighborhood absent")
            result=dict(
                experiment=exp,joint=j,source_rows=len(a),duration_s=float(t[-1]-t[0]),
                relative_time_skew_max_s=float(np.max(skew)),
                source_dt_min_s=float(np.min(np.diff(t))),source_dt_max_s=float(np.max(np.diff(t))),
                source_q_range_rad=[float(q.min()),float(q.max())],
                author_code_load_rms_Nm=rms(got),author_code_load_peak_Nm=float(np.max(np.abs(got))),
                unsmoothed_full_integral_Nm2s=energy(t,got),
                unsmoothed_trimmed_integral_Nm2s=energy(t[trim],got[trim]),
                independent_native_max_Nm=e,independent_native_sign_max_Nm=es,
                literal_sgn_difference_rms_Nm=rms(got_sign-got),
                literal_sgn_difference_peak_Nm=float(np.max(np.abs(got_sign-got))),
                near_zero_count=int(np.count_nonzero(near)),
                near_zero_sign_difference_rms_Nm=rms((got_sign-got)[near]),
                degrees_as_radians_difference_rms_Nm=rms(unit_negative-got),
                no_elbow_frame_reversal_difference_rms_Nm=rms(frame_negative-got),
            )
            results.append(result)
            audit.append((exp,j,len(a),e,es,rms(got)))
            rows+=len(a)
    return dict(
        paper_doi=DOI,paper_source=PAPER,author_repository=REPO,author_commit=COMMIT,
        source_status=("institutional paper PDF reviewed online; "
                       "public source code/logs bytes pinned"),
        source_transcription_sha256=s["source_sha256"],model_description_sha256=document_hash(m.description),
        source_asset_hashes={**PINS,**DATA_PINS},native_aggregate_trace_sha256=sha(canonical(audit)),
        source_dataset_kind="real-world author calibration actuator torque and angular kinematics",
        data_license_unconfirmed=True,source_experiments=8,source_logged_joint_rows=rows,
        native_evaluations=2*rows,source_measured_load_torque_rows=0,
        original_author_code_diff_Nm=max(v["independent_native_max_Nm"] for v in results),
        literal_sgn_reference_diff_Nm=max(v["independent_native_sign_max_Nm"] for v in results),
        per_file=results,
        source_reported_calibration_NRMSE_max=.4470,
        source_reported_stiff_pick_place_NRMSE=2.0031,
        source_reported_other_config_min_NRMSE=.7401,
        source_code_smoothing_not_applied=True,source_MuJoCo_calibration_rerun=False,
        source_CMA_ES_rerun=False,full_paper_acceptance=False,hardware_acceptance=False,
    )


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--verify-only",action="store_true")
    a=p.parse_args(argv)
    raw=canonical(run(verified_assets(a.source_root)))
    if a.verify_only:
        if a.out.read_bytes()!=raw:
            raise ValueError("result replay differs")
    else:
        with a.out.open("xb") as f:
            f.write(raw)
    print(sha(raw))


if __name__=="__main__":
    main()
