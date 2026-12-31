"""Zhang Hall Fig24 display and causal conditional phasor aperture evidence."""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import os
import secrets
import stat
from pathlib import Path

import numpy as np

from benchmarks.frontier_zhang_hall import (
    BASE,
    OFFSET,
    POLES,
    TS,
    K,
    compile_inverse,
    inverse,
)
from oeal.transforms import clarke, inverse_clarke, inverse_park, park

DOI = "10.1109/tie.2025.3645483"
PDF_SHA = "4828b92f6dfb0cc33aafbe6964921b5b5bd46b68420465b31eeafe2806344273"
ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/frontier_zhang_hall.py":
        "3cf26a2c7f976a7649894ebaf2adb61afb8cd1d608d15f421383e0dcfc8bc831",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/algorithm_model.py":
        "4b626f9d96cc4f3763f6da2e11defc82e1c9fd8143d8a8885c1410b8c85d5984",
    "src/oeal/paper_source.py":
        "811d0f1593726687daa9f559574795ba95f64f44ab8a6fd6c6318df3b4c4b078",
}
FIG = {
    "q": dict(xref=281,shape=(262,592,3),
              sha="270b2b428735afff3b870c929d89403eee5011b31d8a3c2a4a573c03b5bd85ff",
              frame=(13,591,24,133), ycrop=(65,100), sign=1, current_div=10.,
              cursor=((113.35333,578.03424),(161.30690,572.14642)),
              source_ms=4.6,target_a=7.5,n=46),
    "d": dict(xref=283,shape=(256,577,3),
              sha="c8cf6c71a998d64a2ad676b354ed733157e637120786071e930726aeffa819db",
              frame=(12,576,23,130), ycrop=(45,91), sign=-1,current_div=5.,
              cursor=((116.83600,681.16797),(165.84677,677.61169)),
              source_ms=4.8,target_a=-6.,n=48),
}
RPM = 600.
PHASES = np.array([0.,2*math.pi/3,-2*math.pi/3])


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def check_source(pdf):
    p=Path(pdf).absolute()
    if p.resolve()!=p or not p.is_file() or p.stat().st_size!=1647863:
        raise ValueError("canonical exact accepted manuscript required")
    if sha(p.read_bytes())!=PDF_SHA:
        raise ValueError("accepted manuscript identity differs")
    for rel,digest in PINS.items():
        if sha((ROOT/rel).read_bytes())!=digest:
            raise ValueError("Hall source model dependency differs")
    return p


def ink(mask,x0,x1,y0,y1,sign):
    ys=np.where(mask[y0:y1,x0:x1+1])[0]+y0
    if len(ys)<3:
        raise ValueError("unresolved source ink aperture")
    q=sign*ys
    return float(np.median(q)),float(q.min()),float(q.max())


def widen(v,px):
    return v[1]-px,v[2]+px


def progress(est_pre,est_cursor,est_final,ref_pre,ref_final,px):
    # Same estimate-pre corner reused in same-plateau denominator.
    ep,ec,ef,rp,rf=(widen(v,px) for v in (est_pre,est_cursor,est_final,ref_pre,ref_final))
    def bounds(rows,own):
        vals=[]
        for a,b,c,d in itertools.product(*rows):
            denom=c-a if own else d-c
            if denom<=0:
                return None
            vals.append((b-a)/denom)
        return min(vals),max(vals)
    own=bounds((ep,ec,ef,(0.,0.)),True)
    ref=bounds((ep,ec,rp,rf),False)
    def label(x):
        if x is None:
            return "unresolved_positive_step"
        return "includes_90_percent" if x[0]<=.9<=x[1] else (
            "below_90_percent" if x[1]<.9 else "above_90_percent")
    return dict(ink_registration_px=px,own_plateau_progress=own,reference_step_progress=ref,
                own_relation=label(own),reference_relation=label(ref))


