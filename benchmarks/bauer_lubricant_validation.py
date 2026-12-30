"""Bauer eight exact measured validation logs, source fixed observer; no refit."""
import argparse
import hashlib
import io
import json
import os
import tempfile
from pathlib import Path

import numpy as np

from benchmarks import bauer_lubricant_observer as base
from oeal import multiphysics

DOI = "10.1109/IECON58223.2025.11221072"
REGISTRY_SHA = "5f0dc8b0e3b678301dc86d1360b8956921ed86b9f2f8010197c32d6ec101ef71"
BASE_SHA = "894624c1eb407e5cc86fe17b8fa8e70f8c1065d5a47374f0eaf661d5ede79fb0"
# Original public registry file ID, directory, name, bytes, MD5, independently read SHA, rows, dt.
FILES = {
    381735: ("heat-up","theta_dot=0p3142.csv",55194653,"073099af422687e0f20247c72bc5dee4",
             "0f23964a51604f8df3759e0047581bfe9747285dd68e52fd8d7c6243592c850e",864001,.0025),
    381729: ("heat-up","theta_dot=0p6283.csv",5413972,"b0f494e7a0315e3fcd7464505f05ef03",
             "99b2e1b1d1f74eef3afa19c7c87fe2a6cd28a94dc1774628cad45c4f5c1d3f46",86401,.025),
    381726: ("heat-up","theta_dot=0p9425.csv",54967809,"8620b74842f3d0277be91125fa88e717",
             "6c96d52aef7859e475c69547c1f0e206c219618cb353ad2628fd5b9129d6fcf9",864001,.0025),
    381730: ("heat-up","theta_dot=1p2566.csv",5338470,"d450a1be3119510117fa5e82363e5f5c",
             "2189fc93bbdfabcd97b47050d0695bd21de07e87ad48d0380fbfdd061911d35e",86401,.025),
    381727: ("heat-up","theta_dot=1p5708.csv",54565302,"fdf0fc0e427e8af194dfaed7f37e9f35",
             "a867f21befd4e4852be3182291075211399917a0047e6ce309fbfe097b9eba1c",864001,.0025),
    381736: ("long-term","theta_dot_1=0p6283_theta_dot_2=0p9425.csv",
             36596654,"d220a56c723d07ad58ae5a7b5f42599f",
             "8e62c6b9aed68c589f6fb16fb2c4b18158ff325dec5870606f651bd02831ae88",576001,.025),
    381740: ("long-term","theta_dot_1=1p2566_theta_dot_2=0p3142.csv",
             36144164,"b212d94cc224170136ed9d370225ecde",
             "1e17f06bfc59f3b526dceca385f9a19c3d3518cafd84cc32d776c6c9140c8e18",576001,.025),
    381732: ("cool-down","cool-down.csv",26352157,"bb938b4f04f9647f3cf8bfa51df75854",
             "15e528f36e97640645fed9c4071360b8e03ec145674b97d3383881a152cab1c3",432001,.1),
}
ROOT = Path(__file__).resolve().parents[1]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def exact(path,size,digest):
    p=Path(path).absolute()
    if p.resolve()!=p or not p.is_file() or p.stat().st_size!=size:
        raise ValueError("exact source path/size mismatch")
    raw=p.read_bytes()
    if sha(raw)!=digest:
        raise ValueError("exact source digest mismatch")
    return raw


def registry(root):
    if Path(base.__file__).resolve()!=ROOT/"benchmarks/bauer_lubricant_observer.py":
        raise ValueError("prior observer import identity mismatch")
    if sha(Path(base.__file__).read_bytes())!=BASE_SHA:
        raise ValueError("prior observer source pin differs")
    base.verify_native()
    raw=exact(Path(root)/"registry.json",24681,REGISTRY_SHA)
    data=json.loads(raw)["data"]
    v=data["latestVersion"]
    entries={f["dataFile"]["id"]:f for f in v["files"]
             if f.get("directoryLabel","").startswith("validation/")}
    if ((v["versionNumber"],v["versionMinorNumber"])!=(1,0)
            or v["datasetPersistentId"]!="doi:10.18419/DARUS-5015"
            or v["license"]["name"]!="CC BY 4.0" or set(entries)!=set(FILES)):
        raise ValueError("official registry version or validation inventory differs")
    for fid,(group,name,size,md5,_,_,_) in FILES.items():
        f=entries[fid]
        x=f["dataFile"]
        if (
            f["directoryLabel"]!="validation/"+group or x["originalFileName"]!=name
            or x["originalFileSize"]!=size or x["checksum"]!={"type":"MD5","value":md5}
        ):
            raise ValueError("official original-file registry identity differs")
    return entries


