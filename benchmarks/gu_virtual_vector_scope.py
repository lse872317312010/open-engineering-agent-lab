"""Gu §3.4 geometry and conditional fixed-speed native holds, not full MPC."""
from __future__ import annotations

import argparse
import cmath
import hashlib
import itertools
import json
import math
import os
import secrets
import stat
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from benchmarks.reproduce_hu_fscd import advance_electrical
from oeal.models import MotorParameters

DOI = "10.3390/wevj17030145"
PDF_SHA = "37628f691b3573ad58e48a4de3340b75bacc5ad7fb9cf6592867d7771203358c"
TEXT_SHA = "6897aa1346c3c2007ff398b1f866221ab32ad6dfa0e5e1ef9737fcdd1dc4a67c"
ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "benchmarks/reproduce_hu_fscd.py":
        "92d883adc68f6a95b42f2d6163d2b899f574b616df1c7a27f431df3e50542093",
    "src/oeal/models/__init__.py":
        "e2b59295bde93e12b922876d581058f3fa578d72234d1a7ee72aa74938fbe57d",
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/multiphysics.py": "093bd7a0374a262343661903f5908a4833d64a8906ba0d7c24ae35df684cbcae",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/current_control.py":
        "a8c89170cd9243892352890c0420cf34aaf6b621a5280b63f0079293ccbc9ff2",
}
R, L, FLUX, P, BUS, TS = .559, .00435, .2748, 4, 300., 40e-6
RPM, LOAD = 600., 12.
W = P*RPM*math.tau/60
IQ = LOAD/(1.5*P*FLUX)
AMP = 2*BUS/3
MOTOR = MotorParameters(R, L, L, FLUX, P, 1.)  # speed fixed, inertia unused
V = {0: 0j} | {i: cmath.exp(1j*(i-1)*math.pi/3) for i in range(1,7)}
TOL = 1e-12
SCALARS = [
    ("I", 100, 10.83, 3.13, 3.71), ("I", 200, 9.81, 2.31, 2.71),
    ("I", 300, 10.48, 2.49, 2.83), ("II", 100, 12.98, 4.36, 4.38),
    ("II", 200, 6.22, 1.59, 2.18), ("II", 300, 6.43, 1.67, 2.23),
    ("III", None, 6.07, 1.75, 2.12),
]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def verify_source(pdf):
    p = Path(pdf).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != 6282855:
        raise ValueError("canonical exact Gu publisher PDF required")
    if sha(p.read_bytes()) != PDF_SHA:
        raise ValueError("Gu publisher PDF bytes differ")
    for rel, digest in PINS.items():
        if sha((ROOT/rel).read_bytes()) != digest:
            raise ValueError("Gu native dependency identity differs")
    raw = subprocess.run(["pdftotext", "-f", "9", "-l", "15", "-layout", str(p), "-"],
                         stdout=subprocess.PIPE, check=True).stdout
    if sha(raw) != TEXT_SHA:
        raise ValueError("Gu exact extracted page text identity differs")
    s = " ".join(raw.decode().split())
    anchors = (
        "12 virtual vectors", "six virtual vectors", "25 repetitions",
        "1/4V 0 + 1/2V 1 + 1/4V 0", "1/3V 0 + 1/3V 1 + 1/3V 2",
        "xp (k + 2|V 2 ) = 1/2[xp (k + 2|V 1 ) + xp (k + 2|V 3 )]",
        "Table 1. Sector determination.", "Table 2. Determinations of sub-sector",
        "25 kHz", "0.559", "4.35 mH", "0.2748 Wb", "600 rpm", "12 N·m",
        "12.98%", "6.22%", "6.43%", "6.07%", "4.38A", "4.36A", "2.12A", "1.75A",
        "10.83%", "9.81%", "10.48%", "3.71A", "3.13A", "2.71A", "2.31A",
        "2.83A", "2.49A", "2.18A", "1.59A", "2.23A", "1.67A",
    )
    if not all(x in s for x in anchors):
        raise ValueError("Gu typed source anchor differs")
    # Original generic ingest control-glyph refusal remains unchanged.
    return sha(raw)


def nxt(i):
    return 1+i%6


def prv(i):
    return 1+(i-2)%6


def base(i):
    return (i,)


def mid(a,b):
    return tuple(sorted((a,b)))


def tri(a,b):
    return tuple(sorted((0,a,b)))


def predicted_vectors(literal=False):
    # Voltage-equivalent affine current predictions, common offset removed.
    # Printed V2 formula generalized by rotation to the even active vectors.
    values = dict(V)
    if literal:
        for j in (2,4,6):
            values[j] = (V[prv(j)] + V[nxt(j)])/2
    out = {base(i):v for i,v in values.items()}
    for i in range(1,7):
        j = nxt(i)
        out[mid(0,i)] = (values[0]+values[i])/2
        out[mid(i,j)] = (values[i]+values[j])/2
        out[tri(i,j)] = (values[0]+values[i]+values[j])/3
    return out