def step_band(pre,late,px,scale_low,scale_high):
    a,b=widen(pre,px),widen(late,px)
    return (b[0]-a[1])*scale_low,(b[1]-a[0])*scale_high


def cursor_line(drawings,x,y):
    hits=[d["rect"].x0 for d in drawings if d.get("color")== (0.,0.,0.)
          and len(d["items"])==1 and d["items"][0][0]=="l"
          and d["rect"].width<1e-4 and abs(d["rect"].x0-x)<.02
          and abs(d["rect"].y0-y)<.02]
    if len(hits)!=1:
        raise ValueError("source cursor vector not unique")
    return hits[0]


def display(pdf):
    p=check_source(pdf)
    import fitz  # source checked first; optional private graphic decoder
    out=[]
    with fitz.open(p) as doc:
        if len(doc)!=14:
            raise ValueError("source page count differs")
        page=doc[10]
        txt=" ".join(page.get_text().split())
        if not all(k in txt for k in ("600 rpm","4.6 ms","4.8 ms","4.6ms","4.8ms","10A/div",
                                      "5A/div","1290","10 kHz","7.5 A")):
            raise ValueError("Fig24 source text anchor differs")
        drawings=page.get_drawings()
        for axis,c in FIG.items():
            pix=fitz.Pixmap(doc,c["xref"])
            if (pix.height,pix.width,pix.n)!=c["shape"] or sha(pix.samples)!=c["sha"]:
                raise ValueError("Fig24 exact image identity differs")
            rects=page.get_image_rects(c["xref"],transform=True)
            if len(rects)!=1:
                raise ValueError("Fig24 image registration differs")
            rect,tr=rects[0]
            if tr.d>=0 or tr.a<=0:
                raise ValueError("expected upright display with vertically flipped source pixels")
            a=np.frombuffer(pix.samples,np.uint8).reshape(c["shape"]).astype(int)
            r,g,b=a.transpose(2,0,1)
            if axis=="q":
                estim=(b-r>15)&(b-g>12)
                ref=(r-g>18)&(b-g>18)
            else:
                estim=(g-r>15)&(g-b>15)
                ref=(r-g>20)&(r-b>20)
            cx=[cursor_line(drawings,*v) for v in c["cursor"]]
            xx=[(x-rect.x0)*pix.width/rect.width for x in cx]
            frame0,frame1,yframe0,yframe1=c["frame"]
            # Frame widths correspond to ten horizontal and eight vertical divisions.
            gray=(np.ptp(a,axis=2)<20)&(a.mean(2)<233)
            if (min(gray[yframe0:yframe1+1,frame0].sum(),
                    gray[yframe0:yframe1+1,frame1].sum())<50
                    or min(gray[yframe0,frame0:frame1+1].sum(),
                           gray[yframe1,frame0:frame1+1].sum())<500):
                raise ValueError("Fig24 frame calibration differs")
            ms=(xx[1]-xx[0])*20/(frame1-frame0)
            # Both cursor registration and frame calibration move independently.
            delta_pt=cx[1]-cx[0]
            low=(delta_pt-1.)*pix.width/rect.width*20/(frame1-frame0+2)
            high=(delta_pt+1.)*pix.width/rect.width*20/(frame1-frame0-2)
            end=round(xx[1])
            y0,y1=c["ycrop"]
            s=c["sign"]
            pre=ink(estim,40,105,y0,y1,s)
            cursor=ink(estim,end-3,end+3,y0,y1,s)
            late=ink(estim,460,540,y0,y1,s)
            rp=ink(ref,40,105,y0,y1,s)
            rf=ink(ref,460,540,y0,y1,s)
            amp_per_px=c["current_div"]*8/(yframe1-yframe0)
            scale_low=c["current_div"]*8/(yframe1-yframe0+2)
            scale_high=c["current_div"]*8/(yframe1-yframe0-2)
            intervals=[]
            for px in (1,2):
                g=progress(pre,cursor,late,rp,rf,px)
                refband=step_band(rp,rf,px,scale_low,scale_high)
                estband=step_band(pre,late,px,scale_low,scale_high)
                intervals.append(g | dict(reference_step_interval_a=refband,
                                           estimate_plateau_step_interval_a=estband,
                                           command_amplitude_in_reference_interval=(
                                               refband[0]<=abs(c["target_a"])<=refband[1]),
                                           command_amplitude_in_plateau_interval=(
                                               estband[0]<=abs(c["target_a"])<=estband[1])))
            out.append(dict(axis=axis,source_response_ms=c["source_ms"],target_a=c["target_a"],
                            nominal_samples=c["n"],source_rgb_sha256=c["sha"],
                            cursor_center_ms=ms,cursor_interval_ms=(low,high),
                            reference_step_center_a=(rf[0]-rp[0])*amp_per_px,
                            estimate_plateau_step_center_a=(late[0]-pre[0])*amp_per_px,
                            center_own_plateau_progress=(cursor[0]-pre[0])/(late[0]-pre[0]),
                            center_reference_step_progress=(cursor[0]-pre[0])/(rf[0]-rp[0]),
                            interval_cases=intervals,
                            printed_cursor_interval_overlap=low<=c["source_ms"]<=high))
    return out


