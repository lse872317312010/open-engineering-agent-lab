"""Lizarraga exact measured-input PID command/driver-epoch witness, no plant fitting."""
import argparse
import hashlib
import io
import json
import math
import os
import secrets
import stat
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import frontier_lizarraga_pid as prior
from benchmarks import jakobeit_stratified as atom

ROOT = Path(__file__).resolve().parents[1]
DOI, COMMIT = prior.DOI, prior.COMMIT
TREE_SHA = "9c50ec1091b2f17327b7398c6a63f0e444b314b679233be0863e59cc1081d1a6"
PINS = {
    "benchmarks/frontier_lizarraga_pid.py":
        "8feae3c7016ecefd88c8b30bca7befd3309577af283555eaf0823e232e242a12",
    "benchmarks/jakobeit_stratified.py":
        "93202accdfde1691a0ea8c550a8fab0165310e16dc54c3dde57c71fa3efd6e43",
}
FIRMWARE = "firmware/TunePID_L298N/"
COHORTS = ("data_experiments_DC_L298N_A90","data_experiments_L298N_A90")
C_FILE = FIRMWARE+"C.ino"
HARNESS = r"""
#include <cmath>
#include <cstdio>
float Kp,Ki,Kd,Ts_s,e_deadband;
float u_min=-255.0f,u_max=255.0f,I=0.0f,e_i=0.0f;
int applied=0;
const int pin_LED=2,LOW=0,HIGH=1;
void digitalWrite(int,int){}
void G(int u){applied=u;}
void stop_G(){applied=0;}
#include "C.ino"
int main(){
 int n;
 while (scanf("%f %f %f %f %f %d",&Kp,&Ki,&Kd,&Ts_s,&e_deadband,&n)==6){
  reset_C();stop_G();
  for(int k=0;k<n;k++){
   float r,y;if(scanf("%f %f",&r,&y)!=2)return 2;
   int u=0;
   if(k>0){u=(int)C(r,y);Policy(r,y,u);}
   printf("%d %d\n",u,applied);
  }
 }
 return 0;
}
"""


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def pinned(root):
    base=Path(root).absolute()
    if base.resolve()!=base or not base.is_dir():
        raise ValueError("exact unlinked source root required")
    for name,digest in PINS.items():
        if sha((ROOT/name).read_bytes())!=digest:
            raise ValueError("reviewed dependency differs")
    tree_path=base/"tree.json"
    if tree_path.resolve()!=tree_path:
        raise ValueError("linked source tree")
    raw=tree_path.read_bytes()
    if sha(raw)!=TREE_SHA:
        raise ValueError("exact official commit tree response required")
    tree=json.loads(raw)
    if tree["sha"]!=COMMIT or tree["truncated"] is not False:
        raise ValueError("unverified commit tree response")
    records={r["path"]:r for r in tree["tree"] if r["type"]=="blob"}
    selected=[k for k in records if k.startswith(FIRMWARE)]
    selected+=["README.md","data/README.md","LICENSE","matlab/acquireExperiment.m",
               "matlab/main_learning.m"]
    cohorts={}
    for c in COHORTS:
        folder=f"data/{c}/"
        logs=sorted(k for k in records if k.startswith(folder+"gen_001/") and k.endswith(".mat"))
        state=folder+"gen_001_state.mat"
        if len(logs)!=(20 if c==COHORTS[0] else 8):
            raise ValueError("unexpected generation-one cohort cardinality")
        selected.extend([state,*logs])
        cohorts[c]=(state,logs)
    blobs={}
    for name in selected:
        path=base/name
        if path.resolve()!=path or not path.is_file():
            raise ValueError("missing or linked source: "+name)
        data=path.read_bytes()
        desc=records[name]
        if (len(data)!=desc["size"] or hashlib.sha1(
                b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()!=desc["sha"]):
            raise ValueError("source Git object identity differs: "+name)
        blobs[name]=data
    state,logs=cohorts[COHORTS[0]]
    prior._checked_bytes(blobs[state],prior.STATE)
    if [Path(k).name for k in logs]!=[x[0] for x in prior.LOGS]:
        raise ValueError("not the earlier reviewed additional cohort")
    for log,desc in zip(logs,prior.LOGS,strict=True):
        prior._checked_bytes(blobs[log],desc)
    return blobs,cohorts


def round_away(v):
    return int(math.copysign(math.floor(abs(float(v))+.5),float(v)))


def decode(blob):
    from scipy.io import loadmat

    return loadmat(io.BytesIO(blob),simplify_cells=True,verify_compressed_data_integrity=True)


def prepare(e):
    data,req,app=e["data"],e["request"],e["applied"]
    t=np.asarray(data["t_ms"])
    logged=np.asarray(data["u"])
    if (not np.array_equal(t,np.arange(121)*25)
            or not np.allclose(data["t_s"],t/1000,rtol=0,atol=1e-12)
            or logged.shape!=(121,) or not np.isfinite(logged).all()
            or not np.array_equal(logged,logged.astype(int)) or max(abs(logged))>255
            or logged[0]!=0 or e["command"]["endLine"]!="END,3000"
            or e["summary"]["nSamples"]!=121
            or e["summary"]["t0_ms"]!=0 or e["summary"]["tf_ms"]!=3000
            or np.asarray(e["command"]["errLine"]).size!=0):
        raise ValueError("incomplete or invalid recorded epoch")
    word=e["command"]["runCmd"].split(",")
    ack=e["command"]["ackLine"].split(",")
    if len(word)!=10 or word[0]!="RUN" or len(ack)!=15 or ack[0]!="ACK":
        raise ValueError("missing exact source RUN/ACK")
    vals=list(map(float,word[1:]))
    reqkeys=("A","Kp","Ki","Kd","t_step_ms","Tf_ms","Ts_ms","CPR","e_deadband")
    if max(abs(vals[i]-float(req[k])) for i,k in enumerate(reqkeys))>5.001e-7:
        raise ValueError("sent RUN and requested values differ")
    if vals[4:]!=[500.,3000.,25.,1336.,.5]:
        raise ValueError("outside known source acquisition configuration")
    appkeys=("A_requested","A_applied","Kp","Ki","Kd","t_step_ms","Tf_ms","Ts_ms",
             "CPR","DPP","e_deadband","u_min","u_max","dir")
    if [float(app[k]) for k in appkeys]!=list(map(float,ack[1:])):
        raise ValueError("ACK and decoded applied values differ")
    # ACK decimal rounding and source RUN float32 parse are distinct.
    for i,k in enumerate(("A_requested","Kp","Ki","Kd","t_step_ms","Tf_ms",
                          "Ts_ms","CPR","e_deadband")):
        if abs(float(np.float32(vals[i]))-float(app[k]))>5.001e-7:
            raise ValueError("source applied gain/setting differs")
    if (app["dir"]!=-1 or app["u_min"]!=-255 or app["u_max"]!=255):
        raise ValueError("unexpected source direction or limits")
    f=np.float32
    dpp=f(f(360)/f(vals[7]))
    if abs(float(dpp)-app["DPP"])>5.01e-10:
        raise ValueError("encoder scale differs")
    target=f(dpp*f(round_away(f(vals[0])/dpp)))
    if abs(float(target)-app["A_applied"])>5.001e-7:
        raise ValueError("source reference quantization differs")
    yraw=np.asarray(data["y"],dtype=float)
    rraw=np.asarray(data["r"],dtype=float)
    if not all(x.shape==(121,) and np.isfinite(x).all() for x in (yraw,rraw)):
        raise ValueError("invalid recorded reference or encoder")
    counts=[round(float(v)/float(dpp)) for v in yraw]
    # H() casts the signed integer encoder count then multiplies by float32 DPP.
    y=np.asarray([f(f(k)*dpp) for k in counts],dtype=np.float32)
    r=np.asarray([f(0) if epoch<vals[4] else target for epoch in t],dtype=np.float32)
    ey=float(max(abs(y.astype(float)-yraw)))
    er=float(max(abs(r.astype(float)-rraw)))
    if max(ey,er)>5.001e-7:
        raise ValueError("outside expected six-decimal log aperture")
    return dict(kp=f(vals[1]),ki=f(vals[2]),kd=f(vals[3]),dt=f(f(vals[6])/f(1000)),
                deadband=f(vals[8]),r=r,y=y,logged=logged.astype(int),max_encoder_error_deg=ey,
                max_reference_error_deg=er,request=tuple(float(req[k]) for k in ("Kp","Ki","Kd")))


def project(x,mode="source"):
    if mode not in ("source","stale_y","no_deadband_reset","unconditional_integrator"):
        raise ValueError("unknown recurrence hypothesis")
    f=np.float32
    kp,ki,kd,dt,dead=(x[k] for k in ("kp","ki","kd","dt","deadband"))
    integral=ei=f(0)
    u=[0]
    applied=[0]
    dead_count=held_integrator=0
    for k in range(1,len(x["y"])):
        r=x["r"][k]
        y=x["y"][k-1 if mode=="stale_y" else k]
        e=f(r-y)
        P=f(kp*e)
        D=f(f(kd*f(e-ei))/dt)
        trial=f(integral+f(f(ki*dt)*e))
        raw=f(f(P+trial)+D)
        clipped=f(min(255.,max(-255.,raw)))
        if (mode=="unconditional_integrator" or raw==clipped
                or (raw>255 and e<0) or (raw<-255 and e>0)):
            integral=trial
        else:
            held_integrator+=1
        command=round_away(f(min(255.,max(-255.,f(f(P+integral)+D)))))
        ei=e
        u.append(command)
        if abs(e)<dead:
            if mode!="no_deadband_reset":
                integral=ei=f(0)
            applied.append(0)
            dead_count+=1
        else:
            applied.append(command)
    return dict(command=np.asarray(u),effective=np.asarray(applied),
                deadband_ticks=dead_count,conditional_integrator_holds=held_integrator)


def c_replay(blobs,prepared):
    # Only the reviewed C.ino contains executable code; wrapper mocks driver and LED.
    # No controller firmware deployment, GPIO or serial/hardware interaction.
    lines=[]
    for x in prepared:
        lines.append(" ".join([*(format(float(x[k]),".9g") for k in
                                  ("kp","ki","kd","dt","deadband")),"121"]))
        lines.extend(f"{float(r):.9g} {float(y):.9g}" for r,y in zip(x["r"],x["y"],strict=True))
    with tempfile.TemporaryDirectory() as tmp:
        root=Path(tmp)
        (root/"C.ino").write_bytes(blobs[C_FILE])
        (root/"harness.cpp").write_text(HARNESS)
        subprocess.run(["g++","-std=c++17","-O0","-ffp-contract=off","-fno-fast-math",
                        str(root/"harness.cpp"),"-o",str(root/"check")],
                       check=True,capture_output=True,timeout=30)
        out=subprocess.run([str(root/"check")],input=("\n".join(lines)+"\n").encode(),
                           check=True,capture_output=True,timeout=15).stdout
    p=np.loadtxt(io.BytesIO(out),dtype=int)
    if p.shape!=(len(prepared)*121,2):
        raise ValueError("reviewed source host harness output shape differs")
    return p.reshape(len(prepared),121,2)


def compare(pred,logged):
    diff=np.asarray(pred)-np.asarray(logged)
    return dict(mismatch_ticks=int(np.count_nonzero(diff)),maximum_abs_count=int(max(abs(diff))))


def replay(source):
    blobs,cohorts=pinned(source)
    metadata=[]
    prepared=[]
    for c,(state,logs) in cohorts.items():
        cp=decode(blobs[state])
        h=cp["History"]
        gains=np.column_stack([h[k] for k in ("Kp","Ki","Kd")])
        if len(gains)!=len(logs):
            raise ValueError("checkpoint first generation size differs")
        found=set()
        for path in logs:
            e=decode(blobs[path])["E"]
            x=prepare(e)
            ix=np.flatnonzero(np.max(abs(gains-np.array(x["request"])),axis=1)<1e-12)
            if len(ix)!=1 or int(ix[0]) in found or h["gen"][ix[0]]!=1:
                raise ValueError("not a unique checkpoint generation candidate")
            i=int(ix[0])
            found.add(i)
            prepared.append(x)
            metadata.append(dict(cohort=c,filename=Path(path).name,
                checkpoint_index=int(h["idx"][i]),checkpoint_acquisition_flag=bool(h["valid"][i]),
                source_abs_angle_guard_exceeded=bool(max(abs(e["data"]["y"]))>cp["pen"]["y_abs_max"]),
                checkpoint_penalty_ge_Jfail=bool(h["P"][i]>=cp["pen"]["Jfail"])))
        if found!=set(range(len(logs))):
            raise ValueError("checkpoint first generation mapping incomplete")
    compiled=c_replay(blobs,prepared)
    rows=[]
    for x,meta,reference in zip(prepared,metadata,compiled,strict=True):
        actual=project(x)
        if (not np.array_equal(actual["command"],reference[:,0])
                or not np.array_equal(actual["effective"],reference[:,1])):
            raise ValueError("independent Python float32 and reviewed C.ino differ")
        logged=x["logged"]
        alternatives={k:compare(project(x,k)["command"],logged)
                      for k in ("stale_y","no_deadband_reset","unconditional_integrator")}
        rows.append(dict(**meta,samples=121,closed_loop_command_updates=120,
             command=compare(actual["command"],logged),
             wrong_postpolicy_as_logged=compare(actual["effective"],logged),
             conditional_driver_command_changes=int(np.count_nonzero(
                 actual["effective"]!=actual["command"])),
             deadband_ticks=actual["deadband_ticks"],
             conditional_integrator_holds=actual["conditional_integrator_holds"],
             max_encoder_error_deg=x["max_encoder_error_deg"],
             max_reference_error_deg=x["max_reference_error_deg"],negative=alternatives))
    return dict(doi=DOI,source_commit=COMMIT,source_tree_sha256=TREE_SHA,
        runner_sha256=sha(Path(__file__).read_bytes()),core_pins=PINS,
        source_files={k:dict(bytes=len(v),sha256=sha(v)) for k,v in sorted(blobs.items())},
        host_harness_sha256=sha(HARNESS.encode()),rows=rows,
        command_samples=len(rows)*121,actual_controller_updates=len(rows)*120,
        actual_firmware_binary_verified=False,source_paper_campaign_mapping_verified=False,
        measured_terminal_voltage_available=False,independent_hardware=False,
        original_scientific_acceptance=False,native_closed_loop=False)


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--verify-only",action="store_true")
    a=p.parse_args(argv)
    path=atom.checked_output(a.out,a.source,a.verify_only)
    with atom.output_directory(path) as fd:
        raw=(json.dumps(replay(a.source),sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
        atom.checked_output(path,a.source,a.verify_only)
        atom.same_parent(path,fd)
        if a.verify_only:
            f=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
            with os.fdopen(f,"rb") as stream:
                info=os.fstat(stream.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_size!=len(raw)
                        or stream.read(len(raw)+1)!=raw):
                    raise ValueError("existing result differs")
            return
        name=".lizarraga-stage-"+secrets.token_hex(16)
        stage=os.open(name,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600,dir_fd=fd)
        try:
            atom.write_stage(stage,raw)
            atom.checked_output(path,a.source,False)
            atom.same_parent(path,fd)
            os.link(name,path.name,src_dir_fd=fd,dst_dir_fd=fd,follow_symlinks=False)
        finally:
            os.unlink(name,dir_fd=fd)


if __name__=="__main__":
    main()
