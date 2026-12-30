"""Hu FSCD Table III/IV and Fig16 computational budget evidence, not WCET measurement."""

import argparse
import hashlib
import json
import re
import subprocess
from decimal import Decimal
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI = "10.1109/tte.2025.3619989"
PDF_SHA = "785cbaadc2ccc0520bf99ac14cf90da2f4a531fa864be0dd7e69eea1be5c02f6"
PDF_SIZE = 4287763
TEXT = (
    "Hu accepted manuscript Table III reports phase-current THD at fixed switching rates "
    "25000 and 10000 Hz for four (n,m) choices. Table IV reports average execution time "
    "for n=1..10 on a 200 MHz MCU. Fig16 fixes proposed sampling at 10000 Hz and uses "
    "asymmetric PWM Th=0.5*Tsw. Conventional comparison assumes 6.95 us per execution "
    "while the meaning of one update/sample needs the plotted frequency convention. "
    "Source computation delay Tc=m*Th."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(r):
    return (json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()


def source(path):
    p=Path(path).absolute()
    if not p.is_file() or p.resolve()!=p or p.stat().st_size!=PDF_SIZE:
        raise ValueError("exact unlinked Hu author manuscript required")
    raw=p.read_bytes()
    if sha(raw)!=PDF_SHA:
        raise ValueError("Hu source PDF bytes differ")
    return raw


def extract(raw):
    text=subprocess.run(["pdftotext","-layout","-","-"],input=raw,
                        capture_output=True,check=True,timeout=20).stdout.decode()
    pages=text.split("\f")
    if len(pages)!=13 or "TABLE III" not in pages[9] or "TABLE IV" not in pages[9]:
        raise ValueError("Hu source page/table inventory differs")
    p=pages[9]
    def row(pattern):
        a=re.findall(pattern,p,re.M)
        if len(a)!=1:
            raise ValueError("Hu source table row missing or duplicated")
        return a[0].split()
    fs=re.findall(r"fs\s*\(Hz\)\s+([\d ]+\d)\s+",p)
    # Avoid accidental right-column matches by requiring exact four numeric tokens.
    if len(fs)!=2 or any(len(v.split())!=4 for v in fs):
        raise ValueError("Hu source sample-frequency rows differ")
    thd=re.findall(r"THD\s*\(%\)\s+([\d. ]+\d)\s+",p)
    if len(thd)!=2 or any(len(v.split())!=4 for v in thd):
        raise ValueError("Hu source THD rows differ")
    times=row(r"Time\s*\(µs\)\s+([\d. ]+\d)\s+")
    if len(times)!=10:
        raise ValueError("Hu measured average execution-time row differs")
    return [x.split() for x in fs],[x.split() for x in thd],times


def model():
    h=sha(TEXT.encode())
    s=verify_source(dict(schema="oeal.paper-source/1",citation=DOI,source_kind="transcription",
                         source_sha256=h,extractor="utf8",
                         pages=[dict(page=1,text=TEXT,sha256=h)]))
    anchor=dict(page=1,start=0,end=len(TEXT),sha256=h)
    expr=dict(util="0.0001*execution_us*frequency_hz",
              slot_us="500000/fsw_hz",deadline_us="m*slot_us",
              slack_us="deadline_us-execution_us-overhead_us",cycles="200*execution_us")
    eq=[dict(name=k,expr=v,unit="1",anchor=anchor) for k,v in expr.items()]
    return compile_model(dict(
        schema="oeal.algorithm-spec/1",id="hu-fscd-budget-arithmetic",
        source_sha256=h,period_s=.0001,
        assumptions=["Numeric units encoded in port names; averages not WCET.",
                     "No actual interrupt/PWM scheduler or author firmware execution."],
        inputs={x:"1" for x in ("execution_us","frequency_hz","fsw_hz","m","overhead_us")},
        parameters={},states={},updates={},equations=eq,outputs={x:x for x in expr}),s)


def compute(m,t,f,fsw,delay,overhead=0):
    return m.step(dict(execution_us=float(t),frequency_hz=float(f),fsw_hz=float(fsw),
                       m=float(delay),overhead_us=float(overhead)))["outputs"]


def tables(raw):
    fs,thd,times=extract(raw)
    m=model()
    combos=[(2,1),(4,2),(5,2),(10,2)]
    out=[]
    for switch,fsrow,thdrow in zip((25000,10000),fs,thd,strict=True):
        for (n,d),f,q in zip(combos,fsrow,thdrow,strict=True):
            f=int(f)
            if f*n!=2*switch:
                raise ValueError("Hu source asymmetrical PWM timing identity differs")
            t=Decimal(times[n-1])
            y=compute(m,t,f,switch,d)
            out.append(dict(fsw_hz=switch,n=n,m=d,fs_hz=f,source_THD_percent=float(q),
                            average_algorithm_time_us=float(t),derived_load_percent=y["util"],
                            average_service_slack_us=y["slack_us"]))
    budgets=[]
    differences=[]
    for n,t in enumerate(times,1):
        t=Decimal(t)
        sw=5000*n
        conventional=compute(m,Decimal(times[0]),sw,sw,1)
        conventional_dual=compute(m,Decimal(times[0]),2*sw,sw,1)
        proposed=compute(m,t,10000,sw,1)
        ref1=Decimal(times[0])*Decimal(sw)/10000
        ref2=t
        differences.extend([abs(conventional_dual["util"]-float(2*ref1)),
                            abs(conventional["util"]-float(ref1)),
                            abs(proposed["util"]-float(ref2))])
        budgets.append(dict(n=n,fsw_hz=sw,proposed_fs_hz=10000,
                            source_average_us=float(t),
                            source_equivalent_mean_cycles=proposed["cycles"],
                            conventional_one_per_cycle_load_percent=conventional["util"],
                            conventional_two_per_cycle_load_percent=conventional_dual["util"],
                            proposed_derived_load_percent=proposed["util"]))
    # Conditional scheduling envelope. Delay n=1 only m=1; n>1 use all m.
    epochs=[]
    for n,t in enumerate(times,1):
        for d in range(1,n+1):
            for overhead in (0.,2.,5.):
                y=compute(m,Decimal(t),10000,5000*n,d,overhead)
                exact=Decimal(100*d)/Decimal(n)-Decimal(t)-Decimal(str(overhead))
                differences.append(abs(y["slack_us"]-float(exact)))
                epochs.append(dict(n=n,m=d,fsw_hz=5000*n,synthetic_overhead_us=overhead,
                                   average_service_deadline_us=y["deadline_us"],
                                   average_service_slack_us=y["slack_us"],
                                   average_meets_deadline=y["slack_us"]>=0))
    worst=max(differences)
    if worst>1e-9:
        raise ValueError("Hu native/Decimal budget reference differs")
    return dict(source_THD_table3=out,source_average_exec_table4=budgets,
                native_budget_reference_max=worst,conditional_epoch_cases=epochs,
                native_budget_evaluations=8+30+len(epochs),
                average_service_deadline_negative_counts={
                    str(h):sum(v["synthetic_overhead_us"]==h and not v["average_meets_deadline"]
                               for v in epochs) for h in (0.,2.,5.)})


def figure(raw,budgets):
    import fitz

    doc=fitz.open(stream=raw,filetype="pdf")
    if len(doc)!=12:
        raise ValueError("Hu source page count differs")
    drawings=doc[9].get_drawings()
    # Verified vector axes: rectangular fill x=0..50 kHz, y=80..0%.
    axes=[d["rect"] for d in drawings if d["fill"]==(1.,1.,1.)
          and 170<d["rect"].width<175 and 75<d["rect"].height<78]
    if len(axes)!=1:
        raise ValueError("Hu Fig16 vector axis identity differs")
    a=axes[0]
    markers={}
    for kind,target,key,num in (("conventional",(0.,.447,.741),"fill",8),
                                ("proposed",(.851,.325,.098),"color",3)):
        selected=[]
        for d in drawings:
            color=d[key]
            r=d["rect"]
            if (color is not None and max(abs(v-w) for v,w in zip(color,target,strict=True))<.001
                    and len(d["items"])==num and r.y0>240 and r.x0>105
                    and r.width<6 and r.height<6):
                # Legend centers do not lie on any of the ten 5-kHz marker grid points.
                x=(r.x0+r.x1)/2
                f=50*(x-a.x0)/a.width
                n=round(f/5)
                if 1<=n<=10 and abs(f-5*n)<.02:
                    # Circle center; triangle centroid using one upper and two lower vertices.
                    y=(r.y0+r.y1)/2 if num==8 else (r.y0+2*r.y1)/3
                    selected.append((n,80*(a.y1-y)/a.height))
        if sorted(n for n,v in selected)!=list(range(1,11)):
            raise ValueError("Hu Fig16 marker inventory differs")
        markers[kind]=dict(selected)
    results=[]
    for b in budgets:
        n=b["n"]
        for k,refkey in (("conventional","conventional_two_per_cycle_load_percent"),
                         ("proposed","proposed_derived_load_percent")):
            center=markers[k][n]
            target=b[refkey]
            # Guard ±.25 pt marker/axis rounding, conservatively expanded into load.
            guard=80*.75/a.height
            results.append(dict(n=n,series=k,source_display_load_percent=center,
                                derived_table_load_percent=target,
                                abs_difference_pp=abs(center-target),
                                within_geometry_guard=abs(center-target)<=guard,
                                one_per_cycle_diff_pp=(abs(center-b["conventional_one_per_cycle_load_percent"])
                                                       if k=="conventional" else None)))
    return dict(source_fig16_marker_evaluations=len(results),
                source_fig16_marker_max_difference_pp=max(v["abs_difference_pp"] for v in results),
                source_fig16_markers_within_geometry_guard=sum(
                    v["within_geometry_guard"] for v in results),
                geometry_guard_pp=guard,source_fig16_marker_comparison=results,
                conventional_one_per_cycle_max_difference_pp=max(
                    v["one_per_cycle_diff_pp"] for v in results if v["series"]=="conventional"),
                conventional_one_per_cycle_within_guard=sum(
                    v["one_per_cycle_diff_pp"]<=guard for v in results
                    if v["series"]=="conventional"))


def audit(path):
    raw=source(path)
    r=tables(raw)
    r.update(figure(raw,r["source_average_exec_table4"]))
    r.update(paper_doi=DOI,source_pdf_sha256=PDF_SHA,source_pdf_kind="accepted_manuscript",
             source_pages=12,source_clock_MHz=200,source_proposed_fixed_sample_hz=10000,
             source_conventional_execution_assumed_us=6.95,
             source_timing_model="Th=Tsw/2; Ts=n*Th; Tc=m*Th",
             native_model_sha256=document_hash(model().description),
             source_transcription_sha256=sha(TEXT.encode()),
             source_raw_measurement_rows=0,author_firmware_run=False,
             wcet_measured=False,full_paper_acceptance=False,hardware_acceptance=False)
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
            raise ValueError("Hu reviewed budget aggregate differs")
    else:
        with a.out.open("xb") as f:
            f.write(raw)
    print(sha(raw))


if __name__=="__main__":
    main()
