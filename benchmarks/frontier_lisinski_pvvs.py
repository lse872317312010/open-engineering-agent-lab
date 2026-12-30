"""Source-bound Lisiński/Tarczewski squared-error voltage candidate audit."""
from __future__ import annotations

import argparse
import cmath
import hashlib
import json
import math
import re
import subprocess
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.paper_source import verify_source

DOI = "10.3390/electronics15173814"
PDF_SHA = "0dfbd0e52008b33180ae8ae08b2501125f4e9c392dca8a691bb9198a01947292"
PDF_BYTES = 23780557
R, L, PSI, P, KPP, TS = 1.05, .0127, .2544, 3, 100., .0001
TEXT = (
    "Source Eq2/10/11 forward-Euler d/q signed speed cross terms and PM back EMF. "
    "Eq4/5 four signed squared-current-error absolute voltage components. "
    "Eq9 sensitivity L squared over period squared and inverter gain. "
    "The physical voltage pair is limited to inverter-gain radius. "
    "Eq12 cost is squared two-step d error at zero reference and q error. "
    "Printed rho_q below Eq7 omits speed from PM term. "
    "Figure 2 puts delay compensation before new candidate calculation."
)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source(path):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact unlinked PVVS PDF required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("wrong PVVS source PDF")
    pages = subprocess.run(["pdftotext","-layout","-","-"],input=raw,
                           capture_output=True,check=True,timeout=25).stdout.decode().split("\f")
    if len(pages)!=18 or "Table 1. Selected parameters" not in pages[7]:
        raise ValueError("wrong PVVS PDF page identity")
    for label, pattern in {
        "R":r"Motor resistance[^\n]*1\.05\s*Ω",
        "L":r"Motor inductance[^\n]*12\.7\s*×\s*10−3\s*H",
        "flux":r"flux of permanent magnet[^\n]*0\.2544\s*Wb",
        "p":r"Pole pair[^\n]*\s3\s*$",
        "Kpp":r"VSI gain[^\n]*\s100\s*$",
        "clock":r"Switching frequency[^\n]*10\s*kHz",
    }.items():
        if not re.search(pattern,pages[7],re.M):
            raise ValueError("PVVS source parameter missing: "+label)
    if "161.29" not in pages[8] or "800 kHz" not in pages[8]:
        raise ValueError("source clock/gain context differs")
    def rows(page, header, count):
        tail=pages[page-1].split(header,1)[1]
        # Table-only lines: numeric columns after unit brackets, keeping source row order.
        found=re.findall(r"\[(?:rad/s|ms|A|µs)\]\s+((?:\d+\.\d+\s+){"+str(count-1)
                         +r"}\d+\.\d+)\s*$",tail,re.M)
        return [[float(x) for x in line.split()] for line in found]
    t3=rows(10,"Table 3. Performance indicators",4)
    t4=rows(11,"Table 4. Performance indicator",4)
    t5=rows(12,"Table 5. Computational burden",3)
    if t3!=[[.36,.36,.42,.42],[1.8,.7,2.1,.7],[2.89,.55,.19,.09],
            [.25,.29,.40,.31],[.24,.32,.63,.23]] or t4!=[
            [.36,.42,.42,.36],[2.3,.7,2.2,.7],[2.96,.91,.24,.15],
            [.25,.29,.47,.31],[.24,.38,.83,.23]] or t5!=[
            [27.22,24.83,28.33],[30.02,26.91,31.26]]:
        raise ValueError("PVVS source performance row identity differs")
    return dict(table3_nominal=t3,table4_inductance_plus50=t4,table5_timing_us=t5,
                reported_zeta=161.29,controller_sampling_hz=10000,scope_sampling_hz=800000,
                source_fft_periods=5,source_harmonic_limit=50,
                source_worst_runtime_period_percent=t5[1][2])


