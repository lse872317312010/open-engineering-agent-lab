"""Khorshidi same-record joint derivative/epoch diagnostic, not clock estimation."""

import hashlib
import json
from pathlib import Path

import numpy as np

from benchmarks import frontier_khorshidi_spot_contact as old

ROOT=Path(__file__).resolve().parents[1]
DOI=old.DOI
PINS={
    "benchmarks/frontier_khorshidi_spot_contact.py": (
        "a788d4479006f0d14adf6b5ba89b2a2794d927e12a3c10d9df1c76ad31eb127f"
    ),
    "benchmarks/frontier_khorshidi_spot_contact.md": (
        "59947ff80d588524562713ac226d4168961cc6c3f5f8771baa654c2804f66bb2"
    ),
}
SELECTED=(
    "data/spot_robot_q.dat","data/spot_robot_dq.dat","data/spot_robot_ddq.dat",
    "data/spot_robot_contact.dat","LICENSE","README.md","demo/run_identification.py",
    "src/dynamics/quadrupd_dynamics.py","src/dynamics/rigid_body_dynamics.py",
)
BLOCKS=(("calibration",0,3500),("heldout",7000,10500))
SHIFTS=tuple(range(-3,4))
EDGE=100
DT=.01


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def source(root):
    root=Path(root).absolute()
    if root.resolve()!=root or not root.is_dir():
        raise ValueError("exact unlinked Khorshidi source root required")
    for p,d in PINS.items():
        if digest(ROOT/p)!=d:
            raise ValueError("reviewed source convention changed")
    pdf=root/"paper.pdf"
    if pdf.resolve()!=pdf or not old.read_pin(pdf,2596806,old.AAM_SHA).startswith(b"%PDF-"):
        raise ValueError("exact author manuscript required")
    raw={}
    for name in SELECTED:
        p=root/"author"/name
        if p.resolve()!=p:
            raise ValueError("source alias")
        raw[name]=old.read_pin(p,*old.PINS[name])
    demo=raw["demo/run_identification.py"].decode()
    if not all(x in demo for x in ('cutoff_freq = 0.15','order = 5',
                                  'default="butterworth"','robot_dq = signal.filtfilt',
                                  'robot_ddq = signal.filtfilt')):
        raise ValueError("reviewed filter convention differs")
    arrays={k:old.read_array(raw[f"data/spot_robot_{k}.dat"],(dim,old.N))
            for k,dim in (("q",19),("dq",18),("ddq",18),("contact",4))}
    if not np.all((arrays["contact"]==0)|(arrays["contact"]==1)):
        raise ValueError("contact flags invalid")
    return arrays


def score(a,b,stable):
    err=a-b
    if not np.isfinite(err).all():
        raise ValueError("nonfinite comparison")
    ref=float(np.sqrt(np.mean(a*a)))
    mse=float(np.mean(err*err))
    # Independent scalar sum of squares to check aggregate denominator/order.
    import math
    scalar=math.fsum(float(v)*float(v) for v in err.ravel())/err.size
    if not math.isclose(mse,scalar,rel_tol=1e-12,abs_tol=1e-20):
        raise ValueError("independent sum of squares differs")
    return dict(rows=len(err),joint_channels=err.shape[1],
                rmse=float(math.sqrt(mse)),relative_rmse=None if ref==0 else math.sqrt(mse)/ref,
                per_joint_rmse=np.sqrt(np.mean(err*err,axis=0)).tolist(),
                same_contact_window_rows=int(stable.sum()),
                same_contact_rmse=float(np.sqrt(np.mean(err[stable]**2))) if stable.any() else None,
                transition_window_rmse=float(np.sqrt(np.mean(err[~stable]**2)))
                if (~stable).any() else None)