def native_phasor(abc,theta):
    ab=clarke(*abc)[:2]
    out=complex(*park(*ab,float(theta)))
    # Independent amplitude-invariant spatial basis and angle rotation.
    ref=2/3*complex(np.sum(abc*np.exp(1j*PHASES)))*np.exp(-1j*theta)
    return out,abs(out-ref)


def temporal(abc,theta):
    """Causal constant-phasor + per-channel DC LS; separate centered 2x2 reference."""
    H=np.column_stack([np.cos(theta),np.sin(theta),np.ones(len(theta))])
    rank=int(np.linalg.matrix_rank(H))
    if rank<3:
        return None,None,rank,None
    beta=np.linalg.lstsq(H,abc,rcond=None)[0]
    got=complex(np.mean((beta[0]-1j*beta[1])*np.exp(1j*PHASES)))
    # Eliminate DC exactly by centering, then solve the two scalar normal equations.
    c=H[:,0]-np.mean(H[:,0])
    s=H[:,1]-np.mean(H[:,1])
    y=abc-np.mean(abc,axis=0)
    cc=float(c@c)
    ss=float(s@s)
    cs=float(c@s)
    det=cc*ss-cs*cs
    if det<=0:
        raise ValueError("nonpositive centered temporal rank")
    cy=c@y
    sy=s@y
    u=(ss*cy-cs*sy)/det
    v=(cc*sy-cs*cy)/det
    ref=complex(np.mean((u-1j*v)*np.exp(1j*PHASES)))
    return got,abs(got-ref),rank,float(np.linalg.cond(H))


def generated_sample(theta,d,q,offset=False):
    # Earlier independently reviewed conditional Hall phasor model,
    # signal scale and installation offset are not author measurements.
    anti=complex(BASE-K*d,K*q)*np.exp(1j*OFFSET)
    inamp=complex(BASE,0.)
    a=np.array(inverse_clarke(*inverse_park(anti.real,anti.imag,float(theta))))
    b=np.array(inverse_clarke(*inverse_park(inamp.real,inamp.imag,float(theta))))
    if offset:
        a+=np.array([.002,-.001,.0005])
        b+=np.array([.001,-.0005,.0015])
    return a,b


