"""Cui 2026: source display and causal harmonic-window/sequence diagnostics."""
import argparse
import cmath
import hashlib
import json
import math
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.ir import document_hash
from oeal.paper_source import verify_source
from oeal.transforms import clarke, inverse_clarke, park

DOI = "10.3390/act15070356"
URL = "https://mdpi-res.com/d_attachment/actuators/actuators-15-00356/article_deploy/actuators-15-00356.pdf"
PDF_SHA = "4e0964fc10d83fda7812424556103f7e804de308c639d5cae3630b3e1279790c"
MODEL_SHA = "63f7a9c84cf68f96e28a4007347f521cecd514aede1dc6aaab43c8a4d9e4534a"
ASSETS = {
    320: (11, 1637, 1315, "685325c3ca4440a1433c811c170f2079fba09e1eb4e8a58b9545340824ea15d4"),
    505: (21, 4151, 1687, "ab5c8e45b864f66170b22d9258f1b1f3825d217d184eaa234cbdf7857d704def"),
    507: (21, 2445, 1492, "8c930ca25bbb13867c82253441cec08f0318b6ad7789db7b00936ea4af84d589"),
    509: (22, 2429, 1493, "ffd37a0695717f26d36037dadbf1673dab73afc4031c33e8befe341038073b47"),
}
R,L,PSI,P,J,TS = .53,.00065,1.6,7,.3,.0001
RPM=200.
W=P*RPM*math.pi/30.
T=2*math.pi/W
TEXT=(
    "Cui equation 16: causal mean on the preceding fundamental period in the "
    "fifth or seventh harmonic rotating frame. Equations 17 and 18: opposite "
    "fifth and seventh rotational voltage cross terms and resistive products. "
    "Equation 21: positive exponent printed for Gaussian membership; figure 6 "
    "shows bounded bell curves. These component checks do not infer PI output units."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source_identity(path):
    p=Path(path)
    if not p.is_file() or p.is_symlink() or p.stat().st_size!=18474168:
        raise ValueError("wrong exact Cui source PDF")
    if sha(p.read_bytes())!=PDF_SHA:
        raise ValueError("wrong exact Cui source PDF")


def source_display(path):
    source_identity(path)
    import fitz
    import numpy as np

    images={}
    with fitz.open(path) as doc:
        if len(doc)!=25:
            raise ValueError("wrong Cui page count")
        for xref,(page,w,h,digest) in ASSETS.items():
            if xref not in {i[0] for i in doc[page-1].get_images()}:
                raise ValueError("wrong Cui image/page identity")
            pix=fitz.Pixmap(doc,xref)
            if (pix.width,pix.height,pix.n,pix.alpha)!=(w,h,3,0) or sha(pix.samples)!=digest:
                raise ValueError("wrong Cui RGB identity")
            images[xref]=np.frombuffer(pix.samples,np.uint8).reshape(h,w,3).astype(int)
    r,g,b=images[320].transpose(2,0,1)
    green=(g>r+45)&(g>b+45)
    membership=[]
    for x,coordinate in [(864,0.),(984,.5),(1105,1.)]:
        y=np.where(green[:,x-2:x+3])[0]
        if len(y)<20:
            raise ValueError("missing green membership curve")
        # Axis calibration from original display, +/-3 pixels. Stroke
        # aperture is intentionally broad, not an exact membership parameter.
        lo,hi=(1092-int(y.max())-3)/957,(1092-int(y.min())+3)/957
        membership.append(dict(offset=coordinate,display=[lo,hi],
            positive_printed_conditional=math.exp((coordinate/.6)**2),
            bounded_bell_conditional=math.exp(-(coordinate/.6)**2)))
    r,g,b=images[505].transpose(2,0,1)
    orange=(r>g+12)&(g>b+15)&(r>175)&(g>80)&(b>45)
    bars=[]
    for name,x0,y0,y1,centers,reported in [
        ("before",251,1284,63,[451.5,1120.5,1455.5],[1.,.31,.12]),
        ("after",2421,1264,63,[2622.,3295.5,3631.5],[1.,.06,.04]),
    ]:
        for h,x,rep in zip((1,5,7),centers,reported,strict=True):
            xx=round(x)
            yy=np.where(orange[:y0,xx-5:xx+6])[0]
            if len(yy)<30:
                raise ValueError("missing source FFT bar")
            # Chart tick labels 50/100/150/200 support 7.1..7.3 px/Hz.
            # Bar center uncertainty +/-3 px; amplitude +/-5 px.
            top=int(yy.min())
            bars.append(dict(case=name,order=h,reported_ratio=rep,
                ratio_display=[(y0-top-5)/(y0-y1),(y0-top+5)/(y0-y1)],
                center_hz_display=[(x-x0-3)/7.3,(x-x0+3)/7.1],
                nominal_hz=h*W/(2*math.pi)))
    extrema=[]
    for n,xlo,xhi,ylo,yhi,y0,dy,base,reported in [
        (507,350,2376,270,1220,1232,1171/300,850.,[952.1,1029.5]),
        (509,305,2346,270,1250,1257,1200/20,190.,[197.25,203.38]),
    ]:
        r,g,b=images[n].transpose(2,0,1)
        red=(r-g>45)&(r-b>45)&(r>100)
        ys=np.where(red[ylo:yhi,xlo:xhi])[0]+ylo
        if len(ys)<100:
            raise ValueError("missing source red trace")
        ext=[]
        for y in (ys.max(),ys.min()):
            # Visible stroke extrema, not the original discrete sample extrema.
            ext.append([base+(y0-int(y)-4)/dy,base+(y0-int(y)+4)/dy])
        extrema.append(dict(figure=22 if n==507 else 23,display_min=ext[0],
            display_max=ext[1],reported_min=reported[0],reported_max=reported[1]))
    return dict(membership=membership,fft_bars=bars,after_extrema=extrema,
        source_fig22_23_period_s=1.,source_torque_peak_to_peak=[125.5,77.4],
        source_speed_peak_to_peak=[9.76,6.13],
        sixth_order_hz=6*W/(2*math.pi),
        sixth_order_alias_hz=abs(6*W/(2*math.pi)-round(6*W/(2*math.pi))),
        source_reported_ripple_reduction_percent=[38.89,36.74],
        nominal_denominator_reduction_percent=[100*(1-77.4/125.5),100*(1-6.13/9.76)])


def model():
    h=sha(TEXT.encode())
    source=verify_source(dict(schema="oeal.paper-source/1",citation=DOI,
        source_kind="transcription",source_sha256=h,extractor="utf8",
        pages=[dict(page=1,text=TEXT,sha256=h)]))
    a=dict(page=1,start=0,end=len(TEXT),sha256=h)
    equations=[("mean_d","sum_d/duration"),("mean_q","sum_q/duration"),
               ("vd","r*id-h*we*l*iq"),("vq","r*iq+h*we*l*id")]
    return compile_model(dict(schema="oeal.algorithm-spec/1",id="cui-harmonic-ports",
        source_sha256=h,period_s=TS,
        assumptions=["PWM period used as conditional sample clock; unknown author ADC clock.",
                     "Normalized numeric units; current phasor, not unspecified PI output.",
                     "Time-window integrals are external; compiler divides causal sums."],
        inputs={k:"1" for k in ("sum_d","sum_q","duration","r","h","we","l","id","iq")},
        parameters={},states={},updates={},
        equations=[dict(name=n,expr=e,unit="1",anchor=a) for n,e in equations],
        outputs={n:n for n,_ in equations}),source)


def phase(theta,unbalance=False):
    # Synthetic, independent of measured FFT magnitude. The fundamental is
    # the source nominal ideal torque equilibrium (iron loss excluded).
    return 1j*1000/(1.5*P*PSI)*cmath.exp(1j*theta)+5*cmath.exp(-5j*theta+.2j) \
        +2*cmath.exp(7j*theta-.4j)+(cmath.exp(-1j*theta) if unbalance else 0j)


def average(m, rpm, *, wrong=False, window="fractional", epoch=0,unbalance=False):
    if (not math.isfinite(rpm) or rpm<=0
            or window not in ("fractional","round","sixth","wrong_speed") or epoch not in (0,1)):
        raise ValueError("invalid window condition")
    w=P*rpm*math.pi/30
    period=2*math.pi/w
    span=period/TS
    # This conditional implementation uses causal left-held samples. Integrate
    # an exact-length window with fractional oldest sample. No future samples.
    if window=="round":
        span=round(span)
    elif window=="sixth":
        span/=6
    elif window=="wrong_speed":
        span*=1.1
    if span<1 or span>10000:
        raise ValueError("window outside supported sample count")
    n=int(span)
    rem=span-n
    cases=[]
    for h,target in [(-5,5*cmath.exp(.2j)),(7,2*cmath.exp(-.4j))]:
        signed=abs(h) if wrong else h
        samples=[]
        t=(math.ceil(span)+1)*TS
        for k in range(-n-1,0):
            theta=w*(t+k*TS)
            z=phase(theta,unbalance)
            abc=inverse_clarke(z.real,z.imag)
            aa,bb,_=clarke(*abc)
            d,q=park(aa,bb,signed*(theta+epoch*w*TS))
            samples.append(complex(d,q))
        acc=sum(samples[-n:])+rem*samples[-n-1]
        o=m.step(dict(sum_d=acc.real*TS,sum_q=acc.imag*TS,duration=span*TS,
            r=R,h=signed,we=w,l=L,id=target.real,iq=target.imag),{})["outputs"]
        got=complex(o["mean_d"],o["mean_q"])
        # Independent closed-form finite geometric sum. Each frequency uses
        # its own complex exponential, avoiding reuse of the native transforms.
        ref=0j
        terms=((1,1j*1000/(1.5*P*PSI)),(-5,5*cmath.exp(.2j)),(7,2*cmath.exp(-.4j)))
        if unbalance:
            terms+=((-1,1.+0j),)
        for order,c in terms:
            k=order-signed
            mass=n+rem if k==0 else (
                cmath.exp(-1j*k*w*TS)*(1-cmath.exp(-1j*k*w*TS*n))/
                (1-cmath.exp(-1j*k*w*TS))+rem*cmath.exp(-1j*k*w*TS*(n+1)))
            ref+=c*cmath.exp(1j*k*w*t-1j*signed*epoch*w*TS)*mass/span
        vh=(R+1j*signed*w*L)*target
        cases.append(dict(h=h,error_A=abs(got-target),independent_A=abs(got-ref),
                          voltage_error_V=abs(complex(o["vd"],o["vq"])-vh)))
    return dict(rpm=rpm,window=window,wrong_sequence=wrong,epoch=epoch,
                unbalance=unbalance,samples=span,cases=cases)


def native(m):
    from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, state_derivative

    motor=MotorParameters(R,L,L,PSI,P,J,0.)
    omega=RPM*math.pi/30
    def target(t):
        return phase(W*t)*cmath.exp(-1j*W*t)
    def voltage(t,branch):
        u=0j
        for h,ih in ((1,1j*1000/(1.5*P*PSI)),(-5,5*cmath.exp(.2j)),(7,2*cmath.exp(-.4j))):
            hs=abs(h) if branch=="wrong_fifth_sign" else h
            a=m.step(dict(sum_d=0.,sum_q=0.,duration=1.,r=R,h=hs,we=W,l=L,
                 id=ih.real,iq=ih.imag),{})["outputs"]
            v=complex(a["vd"],a["vq"])
            if branch=="no_harmonic_cross" and h!=1:
                v=R*ih
            u+=v*cmath.exp(1j*(h-1)*W*t)
        return u+1j*W*PSI
    poles=-(R/L+1j*W)
    rows=[]
    for branch in ("matched","wrong_fifth_sign","no_harmonic_cross","one_tick_stale"):
        x=target(0.)
        exact=x
        errs=[]
        refs=[]
        peak=0.
        for k in range(900):
            t=k*TS
            u=voltage(t+TS/2-(TS if branch=="one_tick_stale" else 0),branch)
            peak=max(peak,abs(u))
            def rhs(z,u=u,t=t):
                a=state_derivative(PMSMState(z.real,z.imag,omega,omega*t),
                                   PMSMInput(u.real,u.imag,0.),motor)
                return complex(a.id_a,a.iq_a)
            # Four native substeps, fixed speed and held rotor-frame voltage.
            dt=TS/4
            for _ in range(4):
                a=rhs(x)
                b=rhs(x+dt*a/2)
                c=rhs(x+dt*b/2)
                d=rhs(x+dt*c)
                x+=dt*(a+2*b+2*c+d)/6
            # Independent analytical complex current under the exact same hold.
            exact=cmath.exp(poles*TS)*exact+(u-1j*W*PSI)/L*(
                cmath.exp(poles*TS)-1)/poles
            refs.append(abs(x-exact))
            errs.append(abs(x-target(t+TS)))
        rows.append(dict(branch=branch,steps=900,substeps=3600,
                         max_independent_A=max(refs),current_target_rms_A=math.sqrt(
                             sum(y*y for y in errs[450:])/450),
                         peak_average_dq_voltage_V=peak))
    return rows


def run(path=None):
    m=model()
    if document_hash(m.description)!=MODEL_SHA:
        raise ValueError("reviewed Cui compiler model identity differs")
    cases=[average(m,rpm,wrong=wrong,window=window,epoch=epoch)
           for rpm in (200.,223.,1000.) for wrong,window,epoch in (
               (False,"fractional",0),(False,"round",0),(False,"sixth",0),
               (False,"wrong_speed",0),(True,"fractional",0),(False,"fractional",1))]
    cases.extend(average(m,200.,window=win,unbalance=True) for win in ("fractional","sixth"))
    # Exact alias nonidentifiability: two continuous sinusoids with arbitrarily
    # different amplitudes can have identical 1 Hz samples at integer cycles.
    alias=max(abs(100*math.sin(2*math.pi*140*n)) for n in range(61))
    out=dict(doi=DOI,source_url=URL,source_pdf_sha=PDF_SHA,license="CC BY 4.0",
        native_held_period_s=TS,source_pwm_period_s=TS,
        source_adc_period_verified=False,model_has_iron_loss=False,
        compiler_window_probes=sum(len(x["cases"]) for x in cases),
        source_image_sha={str(n):q[-1] for n,q in ASSETS.items()},
        model_sha=document_hash(m.description),window_cases=cases,
        alias_100Nm_140Hz_at_1Hz_max_Nm=alias,
        source_conclusion_conflict=True,full_publication_acceptance=False,
        hardware_acceptance=False)
    if path is not None:
        out["source_display"]=source_display(path)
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