def block(q,dq,ddq,contact,mode):
    """All shifts use same restricted row range and no cross-block input."""
    if not (q.shape==dq.shape==ddq.shape and q.shape==(3500,12)
            and contact.shape==(3500,4)):
        raise ValueError("fixed disjoint block shape required")
    if mode not in ("recorded","additional_7p5Hz","additional_10Hz"):
        raise ValueError("unknown filter hypothesis")
    if mode!="recorded":
        from scipy.signal import butter, sosfiltfilt

        hz=7.5 if mode=="additional_7p5Hz" else 10.
        sos=butter(5,hz,fs=100.,output="sos")
        # Filter only within this block. The recorded q is unchanged,
        # matching the *demo's channel selection*, not actual preprocessing.
        dq=sosfiltfilt(sos,dq,axis=0)
        ddq=sosfiltfilt(sos,ddq,axis=0)
    k=np.arange(EDGE,len(q)-EDGE)
    stable=np.all(np.stack([contact[k+j]==contact[k] for j in range(-4,5)]),axis=(0,2))
    out={}
    for name,pos,vel in (("q_to_dq",q,dq),("dq_to_ddq",dq,ddq)):
        center=(pos[k+1]-pos[k-1])/(2*DT)
        forward=(pos[k+1]-pos[k])/DT
        comparisons=[]
        for lag in SHIFTS:
            # Positive lag means comparator later row, not device latency.
            compare=vel[k+lag]
            trapezoid=(compare+vel[k+lag+1])/2
            comparisons.append(dict(
                lag_rows=lag,central=score(center,compare,stable),
                forward_trapezoid=score(forward,trapezoid,stable),
                forward_left=score(forward,compare,stable),
            ))
        out[name]=dict(
            shifts=comparisons,
            wrong_sign_central_zero=score(center,-vel[k],stable),
            reference_signal_rms=float(np.sqrt(np.mean(center**2))),
        )
    return out


def select(calibration,heldout):
    results=[]
    for channel in ("q_to_dq","dq_to_ddq"):
        for metric in ("central","forward_trapezoid","forward_left"):
            train=calibration[channel]["shifts"]
            test=heldout[channel]["shifts"]
            # Tie resolution zero, smaller absolute, then signed lag.
            best=min(train,key=lambda x:(x[metric]["rmse"],abs(x["lag_rows"]),x["lag_rows"]))
            selected=best["lag_rows"]
            frozen=next(x for x in test if x["lag_rows"]==selected)[metric]["rmse"]
            zero=next(x for x in test if x["lag_rows"]==0)[metric]["rmse"]
            results.append(dict(
                channel=channel,metric=metric,calibration_selected_lag_rows=selected,
                calibration_selected_rmse=best[metric]["rmse"],
                heldout_frozen_rmse=frozen,heldout_zero_rmse=zero,
                heldout_frozen_improved=frozen<zero,
            ))
    return results


def run(root):
    a=source(root)
    modes=[]
    for mode in ("recorded","additional_7p5Hz","additional_10Hz"):
        result={}
        for label,lo,hi in BLOCKS:
            result[label]=block(a["q"][lo:hi,7:],a["dq"][lo:hi,6:],
                                a["ddq"][lo:hi,6:],a["contact"][lo:hi],mode)
        modes.append(dict(mode=mode,blocks=result,selection=select(
            result["calibration"],result["heldout"])))
    return dict(
        doi=DOI,paper_sha256=old.AAM_SHA,paper_edition="author arXiv 2409.09850v2 not IEEE VOR",
        author_commit=old.AUTHOR,repository_license="BSD-3-Clause; retained data private",
        source_pins={n:list(old.PINS[n]) for n in SELECTED},
        dependency_sha256=PINS,runner_sha256=digest(Path(__file__)),
        recorded_rows=old.N,publishing_rate_stated_Hz=100,raw_timestamps_absent=True,
        paper_identification_samples_reported=10000,author_demo_file_samples=10500,
        actual_paper_train_holdout_membership_unknown=True,
        block_ranges=[list(x) for x in BLOCKS],excluded_middle=[3500,7000],
        per_block_edge_discard=EDGE,shift_rows=list(SHIFTS),modes=modes,
        source_filter_says_Hz=10,demo_filter_normalized=.15,
        demo_filter_Hz_at_stated_rate=7.5,
        scope="Matched row index and nominal publishing rate only; no time stamps or trajectory "
        "boundaries. Heldout different record section not independent author trajectory. "
        "Additional filtering is an offline hypothesis, each block separate, no raw/q processing "
        "knowledge or author implementation inference. No base tangent or contact projection, "
        "inertial fit, contact force, native dynamics, clock adjustment or hardware.",
        actual_device_clock_inferred=False,author_code_executed=False,old_projection_replayed=False,
        raw_samples_exported=False,original_numerical_acceptance=False,hardware_acceptance=False,
    )


if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    print(json.dumps(run(p.parse_args().source),indent=2,sort_keys=True,allow_nan=False))