def score(est,actual,indices,axis,target):
    if not est:
        return dict(status="rank_rejected",computed_samples=0)
    z=np.asarray(est)
    truth=np.asarray(actual)
    ids=np.asarray(indices,dtype=int)
    # Absolute progress from zero reference, not normalized by final estimate.
    progress=z[:,axis]/target
    post=np.where(ids>=0)[0]
    hits=[int(j) for j in post if progress[j]>=.9]
    sustained=[j for j in hits if np.all(progress[j:]>=.9)]
    return dict(status="conditional",computed_samples=len(z),
                terminal_current_a=z[-1].tolist(),
                max_abs_current_error_a=float(np.max(abs(z-truth))),
                max_axis_error_a=float(np.max(abs(z[:,axis]-truth[:,axis]))),
                max_cross_axis_error_a=float(np.max(abs(z[:,1-axis]-truth[:,1-axis]))),
                max_directed_progress=float(np.max(progress[post])),
                pre_step_mean_axis_a=float(np.mean(z[ids<0,axis])),
                first_90_sample_index=int(ids[hits[0]]) if hits else None,
                first_90_sample_ms=float(ids[hits[0]]*TS*1000) if hits else None,
                sustained_90_sample_index=int(ids[sustained[0]]) if sustained else None,
                sustained_90_sample_ms=float(ids[sustained[0]]*TS*1000) if sustained else None)


def native_case(axis,rpm,variant,model):
    if axis not in FIG or variant not in ("ideal","dc_offset","anti_previous","both_previous"):
        raise ValueError("unknown conditional Hall step or epoch")
    if not math.isfinite(rpm):
        raise ValueError("nonfinite speed")
    n=FIG[axis]["n"]
    target=FIG[axis]["target_a"]
    col=0 if axis=="d" else 1
    # Negative preamble of N samples; every scored causal aperture only sees
    # samples ending at its current tick. No look-ahead.
    ids=np.arange(-2*n,2*n+1)
    w=rpm*math.tau*POLES/60
    theta=ids*TS*w
    sa=w*TS if variant in ("anti_previous","both_previous") else 0.
    sb=w*TS if variant=="both_previous" else 0.
    a,b=[],[]
    ta,tb=[],[]
    actual=[]
    spatial_a,spatial_b=[],[]
    spatial_parity=0.
    for j,t in zip(ids,theta,strict=True):
        dq=[0.,0.]
        if j>=0:
            dq[col]=target
        x,y=generated_sample(float(t),*dq,variant=="dc_offset")
        pa,ea=native_phasor(x,t-sa)
        pb,eb=native_phasor(y,t-sb)
        spatial_parity=max(spatial_parity,ea,eb)
        a.append(x)
        b.append(y)
        ta.append(t-sa)
        tb.append(t-sb)
        spatial_a.append(pa)
        spatial_b.append(pb)
        actual.append(dq)
    a,b,ta,tb=map(np.asarray,(a,b,ta,tb))
    outputs={k:[] for k in ("instant","trailing_spatial_mean","causal_temporal_fit")}
    truth=[]
    scored=[]
    min_rank=3
    max_cond=0.
    fit_ref_error=0.
    inverse_error=0.
    rejected=0
    a0=complex(BASE,0)*np.exp(1j*OFFSET)
    b0=complex(BASE,0)
    def convert(x,y):
        nonlocal inverse_error
        result,err=inverse(x,y,a0,b0,K,model)
        inverse_error=max(inverse_error,err)
        return [float(result[2]),float(result[1])]
    for i in range(n-1,len(ids)):
        j=ids[i]
        if j<-n:
            continue
        start=i-n+1
        # Current sample included at its stated epoch, no future samples.
        outputs["instant"].append(convert(spatial_a[i],spatial_b[i]))
        outputs["trailing_spatial_mean"].append(convert(
            np.mean(spatial_a[start:i+1]),np.mean(spatial_b[start:i+1])))
        fa,ea,ra,ca=temporal(a[start:i+1],ta[start:i+1])
        fb,eb,rb,cb=temporal(b[start:i+1],tb[start:i+1])
        min_rank=min(min_rank,ra,rb)
        if fa is None or fb is None:
            rejected+=1
        else:
            fit_ref_error=max(fit_ref_error,ea,eb)
            max_cond=max(max_cond,ca,cb)
            outputs["causal_temporal_fit"].append(convert(fa,fb))
        scored.append(int(j))
        truth.append(actual[i])
    if rejected and outputs["causal_temporal_fit"]:
        raise ValueError("mixed rank trajectory unsupported")
    return dict(axis=axis,rpm=rpm,variant=variant,nominal_aperture_samples=n,
                nominal_aperture_ms=n*TS*1000,
                first_last_sample_span_ms=(n-1)*TS*1000,
                first_last_electrical_angle_deg=abs(w)*(n-1)*TS*180/math.pi,
                min_temporal_rank=min_rank,max_temporal_condition=max_cond or None,
                rejected_temporal_windows=rejected,spatial_reference_max_signal=spatial_parity,
                temporal_reference_max_signal=fit_ref_error if not rejected else None,
                source_inverse_reference_max_a=inverse_error,
                methods={k:score(vals,truth,scored,col,target) for k,vals in outputs.items()})


