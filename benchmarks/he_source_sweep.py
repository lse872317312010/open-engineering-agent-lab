"""He Tables 2--6 source summary checks and conditional native dq port sensitivity."""

import argparse
import hashlib
import inspect
import json
import math
import re
import subprocess
from decimal import Decimal
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
from oeal.paper_source import verify_source

DOI = "10.3390/s26031072"
PDF_SHA = "f0116f04b08066bb0f9ff0f844ec847cb3f33cb7b68a8c79c46ee2d2f843591e"
PDF_SIZE = 3526564
CORE_SHA = "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f"
BASE = tuple(map(Decimal, ("0.64", "5.50", "0.142")))
NAMES = ("resistance_ohm","inductance_mH","flux_Wb")
TEXT = (
    "He Table1 reports nominal R=.64 ohm, Ld=Lq=5.50 mH, flux=.142 Wb, and 4 pole pairs. "
    "Tables2/3 report relative parameter errors by three methods. Tables4/5/6 report "
    "identified parameter values and signed percentages over speed, load, and injection. "
    "The relative deviation used here is (estimate minus nominal) divided by nominal. "
    "Rotor dq voltage equation gives R*i + L*current derivative and rotational coupling/EMF."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(r):
    return (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def extract(path):
    p=Path(path).absolute()
    if not p.is_file() or p.resolve()!=p or p.stat().st_size!=PDF_SIZE:
        raise ValueError("exact unlinked He PDF required")
    raw=p.read_bytes()
    if sha(raw)!=PDF_SHA:
        raise ValueError("He source PDF bytes differ")
    text=subprocess.run(["pdftotext","-layout","-","-"],input=raw,
                        capture_output=True,check=True,timeout=20).stdout.decode()
    pages=text.split("\f")
    if (len(pages)!=24 or "Stator Resistance/Ω" not in pages[11]
            or "errors controlled within 3%" not in pages[14]):
        raise ValueError("He source page inventory differs")
    return pages


def parse(pages):
    p=[v.replace("−","-") for v in pages]
    if not all(x in p[11] for x in ("0.64","5.50","0.142","Pole Pairs")):
        raise ValueError("He source nominal values missing")
    row=re.compile(r"^\s*(Resistance|Inductance|Flux Linkage) Error \(%\)\s+"
                   r"([+-]?\d+\.\d+)\s+([+-]?\d+\.\d+)\s+([+-]?\d+\.\d+)\s*$",re.M)
    a=[row.findall(p[i]) for i in (14,16)]
    if any([r[0] for r in a1]!=["Resistance","Inductance","Flux Linkage"] for a1 in a):
        raise ValueError("He source method comparison differs")
    val=r"([+-]?\d+(?:\.\d+)?)"
    line=re.compile(r"^\s*"+r"\s+".join([val]*7)+r"\s*$",re.M)
    rows=[line.findall(p[i].split(f"Table {j}.",1)[1]) for i,j in ((16,4),(17,5),(18,6))]
    expected=[["500","1000","1500","2000","2500","3000"],
              ["0","1","2","3","4","5"],["0.5","1","1.5","2","2.5","3"]]
    if [[v[0] for v in rs] for rs in rows]!=expected:
        raise ValueError("He table speed/load/injection inventory differs")
    return a,rows


def model():
    h=sha(TEXT.encode())
    source=verify_source(dict(schema="oeal.paper-source/1",citation=DOI,
                              source_kind="transcription",source_sha256=h,extractor="utf8",
                              pages=[dict(page=1,text=TEXT,sha256=h)]))
    anchor=dict(page=1,start=0,end=len(TEXT),sha256=h)
    return compile_model(dict(
        schema="oeal.algorithm-spec/1",id="he-source-sweep-ratio",
        source_sha256=h,period_s=.00025,
        assumptions=["Source displayed arithmetic, not original current trajectory."],
        inputs={"estimate":"1","nominal":"1"},parameters={},states={},updates={},
        equations=[dict(name="deviation",expr="100*(estimate-nominal)/nominal",
                        unit="1",anchor=anchor)],outputs={"deviation":"deviation"}),source)


def interval(x):
    half=Decimal(".5").scaleb(x.as_tuple().exponent)
    return x-half,x+half


def bounds(x,nominal,rounded_nominal):
    xl,xh=interval(x)
    nl,nh=interval(nominal) if rounded_nominal else (nominal,nominal)
    return 100*(xl-nh)/nh,100*(xh-nl)/nl


def compare(m,x,b,e):
    z=m.step(dict(estimate=float(x),nominal=float(b)))["outputs"]["deviation"]
    gap=abs(z-float(100*(x-b)/b))
    el,eh=interval(e)
    out=dict(value=float(x),printed_percent=float(e),native_percent=z,reference_gap_pp=gap)
    for label,flag in (("fixed_nominal",False),("rounded_nominal",True)):
        lo,hi=bounds(x,b,flag)
        out[label+"_percent_interval"]=[float(lo),float(hi)]
        out[label+"_compatible"]=max(lo,el)<=min(hi,eh)
    if gap>1e-10:
        raise ValueError("He native ratio reference differs")
    return out


def metrics(pages):
    meth,rows=parse(pages)
    m=model()
    methods=[]
    for rpm,rs in zip((2000,500),meth,strict=True):
        for name,v in zip(NAMES,rs,strict=True):
            x=list(map(float,v[1:]))
            methods.append(dict(rpm=rpm,parameter=name,proposed_percent=x[0],
                                zoh_no_comp_percent=x[1],euler_comp_percent=x[2],
                                proposed_absolute_smallest=abs(x[0])<min(abs(x[1]),abs(x[2]))))
    out=[]
    for axis,rs in zip(("speed_rpm","load_Nm","injection_A"),rows,strict=True):
        for row in rs:
            cs=[compare(m,Decimal(row[1+2*j]),BASE[j],Decimal(row[2+2*j]))
                for j in range(3)]
            out.append(dict(sweep=axis,condition=float(row[0]),
                            parameters=dict(zip(NAMES,cs,strict=True))))
    flat=[v for row in out for v in row["parameters"].values()]
    fixed=[dict(sweep=r["sweep"],condition=r["condition"],parameter=k,**v)
           for r in out for k,v in r["parameters"].items() if not v["fixed_nominal_compatible"]]
    rounded=[dict(sweep=r["sweep"],condition=r["condition"],parameter=k,**v)
             for r in out for k,v in r["parameters"].items() if not v["rounded_nominal_compatible"]]
    return dict(source_methods=methods,source_sweeps=out,native_ratio_evaluations=len(flat),
                native_ratio_reference_max_pp=max(v["reference_gap_pp"] for v in flat),
                fixed_nominal_incompatible=fixed,rounded_nominal_incompatible=rounded,
                proposed_absolute_smallest_count=sum(
                    v["proposed_absolute_smallest"] for v in methods),
                table2_flux_methods_with_abs_error_below_3=sum(
                    abs(x)<3 for x in (methods[2]["proposed_percent"],
                                       methods[2]["zoh_no_comp_percent"],
                                       methods[2]["euler_comp_percent"])))


def volts(par,id_,iq,did,diq,omega):
    R,L,psi=par
    return (R*id_+L*did-omega*L*iq,R*iq+L*diq+omega*(L*id_+psi))


def port_audit(rows):
    if sha(Path(inspect.getsourcefile(state_derivative)).read_bytes()) != CORE_SHA:
        raise ValueError("He reviewed native PMSM core differs")
    # Source values used as candidate isotropic parameters; id, iq, derivative
    # and unreported inertia are deliberate synthetic choices, not measured data.
    nominal=(.64,.00550,.142)
    vals=[]
    for r in rows:
        rpm=r["condition"] if r["sweep"]=="speed_rpm" else 1500.
        est=tuple(r["parameters"][k]["value"] for k in NAMES)
        estimate=(est[0],est[1]*1e-3,est[2])
        omega=4*rpm*2*math.pi/60
        for id_,iq,did,diq in ((0.,3.,0.,0.),(.5,3.,30.,-20.),(-.5,-3.,-30.,20.)):
            vd,vq=volts(nominal,id_,iq,did,diq,omega)
            e=state_derivative(PMSMState(id_,iq,rpm*2*math.pi/60,0.),
                               PMSMInput(vd,vq,0.),
                               MotorParameters(estimate[0],estimate[1],estimate[1],estimate[2],4,1.))
            vde,vqe=volts(estimate,id_,iq,did,diq,omega)
            expect=(did+(vd-vde)/estimate[1],diq+(vq-vqe)/estimate[1])
            gap=max(abs(e.id_a-expect[0]),abs(e.iq_a-expect[1]))
            if gap>1e-8:
                raise ValueError("He native dq current derivative reference differs")
            vals.append(dict(sweep=r["sweep"],condition=r["condition"],rpm=rpm,
                             synthetic_id_A=id_,synthetic_iq_A=iq,voltage_d_error_V=vde-vd,
                             voltage_q_error_V=vqe-vq,
                             derivative_error_d_A_per_s=e.id_a-did,
                             derivative_error_q_A_per_s=e.iq_a-diq,native_gap_A_per_s=gap))
    return dict(representative_dq_cases=len(vals),
                native_dq_reference_max_A_per_s=max(v["native_gap_A_per_s"] for v in vals),
                representative_dq_cases_summary=vals)


def audit(pdf):
    r=metrics(extract(pdf))
    r.update(port_audit(r["source_sweeps"]))
    r.update(paper_doi=DOI,source_pdf_sha256=PDF_SHA,source_pages=23,
             source_nominal_R_ohm=.64,source_nominal_L_mH=5.50,source_nominal_flux_Wb=.142,
             source_pole_pairs=4,native_pmsm_core_sha256=CORE_SHA,
             native_model_sha256=document_hash(model().description),
             source_transcription_sha256=sha(TEXT.encode()),
             source_raw_measurement_rows=0,source_FFRLS_replay=False,
             full_paper_acceptance=False,hardware_acceptance=False)
    return r


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    p.add_argument("--verify-only",action="store_true")
    a=p.parse_args(argv)
    raw=canonical(audit(a.pdf))
    if a.verify_only:
        if a.out.read_bytes()!=raw:
            raise ValueError("He source aggregate differs")
    else:
        with a.out.open("xb") as f:
            f.write(raw)
    print(sha(raw))


if __name__=="__main__":
    main()
