"""Chen IDV-IMPVC: source-bound duty, sector, and held-vector verification."""
from __future__ import annotations

import argparse
import cmath
import hashlib
import itertools
import json
import math
import re
import subprocess
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.paper_source import verify_source

DOI="10.3390/act15090495"
PDF_SHA="db0205c622f38e200e6bc45a1e5f9240a4309661074d3b4bbef22f117bd0f3c9"
PDF_BYTES=9401737
R,L,PSI,P,VDC,TS=.17,.00027,.00735,5,24.,66.67e-6
ZEROS=(0,13,13,0,0,13,13,0,0,13,13,0)
TEXT=(
    "Eq7 incremental SPMSM voltage omits speed-difference terms under constant speed. "
    "Eq11 prints arctan beta over alpha; quadrant-aware inverse Park angle needed for "
    "Table1 sectors. Eq14/18 diagonal weighted squared errors with duty sum unity, "
    "not the squared norm of averaged vector error. Figure3 virtual voltage vectors "
    "are half dwell between adjacent active states."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(path):
    p=Path(path).absolute()
    if p.resolve()!=p or not p.is_file() or p.stat().st_size!=PDF_BYTES:
        raise ValueError("exact unlinked Chen IDV PDF required")
    raw=p.read_bytes()
    if sha(raw)!=PDF_SHA:
        raise ValueError("wrong Chen IDV PDF identity")
    pages=subprocess.run(["pdftotext","-layout","-","-"],input=raw,
                         capture_output=True,check=True,timeout=25).stdout.decode().split("\f")
    if len(pages)!=24 or "Table 1. Candidate voltage vectors" not in pages[6]:
        raise ValueError("source sector table identity differs")
    pairs=re.findall(r"u(\d+),u(\d+),u(\d+)",pages[6])
    expected=[(str(i+1),str((i+1)%12+1),str(ZEROS[i])) for i in range(12)]
    if sorted(pairs,key=lambda x:int(x[0]))!=expected:
        raise ValueError("source sector table numerical identity differs")
    if not all(v in pages[13] for v in ("0.17","0.27","0.00735","66.67","0.000029")):
        raise ValueError("source motor parameter identity differs")
    t3=re.findall(r"^\s*(?:MPCC|MPVC)\s+(\d+\.\d+)\s+(\d+\.\d+)\s+"
                  r"(\d+\.\d+)\s+(\d+\.\d+)\s*$",pages[14],re.M)
    t4=re.findall(r"^\s*Condition\s+([123])\s+(MPVC|IDV-IMPVC(?:-AFFRLS)?)\s+"
                  r"(\d+\.\d+)\s+(\d+\.\d+)\s+(\d+\.\d+)\s*$",pages[16],re.M)
    table3=[[float(x) for x in row] for row in t3]
    table4=[[int(row[0]),row[1],*[float(x) for x in row[2:]]] for row in t4]
    expected4=[[1,"MPVC",.10,16.57,.45],[1,"IDV-IMPVC",.04,8.45,.2],
               [2,"IDV-IMPVC",.04,8.97,.2],[3,"MPVC",.18,31.98,.9],
               [3,"IDV-IMPVC",.12,31.80,.87],[3,"IDV-IMPVC-AFFRLS",.04,9.15,.3]]
    if table3!=[[.04,.75,7.08,.08],[.05,.9,7.18,.1]] or table4!=expected4:
        raise ValueError("source performance table identity differs")
    return dict(table3_simulation=table3,table4_experimental=table4,sector_zeros=list(ZEROS),
                source_speed_rpm=1500,source_load_torque_nm=.5,source_period_us=66.67,
                nominal_thd_reduction_percent=100*(1-8.45/16.57),
                nominal_torque_reduction_percent=100*(1-.04/.10))


def model():
    h=sha(TEXT.encode())
    src=verify_source(dict(schema="oeal.paper-source/1",citation=DOI,
        source_kind="transcription",source_sha256=h,extractor="utf8",
        pages=[dict(page=1,text=TEXT,sha256=h)]))
    a=dict(page=1,start=0,end=len(TEXT),sha256=h)
    expr={
        "ud":"ud0+r*did+l*(ndid-did)/ts-l*w*diq",
        "uq":"uq0+r*diq+l*(ndiq-diq)/ts+l*w*did",
        "g":"(ra-va)**2+(rb-vb)**2",
        "d1":"g2/(g1+g2)","d2":"g1/(g1+g2)",
        "f":"(g1*d1*d1+g2*d2*d2)/2",
    }
    return compile_model(dict(schema="oeal.algorithm-spec/1",id="chen-idv",
        source_sha256=h,period_s=TS,
        assumptions=["Numeric SI ports; inverse Park, angle and vector logic external.",
                     "Eq18 diagonal objective explicitly not true averaged vector error."],
        inputs={k:"1" for k in ("ud0","uq0","r","l","did","diq","ndid","ndiq",
                               "ts","w","ra","rb","va","vb","g1","g2")},
        parameters={},states={},updates={},equations=[dict(name=k,expr=v,unit="1",anchor=a)
            for k,v in expr.items()],outputs={k:k for k in expr}),src)


def ev(m, **kw):
    d=dict.fromkeys(("ud0","uq0","r","l","did","diq","ndid","ndiq","w",
                     "ra","rb","va","vb"),0.)
    return m.step(d|dict(ts=TS,g1=1.,g2=1.)|kw)["outputs"]


def vectors():
    active=[(2/3)*VDC*cmath.exp(1j*k*math.pi/3) for k in range(6)]
    out={0:0j,13:0j}
    for k,v in enumerate(active):
        out[2*k+1]=v
        out[2*k+2]=(v+active[(k+1)%6])/2
    return out


def sector(z,literal=False):
    if not math.isfinite(z.real) or not math.isfinite(z.imag) or abs(z)==0:
        raise ValueError("zero/nonfinite voltage angle")
    if literal:
        if z.real==0:
            raise ValueError("literal atan ratio undefined")
        angle=math.atan(z.imag/z.real)%math.tau
    else:
        angle=math.atan2(z.imag,z.real)%math.tau
    i=min(11,int(angle/(math.pi/6)))
    return (i+1,(i+1)%12+1,ZEROS[i])


def select(m,z,literal=False):
    vs=vectors()
    rows=sorted((ev(m,ra=z.real,rb=z.imag,va=vs[k].real,vb=vs[k].imag)["g"],k)
                for k in sector(z,literal))
    (g1,k1),(g2,k2)=rows[:2]
    if g1+g2<=0:
        raise ValueError("degenerate dual-vector cost")
    out=ev(m,g1=g1,g2=g2)
    a,b=vs[k1],vs[k2]
    d=out["d1"]
    if not 0<=d<=1 or abs(d+out["d2"]-1)>1e-12:
        raise ValueError("invalid dual duty cycle")
    return k1,k2,d,a*d+b*(1-d),out["f"],g1,g2


def projection(z,a,b):
    # Exact Euclidean projection onto closed line segment using complex dot product.
    direction=a-b
    if abs(direction)==0:
        return 0.,b
    t=max(0.,min(1.,((z-b)*direction.conjugate()).real/abs(direction)**2))
    return t,b+t*direction


def geometry(m):
    v=vectors()
    total=0
    worsens=0
    pair_suboptimal=0
    all_suboptimal=0
    literal_wrong=0
    max_gate=0.
    max_gain=0.
    max_surrogate_gap=0.
    max_euclidean_gap=0.
    ref_witness=None
    linear_witness=None
    by_radius=[]
    physical_counts={}
    coalesced_counts={}
    for rad in (1.,3.,6.,9.,12.,14.,16.,18.):
        radius_worse=0
        radius_suboptimal=0
        for k in range(360):
            z=rad*cmath.exp(1j*math.tau*(k+.37)/360)
            k1,k2,d,u,f,g1,g2=select(m,z)
            best=abs(z-v[k1])**2
            actual=abs(z-u)**2
            t,proj=projection(z,v[k1],v[k2])
            pair_error=abs(z-proj)**2
            all_error=min(abs(z-projection(z,v[a],v[b])[1])**2
                          for a,b in itertools.combinations(sector(z),2))
            if actual>best+1e-10:
                worsens+=1
                radius_worse+=1
                if ref_witness is None or actual-best>ref_witness["excess_v2"]:
                    ref_witness=dict(reference_v=[z.real,z.imag],selected=[k1,k2],
                        duty=d,projection_duty=t,best_single_error_v2=best,
                        synthesized_error_v2=actual,pair_min_error_v2=pair_error,
                        excess_v2=actual-best)
                if rad<=VDC/math.sqrt(3) and (linear_witness is None or
                        actual-best>linear_witness["excess_v2"]):
                    linear_witness=dict(reference_v=[z.real,z.imag],radius_v=rad,selected=[k1,k2],
                        duty=d,projection_duty=t,best_single_error_v2=best,
                        synthesized_error_v2=actual,pair_min_error_v2=pair_error,
                        excess_v2=actual-best)
            radius_suboptimal+=int(actual>pair_error+1e-10)
            sequence=expansion(k1,d)+expansion(k2,1-d)
            nseg=len(sequence)
            ncoalesced=1+sum(x[0]!=y[0] for x,y in zip(sequence[:-1],sequence[1:],strict=True))
            physical_counts[str(nseg)]=physical_counts.get(str(nseg),0)+1
            coalesced_counts[str(ncoalesced)]=coalesced_counts.get(str(ncoalesced),0)+1
            pair_suboptimal+=int(actual>pair_error+1e-10)
            all_suboptimal+=int(actual>all_error+1e-10)
            max_euclidean_gap=max(max_euclidean_gap,actual-pair_error)
            max_gain=max(max_gain,best-actual)
            # Independent derivative minimizer of source surrogate.
            ref=g2/(g1+g2)
            max_gate=max(max_gate,abs(d-ref),abs(f-(g1*ref**2+g2*(1-ref)**2)/2))
            # Cross term in true averaged squared error.
            cross=2*d*(1-d)*((z-v[k1])*(z-v[k2]).conjugate()).real
            max_surrogate_gap=max(max_surrogate_gap,abs(actual-(2*f+cross)))
            literal_wrong+=int(sector(z,True)!=sector(z,False))
            total+=1
        by_radius.append(dict(radius_v=rad,worse_than_single=radius_worse,
                              suboptimal_same_pair=radius_suboptimal))
    return dict(cases=total,mean_error_worse_than_best_single=worsens,
                source_duty_suboptimal_same_pair=pair_suboptimal,
                source_duty_suboptimal_sector_pairs=all_suboptimal,
                literal_atan_wrong_sector=literal_wrong,source_surrogate_reference_max=max_gate,
                actual_cross_term_reconstruction_max_v2=max_surrogate_gap,
                max_gap_from_true_pair_projection_v2=max_euclidean_gap,
                max_mean_improvement_over_single_v2=max_gain,witness=ref_witness,
                within_linear_circle_witness=linear_witness,by_radius=by_radius,
                physical_segment_count_histogram=physical_counts,
                coalesced_segment_count_histogram=coalesced_counts)


def incremental(m):
    rows=[]
    for delta_w in (0.,1.,10.,-10.):
        wm=785.
        z0=2+4j
        z1=2.2+4.1j
        z2=2.1+4.5j
        v0=R*z0+L*(z1-z0)/TS+1j*wm*(L*z0+PSI)
        vtrue=R*z1+L*(z2-z1)/TS+1j*(wm+delta_w)*(L*z1+PSI)
        out=ev(m,ud0=v0.real,uq0=v0.imag,r=R,l=L,w=wm+delta_w,
               did=(z1-z0).real,diq=(z1-z0).imag,ndid=(z2-z1).real,ndiq=(z2-z1).imag)
        v=complex(out["ud"],out["uq"])
        missing=1j*delta_w*(L*z0+PSI)
        rows.append(dict(delta_electrical_speed_rad_s=delta_w,prediction_error_v=abs(vtrue-v),
                         corrected_identity_error_v=abs(vtrue-v-missing)))
    return rows


def expansion(k,d):
    if not 0<=d<=1:
        raise ValueError("invalid physical dwell")
    if k in (0,13) or k%2:
        return [(k,d)] if d else []
    return [(k-1,d/2),(k+1 if k<12 else 1,d/2)] if d else []


def native(m):
    from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative
    wm=1500*math.tau/60
    w=P*wm
    motor=MotorParameters(R,L,L,PSI,P,.000029)
    iq=.5/(1.5*P*PSI)
    z0=1j*iq
    vref=R*z0+1j*w*(L*z0+PSI)
    vs=vectors()
    rows=[]
    for k in range(72):
        theta=math.tau*(k+.22)/72
        ref=vref*cmath.exp(1j*theta)
        a,b,d,mean,*_=select(m,ref)
        dwell=expansion(a,d)+expansion(b,1-d)
        # Opposite ordering is physically admissible with identical mean,
        # but the source did not publish exact physical vector sequencing.
        def integrate(seq,theta=theta):
            z=z0
            t=0.
            exact_gap=0.
            for vec,fraction in seq:
                voltage=vs[vec]
                dt=TS*fraction
                electrical=theta+w*t
                # Independent exact stationary-frame RL + sinusoidal EMF hold.
                i=z*cmath.exp(1j*electrical)
                ar=-R/L
                ex=math.exp(ar*dt)
                out=i*ex+voltage/L*(ex-1)/ar
                out+=(-1j*w*PSI/L)*cmath.exp(1j*electrical)*(
                    cmath.exp(1j*w*dt)-ex)/(1j*w-ar)
                exact=out*cmath.exp(-1j*(electrical+w*dt))
                def slope(zz,offset,voltage=voltage,electrical=electrical):
                    v=voltage*cmath.exp(-1j*(electrical+w*offset))
                    q=state_derivative(PMSMState(zz.real,zz.imag,wm,0.),
                                       PMSMInput(v.real,v.imag,0.),motor)
                    return complex(q.id_a,q.iq_a)
                h=dt/8
                for j in range(8):
                    at=j*h
                    p=slope(z,at)
                    q=slope(z+h*p/2,at+h/2)
                    r=slope(z+h*q/2,at+h/2)
                    s=slope(z+h*r,at+h)
                    z+=h*(p+2*q+2*r+s)/6
                exact_gap=max(exact_gap,abs(z-exact))
                t+=dt
            return z,exact_gap
        zf,gf=integrate(dwell)
        zr,gr=integrate(dwell[::-1])
        physical_mean=sum(vs[x]*t for x,t in dwell)
        rows.append(dict(phase_rad=theta,physical_segments=len(dwell),
                         voltage_mean_identity_v=abs(physical_mean-mean),
                         independently_checked_hold_error_a=max(gf,gr),
                         forward_reverse_terminal_gap_a=abs(zf-zr),
                         forward_terminal_current_error_a=abs(zf-z0),
                         reverse_terminal_current_error_a=abs(zr-z0)))
    return dict(rows=rows,native_periods=2*len(rows),
                physical_segments=sum(2*x["physical_segments"] for x in rows),
                native_substeps=16*sum(x["physical_segments"] for x in rows),
                source_iq_equilibrium_a=iq)


def run(pdf):
    t=source(pdf)
    m=model()
    return dict(doi=DOI,source_pdf_sha256=PDF_SHA,source_license="CC BY 4.0",
                code_sha256=sha(Path(__file__).read_bytes()),transcription_sha256=sha(TEXT.encode()),
                source_tables=t,geometry=geometry(m),incremental=incremental(m),native=native(m),
                source_raw_rows=0,source_affrls_reproduced=False,source_full_controller=False,
                scientific_acceptance=False,hardware_acceptance=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",required=True)
    p.add_argument("--output",required=True)
    a=p.parse_args()
    Path(a.output).write_text(json.dumps(run(a.pdf),sort_keys=True,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