def model():
    h=sha(TEXT.encode())
    src=verify_source(dict(schema="oeal.paper-source/1",citation=DOI,
        source_kind="transcription",source_sha256=h,extractor="utf8",
        pages=[dict(page=1,text=TEXT,sha256=h)]))
    a=dict(page=1,start=0,end=len(TEXT),sha256=h)
    expr={
        "zeta":"l*l/(ts*ts*kpp)",
        "vd_abs":"zeta*ed*ed", "vq_abs":"zeta*eq*eq",
        "id_next":"idc+ts*(vd-r*idc+p*wm*l*iqc)/l",
        "iq_next":"iqc+ts*(vq-r*iqc-p*wm*(l*idc+psi))/l",
        "rhoq_literal":"ts*(-r*iqc-p*wm*l*idc-p*psi)/l",
        "cost":"id_next*id_next+(ref-iq_next)*(ref-iq_next)",
    }
    return compile_model(dict(schema="oeal.algorithm-spec/1",id="lisinski-pvvs",
        source_sha256=h,period_s=TS,
        assumptions=["Numeric SI ports, physical volts not normalized command.",
                     "Circle clipping, signs and two-step candidate selection external."],
        inputs={k:"1" for k in ("l","ts","kpp","ed","eq","idc","iqc","vd","vq",
                                "r","p","wm","psi","ref")},
        parameters={},states={},updates={},equations=[dict(name=k,expr=v,unit="1",anchor=a)
            for k,v in expr.items()],outputs={k:k for k in expr}),src)


def ev(m, z=0j, v=0j, omega=0., inductance=L, ref=0., err=0j):
    return m.step(dict(l=inductance,ts=TS,kpp=KPP,ed=err.real,eq=err.imag,idc=z.real,iqc=z.imag,
                       vd=v.real,vq=v.imag,r=R,p=P,wm=omega,psi=PSI,ref=ref))["outputs"]


def exact(z,v,wm,dt=TS):
    # Independent closed-form fixed-speed SPMSM dq hold.
    a=-R/L-1j*P*wm
    b=(v-1j*P*wm*PSI)/L
    return cmath.exp(a*dt)*z + b*(cmath.exp(a*dt)-1)/a


def euler(z,v,wm,inductance):
    return z+TS*((v-R*z)/inductance-1j*P*wm*(z+PSI/inductance))


def clip(v):
    if not math.isfinite(v.real) or not math.isfinite(v.imag):
        raise ValueError("nonfinite PVVS voltage")
    if abs(v)>KPP:
        return v*KPP/abs(v)
    return v


def candidates(m,z,ref,inductance):
    if not math.isfinite(inductance) or inductance<=0:
        raise ValueError("invalid PVVS inductance")
    x=ev(m,inductance=inductance,err=complex(-z.real,ref-z.imag))
    return [clip(complex(i*x["vd_abs"],j*x["vq_abs"])) for i in (-1,1) for j in (-1,1)]


def choose(m,z,queued,wm,ref,inductance,epoch,scale_inductance):
    if epoch not in ("measured_k","predicted_k1"):
        raise ValueError("invalid candidate epoch")
    p=ev(m,z,queued,wm,inductance,ref)
    z1=complex(p["id_next"],p["iq_next"])
    gap=abs(z1-euler(z,queued,wm,inductance))
    base=z if epoch=="measured_k" else z1
    best=None
    for v in candidates(m,base,ref,scale_inductance):
        q=ev(m,z1,v,wm,inductance,ref)
        y=euler(z1,v,wm,inductance)
        err=abs(y-1j*ref)**2
        gap=max(gap,abs(q["cost"]-err))
        if best is None or q["cost"]<best[0]:
            best=(q["cost"],v)
    if best is None or abs(best[1])>KPP+1e-12:
        raise ValueError("invalid selected PVVS voltage")
    return best[1],gap


