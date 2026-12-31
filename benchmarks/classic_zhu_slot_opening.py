"""Zhu/Howe Fig12 independent source display interval arithmetic only."""

from __future__ import annotations

import hashlib
import json
import math
from fractions import Fraction as F
from itertools import product
from pathlib import Path

DOI="10.1109/60.900501"
ROOT=Path(__file__).resolve().parents[1]
NOTE="benchmarks/classic_zhu_slot_opening.md"
NOTE_SHA="91bd38774c616a4389e2399d1369b7ca610e7212c3556085f447937bb82db1ce"
A={
    2: {"12/4":(363,379),"6/4":(392,407),"9/8":(408,423)},
    3: {"12/4":(301,318),"6/4":(363,383),"9/8":(393,412)},
    4: {"12/4":(229,248),"6/4":(326,345),"9/8":(381,398)},
}
B={
    2: {"12/4":(".73",".90"),"6/4":(".32",".47"),"9/8":(".11",".24")},
    3: {"12/4":("1.59","1.77"),"6/4":(".73",".90"),"9/8":(".25",".40")},
    4: {"12/4":("2.57","2.76"),"6/4":("1.23","1.40"),"9/8":(".43",".57")},
}
GEOMETRIES=("12/4","6/4","9/8")


def axis_box(y):
    if len(y)!=2 or not (138<y[0]<=y[1]<424):
        raise ValueError("reviewed interior torque strip required")
    points=[F(4*(z-p),z-t) for z,t,p in product((424,428),(138,142),y)]
    return min(points),max(points)


def union(a,b):
    return min(a[0],b[0]),max(a[1],b[1])


def ratio(a,b):
    if not 0 < b[0] <= b[1] or not 0 <= a[0] <= a[1]:
        raise ValueError("positive conservative torque denominator required")
    return a[0]/b[1],a[1]/b[0]


def overlap(a,b):
    return max(a[0],b[0]) <= min(a[1],b[1])


def intersect(boxes):
    lo=max(x[0] for x in boxes)
    hi=min(x[1] for x in boxes)
    return (lo,hi) if lo<=hi else None


def floats(box):
    return [float(x) for x in box]


def run():
    if hashlib.sha256((ROOT/NOTE).read_bytes()).hexdigest()!=NOTE_SHA:
        raise ValueError("reviewed transcriptions/source note differs")
    hull={}
    readings=[]
    for w in (2,3,4):
        hull[w]={}
        for g in GEOMETRIES:
            a=axis_box(A[w][g])
            b=tuple(F(v) for v in B[w][g])
            h=union(a,b)
            hull[w][g]=h
            readings.append({
                "width_mm":w,"geometry":g,"reviewer_A_pixel_band":A[w][g],
                "reviewer_A_Nm":floats(a),"reviewer_B_Nm":floats(b),"union_hull_Nm":floats(h),
            })
    ct={g:math.gcd(*(int(v) for v in g.split("/"))) for g in GEOMETRIES}
    widths=[]
    for w,x in hull.items():
        ratio_hi=ratio(x["12/4"],x["6/4"])
        ratio_lo=ratio(x["9/8"],x["6/4"])
        shared=intersect([tuple(v/ct[g] for v in x[g]) for g in GEOMETRIES])
        widths.append({
            "width_mm":w,"12_4_over_6_4":floats(ratio_hi),
            "9_8_over_6_4":floats(ratio_lo),
            "two_ratio_compatible":ratio_hi[0]<=2<=ratio_hi[1],
            "half_ratio_compatible":ratio_lo[0]<=F(1,2)<=ratio_lo[1],
            "upper_strictly_above_mid":x["12/4"][0]>x["6/4"][1],
            "mid_strictly_above_low":x["6/4"][0]>x["9/8"][1],
            "possible_common_Ct_coefficient_Nm":floats(shared) if shared else None,
        })
    shapes=[]
    for g in GEOMETRIES:
        a,b,c=(hull[w][g] for w in (2,3,4))
        end=ratio(c,a)
        shapes.append({
            "geometry":g,"adjacent_increase_resolved":[b[0]>a[1],c[0]>b[1]],
            "endpoint_increase_resolved":c[0]>a[1],
            "doubling_width_torque_ratio":floats(end),
            "exact_linear_width_ratio_compatible":end[0]<=2<=end[1],
            "exact_width_independent_ratio_compatible":end[0]<=1<=end[1],
        })
    return {
        "doi":DOI,"source_url":"https://eprints.whiterose.ac.uk/id/eprint/889/1/zhuzq20.pdf",
        "source_kind":"two independent manual reads of institutional web-rendered PDF, no binary",
        "source_note_sha256":NOTE_SHA,
        "runner_sha256":hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "scope": ("source display interval arithmetic only; "
                  "no FEM, reconstructed waveform or hardware"),
        "Ct":ct,"readings":readings,"same_width":widths,"cross_width":shapes,
    }


if __name__=="__main__":
    print(json.dumps(run(),indent=2,sort_keys=True,allow_nan=False))
