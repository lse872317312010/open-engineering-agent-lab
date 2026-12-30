"""BAM eRob measured integral momentum fit and disjoint whole-log holdout."""
import argparse
import hashlib
import json
import math
import os
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import frontier_bam_erob as source

DOI = source.DOI
ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/frontier_bam_erob.py":
        "5b6bab83f225c92962903c2b8fab3b25b0c51c4ba3c541e98e0337700866f567",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
}
# Predeclared source M1 parameter bounds from author's erob_actuator.py.
LIMITS = ((1.,.001,0.,0.),(15.,2.,10.,30.))
WINDOW = 50
MIN_SPEED = .1
DT = source.DT


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def split(logs):
    groups = {"train":[], "mass_only":[], "gain_only":[], "both":[]}
    for r in logs:
        heavy,fast = r[1]==19.6,r[2]==100
        label = ("both" if heavy and fast else "mass_only" if heavy
                 else "gain_only" if fast else "train")
        groups[label].append(r)
    names = [r[0] for group in groups.values() for r in group]
    if len(names)!=60 or len(set(names))!=60 or (
        [len(groups[k]) for k in groups]!=[39,6,13,2]
    ):
        raise ValueError("source disjoint split inventory differs")
    return groups


def integrals(group, demand=False):
    """Actual 50ms nonoverlap enabled, sign-continuous moving windows."""
    X,y,jknown = [],[],[]
    exclusions = {"disabled":0,"near_zero_or_reversal":0}
    integral_gap = 0.
    for _,mass,_,_,d in group:
        for i in range(0,6000,WINDOW):
            s = d[i:i+WINDOW+1]
            v,q = s[:,1],s[:,0]
            if not np.all(s[:,5]==1):
                exclusions["disabled"]+=1
                continue
            if not (np.all(v>MIN_SPEED) or np.all(v<-MIN_SPEED)):
                exclusions["near_zero_or_reversal"]+=1
                continue
            u = s[:,4] if demand else s[:,3]
            te = -(mass+1.3/2)*9.80665*.5*np.sin(q)

            def integral(a):
                nonlocal integral_gap
                result = float(np.sum((a[1:]+a[:-1])*.5)*DT)
                independent = math.fsum((float(x)+float(y))*.5*DT
                                        for x,y in zip(a[:-1],a[1:],strict=True))
                integral_gap=max(integral_gap,abs(result-independent))
                return result

            dv = v[-1]-v[0]
            j = (mass+1.3/3)*.25
            X.append([integral(u),-dv,-integral(np.sign(v)),-integral(v)])
            y.append(j*dv-integral(te))
            jknown.append(j)
    if len(X)+sum(exclusions.values())!=len(group)*120 or integral_gap>1e-12:
        raise ValueError("window inventory/integral reference differs")
    return np.asarray(X),np.asarray(y),np.asarray(jknown),exclusions,integral_gap


def fit_only(group):
    from scipy.optimize import lsq_linear

    X,y,_,excluded,gap=integrals(group)
    if len(X)!=2853 or np.linalg.matrix_rank(X)!=4:
        raise ValueError("training design rank or count differs")
    fit=lsq_linear(X,y,bounds=LIMITS)
    if not fit.success or not np.isfinite(fit.x).all():
        raise ValueError("bounded training calibration failed")
    # The reviewed fit is interior, so independently solve normal equations;
    # a future active-bound case needs another reference rather than silent promotion.
    reference=np.linalg.solve(X.T@X,X.T@y)
    lo,hi=map(np.asarray,LIMITS)
    if np.any(fit.x<=lo+1e-7) or np.any(fit.x>=hi-1e-7):
        raise ValueError("new active-bound condition not verified")
    diff=float(np.max(abs(fit.x-reference)))
    if diff>1e-8:
        raise ValueError("independent calibration mismatch")
    return fit.x, {
        "accepted_windows":len(X),"excluded":excluded,"rank":4,
        "condition":float(np.linalg.cond(X)),"independent_parameter_max_abs":diff,
        "integral_reference_max":gap,"training_momentum_rms_Nms":float(
            np.sqrt(np.mean((X@fit.x-y)**2))
        ),
    }


def metric(x):
    return {"rms":float(np.sqrt(np.mean(x*x))),"mean":float(np.mean(x)),
            "max_abs":float(np.max(abs(x)))}


