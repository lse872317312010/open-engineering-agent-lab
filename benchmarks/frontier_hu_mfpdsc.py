"""Hu 2026 direct-speed ultra-local model: actual display and hidden-state timing."""
import argparse
import cmath
import hashlib
import json
import math
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source

DOI="10.3390/act15100549"
URL="https://mdpi-res.com/d_attachment/actuators/actuators-15-00549/article_deploy/actuators-15-00549.pdf"
PDF_SHA="ba64d631314f5db451c013fa9d56868d8cf1fa4433f64aef940f31ef83c45b76"
PDF_BYTES=51605533
MODEL_SHA="bba612141d892cf45a17811e342fbe52b371bea38c84dda50ec9c20d80054322"
R,L,J,P,TS=.165,.00045,1.89e-5,4,50e-6
# Exact PDF page *renders* at scale 3 within image rectangle, not raw xref RGB.
RENDERS={
    377:(16,1179,589,"4fe52c52878059dba31e09f5cb4444ab542133627299349b1f2856d3dc9e3c55"),
    395:(17,1179,532,"30a7547e68d9c2e7f0ddec901f00a60c3e17eab44c6a5b873f792939b3046a7f"),
}
TEXT=(
    "Hu equations 28-31 substitute the endpoint current integral into the speed "
    "Euler step, producing voltage gain alpha_omega alpha_q Ts. Equation 32 "
    "uses twice the same voltage in a two-step prediction. Equations 34,35 "
    "use a speed-error half-step voltage and a prior finite difference minus "
    "the previous voltage. Equations 45,48 give an ideal scalar pole 1-Kz/2. "
    "Independent held acceleration and augmented current/delay states are not "
    "identified with the scalar model."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_identity(path):
    p=Path(path)
    if not p.is_file() or p.is_symlink() or p.stat().st_size!=PDF_BYTES:
        raise ValueError("wrong exact Hu MFPDSC PDF")
    if sha(p.read_bytes())!=PDF_SHA:
        raise ValueError("wrong exact Hu MFPDSC PDF")


def display(path):
    source_identity(path)  # before decoder
    import fitz
    import numpy as np

    images={}
    with fitz.open(path) as doc:
        if len(doc)!=20:
            raise ValueError("wrong Hu MFPDSC page count")
        for xref,(page,w,h,d) in RENDERS.items():
            pg=doc[page-1]
            rects=pg.get_image_rects(xref)
            if len(rects)!=1:
                raise ValueError("wrong Hu figure aperture")
            pix=pg.get_pixmap(matrix=fitz.Matrix(3,3),clip=rects[0],alpha=False)
            if (pix.width,pix.height,pix.n)!=(w,h,3) or sha(pix.samples)!=d:
                raise ValueError("wrong Hu clipped source render identity")
            images[xref]=np.frombuffer(pix.samples,np.uint8).reshape(h,w,3).astype(int)
    r,g,b=images[377].transpose(2,0,1)
    red=(r>g+45)&(r>b+45)&(r>125)
    troughs=[]
    for name,xlo,xhi,reported in (("PI",145,230,728.5),("MFPCC",520,600,681.2),
                                  ("MFPDSC",890,975,797.1)):
        ys,xs=np.where(red[20:126,xlo:xhi])
        if len(ys)<100:
            raise ValueError("missing Hu speed trough stroke")
        y=int(ys.max())+20
        # y=20 is 1200 rpm, y=114 is 600 rpm. Broad 3px stroke/grid
        # allowance; not digitized original sample confidence interval.
        low,high=1200-(y+3-20)*600/94,1200-(y-3-20)*600/94
        troughs.append(dict(method=name,display_trough_rpm=[low,high],
            printed_trough_rpm=reported,reported_drop_rpm=1000-reported,
            printed_overlap=low<=reported<=high,
            visible_minimum_time_px=float(np.median(xs[ys+20==y])+xlo)))
    r,g,b=images[395].transpose(2,0,1)
    ys=(101,123,145,187,209,231,273,295,317,360,382,404)
    barrows=[]
    data=(
        ("half",79,548,11.14,(3.,21.2,17.1,27.7,12.5,7.7,38.1,7.1,7.8,1.1,5.7,1.)),
        ("double",654,1123,9.37,(14.3,21.1,1.2,43.,25.,4.8,39.,6.3,6.9,17.,23.1,1.1)),
    )
    for case,x0,x1,scale,labels in data:
        for n,y in enumerate(ys):
            if n%3==0:
                mask=(r[y]>160)&(r[y]>g[y]+40)&(g[y]>b[y]+10)
            elif n%3==1:
                mask=(b[y]>r[y]+30)&(g[y]>r[y]+30)
            else:
                mask=(g[y]>r[y]+25)&(g[y]>b[y]+40)
            xx=np.where(mask)[0]
            xx=xx[(xx>=x0)&(xx<x1)]
            if not len(xx):
                raise ValueError("missing Hu fluctuation bar")
            dx=int(xx.max())-x0
            lo,hi=max(0.,(dx-3)/scale),(dx+3)/scale
            barrows.append(dict(condition=case,channel=("speed","id","iq","ia")[n//3],
                method=("PI","MFPCC","MFPDSC")[n%3],printed_pct=labels[n],
                display_pct=[lo,hi],printed_overlap=lo<=labels[n]<=hi))
    return dict(troughs=troughs,barrows=barrows,bar_overlap_count=sum(
        row["printed_overlap"] for row in barrows),
        narrative_half_mfpdsc_iq_change_pct=4.7,
        displayed_half_mfpdsc_iq_change_pct=7.8,
        observed_speed_recovery_s=[1.223,.737,.304],
        source_600_1200_settling_s=[.365,.303,.226],
        source_1200_600_settling_s=[.541,.351,.232],
        source_figs_are_display_only=True)


def model():
    h=sha(TEXT.encode())
    src=verify_source(dict(schema="oeal.paper-source/1",citation=DOI,
        source_kind="transcription",source_sha256=h,extractor="utf8",
        pages=[dict(page=1,text=TEXT,sha256=h)]))
    a=dict(page=1,start=0,end=len(TEXT),sha256=h)
    eq=[
        ("endpoint","y+x+u"),("continuous_hold","y+x+u/2"),
        ("source_two","y+2*f+2*u"),("delayed_two","y+2*f+prev+u"),
        ("fhat","y-yprev-prev"),("command","(ref-y)/2-fhat"),
        ("source_pole","1-k/2"),
    ]
    return compile_model(dict(schema="oeal.algorithm-spec/1",id="hu-mfpdsc-conditional",
        source_sha256=h,period_s=TS,
        assumptions=[
            "Normalized increments: y=speed, x=alpha_omega Ts iq, "
            "u=alpha_omega alpha_q Ts^2 voltage, f=Ts Fz.",
            "Endpoint and continuous-hold branches distinct; constant current derivative.",
            "Previous command is explicit, not automatically previous applied voltage.",
            "Independent sample-delay and native q-mechanical test outside scalar proof.",
        ],
        inputs={k:"1" for k in ("y","x","u","prev","f","yprev","ref","k")},
        parameters={},states={},updates={},
        equations=[dict(name=n,expr=e,unit="1",anchor=a) for n,e in eq],
        outputs={n:n for n,_ in eq}),src)


def compiler_checks(m):
    worst=0.
    differences=[]
    for x in (-2.,0.,3.):
        for u in (-1.,.5,2.):
            for prev in (-1.,0.,1.):
                y=.3
                f=x
                o=m.step(dict(y=y,x=x,u=u,prev=prev,f=f,yprev=.2,ref=.4,k=2.5),{})["outputs"]
                # Midpoint integral of a linear current ramp is independent.
                ref=y+(x+(x+u))/2
                worst=max(worst,abs(ref-o["continuous_hold"]),
                    abs(o["endpoint"]-ref-u/2),
                    abs(o["source_two"]-o["delayed_two"]-(u-prev)),
                    abs(o["command"]-(.05-(y-.2-prev))))
                differences.append(abs(o["endpoint"]-o["continuous_hold"]))
    return dict(probes=len(differences),max_error=worst,max_endpoint_minus_hold=max(differences))


def scalar_poles():
    import numpy as np

    rows=[]
    for k in (.25,.5,1.,1.5,1.9,2.,2.5,3.,3.9,4.):
        # Ideal scalar no-delay source; with a genuine one-tick actuation
        # delay the oracle disturbance-cancelled scalar characteristic is z²-z+K/2.
        delayed=max(abs(z) for z in np.roots((1.,-1.,k/2)))
        rows.append(dict(k=k,source_radius=abs(1-k/2),actual_delay_radius=float(delayed),
            source_strict=0<k<4,delay_strict=0<k<2))
    # Constant current derivative ideal physical two-state plant with source
    # finite-difference estimator. State [speed, scaled current, previous command].
    k=1.
    feedback=np.array([-.5,-1.,1.+k/2])
    a=np.array([[1.,1.,0.],[0.,1.,0.],[0.,0.,0.]])+np.outer([k/2,k,1.],feedback)
    return dict(cases=rows,hidden_current_ideal_hold_radius=float(max(abs(np.linalg.eigvals(a)))))


def plant(psi):
    import numpy as np

    from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative

    if not math.isfinite(psi) or psi<=0:
        raise ValueError("positive finite conditional flux required")
    aw=1.5*P*psi/J
    scale=aw/L*TS**2
    params=MotorParameters(R,L,L,psi,P,J,0.)
    # Native full machine derivative restricted to exactly clamped id=0 and
    # zero load; no author flux, no torque control limits, no inverter.
    def native_step(z,u):
        z=np.asarray(z,float).copy()
        def rhs(s):
            y,x=s
            iq=x/(aw*TS)
            vd=-P*y*L*iq
            d=state_derivative(PMSMState(0.,iq,y,0.),PMSMInput(vd,u/scale,0.),params)
            return np.array([d.mechanical_speed_rad_s,aw*TS*d.iq_a])
        h=TS/8
        for _ in range(8):
            a=rhs(z)
            b=rhs(z+h*a/2)
            c=rhs(z+h*b/2)
            d=rhs(z+h*c)
            z+=h*(a+2*b+2*c+d)/6
        return z
    # Independent exact matrix exponential for q-current/mechanical linear
    # state on normalized sample time. M= [[0,1],[-c,-d]].
    c=aw*TS**2*P*psi/L
    d=R*TS/L
    mat=np.array([[0.,1.],[-c,-d]])
    center=-d/2
    delta=cmath.sqrt(center*center-c)
    fac=cmath.sinh(delta)/delta if abs(delta)>1e-15 else 1.+0j
    aa=np.real_if_close(math.exp(center)*(cmath.cosh(delta)*np.eye(2)
         +fac*(mat-center*np.eye(2)))).astype(float)
    bb=np.linalg.solve(mat,(aa-np.eye(2))@np.array([0.,1.]))
    na=np.column_stack([native_step(e,0.) for e in np.eye(2)])
    nb=native_step(np.zeros(2),1.)
    return native_step,aa,bb,na,nb,scale


def native(m):
    import numpy as np

    rows=[]
    for psi in (.015,.03,.06):
        step,a,b,an,bn,scale=plant(psi)
        matrix_error=max(float(np.max(abs(a-an))),float(np.max(abs(b-bn))))
        for delay in (False,True):
            # [speed, scaled iq, previous speed, previous command]. Literal
            # Eq35 uses previous command; in delayed branch actual prior input
            # may be the older one. Source timing isn't supplied.
            mat=np.zeros((4,4))
            mat[:2,:2]=a
            mat[2,0]=1.
            gain=np.array([-1.5,0.,1.,1.])
            if delay:
                mat[:2,3]=b
                mat[3]=gain
            else:
                mat+=np.outer([b[0],b[1],0.,1.],gain)
            radius=float(max(abs(np.linalg.eigvals(mat))))
            z=np.array([1e-4,0.])
            exact=z.copy()
            prev_y=z[0]
            prev_u=0.
            errors=[]
            reject=None
            for k in range(32):
                out=m.step(dict(y=float(z[0]),x=float(z[1]),u=0.,prev=prev_u,
                    f=0.,yprev=float(prev_y),ref=0.,k=1.),{})["outputs"]
                u=out["command"]
                if abs(u/scale)>20.:
                    reject=k
                    break
                applied=prev_u if delay else u
                prev_y=float(z[0])
                prev_u=u
                # Independent same actually issued voltage; does not assume
                # same controller trajectory for independently recomputed noise.
                z=step(z,applied)
                exact=a@exact+b*applied
                errors.append(float(np.max(abs(z-exact))))
            rows.append(dict(assumed_flux_Wb=psi,actuation_delay_ticks=int(delay),
                physical_augmented_radius=radius,matrix_max_abs_error=matrix_error,
                accepted_holds=len(errors),native_substeps=len(errors)*8,
                rejected_prefix_at=reject,max_same_hold_reference_error=max(errors,default=0.),
                final_speed_rad_s=float(z[0]),final_scaled_current=float(z[1]),
                assumed_voltage_guard_V=20.,source_gain_confirmed=False))
    return rows


def run(path=None):
    m=model()
    if document_hash(m.description)!=MODEL_SHA:
        raise ValueError("reviewed Hu compiler model identity differs")
    out=dict(doi=DOI,source_url=URL,source_pdf_sha=PDF_SHA,license="CC BY 4.0",
        source_render_sha={str(n):q[-1] for n,q in RENDERS.items()},
        model_sha=document_hash(m.description),compiler=compiler_checks(m),
        scalar=scalar_poles(),source_sampling_s=TS,
        full_publication_acceptance=False,hardware_acceptance=False)
    if path is not None:
        out["source_display"]=display(path)
        out["native_conditional"]=native(m)
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",type=Path,required=True)
    p.add_argument("--output",type=Path)
    a=p.parse_args()
    raw=json.dumps(run(a.pdf),sort_keys=True,indent=2,allow_nan=False)+"\n"
    if a.output:
        a.output.write_text(raw)
    else:
        print(raw,end="")


if __name__=="__main__":
    main()