def native():
    model=compile_inverse()
    return [native_case(axis,rpm,variant,model) for axis in FIG for rpm,variant in (
        (RPM,"ideal"),(RPM,"dc_offset"),(RPM,"anti_previous"),(RPM,"both_previous"),(0.,"ideal"))]


def run(pdf):
    source_display=display(pdf)
    return dict(doi=DOI,source_sha256=PDF_SHA,runner_sha256=sha(Path(__file__).read_bytes()),
                core_sha256=PINS,display=source_display,
                source_rpm=RPM,source_pole_pairs=POLES,conditional_interrupt_period_s=TS,
                source_gain_coefficient=K,conditional_base_signal=BASE,
                conditional_relative_installation_angle_rad=OFFSET,
                conditional_native=native(),
                original_scientific_acceptance=False,independent_hardware_acceptance=False,
                scope="Exact AAM Fig24 display aggregate and conditional known-angle Hall signal "
                      "step/causal phasor fit. No original MCCF/PLL, FOC/motor gains or hardware. "
                      "Response-length aperture is an engineering witness, not author filter.")


def stage_bytes(stream,raw):
    if stream.write(raw)!=len(raw):
        raise OSError("short staged result write")
    stream.flush()
    os.fsync(stream.fileno())


def publish(pdf,output,*,verify_only=False):
    # Trusted operator-local nonconcurrent workspace, no overwrite.
    src=Path(pdf).absolute()
    dst=Path(output).absolute()
    if (src.resolve()!=src or dst.parent.resolve()!=dst.parent or ".." in dst.parts
            or dst.is_relative_to(src.parent)):
        raise ValueError("canonical separate output required")
    found=dst.lstat() if os.path.lexists(dst) else None
    if verify_only:
        if found is None or not stat.S_ISREG(found.st_mode) or found.st_size>1048576:
            raise ValueError("verify-only requires bounded regular result")
    elif found is not None:
        raise FileExistsError("output already exists")
    raw=(json.dumps(run(src),indent=2,sort_keys=True,allow_nan=False)+"\n").encode()
    if verify_only:
        fd=os.open(dst,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,"rb") as stream:
            st=os.fstat(stream.fileno())
            if (not stat.S_ISREG(st.st_mode) or (st.st_dev,st.st_ino)!=(found.st_dev,found.st_ino)
                    or stream.read(len(raw)+1)!=raw):
                raise ValueError("existing result differs from replay")
        return
    temp=dst.parent/(".zhang-hall-dynamic-stage-"+secrets.token_hex(16))
    fd=os.open(temp,os.O_CREAT|os.O_EXCL|os.O_WRONLY|os.O_NOFOLLOW,0o600)
    try:
        with os.fdopen(fd,"wb") as stream:
            stage_bytes(stream,raw)
        os.link(temp,dst,follow_symlinks=False)
    finally:
        temp.unlink()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--verify-only",action="store_true")
    a=p.parse_args()
    publish(a.pdf,a.output,verify_only=a.verify_only)


if __name__=="__main__":
    main()