def residuals(group,theta,author):
    X,y,j,exclusions,gap=integrals(group)
    bad,yy,jj,ex2,gap2=integrals(group,demand=True)
    if not np.array_equal(y,yy) or not np.array_equal(j,jj) or ex2!=exclusions:
        raise ValueError("port negative support differs")
    zero=theta.copy()
    zero[2:]=0.
    out={}
    for name,m,p in (("fit_measured_current",X,theta),("fit_wrong_demand_port",bad,theta),
                     ("fit_zero_friction",X,zero),("author_M1_unknown_split",X,author)):
        e=m@p-y
        out[name]={"momentum_residual_Nms":metric(e),
                   "conditional_delta_v_residual_rad_s":metric(e/(j+p[1]))}
    return {"logs":len(group),"accepted_windows":len(X),"excluded":exclusions,
            "independent_integral_max":max(gap,gap2),"modes":out}


def analyze(root):
    for name,digest in PINS.items():
        p=ROOT/name
        if p.resolve()!=p or sha(p.read_bytes())!=digest:
            raise ValueError("reviewed native source pin differs")
    raw=source.source_bytes(Path(root).absolute())
    logs=source.parse_logs(raw["erob80_100.tgz"])
    groups=split(logs)
    theta,training=fit_only(groups["train"])
    pfit=dict(zip(("kt","armature","friction_base","friction_viscous"),
                  map(float,theta),strict=True))
    author=source.parameters(raw)[0]
    author_vec=np.array([author[k] for k in pfit])
    # Entire held-out logs, no per-log reinitialization after first measured state.
    hold=sorted(sum((groups[k] for k in ("mass_only","gain_only","both")),[]),key=lambda r:r[0])
    group_for={r[0]:key for key in ("mass_only","gain_only","both") for r in groups[key]}
    compiler=source.compile_kinematics()
    zero=pfit|{"friction_base":0.,"friction_viscous":0.}
    simulation=[]
    for label,p,mode in (
        ("fit_measured_current",pfit,"measured_current"),
        ("fit_wrong_demand_port",pfit,"demand_not_current"),
        ("fit_zero_friction",zero,"measured_current"),
        ("author_M1_unknown_split",author,"measured_current"),
    ):
        try:
            r=source.rollout(hold,p,1,mode,compiler if label=="fit_measured_current" else None)
        except ValueError as exc:
            # Preserve failed full branch if source speed limit is exceeded. No repaired rerun.
            if "velocity clip unexpectedly active" not in str(exc):
                raise
            simulation.append({"label":label,"status":"rejected_source_speed_limit"})
            continue
        # Existing native model bound and independent scalar kinematic cross-check.
        if label=="fit_measured_current" and r["compiler_max_abs"]>=1e-10:
            raise ValueError("native kinematics reference mismatch")
        tr=r.pop("trace_mae_rad")
        by_group={k:float(np.mean([v for v,log in zip(tr,hold,strict=True)
                                  if group_for[log[0]]==k]))
                  for k in ("mass_only","gain_only","both")}
        simulation.append({"label":label,"status":"completed",
                           "group_angle_mae_rad":by_group,**r})
    return {
        "doi":DOI,"author_source_commit":source.COMMIT,
        "manuscript_sha256":source.PINS["manuscript.pdf"][1],
        "measured_archive_sha256":source.PINS["erob80_100.tgz"][1],
        "source_model_sha256":source.PINS["model.py"][1],
        "source_author_M1_sha256":source.PINS["m1.json"][1],
        "source_bounds_sha256":source.PINS["erob_actuator.py"][1],
        "source_log_count":60,"source_samples":360060,
        "source_archive_separate_license_confirmed":False,
        "split_log_counts":{k:len(v) for k,v in groups.items()},
        "train_excludes_mass_kg":19.6,"train_excludes_kp":100,
        "window_samples":WINDOW,"moving_min_abs_speed_rad_s":MIN_SPEED,
        "fit_parameter_order":list(pfit),"fit_parameters":pfit,
        "fit_source_bounds":list(map(list,LIMITS)),
        "fit_train_summary":training,
        "heldout_window_summary":{
            k:residuals(v,theta,author_vec) for k,v in groups.items() if k!="train"
        },
        "heldout_full_summary":residuals(hold,theta,author_vec),
        "heldout_forward_rollouts":simulation,
        "full_holdout_initial_state_only":True,"train_fit_uses_heldout":False,
        "author_original_membership_known":False,
        "measured_flux_or_friction_torque_truth_available":False,
        "author_optimizer_reproduced":False,"physical_cause_identified":False,
        "full_paper_acceptance":False,"hardware_acceptance":False,
        "runner_sha256":sha(Path(__file__).read_bytes()),
    }


def encode(r):
    return (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def publish(path,raw,verify):
    p=Path(path).absolute()
    if p.parent.resolve()!=p.parent or p.is_symlink():
        raise ValueError("unsafe output path")
    if verify:
        if not p.is_file() or p.read_bytes()!=raw:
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


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-root",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--verify-only",action="store_true")
    a=p.parse_args()
    publish(a.out,encode(analyze(a.source_root)),a.verify_only)