def algebra(m):
    delta=TS*KPP/L
    zeta=ev(m)["zeta"]
    both=ev(m,err=complex(delta,delta))
    vector=complex(both["vd_abs"],both["vq_abs"])
    rows=[]
    for wm in (0.,25.,100.,-25.):
        v=1j*P*wm*PSI
        out=ev(m,omega=wm)
        # zero error -> every candidate zero; compare required equilibrium voltage.
        zero_candidates=candidates(m,0j,0.,L)
        rows.append(dict(wm_rad_s=wm,required_zero_current_voltage_v=abs(v),
            zero_error_candidate_max_v=max(map(abs,zero_candidates)),
            literal_rhoq_a=out["rhoq_literal"],correct_delta_iq_a=out["iq_next"],
            native_exact_zero_hold_iq_a=exact(0j,0j,wm).imag))
    return dict(delta_is_a=delta,zeta=zeta,unclipped_two_axis_voltage_v=abs(vector),
        clipped_two_axis_voltage_v=abs(clip(vector)),zero_error_rows=rows)


def native(m):
    from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
    motor=MotorParameters(R,L,L,PSI,P,.0177,.014)
    def hold(z,v,wm):
        # Freeze speed explicitly and use only the native electrical derivative.
        def f(x):
            d=state_derivative(PMSMState(x.real,x.imag,wm,0.),
                               PMSMInput(v.real,v.imag,0.),motor)
            return complex(d.id_a,d.iq_a)
        dt=TS/4
        for _ in range(4):
            a=f(z)
            b=f(z+dt*a/2)
            c=f(z+dt*b/2)
            d=f(z+dt*c)
            z+=dt*(a+2*b+2*c+d)/6
        return z
    rows=[]
    for wm in (0.,25.,100.,-10.):
        # Author mismatch tests do not bind whether Eq9 sensitivity is rederived.
        for ratio,scale_ratio in ((1.,1.),(1.5,1.5),(1.5,1.)):
            for epoch in ("measured_k","predicted_k1"):
                z=0j
                queued=0j
                gap=0.
                exact_gap=0.
                vals=[]
                count=0
                peak=0.
                for k in range(400):
                    ref=0. if k<40 else 2. if k<240 else -2.
                    v,err=choose(m,z,queued,wm,ref,L*ratio,epoch,L*scale_ratio)
                    gap=max(gap,err)
                    oracle=exact(z,queued,wm)
                    z=hold(z,queued,wm)
                    exact_gap=max(exact_gap,abs(z-oracle))
                    peak=max(peak,abs(z))
                    if k>=340:
                        vals.append(z)
                    queued=v
                    count+=1
                rows.append(dict(speed_rad_s=wm,controller_l_ratio=ratio,scale_l_ratio=scale_ratio,epoch=epoch,
                    accepted_holds=count,independent_exact_max_a=exact_gap,
                    compiler_reference_max=gap,peak_current_a=peak,
                    terminal_id_mean_a=sum(x.real for x in vals)/len(vals),
                    terminal_iq_mean_a=sum(x.imag for x in vals)/len(vals),
                    terminal_q_bias_a=-2-sum(x.imag for x in vals)/len(vals),
                    terminal_iq_pp_a=max(x.imag for x in vals)-min(x.imag for x in vals),
                    terminal_id_pp_a=max(x.real for x in vals)-min(x.real for x in vals)))
    return dict(rows=rows,holds=sum(x["accepted_holds"] for x in rows),
                substeps=4*sum(x["accepted_holds"] for x in rows))


def run(pdf):
    s=source(pdf)
    m=model()
    return dict(doi=DOI,source_pdf_sha256=PDF_SHA,source_license="CC BY 4.0",
                code_sha256=sha(Path(__file__).read_bytes()),transcription_sha256=sha(TEXT.encode()),
                source_tables=s,math=algebra(m),native=native(m),source_raw_rows=0,
                source_closed_loop_reproduced=False,scientific_acceptance=False,
                hardware_acceptance=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",required=True)
    p.add_argument("--output",required=True)
    a=p.parse_args()
    Path(a.output).write_text(json.dumps(run(a.pdf),sort_keys=True,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