def read(root,fid):
    _,_,size,md5,digest,rows,dt=FILES[fid]
    raw=exact(Path(root)/f"{fid}.csv",size,digest)
    if hashlib.md5(raw).hexdigest()!=md5:
        raise ValueError("official original-file MD5 differs")
    stream=io.BytesIO(raw)
    if tuple(stream.readline().decode("utf-8-sig").strip().split(","))!=base.HEADER:
        raise ValueError("original file header differs")
    a=np.loadtxt(stream,delimiter=",")
    if (a.shape!=(rows,6) or not np.isfinite(a).all()
            or not np.allclose(a[:,0],np.arange(rows)*dt,rtol=0,atol=1e-8)):
        raise ValueError("original file dimensional/cadence mismatch")
    return a


def step(x,u,observer,dt):
    lane=int(observer)
    state=np.tile(x,(4,1))
    p,te=float(u[0]),float(u[1])
    th=float(u[2]) if observer else 0.
    return multiphysics.rk4(lambda t,z:base.rhs(z,p,te,th),0.,state,dt)[lane]


def matrices(observer,dt):
    """Exact linear map of the native RK4 function at this file's real cadence."""
    n=3 if observer else 2
    f=np.column_stack([step(e,np.zeros(n),observer,dt) for e in np.eye(2)])
    g=np.column_stack([step(np.zeros(2),e,observer,dt) for e in np.eye(n)])
    return f,g


def exact_zoh(observer,dt):
    """Independent closed form Cayley-Hamilton, generalized to actual cadence."""
    a=np.array([[-base.KLH/base.CL,base.KLH/base.CL],
                [base.KLH/base.CH,-(base.KLH+base.KHE)/base.CH]])
    b=np.array([[1/base.CL,0.],[0.,base.KHE/base.CH]])
    if observer:
        a=a-np.outer(base.L,[0.,1.])
        b=np.column_stack([b,base.L])
    mid=np.trace(a)/2
    d=a-mid*np.eye(2)
    w=np.sqrt(complex(d[0,0]**2+d[0,1]*d[1,0]))
    f=np.exp(mid*dt)*(np.cosh(w*dt)*np.eye(2)+(np.sinh(w*dt)/w if w else dt)*d)
    if np.max(abs(f.imag))>1e-13:
        raise ValueError("independent exact-ZOH not real")
    f=f.real
    g=np.linalg.solve(a,(f-np.eye(2))@b)
    return f,g


def propagate(f,g,u,initial):
    """Accelerated equivalent affine update, causal modal scalar recurrences."""
    from scipy.signal import lfilter

    lam,v=np.linalg.eig(f)
    if max(abs(lam))>=1 or np.linalg.cond(v)>1000:
        raise ValueError("unstable/ill-conditioned modal recurrence")
    vi=np.linalg.inv(v)
    forcing=u[:-1]@(vi@g).T
    x0=vi@initial
    modes=[]
    for k in range(2):
        y,_=lfilter([1.],[1.,-lam[k]],forcing[:,k],zi=[lam[k]*x0[k]])
        modes.append(y)
    full=np.vstack([x0,np.column_stack(modes)])@v.T
    imag=float(np.max(abs(full.imag)))
    if imag>1e-8:
        raise ValueError("modal reconstruction imaginary residual")
    return full.real


def metrics(pred,truth):
    e=pred-truth
    return {
        "mae_K":np.mean(abs(e),axis=0).tolist(),
        "max_abs_K":np.max(abs(e),axis=0).tolist(),
        "end_error_K":e[-1].tolist(),
        "rmse_K":np.sqrt(np.mean(e*e,axis=0)).tolist(),
    }


