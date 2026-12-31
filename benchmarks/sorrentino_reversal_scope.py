"""Sorrentino measured effort reversal matching, not friction ground truth."""
import argparse
import json
import math
import os
import platform
import secrets
import stat
from collections import defaultdict
from pathlib import Path

import numpy as np

from benchmarks import frontier_sorrentino_friction as s
from benchmarks import jakobeit_stratified as atom
from oeal.ir import document_hash

ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/frontier_sorrentino_friction.py":
        "6b6b21e7f31f3c24d03f98907b5811b5915bf0baae1401a692a41c7eb5a8e7dc",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
FILES=("sinusoid.mat","ramp.mat")
GUARDS=(1.,10.)
MODELS=("uncorrected","cv","scv_abs","helper","wrong_motor_velocity","wrong_ratio")
POSITION_BIN=.05
SPEED_BIN=.05
MIN_SPEED=.02


def check_code():
    for rel,sha in PINS.items():
        p=ROOT/rel
        if p.resolve()!=p or s.sha(p.read_bytes())!=sha:
            raise ValueError("reviewed dependency differs: "+rel)
    if Path(s.__file__).resolve()!=ROOT/next(iter(PINS)):
        raise ValueError("source benchmark import differs")
    if Path(atom.__file__).resolve()!=ROOT/"benchmarks/jakobeit_stratified.py":
        raise ValueError("atomic helper import differs")
    return s.sha(Path(__file__).read_bytes())


def pair_indices(data,acceleration):
    if acceleration not in GUARDS:
        raise ValueError("invalid prespecified acceleration guard")
    v=data["v"]
    # Membership only from source position, velocity, acceleration and measured-current
    # validity; never use modeled effort or residual when choosing opposite direction.
    nz=(abs(v)>=MIN_SPEED)&(abs(v)<10)
    ac=abs(data["a"])<acceleration
    current=abs(data["im"])<10
    valid=nz&ac&current
    pairs=[]
    for chunk,(lo,hi) in enumerate(zip(data["edges"][:-1],data["edges"][1:],strict=True)):
        bins=defaultdict(lambda:[[],[]])
        for k in np.flatnonzero(valid[lo:hi])+lo:
            key=(int(math.floor(data["s"][k]/POSITION_BIN)),
                 int(math.floor(abs(v[k])/SPEED_BIN)))
            bins[key][int(v[k]<0)].append(int(k))
        for key,(positive,negative) in sorted(bins.items()):
            for a,b in zip(positive,negative,strict=False):
                pairs.append((chunk,*key,a,b))
    return pairs,dict(samples=len(v),stationary_or_speed_reject=int(np.sum(~nz)),
                      acceleration_reject_among_speed=int(np.sum(nz&~ac)),
                      current_reject_after_speed_accel=int(np.sum(nz&ac&~current)),
                      eligible=int(np.sum(valid)),eligible_positive=int(np.sum(valid&(v>0))),
                      eligible_negative=int(np.sum(valid&(v<0))),
                      matched_pairs=len(pairs),unmatched_eligible=int(np.sum(valid))-2*len(pairs))


def filter_currents(data):
    from scipy.signal import butter, sosfilt, sosfilt_zi, sosfiltfilt
    raw=data["im"].copy()
    adjusted=raw.copy()
    adjusted[:2]=data["goal"][0]
    adjusted[-3:]=data["goal"][-1]
    sos=butter(5,.2,btype="low",output="sos")
    causal=np.empty_like(raw)
    zero=np.empty_like(raw)
    for lo,hi in zip(data["edges"][:-1],data["edges"][1:],strict=True):
        c=adjusted[lo:hi]
        causal[lo:hi],_=sosfilt(sos,c,zi=sosfilt_zi(sos)*c[0])
        zero[lo:hi]=sosfiltfilt(sos,c)
    return {"raw":raw,"chunk_causal":causal,"chunk_zero_phase":zero}