def feasible(ref):
    if not math.isfinite(ref.real) or not math.isfinite(ref.imag):
        raise ValueError("nonfinite voltage reference")
    return all((ref*cmath.exp(-1j*(k+.5)*math.pi/3)).real <= math.sqrt(3)/2+TOL
               for k in range(6))


def cost(value,ref,ratio=1.):
    d=value-ref
    return d.real*d.real+(ratio*d.imag)**2


def choices(values):
    best=min(values.values())
    return tuple(k for k,v in values.items() if v<=best+TOL)


def search(ref,*,literal=False,ratio=1.):
    if not feasible(ref):
        return dict(status="outside_hexagon")
    if not math.isfinite(ratio) or ratio<=0:
        raise ValueError("invalid conditional cost weighting")
    p=predicted_vectors(literal)
    costs={}
    def g(k):
        if k not in costs:
            costs[k]=cost(p[k],ref,ratio)
        return costs[k]
    odd=sorted((1,3,5),key=lambda i:g(base(i)))
    if any(abs(g(base(a))-g(base(b)))<=TOL for a,b in zip(odd[:-1],odd[1:],strict=True)):
        return dict(status="sector_tie",evaluated=len(costs))
    sector={(1,3,5):1,(3,1,5):2,(3,5,1):3,(5,3,1):4,(5,1,3):5,(1,5,3):6}[tuple(odd)]
    a,b=sector,nxt(sector)
    ranked=sorted((0,a,b),key=lambda i:g(base(i)))
    if abs(g(base(ranked[-1]))-g(base(ranked[-2])))<=TOL:
        return dict(status="subsector_tie",evaluated=len(costs),sector=sector)
    lo,hi=ranked[:2]
    subset=(base(lo),base(hi),mid(lo,hi),tri(a,b))
    selected=choices({k:g(k) for k in subset})
    return dict(status="argmin_tie" if len(selected)>1 else "selected",evaluated=len(costs),
                sector=sector,selected=selected)


def search_witness():
    true=predicted_vectors()
    lit=predicted_vectors(True)
    offset=complex(.31,-.72)
    gain=200*TS*AMP
    xp={i:offset+gain*V[i] for i in V}
    affine_error=max(abs(xp[i]-(xp[prv(i)]+xp[nxt(i)]-xp[0])) for i in (2,4,6))
    literal_error=max(abs(xp[i]-(xp[prv(i)]+xp[nxt(i)])/2) for i in (2,4,6))
    refs=[]
    for i in range(1,7):
        for u in range(13):
            for v in range(13-u):
                refs.append(("sector_lattice",(u*V[i]+v*V[nxt(i)])/12))
    ue=-W*L*IQ+1j*(R*IQ+W*FLUX)
    refs += [("source_equilibrium",ue*cmath.exp(1j*k*math.pi/18)/AMP) for k in range(36)]
    refs += [("outside",1.01*V[i]) for i in range(1,7)]
    summaries=[]
    for literal,ratio in ((False,1.),(True,1.),(False,2.)):
        counts={s:0 for s in ("outside_hexagon","sector_tie","subsector_tie",
                              "argmin_tie","selected")}
        wrong=0
        partial=0
        max_regret=0.
        samples=[]
        eq_count=eq_wrong=0
        for kind,ref in refs:
            row=search(ref,literal=literal,ratio=ratio)
            counts[row["status"]]+=1
            if row["status"] not in ("selected","argmin_tie"):
                continue
            if row["evaluated"]!=7:
                raise ValueError("source seven-cost accounting differs")
            full={k:cost(v,ref,ratio) for k,v in true.items()}
            optimum=choices(full)
            regret=min(full[k] for k in row["selected"])-min(full.values())
            mismatch=not any(k in optimum for k in row["selected"])
            partial+=int(not mismatch and not all(k in optimum for k in row["selected"]))
            if kind=="source_equilibrium":
                eq_count+=1
                eq_wrong+=int(mismatch)
            if mismatch:
                wrong+=1
                max_regret=max(max_regret,regret)
                if len(samples)<3:
                    samples.append(dict(kind=kind,ref_norm=[ref.real,ref.imag],
                                        chosen=row["selected"],true_argmin=optimum,
                                        normalized_cost_regret=regret))
        summaries.append(dict(literal=literal,conditional_q_weight_ratio=ratio,
                              counts=counts,physical_argmin_misses=wrong,
                              partial_nonoptimal_ties=partial,
                              source_equilibrium_resolved=eq_count,
                              source_equilibrium_argmin_misses=eq_wrong,
                              max_normalized_regret=max_regret,counterexamples=samples))
    return dict(physical_unique_vectors=len(set((round(x.real,12),round(x.imag,12))
                                                for x in true.values())),
                literal_unique_predicted_vectors=len(set((round(x.real,12),round(x.imag,12))
                                                         for x in lit.values())),
                references=len(refs),source_equilibrium_voltage_v=abs(ue),
                affine_identity_max_a=affine_error,literal_identity_max_a=literal_error,
                literal_even_voltage_error_v=AMP*abs(true[base(2)]-lit[base(2)]),
                cases=summaries)