def replay(a,dt,cool):
    power=a[:,4]*a[:,5]
    neg=int(np.count_nonzero(power<0))
    # Source Eq1 absolute; no negative samples for current complete validation set.
    if neg:
        raise ValueError("new sign condition needs separate reviewed branch")
    truth=a[:,1:3]
    states={}
    reviews={}
    full_metric={}
    for observer,label in ((False,"model"),(True,"luenberger")):
        f,g=matrices(observer,dt)
        z,h=exact_zoh(observer,dt)
        inp=np.column_stack([abs(power),a[:,3],a[:,2]]) if observer else np.c_[abs(power),a[:,3]]
        for mode,initial in (("correct",truth[0]),("wrong",truth[0]+[-10.,0.])):
            k=label+"_"+mode
            x=propagate(f,g,inp,initial)
            y=propagate(z,h,inp,initial)
            gap=float(np.max(abs(x-y)))
            direct=0.
            ind=0.
            anchors=np.linspace(0,len(a)-2,64,dtype=int)
            for i in anchors:
                direct=max(direct,float(np.max(abs(step(x[i],inp[i],observer,dt)-x[i+1]))))
                ind=max(ind,float(np.max(abs(z@y[i]+h@inp[i]-y[i+1]))))
            if gap>1e-6 or direct>1e-8 or ind>1e-8:
                raise ValueError(f"native affine or exact-ZOH replay differs: {gap}/{direct}")
            full_metric[k]=metrics(x,truth)
            reviews[k]={"native_equivalent_intervals":len(a)-1,
                        "native_direct_actual_step_probes":len(anchors),
                        "native_direct_max_K":direct,
                        "independent_direct_max_K":ind,
                        "native_vs_exact_ZOH_max_K":gap}
            states[k]=x
        if cool:
            inp[:,0]=0.
            zero=propagate(f,g,inp,truth[0])
            zz=propagate(z,h,inp,truth[0])
            gap=float(np.max(abs(zero-zz)))
            anchors=np.linspace(0,len(a)-2,64,dtype=int)
            direct=max(float(np.max(abs(step(zero[i],inp[i],observer,dt)-zero[i+1])))
                       for i in anchors)
            ind=max(float(np.max(abs(z@zz[i]+h@inp[i]-zz[i+1]))) for i in anchors)
            if gap>1e-6 or direct>1e-8 or ind>1e-8:
                raise ValueError("zero-power comparator replay differs")
            k=label+"_zero_power_cooldown"
            full_metric[k]=metrics(zero,truth)
            reviews[k]={"native_equivalent_intervals":len(a)-1,
                        "native_direct_actual_step_probes":len(anchors),
                        "native_direct_max_K":direct,"independent_direct_max_K":ind,
                        "native_vs_exact_ZOH_max_K":gap}
    convergence={}
    for label in ("model","luenberger"):
        x,y=states[label+"_correct"],states[label+"_wrong"]
        hit=np.flatnonzero(np.linalg.norm(x-y,axis=1)<1.)
        convergence[label]=float(a[hit[0],0]) if len(hit) else None
    return {
        "rows":len(a),"duration_s":float(a[-1,0]),"period_s":dt,
        "negative_power_rows":neg,"measured_energy_abs_J":float(np.sum(abs(power[:-1]))*dt),
        "max_abs_speed_rad_s":float(np.max(abs(a[:,4]))),
        "initial_speed_rad_s":float(a[0,4]),"initial_temperature_C":truth[0].tolist(),
        "metrics":full_metric,"replay_checks":reviews,"initialization_delta_lt1_s":convergence,
    }


def analyze(root):
    registry(root)
    results=[]
    for fid,(group,name,size,md5,digest,_,dt) in FILES.items():
        a=read(root,fid)
        results.append({"file_id":fid,"scenario":group,"original_name":name,"bytes":size,
                        "registry_md5":md5,"sha256":digest,**replay(a,dt,group=="cool-down")})
    total=sum(r["rows"]-1 for r in results)
    if total!=4348800:
        raise ValueError("complete validation interval inventory differs")
    aggregates={}
    for label in base.LABELS:
        count=sum(r["rows"] for r in results)
        aggregates[label]={
            "sample_weighted_mae_K":[sum(r["rows"]*r["metrics"][label]["mae_K"][k]
                                          for r in results)/count for k in range(2)],
            "equal_file_mean_mae_K":[sum(r["metrics"][label]["mae_K"][k]
                                         for r in results)/len(results) for k in range(2)],
            "duration_weighted_mae_K":[sum(r["duration_s"]*r["metrics"][label]["mae_K"][k]
                                           for r in results)/sum(r["duration_s"] for r in results)
                                        for k in range(2)],
            "max_abs_K":[max(r["metrics"][label]["max_abs_K"][k] for r in results)
                         for k in range(2)],
        }
    return {
        "doi":DOI,"source_author_text":"https://arxiv.org/html/2610.23881v1",
        "dataset_doi":"10.18419/DARUS-5015","dataset_version":"1.0","dataset_license":"CC BY 4.0",
        "dataset_registry_sha256":REGISTRY_SHA,"complete_validation_file_count":len(results),
        "measured_intervals":total,"native_equivalent_intervals_four_modes":4*total,
        "results":results,"aggregates":aggregates,
        "reported_source_table_II":{"model":{"MAE":.8427,"maximum":3.4389},
                                    "luenberger":{"MAE":1.3073,"maximum":3.6098},
                                    "kalman":{"MAE":1.2956,"maximum":3.8232}},
        "source_table_II_exact_reproduced":False,"measured_friction_replaces_fitted_law":True,
        "original_Kalman_reproduced":False,"source_model_refit":False,
        "cooldown_motor_enable_measured":False,"native_direct_every_interval":False,
        "hardware_acceptance":False,"full_paper_acceptance":False,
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
