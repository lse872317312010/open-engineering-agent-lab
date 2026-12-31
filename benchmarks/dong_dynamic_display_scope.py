"""Dong Fig13–15 display timing and source branch-port discriminator, scoped only."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
from pathlib import Path

import numpy as np

from benchmarks import ab8_dong_rotating_switching as old
from oeal.models import MotorParameters

ROOT = Path(__file__).resolve().parents[1]
PDF_BYTES = 8259636
PDF_SHA = "be703cddd893f64c83d1b7ec5b84a31581aa7a48afa1b02e9285f8c10cc4ee40"
DOI = "10.3390/en17010147"
PINS = old.PINNED_SOURCES | {
    "benchmarks/ab8_dong_rotating_switching.py": (
        "b530c76d38bf224ac51f2630bd25eef880e48b32250fff651655fe88f566225f"
    ),
}
IMAGES = {
    13: (9,141,(1024,1792,3),256578,
         "83915783e44db68245e4969f4e74021a90114f686228a1b4de2bf3277ae2ecc3"),
    14: (9,144,(1008,1731,3),250686,
         "35c6cd29507875cf55e487cab6ed816a365af044299e683c0a8f0c6a95176097"),
    15: (10,154,(966,2859,3),149225,
         "183f530e08517555bf20a677b48e3e57dcb7829147a7ee87c5fb083837ddde72"),
}
# Grid anchors from the exact embedded display, not instrument calibration.
# x: ten major divisions, y: eight major divisions.
AXES = {13: (85,1751,38,924,100.,1000.,5.),
        14: (70,1705,28,919,50.,1000.,10.)}
THRESHOLDS = (25,40,60)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(pdf):
    p = Path(pdf).absolute()
    if p.resolve()!=p or not p.is_file() or p.stat().st_size!=PDF_BYTES:
        raise ValueError("exact unlinked Dong PDF required")
    raw=p.read_bytes()
    if sha(raw)!=PDF_SHA:
        raise ValueError("Dong source hash differs")
    for rel,digest in PINS.items():
        q=ROOT/rel
        if q.resolve()!=q or sha(q.read_bytes())!=digest:
            raise ValueError("reviewed native dependency differs")
    if Path(old.__file__).resolve()!=ROOT/"benchmarks/ab8_dong_rotating_switching.py":
        raise ValueError("reviewed native import differs")
    import fitz
    from PIL import Image
    out={}
    with fitz.open(stream=raw,filetype="pdf") as d:
        if len(d)!=13:
            raise ValueError("source edition differs")
        for fig,(page,xref,shape,size,digest) in IMAGES.items():
            if xref not in [item["xref"] for item in d[page].get_image_info(xrefs=True)]:
                raise ValueError("figure registration differs")
            im=d.extract_image(xref)
            if im["ext"]!="jpeg" or len(im["image"])!=size or sha(im["image"])!=digest:
                raise ValueError("exact figure bytes differ")
            a=np.asarray(Image.open(io.BytesIO(im["image"])).convert("RGB"),dtype=np.int16)
            if a.shape!=shape:
                raise ValueError("exact figure shape differs")
            out[fig]=a
    return out


def ink(a, figure, trace, threshold):
    if trace=="speed":
        m=(a[:,:,0]-a[:,:,1]>threshold)&(a[:,:,2]-a[:,:,1]>threshold)
        ylo,yhi=(80,220) if figure==13 else (140,220)
    elif trace=="torque":
        m=(a[:,:,1]-a[:,:,0]>threshold)&(a[:,:,2]-a[:,:,0]>threshold)
        ylo,yhi=(240,430) if figure==13 else (410,490)
    else:
        raise ValueError("unknown trace")
    m[:ylo]=False
    m[yhi:]=False
    return m


def display_plateau(mask,lo,hi):
    ys,xs=np.where(mask[:,lo:hi])
    if len(ys)==0:
        raise ValueError("no visible trace")
    return dict(y_min=int(ys.min()),y_max=int(ys.max()),y_median=float(np.median(ys)),
                visible_columns=int(len(set(xs))),selected_columns=hi-lo)


def difference(before,after,scale):
    # positive when display moves upward. +-3 pixels at each band;
    # +/-2px axis endpoint uncertainty over the eight divisions.
    lo=before["y_min"]-after["y_max"]-6
    hi=before["y_max"]-after["y_min"]+6
    return [min(lo*v for v in scale),max(hi*v for v in scale)]


def crossing(mask,target):
    possible=[]
    definite=[]
    for x in range(800,1350):
        yy=np.flatnonzero(mask[:,x])
        if len(yy):
            if yy.min()-3<=target:
                possible.append(x)
            if yy.max()+3<=target:
                definite.append(x)
    if not possible or not definite:
        return None
    return [min(possible)-3,min(definite)+3]


def verify_grid(a,fig):
    x0,x1,y0,y1,*_=AXES[fig]
    gray=(a.max(2)-a.min(2)<20)&(a.max(2)<210)
    for i in range(11):
        x=round(x0+(x1-x0)*i/10)
        if gray[50:630,x-4:x+5].sum()<35:
            raise ValueError("horizontal grid registration differs")
    # Bottom minor horizontal lines may be occluded by phase-current ink.
    for i in (0,1,2,3,4,5,8):
        y=round(y0+(y1-y0)*i/8)
        support=gray[y-4:y+5,100:180].sum()+gray[y-4:y+5,-160:-90].sum()
        if support<20:
            raise ValueError("vertical grid registration differs")


def dynamics(a,figure):
    verify_grid(a,figure)
    x0,x1,y0,y1,tunit,sunit,qunit=AXES[figure]
    ts=(10*tunit/(x1-x0+4),10*tunit/(x1-x0-4))
    scales={"speed":(8*sunit/(y1-y0+4),8*sunit/(y1-y0-4)),
            "torque":(8*qunit/(y1-y0+4),8*qunit/(y1-y0-4))}
    rows=[]
    for threshold in THRESHOLDS:
        for trace in ("speed","torque"):
            m=ink(a,figure,trace,threshold)
            before=display_plateau(m,150,800)
            after=display_plateau(m,1350,1650)
            whole=display_plateau(m,150,1650)
            scale=scales[trace]
            mid=(scale[0]+scale[1])/2
            row=dict(threshold=threshold,trace=trace,
                     before_coverage=[before["visible_columns"],before["selected_columns"]],
                     after_coverage=[after["visible_columns"],after["selected_columns"]],
                     median_change=(before["y_median"]-after["y_median"])*mid,
                     conservative_change_interval=difference(before,after,scale),
                     # display excursion relative to pre plateau, not measured load torque.
                     overall_range_above_pre_interval=[
                         max(0,(before["y_min"]-whole["y_min"]-6)*scale[0]),
                         max(0,(before["y_max"]-whole["y_min"]+6)*scale[1])],
                     whole_visible_span=(whole["y_max"]-whole["y_min"])*mid)
            if figure==13 and trace=="speed":
                # Median-referenced crossings only, not raw step/settling.
                a10=.9*before["y_median"]+.1*after["y_median"]
                a90=.1*before["y_median"]+.9*after["y_median"]
                c10,c90=crossing(m,a10),crossing(m,a90)
                row["median_10_90_display_rise_ms"]=(
                    None if c10 is None or c90 is None else
                    [max(0.,(c90[0]-c10[1])*ts[0]),(c90[1]-c10[0])*ts[1]])
                # If broad plateau envelope can already meet 10% at scan start,
                # report left censor and no duration bound.
                pre=[before["y_min"]-3,before["y_max"]+3]
                post=[after["y_min"]-3,after["y_max"]+3]
                broad=crossing(m,max(.9*u+.1*v for u in pre for v in post))
                row["broad_10_percent_left_censored"]=broad is None or broad[0]<=800
            rows.append(row)
    return rows


def timing(a):
    # Printed legend/prose labels are manual source readings: CQCD 15.7,
    # IQCD 21.8, LCDV 15.3us. Colored bars and 0..25us ticks independently.
    dark=(a.max(2)-a.min(2)<20)&(a.max(2)<120)
    anchors=(239.5,713.,1186.5,1659.5,2133.,2606.5)
    for x in anchors:
        if dark[840:886,int(x)-5:int(x)+6].sum()<20:
            raise ValueError("Fig15 axis anchor differs")
    deltas=(25/(anchors[-1]-anchors[0]+4),25/(anchors[-1]-anchors[0]-4))
    masks={
      "CQCD":((a[:,:,0]>a[:,:,1]+60)&(a[:,:,0]>a[:,:,2]+60),15.7),
      "IQCD":((a[:,:,1]>a[:,:,0]+25)&(a[:,:,0]>a[:,:,2]+25),21.8),
      "LCDV":((a[:,:,2]>a[:,:,1]+25)&(a[:,:,1]>a[:,:,0]+25),15.3)}
    rows=[]
    for label,(m,value) in masks.items():
        ys,xs=np.where(m)
        left,r=int(xs.min()),int(xs.max())
        endpoint=[(r-4-anchors[0])*deltas[0],(r+4-anchors[0])*deltas[1]]
        width=[(r-left-8)*deltas[0],(r-left+8)*deltas[1]]
        rows.append(dict(method=label,printed_us=value,tick_zero_endpoint_interval_us=endpoint,
                         colored_width_interval_us=width,
                         printed_rounding_intersects_endpoint=(
                             endpoint[0]<=value+.05 and endpoint[1]>=value-.05),
                         printed_rounding_intersects_width=(
                             width[0]<=value+.05 and width[1]>=value-.05),
                         printed_time_reciprocal_kHz=1000/value))
    return rows


def branch_gate(error,previous,absolute=False):
    if not math.isfinite(error) or previous not in range(7):
        raise ValueError("invalid branch input")
    x=abs(error) if absolute else error
    if previous==0 or x>1:
        return "full_first_whole_hold"
    if x<1:
        return "three_first_then_second"
    return "source_unassigned_equality"


def native_scope():
    # Fig13 initial speed2000rpm; 2500rpm reference step is positive.
    # Reverse and equality are counterfactual. Model Table2 R/L/p and prior
    # conditional 300V DC, 18Apeak/RMS flux hypotheses, not actual experiment.
    w=2000*math.tau/60*old.P
    T=50e-6
    rows=[]
    delta=500*math.tau/60
    for convention in ("18A_peak","18A_rms"):
        iq=18 if convention=="18A_peak" else 18*math.sqrt(2)
        psi=10/(1.5*old.P*iq)
        i=1j*iq
        ref=i
        motor=MotorParameters(old.R,old.L,old.L,psi,old.P,.01)
        # First-selection time-zero Euler, independent source Eq3/4 arithmetic.
        pred=[i+T*(v-(old.R+1j*w*old.L)*i-1j*w*psi)/old.L for v in old.V]
        costs=[old.l1(x-ref) for x in pred]
        full=min(old.FULL,key=lambda k:(costs[k],k))
        cache={}
        for prev in range(1,7):
            local=min(old.nb(prev),key=lambda k:(costs[k],k))
            # Only the whole-first-word diagnostic: local source actual second
            # dwell NOT run/new full controller not claimed.
            for k in (full,local):
                if k not in cache:
                    z=old.native(i,old.V[k],0.,T,w,motor)
                    e=old.exact(i,old.V[k],0.,T,w,psi)
                    if abs(z-e)>1e-8:
                        raise ValueError("native exact hold differs")
                    cache[k]=(z,abs(z-e))
            rows.append(dict(convention=convention,previous=prev,full_first=full,
                             local_first=local,local_euler_cost_excess_A=costs[local]-costs[full],
                             full_whole_first_endpoint_error_A=abs(cache[full][0]-ref),
                             local_whole_first_endpoint_error_A=abs(cache[local][0]-ref),
                             native_reference_max_A=max(cache[full][1],cache[local][1]),
                             branch_plus=branch_gate(delta,prev),
                             branch_minus_literal=branch_gate(-delta,prev),
                             branch_minus_absolute=branch_gate(-delta,prev,True),
                             branch_equality=branch_gate(1.,prev)))
        # Distinct native holds per case, not rows times two.
        rows[-1]["case_distinct_holds"]=len(cache)
    return rows


def run(pdf):
    a=source(pdf)
    rows=native_scope()
    return dict(doi=DOI,source_pdf_sha256=PDF_SHA,source_license="CC BY 4.0",
                runner_sha256=sha(Path(__file__).read_bytes()),dependency_sha256=PINS,
                image_byte_sha256={str(k):v[-1] for k,v in IMAGES.items()},
                fig13=dynamics(a[13],13),fig14=dynamics(a[14],14),fig15=timing(a[15]),
                source_counts=dict(table4_first=[6,6,3],table4_second=[0,6,3],
                                   prose_IQCD_second_hypothesis=3,
                                   actual_sample_period_known=False),
                conditional_first_selection=rows,
                native_holds=sum(x.get("case_distinct_holds",0) for x in rows),
                native_substeps=8*sum(x.get("case_distinct_holds",0) for x in rows),
                scope=("Source visible display bounds only; unknown real command epoch/settle, "
                       "actual torque/load port, sensor calibration, sample clock and motor. "
                       "Fig13 speed step 2000 to2500rpm; Fig14 load 10 to8Nm, not identical "
                       "to electromagnetic torque. Conditional Table2 model at2000rpm with "
                       "300V DC and 18A conventions, 50us, first selection, native hold "
                       "not full controller/second dwell or actual speed dynamics."),
                original_numerical_acceptance=False,hardware_acceptance=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",type=Path,required=True)
    a=p.parse_args()
    print(json.dumps(run(a.pdf),sort_keys=True,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
