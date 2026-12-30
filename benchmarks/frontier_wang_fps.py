"""Wang et al. FPS-PLL source-bound angle search and native port witness."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import subprocess
from pathlib import Path

from oeal.algorithm_model import compile_model
from oeal.paper_source import verify_source

DOI = "10.3390/act15030134"
PDF_SHA = "736c153e733cd3aabc18a2a4c90ea56bda00f38cc88a62ea2855152f73d929bb"
PDF_BYTES = 2430142
R, L, PSI, TS = .27, .00068, .012475, .00025
STEP = math.pi / 4096
TEXT = (
    "Equations 1-2: stationary SPMSM voltage balance and rotating signed EMF. "
    "Equation 16 selects negative projected q EMF. Equations 17-18 and "
    "Figure 7 define 2 candidate angles per level, ten levels, base pi/8. "
    "Figure 5 also updates the base step after a level: literal alternative. "
    "Equation 13 derivative of half squared integral sliding surface. "
    "Table 1 reports 4 kHz sampled timing and experimental aggregate metrics."
)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def source(path):
    p = Path(path).absolute()
    if p.resolve() != p or not p.is_file() or p.stat().st_size != PDF_BYTES:
        raise ValueError("exact, unlinked Wang FPS PDF required")
    raw = p.read_bytes()
    if sha(raw) != PDF_SHA:
        raise ValueError("wrong Wang FPS PDF")
    pages = subprocess.run(["pdftotext", "-layout", "-", "-"], input=raw,
                           capture_output=True, check=True, timeout=20).stdout.decode().split("\f")
    if len(pages) != 18 or "Table 1. Steady-state performance comparison" not in pages[14]:
        raise ValueError("source PDF page identity differs")
    labels = {
        "iteration": "Iteration number",
        "execution_us": r"Execution time \(us\)",
        "max_speed_deviation": "Max speed deviation",
        "position_std": "Standard deviation of position deviation",
        "position_variance": r"Variance \(dispersion\)",
        "speed_std": "Standard deviation",
    }
    table = {}
    for key, label in labels.items():
        found = re.search(r"^\s*" + label + r"\s+(N/A|[\d.]+)\s+([\d.]+)\s+([\d.]+)\s*$",
                          pages[14], re.M)
        if not found:
            raise ValueError("source table row missing: " + key)
        table[key] = [None if s == "N/A" else float(s) for s in found.groups()]
    expected = {"iteration": [None, 64., 20.], "execution_us": [6.12, 101.61, 61.26],
                "max_speed_deviation": [26.9442, 20.7761, 19.6472],
                "position_std": [.0975, .017, .0136],
                "position_variance": [.0095, .0003, .0002],
                "speed_std": [5.4053, 3.0875, 3.0251]}
    if table != expected:
        raise ValueError("source table numeric identity differs")
    table["sample_utilization_percent"] = [x / (TS * 1e6) * 100 for x in table["execution_us"]]
    table["hypothetical_10khz_utilization_percent"] = table["execution_us"][:]
    table["iteration_reduction_percent"] = 100*(1-20/64)
    table["execution_reduction_percent"] = 100*(1-61.26/101.61)
    table["position_variance_rounding_agreement"] = [
        round(s*s, 4) == v for s,v in zip(
            table["position_std"],table["position_variance"],strict=True)]
    # Page 12 prose uses the phrase "further reduces" but prints .075
    # against .074. Keep the numerical comparison, not a claim of source error.
    if "0.074 rad" not in pages[11] or "0.075 rad" not in pages[11]:
        raise ValueError("source acceleration peak context differs")
    table["acceleration_position_peak_rad"] = [.565,.074,.075]
    table["acceleration_20_vs_64_peak_difference_rad"] = .075-.074
    return table


def compiler():
    h = sha(TEXT.encode())
    s = verify_source(dict(schema="oeal.paper-source/1", citation=DOI,
                           source_kind="transcription", source_sha256=h,
                           extractor="utf8", pages=[dict(page=1,text=TEXT,sha256=h)]))
    anchor = dict(page=1, start=0, end=len(TEXT), sha256=h)
    expr = {"cost":"ea*sn-eb*cs",
            "emf":"v-r*i-l*di",
            "first":"(chi-r/l)*surf*err",
            "vdot":"surf*((chi-r/l)*err-(z+k-e)/l)"}
    return compile_model(dict(schema="oeal.algorithm-spec/1",id="wang-fps-candidate",
        source_sha256=h,period_s=TS,
        assumptions=["Numeric SI ports; trigonometric, sector, and history logic external.",
                     "Only projection, voltage-balance and Lyapunov arithmetic generated."],
        inputs={x:"1" for x in ("ea","eb","sn","cs","v","r","i","l","di",
                              "chi","surf","err","z","k","e")},
        parameters={},states={},updates={},equations=[dict(name=n,expr=e,unit="1",anchor=anchor)
            for n,e in expr.items()],outputs={n:n for n in expr}),s)


def evaluate(model, **kw):
    d={k:0. for k in ("ea","eb","sn","cs","v","r","i","di","chi","surf","err","z","k","e")}
    d["l"]=L
    return model.step(d | kw)["outputs"]


def wrap(x):
    return (x + math.pi) % math.tau - math.pi


def sector(ea, eb):
    if not math.isfinite(ea) or not math.isfinite(eb) or math.hypot(ea,eb)==0:
        raise ValueError("zero/nonfinite EMF has no phase")
    if ea <= 0 and eb > 0:
        return math.pi/4
    if ea < 0 and eb <= 0:
        return 3*math.pi/4
    if ea >= 0 and eb < 0:
        return 5*math.pi/4
    return 7*math.pi/4


def search(model, ea, eb, *, branch="fixed"):
    if branch not in ("fixed", "literal_mutating_base"):
        raise ValueError("unknown branch")
    center=sector(ea,eb)
    base=math.pi/8
    best=math.inf
    max_diff=0.
    evaluations=0
    # Eq17/18 and Figure 7 keep original base. Literal Figure 5
    # instead overwrites base by already-halved current step each round.
    for i in range(10):
        step=base*2**(-i)
        next_center=center
        for j in (-1,1):
            theta=center+j*step
            cost=evaluate(model,ea=ea,eb=eb,sn=math.sin(theta),cs=math.cos(theta))["cost"]
            reference=(
                -(complex(eb,-ea)*complex(math.cos(theta),-math.sin(theta))).real)
            max_diff=max(max_diff,abs(cost-reference))
            evaluations+=1
            if cost<best:
                best=cost
                next_center=theta
        center=next_center
        if branch=="literal_mutating_base":
            base=step
    return center % math.tau,evaluations,max_diff


def math_audit(model):
    errors={k:[] for k in ("fixed","literal_mutating_base")}
    count=0
    gap=0.
    # Include exact axes as numbers, plus dense non-grid offset phase.
    samples=[(-0.,1.,0.),(-1.,0.,math.pi/2),(0.,-1.,math.pi),(1.,0.,3*math.pi/2)]
    samples.extend((-math.sin(t),math.cos(t),t)
                   for t in (math.tau*(i+.37)/1024 for i in range(1024)))
    for ea,eb,t in samples:
        for b in errors:
            a,n,g=search(model,ea,eb,branch=b)
            errors[b].append(abs(wrap(a-t)))
            count+=n
            gap=max(gap,g)
    reverse,_,_=search(model,0.,-1.)
    safe,_,_=search(model,-0.,1.)
    # Same absolute 1 mV perturbation, different EMF amplitudes:
    # this is an explicit mathematical conditioning witness, not an author noise model.
    weak,_,_=search(model,-.001,.001)
    strong,_,_=search(model,-.001,1.)
    zero_rejected=False
    try:
        search(model,0.,0.)
    except ValueError:
        zero_rejected=True
    # Eq14 sign is not implied by 0<chi<R/L alone, history can
    # produce S=+1 while instantaneous error=-1.
    chi=R/L/2
    first=evaluate(model,chi=chi,r=R,surf=1.,err=-1.)["first"]
    # Eq13 derivative with small S, K=0, positive external EMF;
    # explicitly assumed a1=a2=a=1 SI numeric, not author gains.
    s=.001
    z=s+math.tanh(s)
    vd=evaluate(model,chi=chi,r=R,surf=s,err=s,z=z,k=0.,e=1.)["vdot"]
    # K integrates its own history; previous positive surface can
    # leave K positive after a sign change, violating another proof premise.
    k_after_positive_history=.02*2*(1+.5-math.exp(-1))/.5
    opposed=(-.1*k_after_positive_history)
    return dict(phase_samples=len(samples),cost_evaluations=count,max_reference_v=gap,
                theoretical_resolution_rad=STEP,
                branches={b:dict(max_error_rad=max(v),
                    above_resolution=sum(x>STEP+1e-12 for x in v)) for b,v in errors.items()},
                reverse_without_sign_rad=abs(wrap(reverse)),
                reverse_sign_corrected_rad=abs(wrap(safe)),
                zero_rejected=zero_rejected,
                weak_emf_1mv_phase_rad=abs(wrap(weak)),
                strong_emf_1mv_phase_rad=abs(wrap(strong)),lyapunov=dict(chi=chi,first_term_positive=first,
                    vdot_positive=vd,surface_times_memory_gain_negative=opposed),
                raw_wrap_delta_rad=0.01-(math.tau-.01),
                wrapped_delta_rad=wrap(.01-(math.tau-.01)))


def native(model):
    from oeal.models.pmsm import MotorParameters, PMSMInput, PMSMState, simulate, state_derivative
    # Source omits pole pairs/inertia/observer gains/LPF/DC-link. Two
    # illustrative pole-pair branches, inertial placeholder; equilibrium
    # speed is fixed by equal torque. This is a voltage-port witness only.
    rows=[]
    for p in (2,4):
        motor=MotorParameters(R,L,L,PSI,p,.001)
        for rpm in (1200.,1400.,1600.,-1200.):
            wm=rpm*math.tau/60
            we=p*wm
            iq=2.
            vd=-we*L*iq
            vq=R*iq+we*PSI
            torque=1.5*p*PSI*iq
            inp=PMSMInput(vd,vq,torque)
            trace=simulate(motor,inp,80*TS,TS,PMSMState(0.,iq,wm,0.))
            emax=0.
            phase=[]
            stale=[]
            wrong=[]
            past=None
            for row in trace.states[:-1]:
                st=PMSMState.from_array(row)
                th=p*st.mechanical_angle_rad
                rot=complex(math.cos(th),math.sin(th))
                current=complex(st.id_a,st.iq_a)*rot
                vol=complex(vd,vq)*rot
                ds=state_derivative(st,inp,motor)
                deriv=(complex(ds.id_a,ds.iq_a)+1j*we*complex(st.id_a,st.iq_a))*rot
                emf=complex(*[evaluate(model,v=v,r=R,i=i,di=di)["emf"]
                    for v,i,di in ((vol.real,current.real,deriv.real),
                                   (vol.imag,current.imag,deriv.imag))])
                ref=1j*we*PSI*rot
                emax=max(emax,abs(emf-ref))
                sign=1. if rpm>0 else -1.
                est,_,_=search(model,sign*emf.real,sign*emf.imag)
                bad,_,_=search(model,emf.real,emf.imag)
                phase.append(abs(wrap(est-th)))
                wrong.append(abs(wrap(bad-th)))
                if past is not None:
                    old,_,_=search(model,sign*past.real,sign*past.imag)
                    stale.append(abs(wrap(old-th)))
                past=emf
            rows.append(dict(pole_pairs_assumed=p,rpm=rpm,holds=len(phase),
                max_emf_reference_error_v=emax,maximum_aligned_phase_rad=max(phase),
                maximum_stale_phase_rad=max(stale),maximum_unsigned_phase_rad=max(wrong)))
    return dict(rows=rows,native_holds=sum(x["holds"] for x in rows))


def run(pdf):
    table=source(pdf)
    m=compiler()
    return dict(doi=DOI,pdf_sha256=PDF_SHA,pdf_license="CC BY 4.0",
                code_sha256=sha(Path(__file__).read_bytes()),transcription_sha256=sha(TEXT.encode()),
                source_table=table,conditional_math=math_audit(m),conditional_native=native(m),
                source_raw_rows=0,source_controller_reproduced=False,
                scientific_acceptance=False,hardware_acceptance=False)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pdf",required=True)
    p.add_argument("--output",required=True)
    a=p.parse_args()
    r=run(a.pdf)
    Path(a.output).write_text(json.dumps(r,sort_keys=True,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
