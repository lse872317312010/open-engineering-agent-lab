"""Sun 2026 HFI/active-flux pre-synchronization display and native port audit."""
import argparse
import cmath
import hashlib
import json
import math
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source
from oeal.transforms import inverse_park, park

DOI="10.3390/electronics15163526"
URL="https://mdpi-res.com/d_attachment/electronics/electronics-15-03526/article_deploy/electronics-15-03526-v2.pdf"
PDF_SHA="5e167706a23a14ea97c965e34aa5ce8447611bbd4ac535d12975c4d2ac87165a"
PDF_BYTES=6149940
MODEL_SHA="484ffe679fd8c1a323da3120bf7492dc33a25ad882d6e9db93d5847c16c5f484"
R,LD,LQ,PSI,P,TS,GAMMA=3.69,.009141,.013742,.034,5,.0001,8e4
RENDERS={
    "fig12":(15,(47,336,540,522),1479,558,
             "c3e50b7c469c29a6f217e765b464e4cb74b23799d67f57c0630c71568e7c2e40"),
    "fig13":(16,(48,75,540,246),1476,513,
             "ee896e0c10c68ca50dbadcb016e834b5c95e599d68406a1a94c0328761c2c067"),
}
TEXT=(
    "Sun equations 18-22 stator flux minus q inductive flux, magnitude correction "
    "with id=0. Equations 28-37 wrapped angular error and orthogonal correction "
    "scaled by HFI weight. Equation 38 uses absolute per-unit speed and boundary "
    "normalized sigmoid; printed last condition omits absolute bars. Equations "
    "39-41 blend angle unit vectors and scale injection amplitude; vector angle "
    "is defined only for nonzero norm. Table 2 PI gains are normalized discrete "
    "coefficients, not confirmed physical continuous gains."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_identity(path):
    p=Path(path)
    if not p.is_file() or p.is_symlink() or p.stat().st_size!=PDF_BYTES:
        raise ValueError("wrong exact Sun presync PDF")
    if sha(p.read_bytes())!=PDF_SHA:
        raise ValueError("wrong exact Sun presync PDF")


def display(path):
    source_identity(path)
    import fitz
    import numpy as np

    images={}
    with fitz.open(path) as doc:
        if len(doc)!=19:
            raise ValueError("wrong Sun PDF pages")
        for name,(page,box,w,h,d) in RENDERS.items():
            z=doc[page-1].get_pixmap(matrix=fitz.Matrix(3,3),clip=fitz.Rect(*box),alpha=False)
            if (z.width,z.height,z.n)!=(w,h,3) or sha(z.samples)!=d:
                raise ValueError("wrong Sun source page render")
            images[name]=np.frombuffer(z.samples,np.uint8).reshape(h,w,3).astype(int)
    r,g,b=images["fig12"].transpose(2,0,1)
    red=(r-g>12)&(r-b>8)
    blue=(b-r>10)&(b-g>8)
    magenta=(r-g>9)&(b-g>9)&(abs(r-b)<65)
    rows=[]
    for name,lo,hi,reported in (("without",350,460,18.),("with",1180,1240,3.)):
        centers=[]
        for mask in (red,blue,magenta):
            counts=mask[345:405,lo:hi].sum(0)
            if counts.max()<20:
                raise ValueError("missing source wrap stroke")
            # Centroid of columns above half max, not exact raw wrap instant.
            peaks=np.flatnonzero(counts>=.5*counts.max())+lo
            centers.append(float(peaks.mean()))
        dx=abs(centers[0]-centers[1])
        # Scope 5 ms/div; grid ~69px/div, allow ±1 px and ±5px for each
        # visible wrap center (overlap/antialias); 120 rpm*5 = 10 Hz.
        interval=[max(0.,dx-10)*5/70*3.6,(dx+10)*5/68*3.6]
        rows.append(dict(case=name,visible_hfi_observer_offset_px=dx,
            visible_reference_observer_offset_px=abs(centers[2]-centers[1]),
            angular_display_deg=interval,reported_deg=reported,
            printed_overlap=interval[0]<=reported<=interval[1]))
    r,g,b=images["fig13"].transpose(2,0,1)
    blue=(b-r>10)&(b-g>8)
    windows=[]
    for case,lo,hi,reported in (("accel",380,455,8.),("decel",1050,1160,12.)):
        vals=[]
        for x in range(lo,hi):
            yy=np.where(blue[365:411,x])[0]+365
            if len(yy):
                vals.append((x,float(np.median(yy))))
        if len(vals)<.8*(hi-lo):
            raise ValueError("missing source weighting trace")
        y0=float(np.median([v[1] for v in vals[:8]]))
        y1=float(np.median([v[1] for v in vals[-8:]]))
        if abs(y1-y0)<18:
            raise ValueError("source weight plateau missing")
        xedge=[]
        for frac in (.1,.9):
            xedge.append(next(x for x,y in vals if (y-y0)/(y1-y0)>=frac))
        dx=xedge[1]-xedge[0]
        # Zoom 20 ms/div, horizontal ~66–68px/div. ±3px per threshold.
        windows.append(dict(case=case,reported_full_region_ms=reported,
            visible_10_90_ms=[max(0,dx-6)*20/69,(dx+6)*20/65],
            visible_10_90_width_px=dx,plateau_change_px=abs(y1-y0)))
    return dict(wrap_rows=rows,weight_windows=windows,
        source_angle_steps_deg=[39.,95.],source_speed_steps_rpm=[[110.,70.],[100.,70.]],
        source_scope_zoom_ms_div=[5.,20.],source_region_rpm=[120,180],
        source_fig14_15_narrative_only=True)


def model():
    h=sha(TEXT.encode())
    src=verify_source(dict(schema="oeal.paper-source/1",citation=DOI,
        source_kind="transcription",source_sha256=h,extractor="utf8",
        pages=[dict(page=1,text=TEXT,sha256=h)]))
    a=dict(page=1,start=0,end=len(TEXT),sha256=h)
    eq=[
        ("ea","xa-lq*ia"),("eb","xb-lq*ib"),
        ("rad","gamma*(psi*psi-ea*ea-eb*eb)/2"),
        ("ca","rad*ea-w*us*eb"),("cb","rad*eb+w*us*ea"),
        ("pa","w*ha+(1-w)*oa"),("pb","w*hb+(1-w)*ob"),
        ("inj","w*baseinj"),
    ]
    return compile_model(dict(schema="oeal.algorithm-spec/1",id="sun-presync-conditional",
        source_sha256=h,period_s=TS,
        assumptions=["Normalized numeric coordinates, radians supplied explicitly.",
                     "Pre-sync PI output us external; no author continuous gain inference.",
                     "Weight and wrapped phase externally checked; observer tangent from Eq37.",
                     "id=0 nominal active-flux branch. No HFI demodulation or PLL replay."],
        inputs={k:"1" for k in ("xa","xb","lq","ia","ib","gamma","psi","w","us",
                                "ha","hb","oa","ob","baseinj")},
        parameters={},states={},updates={},
        equations=[dict(name=n,expr=e,unit="1",anchor=a) for n,e in eq],
        outputs={n:n for n,_ in eq}),src)


def weight(rpm,*,literal=False):
    if not math.isfinite(rpm):
        raise ValueError("finite speed required")
    n=abs(rpm)/1200.
    if n<=.1:
        return 1.
    if n>=.15:
        if literal and rpm<0:
            raise ValueError("printed unsigned final branch undefined")
        return 0.
    def s(x):
        return 1/(1+math.exp(200*(x-.125)))
    return (s(n)-s(.15))/(s(.1)-s(.15))


def wrap(x):
    return math.atan2(math.sin(x),math.cos(x))


def output(m,flux,cur,w,us,hfi,obs,psi=PSI):
    if not all(math.isfinite(z) for z in (flux.real,flux.imag,cur.real,cur.imag,w,us,psi,hfi,obs)):
        raise ValueError("nonfinite observer input")
    if not 0<=w<=1 or psi<=0:
        raise ValueError("invalid observer domain")
    h=cmath.exp(1j*hfi)
    o=cmath.exp(1j*obs)
    return m.step(dict(xa=flux.real,xb=flux.imag,lq=LQ,ia=cur.real,ib=cur.imag,
        gamma=GAMMA,psi=psi,w=w,us=us,ha=h.real,hb=h.imag,oa=o.real,ob=o.imag,
        baseinj=20.),{})["outputs"]


def blend(m,rpm,hfi,obs):
    w=weight(rpm)
    o=output(m,0j,0j,w,0.,hfi,obs)
    z=complex(o["pa"],o["pb"])
    if abs(z)<1e-8:
        raise ValueError("antipodal vector blend undefined")
    return cmath.phase(z),abs(z),o["inj"]


def component_checks(m):
    cases=[]
    worst=0.
    for rpm in (-180.,-151.,-120.,0.,120.,137.,150.,163.,180.):
        for delta in (-179.,-90.,-3.,0.,3.,90.,179.):
            hfi=math.radians(179.)
            obs=hfi+math.radians(delta)
            got,mag,inj=blend(m,rpm,hfi,obs)
            w=weight(rpm)
            z=w*cmath.exp(1j*hfi)+(1-w)*cmath.exp(1j*obs)
            worst=max(worst,abs(wrap(got-cmath.phase(z))),abs(mag-abs(z)),abs(inj-20*w))
            if rpm==150.:
                cases.append(dict(angle_difference_deg=delta,norm=mag,
                                  phase_deg=math.degrees(got)))
    rejected=False
    try:
        blend(m,150.,0.,math.pi)
    except ValueError:
        rejected=True
    literal=False
    try:
        weight(-180.,literal=True)
    except ValueError:
        literal=True
    a,b=blend(m,150.,math.radians(179),math.radians(-179))[:2]
    # Analytic inside edge and midpoint derivatives in rpm, outside zero.
    edge=-200*(1/(1+math.exp(5)))*(1-1/(1+math.exp(5)))/(
        (1/(1+math.exp(-5))-1/(1+math.exp(5)))*1200)
    mid=-200*.25/((1/(1+math.exp(-5))-1/(1+math.exp(5)))*1200)
    return dict(probes=63,max_error=worst,antipodal_rejected=rejected,
        literal_negative_upper_branch_rejected=literal,
        wrap_vector_deg=math.degrees(a),wrap_scalar_deg=0.,wrap_norm=b,
        inside_edge_dW_per_rpm=edge,outside_edge_dW_per_rpm=0.,
        midpoint_dW_per_rpm=mid,midpoint_cases=cases,
        nyquist_hfi_alternating_sample_signs=[1,-1,1,-1],
        one_tick_stale_demodulated_sign=-1)


def native_trace(id_a):
    from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative

    motor=MotorParameters(R,LD,LQ,PSI,P,1.)
    # Mechanical speed prescribed, unknown source inertia never inferred.
    # Source 120 rpm pre-sync, then declared 8 ms rise, 12 ms fall.
    rpm=[120.]*500+[120.+60*k/80 for k in range(1,81)]+[180.]*100+[
        180.-60*k/120 for k in range(1,121)]
    iq=1.
    x=complex(id_a,iq)
    theta=0.
    rows=[]
    worst=0.
    for speed in rpm:
        wm=speed*math.pi/30
        we=P*wm
        v=complex(R*id_a-we*LQ*iq,R*iq+we*(LD*id_a+PSI))
        def rhs(z,wm=wm,theta=theta,v=v):
            a=state_derivative(PMSMState(z.real,z.imag,wm,theta),
                               PMSMInput(v.real,v.imag,0.),motor)
            return complex(a.id_a,a.iq_a)
        start=x
        h=TS/4
        for _ in range(4):
            a=rhs(x)
            b=rhs(x+h*a/2)
            c=rhs(x+h*b/2)
            d=rhs(x+h*c)
            x+=h*(a+2*b+2*c+d)/6
        end=theta+we*TS
        ca=complex(*inverse_park(start.real,start.imag,theta))
        cb=complex(*inverse_park(x.real,x.imag,end))
        fa=complex(*inverse_park(LD*start.real+PSI,LQ*start.imag,theta))
        fb=complex(*inverse_park(LD*x.real+PSI,LQ*x.imag,end))
        # Independent stationary-frame integral for equilibrium dq port.
        integ=(v-R*start)*cmath.exp(1j*theta)*(cmath.exp(1j*we*TS)-1)/(1j*we)
        worst=max(worst,abs(fb-fa-integ),abs(x-start),abs(complex(*park(ca.real,ca.imag,theta))-start))
        rows.append((speed,theta,end,ca,cb,fa,fb,integ))
        theta=end
    return rows,worst


def native(m):
    traces={d:native_trace(d) for d in (0.,-1.)}
    rows=[]
    for name,id_a,gain,sign,bias,epoch in (
        ("no_presync",0.,0.,1.,0.,0),
        ("conditional_presync",0.,60.,1.,0.,0),
        ("reversed_tangent",0.,60.,-1.,0.,0),
        ("biased_hfi",0.,60.,1.,3.,0),
        ("stale_hfi",0.,60.,1.,0.,1),
        ("field_weakening_nominal_magnitude",-1.,60.,1.,0.,0),
    ):
        trace,worst=traces[id_a]
        speed,th,_,cur,_,fa,_,_=trace[0]
        physical_mag=PSI+(LD-LQ)*id_a
        # Starting observer active flux 18 deg behind physical angle.
        xhat=LQ*cur+physical_mag*cmath.exp(1j*(th-math.radians(18)))
        xi=0.
        samples=[]
        reject=None
        independent=0.
        fine_errors=[]
        hfi_epoch_error=[]
        for k,(rpm,theta,end,ca,cb,fa,_fb,integ) in enumerate(trace):
            eta=xhat-LQ*ca
            if abs(eta)<1e-8:
                reject=k
                break
            # Ideal HFI angle proxy, not source demodulator replay.
            hfi=theta+math.radians(bias)
            obs=cmath.phase(eta)
            e=wrap(hfi-obs)
            # Explicit *conditional* continuous Kps=60/s, Kis=200/s².
            # Printed Table2 normalized discrete PI coefficients not mapped.
            us=sign*(gain*e+(200*xi if gain else 0.))
            w=weight(rpm)
            o=output(m,xhat,ca,w,us,hfi,obs)
            correction=complex(o["ca"],o["cb"])
            ref=GAMMA/2*eta*(PSI**2-abs(eta)**2)+1j*w*us*eta
            independent=max(independent,abs(correction-ref))
            # Independent local fine integrator: exact equilibrium rotating
            # current/stator-flux input, frozen u_sync over the same interval.
            # Not the source discrete implementation.
            if k%40==0:
                we=P*rpm*math.pi/30
                def rhs(at,z,ca=ca,fa=fa,we=we,us=us,w=w):
                    rot=cmath.exp(1j*we*at)
                    ef=z-LQ*ca*rot
                    return 1j*we*fa*rot+GAMMA/2*ef*(PSI**2-abs(ef)**2)+1j*w*us*ef
                fine=xhat
                dt=TS/16
                for j in range(16):
                    t=j*dt
                    a=rhs(t,fine)
                    b=rhs(t+dt/2,fine+dt*a/2)
                    c=rhs(t+dt/2,fine+dt*b/2)
                    d=rhs(t+dt,fine+dt*c)
                    fine+=dt*(a+2*b+2*c+d)/6
                fine_errors.append(abs(xhat+integ+TS*correction-fine))
            xhat+=integ+TS*correction
            xi+=TS*e
            eta_end=xhat-LQ*cb
            if abs(eta_end)<1e-8 or abs(eta_end)>2*physical_mag:
                reject=k
                break
            obs_end=cmath.phase(eta_end)
            hfi_end=(theta if epoch else end)+math.radians(bias)
            hfi_epoch_error.append(abs(math.degrees(wrap(hfi_end-end-math.radians(bias)))))
            final,mag,_=blend(m,rpm,hfi_end,obs_end)
            samples.append((abs(math.degrees(wrap(end-obs_end))),
                            abs(math.degrees(wrap(end-final))),abs(eta_end),mag))
        rows.append(dict(case=name,id_A=id_a,physical_active_flux_Wb=physical_mag,
            conditional_gain_per_s=gain,source_pi_units_confirmed=False,
            assumed_continuous_gain_not_author=True,accepted_holds=len(samples),
            rejected_prefix_at=reject,native_port_reference_max=worst,
            compiled_correction_reference_max=independent,
            local_fine_compare_count=len(fine_errors),
            local_fine_max_Wb=max(fine_errors,default=None),
            hfi_epoch_only_max_deg=max(hfi_epoch_error,default=None),
            pretransition_observer_error_deg=samples[499][0] if len(samples)>=500 else None,
            fused_transition_max_deg=max((a[1] for a in samples[500:580]),default=None),
            minimum_blend_norm=min((a[3] for a in samples),default=None),
            terminal_active_flux_Wb=samples[-1][2] if samples else None))
    return dict(unique_native_holds=sum(len(t[0]) for t in traces.values()),
                unique_native_substeps=4*sum(len(t[0]) for t in traces.values()),cases=rows,
                source_hfi_estimator_reproduced=False,source_pll_reproduced=False)


def run(path=None):
    m=model()
    if document_hash(m.description)!=MODEL_SHA:
        raise ValueError("reviewed Sun presync compiler model differs")
    r=dict(doi=DOI,source_url=URL,source_pdf_sha=PDF_SHA,license="CC BY 4.0",
        source_render_sha={n:v[-1] for n,v in RENDERS.items()},
        model_sha=document_hash(m.description),component=component_checks(m),
        full_publication_acceptance=False,hardware_acceptance=False)
    if path is not None:
        r["source_display"]=display(path)
        r["native_conditional"]=native(m)
    return r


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