def measure(data,pairs):
    if not pairs:
        return dict(status="no_matches",pair_count=0,groups=[],summary={})
    a=np.asarray([x[3] for x in pairs])
    b=np.asarray([x[4] for x in pairs])
    v=data["v"]
    if not (np.all(v[a]>0) and np.all(v[b]<0)
            and len(set(a)|set(b))==2*len(pairs)
            and np.all(data["c"][a]==data["c"][b])):
        raise ValueError("invalid matched direction/chunk identity")
    pd=abs(data["s"][a]-data["s"][b])
    vd=abs(abs(v[a])-abs(v[b]))
    if np.max(pd)>=POSITION_BIN+1e-12 or np.max(vd)>=SPEED_BIN+1e-12:
        raise ValueError("matched band violation")
    f={m:s.paper_friction(v,m) for m in ("cv","scv_abs","helper")}
    f["uncorrected"]=np.zeros_like(v)
    f["wrong_motor_velocity"]=s.paper_friction(data["om"],"scv_abs")
    f["wrong_ratio"]=f["scv_abs"]
    currents=filter_currents(data)
    compiled=s.compile_source()
    error=0.
    selected=np.unique(np.r_[a,b])
    probe=selected[np.linspace(0,len(selected)-1,min(256,len(selected)),dtype=int)]
    for k in probe:
        u=float(v[k])
        im=float(currents["chunk_causal"][k])
        z=compiled.step(dict(v=u,cur=im,tanhsc=math.tanh(s.SCV[0]*u),
            expabs=math.exp(-((abs(u)/s.SCV[4])**s.SCV[5]))))["outputs"]
        error=max(error,abs(z["fr"]-f["scv_abs"][k]),
                  abs(z["load"]-(s.RATIO*s.KT*im-f["scv_abs"][k])))
    summary={}
    groups={}
    bins=defaultdict(list)
    for j,(_,position,speed,_,_) in enumerate(pairs):
        bins[(position,speed)].append(j)
    for key,current in currents.items():
        effort=s.RATIO*s.KT*current
        summary[key]={}
        for model in MODELS:
            corrected=(-effort if model=="wrong_ratio" else effort)-f[model]
            odd=(corrected[a]-corrected[b])/2
            even=(corrected[a]+corrected[b])/2
            raw_odd=(effort[a]-effort[b])/2
            summary[key][model]=dict(
                odd_RMS_Nm=s.rms(odd),odd_median_Nm=float(np.median(odd)),
                even_RMS_Nm=s.rms(even),even_median_Nm=float(np.median(even)),
                abs_odd_less_than_uncorrected=int(np.sum(abs(odd)<abs(raw_odd))),
                abs_odd_greater_than_uncorrected=int(np.sum(abs(odd)>abs(raw_odd))),
                modeled_negative_friction_power_samples=int(np.sum(f[model][selected]*v[selected]<0)))
            if key=="chunk_causal":
                for code,js in bins.items():
                    g=groups.setdefault(code,dict(position_bin=code[0],speed_bin=code[1],
                                                   pairs=len(js),model={}))
                    g["model"][model]=dict(odd_median_Nm=float(np.median(odd[js])),
                                          even_median_Nm=float(np.median(even[js])))
    return dict(status="matched",pair_count=len(pairs),
                chunks_with_pairs=len(set(x[0] for x in pairs)),
                max_position_gap_rad=float(max(pd)),max_abs_speed_gap_rad_s=float(max(vd)),
                motor_joint_sign_opposed_samples=int(np.sum(data["om"][selected]*v[selected]<0)),
                compiled_probe_count=len(probe),compiler_error_Nm=error,
                compiler_sha=document_hash(compiled.description),summary=summary,
                groups=[groups[k] for k in sorted(groups)])


def compare_groups(left,right):
    # No cross-file sample pairing/training. Compare same fixed physical bin summaries only.
    left_bins={(g["position_bin"],g["speed_bin"]):g for g in left["groups"]}
    right_bins={(g["position_bin"],g["speed_bin"]):g for g in right["groups"]}
    common=sorted(left_bins.keys()&right_bins.keys())
    out=dict(common_bins=len(common),sine_only_bins=len(left_bins.keys()-right_bins.keys()),
             ramp_only_bins=len(right_bins.keys()-left_bins.keys()),model={})
    for m in MODELS:
        odd=[left_bins[k]["model"][m]["odd_median_Nm"]
             -right_bins[k]["model"][m]["odd_median_Nm"] for k in common]
        even=[left_bins[k]["model"][m]["even_median_Nm"]
              -right_bins[k]["model"][m]["even_median_Nm"] for k in common]
        out["model"][m]=dict(odd_bin_median_transfer_RMS_Nm=s.rms(odd) if common else None,
                             even_bin_median_transfer_RMS_Nm=s.rms(even) if common else None)
    return out


def replay(root):
    import h5py
    import scipy
    runner=check_code()
    s.source_identity(root)
    rows={}
    for name in FILES:
        a=s.read(root,name)
        groups={}
        for threshold in GUARDS:
            pairs,coverage=pair_indices(a,threshold)
            groups[str(threshold)]=dict(coverage=coverage,**measure(a,pairs))
        rows[name]=groups
    return dict(doi=s.DOI,source=s.SOURCE,repo=s.REPO,commit=s.COMMIT,dataset=s.DATASET,
                revision=s.REV,source_sha256={k:v[1] for k,v in s.PINS.items()},
                runtime=dict(python=platform.python_version(),numpy=np.__version__,
                             h5py=h5py.__version__,scipy=scipy.__version__),
                runner_sha256=runner,core_pins=PINS,position_bin_rad=POSITION_BIN,
                absolute_speed_bin_rad_s=SPEED_BIN,minimum_speed_rad_s=MIN_SPEED,
                accel_guards_rad_s2=GUARDS,source_current_loop_hz=20000,
                source_acquisition_hz=500,source_resampled_hz=1000,
                source_is_author_preprint_not_vor=True,model_fit_performed=False,
                source_joint_load_truth_available=False,original_pinn_recovered=False,
                original_closed_loop_acceptance=False,independent_hardware_acceptance=False,
                signed_ratio=s.RATIO,kt_Nm_A=s.KT,rows=rows,
                transfer={str(g):compare_groups(rows[FILES[0]][str(g)],rows[FILES[1]][str(g)])
                          for g in GUARDS})


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("root",type=Path)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--verify-only",action="store_true")
    args=p.parse_args(argv)
    path=atom.checked_output(args.out,args.root,args.verify_only)
    with atom.output_directory(path) as fd:
        r=replay(args.root)
        raw=(json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        atom.checked_output(path,args.root,args.verify_only)
        atom.same_parent(path,fd)
        if args.verify_only:
            f=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
            with os.fdopen(f,"rb") as stream:
                info=os.fstat(stream.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_size!=len(raw)
                        or stream.read(len(raw)+1)!=raw):
                    raise ValueError("existing result differs")
            return
        name=".sorrentino-reversal-stage-"+secrets.token_hex(16)
        stage=os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            atom.write_stage(stage,raw)
            atom.checked_output(path,args.root,False)
            atom.same_parent(path,fd)
            os.link(name,path.name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
        finally:
            os.unlink(name,dir_fd=fd)


if __name__=="__main__":
    main()
