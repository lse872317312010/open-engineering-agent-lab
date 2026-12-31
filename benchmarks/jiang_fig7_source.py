"""Jiang Fig7 signed forecast display vs conditional equilibrium/one native hold."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np

from benchmarks import ab7_jiang as prior
from benchmarks import jiang_inverse_binding as j
from benchmarks.reproduce_hu_fscd import Case, advance_electrical

DOI = "10.3390/machines13110995"
PDF_SHA = "f3f8499d421e60ae8ebb7c73209b4795d7ba86ea5432ded1ae4a85111aff789a"
PDF_BYTES = 3610949
ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/ab7_jiang.py": "479f31e8a2cf7ba235577bb2defa0c501a8b3be69c8e50ef4a7099eea8de19f4",
    "benchmarks/jiang_inverse_binding.py": (
        "21e4c7b0ad2d5f6018e559fb73b3c87c308d97c5690aed18df20a6e4c6da2c16"
    ),
    "benchmarks/reproduce_hu_fscd.py": (
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093"
    ),
    "benchmarks/ab4_jiang.py": "aeeed99346f1f8a49613f071e9b0c65ff5e84539babde0a48719ce99b51b658a",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
}
CRS = (10, 15, 20, 40, 60, 80)
MODES = ("standard", "corrected", "flux")
Q = (0.0, 12.5, 13.3)  # conditional; latter two rounded Fig11 references, not Fig7
AXES = (192.48, 385.2, 139.68, 234.54)
COLORS = ((.102, .434, .875), (1., 0., 0.), (.863, .863, 0.), (.5, 0., 1.))
NAMES = ("conventional_d", "conventional_q", "improved_d", "improved_q")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(path):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked source PDF required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("source hash differs")
    for rel, digest in PINS.items():
        q = ROOT / rel
        if q.resolve() != q or sha(q.read_bytes()) != digest:
            raise ValueError("reviewed dependency differs")
    if Path(prior.__file__).resolve() != ROOT / "benchmarks/ab7_jiang.py":
        raise ValueError("reviewed prior import differs")
    if Path(j.__file__).resolve() != ROOT / "benchmarks/jiang_inverse_binding.py":
        raise ValueError("reviewed source binding import differs")
    import fitz
    with fitz.open(stream=raw, filetype="pdf") as pdf:
        if len(pdf) != 18:
            raise ValueError("source pagination differs")
        page = pdf[9]
        text = page.get_text()
        if not all(x in text for x in ("Carrier wave ratio", "Forecast error / A",
                                       "Figure 7.", "below 15", "above 40")):
            raise ValueError("source Fig7 identity differs")
        draws = page.get_drawings()
    # Exact source graph vector strokes seq269..325; legend seq383 onward excluded.
    groups = {name: [] for name in NAMES}
    for d in draws:
        if not 269 <= d["seqno"] <= 325:
            continue
        matches = [n for n, c in zip(NAMES, COLORS, strict=True)
                   if np.allclose(d["color"], c, atol=.001, rtol=0)]
        if len(matches) != 1 or not 1.39 <= d["width"] <= 1.43:
            raise ValueError("unexpected figure stroke")
        for item in d["items"]:
            if item[0] != "l":
                raise ValueError("unexpected graph geometry")
            groups[matches[0]].append((item[1].x, item[1].y, item[2].x, item[2].y))
    if [len(groups[n]) for n in NAMES] != [9, 9, 30, 31]:
        raise ValueError("source stroke inventory differs")
    # Axis endpoint and legend color identity from existing source geometry.
    for seq, expect in ((326, (192.48,234.54,385.2,234.54)),
                        (338, (192.48,139.68,385.2,139.68)),
                        (350, (192.48,139.68,192.48,234.54)),
                        (366, (385.2,139.68,385.2,234.54))):
        d = next(x for x in draws if x["seqno"] == seq)
        if not np.allclose(tuple(d["rect"]), expect, atol=.002, rtol=0):
            raise ValueError("source axis registration differs")
    for seq,c in zip((383,392,407,425),COLORS,strict=True):
        d = next(x for x in draws if x["seqno"] == seq)
        if not np.allclose(d["color"],c,atol=.001,rtol=0):
            raise ValueError("source legend differs")
    return groups


def visible_interval(segments, cr, *, x_margin=0.94, y_margin=0.94):
    # +/- .94 PDF point includes half stroke 0.704 + .236 calibration allowance;
    # horizontal aperture only visible line intersections, never bridge dash gaps.
    x0,x1,yt,yb = AXES
    x=x0+(x1-x0)*cr/100
    support=[]
    for a,b,c,d in segments:
        if c < a:
            a,b,c,d=c,d,a,b
        if c == a:
            if abs(a-x)<=x_margin:
                support.extend((b,d))
            continue
        left=max(a,x-x_margin)
        right=min(c,x+x_margin)
        if left<=right:
            support.extend(b+(d-b)*(u-a)/(c-a) for u in (left,right))
    if not support:
        return None
    scale=14/(yb-yt)
    return [12-(max(support)+y_margin-yt)*scale,
            12-(min(support)-y_margin-yt)*scale]


def equilibrium(cr, mode, q):
    if cr not in CRS or mode not in MODES or q not in Q:
        raise ValueError("outside reviewed conditions")
    h=math.tau/(prior.W*cr)
    F,B,d=prior.flow(h)
    U,V,e,H=prior.affine(h,mode)
    ref=np.array([0.,q])
    M=np.block([[F,B],[H@U,H@V]])
    c=np.r_[d,H@e+np.linalg.solve(V,ref-e)]
    rho=float(max(abs(np.linalg.eigvals(M))))
    state=np.linalg.solve(np.eye(4)-M,c)
    i,u=state[:2],state[2:]
    nxt=F@i+B@u+d
    pred=U@i+V@u+e
    issued=H@pred+np.linalg.solve(V,ref-e)
    # No clipping simulated: reject circular 400V IF hypothesis and 17A peak
    # monitor. Table source rated voltage/current conventions unknown.
    voltage=float(np.linalg.norm(u))
    peak=float(np.linalg.norm(i))
    result=dict(cr=cr,mode=mode,conditional_q_A=q,period_s=h,
                spectral_radius=rho,voltage_required_V=math.sqrt(3)*voltage,
                steady_peak_A=peak,conditional_400V_circle_admitted=voltage<=400/math.sqrt(3),
                conditional_17A_peak_admitted=peak<=17,
                signed_eq13_A=(pred-i).tolist(),
                equilibrium_residual_A=float(np.linalg.norm(nxt-i)),
                command_residual_V=float(np.linalg.norm(issued-u)))
    if (rho >= 1 or not result["conditional_400V_circle_admitted"]
            or not result["conditional_17A_peak_admitted"]):
        result["status"]="conditional_equilibrium_not_admitted"
        return result
    # Existing native stationary hold vs analytic affine flow; no 1-s replay.
    case=Case(j.R,j.LD,prior.W/math.tau,h,1,1)
    actual=advance_electrical(case,j.MOTOR,i.copy(),0.,float(u[0]),float(u[1]),128)
    err=float(np.linalg.norm(actual-nxt))
    if err>1e-8:
        raise ValueError("native single hold disagrees")
    result.update(status="conditional_native_single_hold",native_endpoint_error_A=err,
                  native_signed_one_hold_A=(pred-actual).tolist())
    return result


def run(pdf):
    groups=source(pdf)
    display=[dict(cr=cr,intervals_A={n:visible_interval(groups[n],cr) for n in NAMES})
             for cr in CRS]
    rows=[equilibrium(cr,mode,q) for cr in CRS for mode in MODES for q in Q]
    # Compare only admitted conditional steady-state signed forecasts with
    # visible source intervals; not source same operating point or one-second raw mean.
    for row in rows:
        if row["status"]!="conditional_native_single_hold":
            continue
        b=next(x["intervals_A"] for x in display if x["cr"]==row["cr"])
        prefix="conventional" if row["mode"]=="standard" else "improved"
        for name, fn in (("signed", lambda x: x), ("reversed", lambda x: -x),
                         ("absolute", abs)):
            row[name+"_visible_interval_match"] = [
                None if b[prefix+"_"+axis] is None else
                b[prefix+"_"+axis][0] <= fn(value) <= b[prefix+"_"+axis][1]
                for axis,value in zip("dq",row["signed_eq13_A"],strict=True)]

    return dict(doi=DOI,pdf_sha256=PDF_SHA,source_license="CC BY 4.0",
                runner_sha256=sha(Path(__file__).read_bytes()),dependency_sha256=PINS,
                source_graph=("Fig7 vector line visible intervals, signed Eq13 preceding "
                              "prediction averaged 1s per source; no raw waveform/operating point"),
                source_scope=("Unknown Fig7 current reference, speed sweep, bus, source plant "
                              "details beyond Table1; source says CR below 15 conventional "
                              "loses stable control"),
                conditional_scope=("370rpm p22; CR sets hypothetical exact clock; q=0,12.5,13.3A "
                              "external comparison not Fig7; linear uncapped equilibrium and "
                              "conditional circle/peak limits, single native hold only; "
                              "at equilibrium "
                              "timing shifts "
                                   "cannot be identified; signed Eq13, sign-reversed and absolute "
                                   "hypotheses separate, no 1s sampled RMS"),
                vector_display=display,conditional_rows=rows,source_accepted=False,
                original_closed_loop_accepted=False,hardware_accepted=False)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pdf",type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(run(args.pdf),sort_keys=True,indent=2,allow_nan=False))


if __name__=="__main__":
    main()