def analytic(z,t,h,volts):
    a=R/L+1j*W
    e=cmath.exp(-a*h)
    return (z*e+volts*cmath.exp(-1j*W*t)*(cmath.exp(-1j*W*h)-e)/R
            -1j*W*FLUX/L*(1-e)/a)


def held(sequence,theta):
    if not math.isfinite(theta) or not math.isclose(
            sum(f for _,f in sequence),1.,rel_tol=0.,abs_tol=1e-14):
        raise ValueError("invalid sequence time grid")
    if any(not feasible(v) or not math.isfinite(f) or f<=0 for v,f in sequence):
        raise ValueError("invalid held voltage/dwell")
    z=complex(0,IQ)
    n=np.array([z.real,z.imag])
    t=theta/W
    error=0.
    for v,f in sequence:
        h=f*TS
        volts=AMP*v
        z=analytic(z,t,h,volts)
        n=advance_electrical(SimpleNamespace(w=W,h=h),MOTOR,n,t,volts.real,volts.imag,2)
        error=max(error,abs(complex(*n)-z))
        t+=h
    return complex(*n),error


def compare(label,k,sequences,average):
    theta=k*math.pi/3
    avg,err=held((average,),theta)
    rows=[]
    for name,sequence in sequences.items():
        end,referr=held(sequence,theta)
        rows.append(dict(pattern=name,segments=len(sequence),native_reference_max_a=referr,
                         endpoint_delta_current_a=abs(end-avg),
                         endpoint_delta_torque_nm=1.5*P*FLUX*(end-avg).imag,
                         endpoint_torque_change_nm=1.5*P*FLUX*(end.imag-IQ)))
    return dict(label=label,conditional_start_electrical_deg=60*k,
                average_native_reference_max_a=err,patterns=rows)


def pulse_witness():
    # Source 18 virtual labels; six conditional rotor phases, all triple
    # permutations because no ordered three-vector dwell sequence is specified.
    results=[]
    for i in range(1,7):
        j=nxt(i)
        for a,b in ((0,i),(i,j)):
            sequences={
                "symmetric":((V[a],.25),(V[b],.5),(V[a],.25)),
                "asymmetric_ab":((V[a],.5),(V[b],.5)),
                "asymmetric_ba":((V[b],.5),(V[a],.5)),
            }
            average=((V[a]+V[b])/2,1.)
            for k in range(6):
                results.append(compare(mid(a,b),k,sequences,average))
        triple=(0,i,j)
        sequences={"order_"+"".join(map(str,order)):tuple((V[x],1/3) for x in order)
                   for order in itertools.permutations(triple)}
        average=(sum(V[x] for x in triple)/3,1.)
        for k in range(6):
            results.append(compare(tri(i,j),k,sequences,average))
    return results


def run(pdf):
    text_sha=verify_source(pdf)
    sw=search_witness()
    pulses=pulse_witness()
    # Only aggregate endpoints and reference parity, not source trajectories.
    return dict(doi=DOI,source_sha256=PDF_SHA,source_text_pages9_15_sha256=text_sha,
                runner_sha256=sha(Path(__file__).read_bytes()),core_sha256=PINS,
                source_parameters=dict(r_ohm=R,l_h=L,flux_wb=FLUX,pole_pairs=P,bus_v=BUS,
                                       period_s=TS,rpm=RPM,load_nm=LOAD,iq_conditional_a=IQ),
                source_scalars=[dict(method=m,gain_per_h=a,thd_percent=t,id_ripple_a=d,
                                     iq_ripple_a=q) for m,a,t,d,q in SCALARS],
                virtual_search=sw,native_virtual_holds=pulses,
                original_scientific_acceptance=False,independent_hardware_acceptance=False,
                scope="Geometric voltage-equivalent cost and fixed-speed one-period held plant; "
                      "source Fig12–14 displayed scalars only, no full LESO, adaptive controller, "
                      "timing reconstruction, THD or hardware replay. Triple order unknown.")


def stage_bytes(stream,raw):
    if stream.write(raw)!=len(raw):
        raise OSError("short staged result write")
    stream.flush()
    os.fsync(stream.fileno())


def publish(pdf,output,*,verify_only=False):
    # Trusted operator-local nonconcurrent publication; no overwrite.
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
    temp=dst.parent/(".gu-virtual-stage-"+secrets.token_hex(16))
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
