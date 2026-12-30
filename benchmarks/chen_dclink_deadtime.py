"""Chen 2026 DC-link current/compensation source and native PWM aperture audit."""
import argparse
import hashlib
import json
import math
import subprocess
import tempfile
from pathlib import Path

import numpy as np

from oeal import algorithm_model, foc, paper_source, transforms
from oeal.models import pmsm

DOI = "10.3390/app16105087"
PDF_SHA = "dc7fdb2eeed5f9d58f969b9d6a0a9ce015e873542d2a68313226a48623f45ffe"
PDF_BYTES = 6556756
EXTRACT_SHA = "d72322b4c6e12d1df09b5416b108a457926791452ae3e835ee62fd74ae69afde"
ROOT = Path(__file__).resolve().parents[1]
PINS = {
    "src/oeal/models/pmsm.py": "494ca5dd0bfeb062340ed3f2d67f814ad6afdd3f65e3fa44fcf35eb05e0e404f",
    "src/oeal/foc.py": "5f826e246a32898c933fd27ec14594d5f71fbd71b721461c0626a5b35494837c",
    "src/oeal/transforms.py": "2200ae16d249f61928be4ab471d24d10a01e60d900bc72f2744061f5164e47b0",
}
R, LD, LQ, PSI, P, J, BUS, TS = .02, .0098, .0219, .1, 4, .0002, 610., 200e-6
MOTOR = pmsm.MotorParameters(R, LD, LQ, PSI, P, J)
NOTE = ("Chen et al. DOI10.3390/app16105087, exact PDF "+PDF_SHA+"; pages6,8 visually checked.\n"
        "Eq8 Idc=-(la*ia+lb*ib+lc*ic)/peak; Eq15 alpha=ud*(2*sa-sb-sc)/3; "
        "beta=ud*(sb-sc)/sqrt(3); ud=td/ts*udc. Signs determined externally.\n")
# Printed Table2 rows T4,T6; columns code N I..VI, not silently relabeled.
TABLE2 = (("Z","Y"),("Y","-X"),("-Z","X"),("-X","Z"),("X","-Y"),("-Y","-Z"))
# Table4 printed coefficients phase index with signs; compare absolute magnitude.
TABLE4 = ((3,1,1,3,1,1),(-1,-3,-3,-2,-3,-2),(2,2,2,1,2,3),
          (-3,-1,-1,-3,-1,-1),(1,3,3,2,3,2),(-2,-2,-2,-1,-2,-3))
SIGN_CURRENTS = ((-1.,-2.,3.),(1.,-3.,2.),(3.,-1.,-2.),
                 (1.,2.,-3.),(-1.,3.,-2.),(-3.,1.,2.))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(obj):
    return (json.dumps(obj, sort_keys=True, allow_nan=False, indent=2)+"\n").encode()


def checked_pdf(pdf):
    pdf = Path(pdf)
    if (pdf.is_symlink() or not pdf.is_file() or pdf.stat().st_size != PDF_BYTES
            or sha(pdf.read_bytes()) != PDF_SHA):
        raise ValueError("Chen source PDF identity mismatch")
    raw = pdf.read_bytes()
    e = subprocess.run(["pdftotext","-enc","UTF-8","-","-"], input=raw,
                       check=True, capture_output=True, timeout=60)
    if e.stderr or sha(e.stdout) != EXTRACT_SHA:
        raise ValueError("Chen exact extraction identity mismatch")
    pages = e.stdout.decode().split("\f")[:-1]
    controls = [[i+1, j, ord(c)] for i,page in enumerate(pages) for j,c in enumerate(page)
                if ord(c)<32 and c not in "\r\n\t"]
    if len(pages) != 19 or len(controls) != 4 or any(v[0] != 8 for v in controls):
        raise ValueError("Chen extracted control glyph inventory mismatch")
    try:
        paper_source.ingest_source(pdf, citation=DOI)
    except ValueError as ex:
        if "invalid page text" not in str(ex):
            raise
        strict = str(ex)
    else:
        raise ValueError("strict source importer semantics changed; review separately")
    for path, digest in PINS.items():
        if sha((ROOT/path).read_bytes()) != digest:
            raise ValueError("Chen native core binding mismatch")
    return {"raw_extract_sha256": EXTRACT_SHA, "page_control_glyph_locations": controls,
            "strict_import_rejection": strict, "typed_transcription_sha256": sha(NOTE.encode())}


def compiled_equations():
    digest = sha(NOTE.encode())
    src = paper_source.verify_source({"schema":"oeal.paper-source/1","citation":DOI,
        "source_kind":"transcription","source_sha256":digest,"extractor":"utf8",
        "pages":[{"page":1,"text":NOTE,"sha256":digest}]})
    start = NOTE.index("Eq8")
    anchor = {"page":1,"start":start,"end":len(NOTE),"sha256":sha(NOTE[start:].encode())}
    eqs = [("idc","A","-(la*ia+lb*ib+lc*ic)/peak"),
           ("alpha","V","ud*(2*sa-sb-sc)/3"),("beta","V","ud*(sb-sc)/root3")]
    return algorithm_model.compile_model({"schema":"oeal.algorithm-spec/1",
        "id":"chen-2026-dclink-loss","source_sha256":digest,"period_s":TS,
        "assumptions":["Balanced three-wire currents; ideal amplitude-invariant Clarke.",
                       "Carrier compare is falling-pulse complement; "
                       "signs selected outside model."],
        "inputs":{**dict.fromkeys(("ia","ib","ic"),"A"),
                  **dict.fromkeys(("la","lb","lc","sa","sb","sc","peak"),"1"),"ud":"V"},
        "parameters":{"root3":{"unit":"1","value":math.sqrt(3)}},"states":{},
        "equations":[{"name":n,"unit":u,"expr":e,"anchor":anchor} for n,u,e in eqs],
        "outputs":{"idc":"idc","alpha":"alpha","beta":"beta"},"updates":{}},src)


def eq_eval(model, currents, duties, signs, td):
    # Eq8 compares normalized carrier thresholds 1-duty, not direct high duty.
    keys = ("ia","ib","ic","la","lb","lc","sa","sb","sc","peak","ud")
    args = map(float,[*currents,*(1-np.asarray(duties)),*signs,1.,td/TS*BUS])
    out = model.step(dict(zip(keys,args,strict=True)))["outputs"]
    current = float(np.dot(duties,currents))
    loss = np.asarray(transforms.clarke(*(td/TS*BUS*np.asarray(signs)))[:2])
    if max(abs(out["idc"]-current), abs(out["alpha"]-loss[0]),
           abs(out["beta"]-loss[1])) > 1e-10:
        raise ArithmeticError("Chen Eq8/15 compiler parity")
    return out["idc"],loss


def table_audit():
    # All geometric sectors tested at interior midpoints, independent dwell
    # from native centered duty order; N-code permutation remains separate.
    rows = []
    for s in range(6):
        angle=(s+.5)*math.pi/3
        alpha,beta=.4*BUS*math.cos(angle),.4*BUS*math.sin(angle)
        x=math.sqrt(3)*TS/BUS*beta
        y=math.sqrt(3)*TS/BUS*(math.sqrt(3)/2*alpha+.5*beta)
        z=math.sqrt(3)*TS/BUS*(-math.sqrt(3)/2*alpha+.5*beta)
        d={"X":x,"Y":y,"Z":z,"-X":-x,"-Y":-y,"-Z":-z}
        _,_,duty=foc.average_svpwm(alpha,beta,BUS)
        native=np.diff(sorted(duty))*TS
        printed=[d[t] for t in TABLE2[s]]
        eligible=[j+1 for j,labels in enumerate(TABLE2) if
                  np.allclose(sorted(d[t] for t in labels), sorted(native), atol=1e-14)]
        rows.append({"geometric_sector":s+1,"printed_dwell_s":printed,
                     "native_unordered_active_dwell_s":native.tolist(),
                     "printed_nonnegative":min(printed)>=0,
                     "alternate_matching_table_code":eligible})
    signs=[]
    for c,coeffs in zip(SIGN_CURRENTS,TABLE4,strict=True):
        nec=sum(abs(i) for i in c)
        for s,coef in enumerate(coeffs):
            val=2*math.copysign(1,coef)*c[abs(coef)-1]
            signs.append({"current_fixture_a":c,"geometric_sector":s+1,
                          "printed_error_coefficient_a":val,"duty_loss_coefficient_a":nec,
                          "absolute_magnitude_matches":abs(val)==nec})
    return {"table2":rows,"table4":signs,"table4_mismatch_count":sum(
        not r["absolute_magnitude_matches"] for r in signs),
        "eq13_power_vs_eq14_amplitude_scale_ratio":math.sqrt(3/2)}


def phase_currents(state):
    return np.array(transforms.inverse_clarke(*transforms.inverse_park(
        state.id_a,state.iq_a,P*state.mechanical_angle_rad)))


def switching_events(duties,signs,td):
    duties=np.asarray(duties)
    rises=(1-duties)*TS/2+td*(signs>0)
    falls=(1+duties)*TS/2+td*(signs<0)
    if np.any(rises<0) or np.any(falls>TS) or np.any(falls<=rises):
        raise ValueError("dead-time pulse infeasible")
    times=sorted(set([0.,TS,*rises.tolist(),*falls.tolist(),TS/2]))
    return [(a,b,((a+b)/2>=rises)&((a+b)/2<falls)) for a,b in zip(times[:-1],times[1:],strict=True)]


def physical_event(state,voltage,load,duration,sw):
    # Native RK4 state advance, Simpson current charge from endpoints/midpoint.
    mid=foc._advance_hold(MOTOR,state,voltage,load,duration/2,TS/64)
    end=foc._advance_hold(MOTOR,mid,voltage,load,duration/2,TS/64)
    samples=[phase_currents(x) for x in (state,mid,end)]
    q=duration/6*float(np.dot(sw,samples[0]+4*samples[1]+samples[2]))
    # Independent expression of instantaneous DC power at each node.
    q_power=0.
    for k,x in enumerate((state,mid,end)):
        va,vb=transforms.park(*voltage,P*x.mechanical_angle_rad)
        q_power+= (1,4,1)[k]*1.5*(va*x.id_a+vb*x.iq_a)/BUS*duration/6
    if abs(q-q_power)>1e-10:
        raise ArithmeticError("Chen DC switch current / AC power parity")
    return end,q,samples,abs(q-q_power)


def independent_event(x,sw,load,duration):
    # Independent augmented RK4, direct abc switching current and mechanical
    # equations. Refines both native state integration and charge quadrature.
    a,b,c=map(float,sw)
    alpha,beta=BUS*(2*a-b-c)/3, BUS*(b-c)/math.sqrt(3)
    n=math.ceil(duration/(TS/128))
    h=duration/n

    def rhs(v):
        d,q,wm,ang,_charge=v
        theta=P*ang
        co,si=math.cos(theta),math.sin(theta)
        vd,vq=alpha*co+beta*si,-alpha*si+beta*co
        ia=d*co-q*si
        ib=d*math.cos(theta-2*math.pi/3)-q*math.sin(theta-2*math.pi/3)
        ic=-ia-ib
        w=P*wm
        torque=1.5*P*(PSI+(LD-LQ)*d)*q
        return np.array([(vd-R*d+w*LQ*q)/LD,(vq-R*q-w*(LD*d+PSI))/LQ,
                         (torque-load)/J,wm,a*ia+b*ib+c*ic])
    for _ in range(n):
        k1=rhs(x)
        k2=rhs(x+.5*h*k1)
        k3=rhs(x+.5*h*k2)
        k4=rhs(x+h*k3)
        x=x+h*(k1+2*k2+2*k3+k4)/6
    return x


def native_aperture(model,rpm,torque,id_,td,phase,branch,check_reference=False):
    wm=rpm*math.tau/60
    iq=torque/(1.5*P*(PSI+(LD-LQ)*id_))
    state=pmsm.PMSMState(id_,iq,wm,phase/P)
    currents=phase_currents(state)
    signs=np.sign(currents)
    # Exact-zero sign is not specified by source threshold or freewheel law.
    if min(abs(currents))<1e-9:
        return {"status":"zero_sign_undefined"}
    fd,fq=foc.decoupling_voltage(MOTOR,state)
    cmd=np.asarray(transforms.inverse_park(fd+R*id_,fq+R*iq,phase))
    _,_,ideal=foc.average_svpwm(*cmd,BUS)
    if np.linalg.norm(cmd)>BUS/math.sqrt(3):
        return {"status":"conditional_linear_voltage_exceeded",
                "required_v":float(np.linalg.norm(cmd))}
    stale=np.sign(transforms.inverse_clarke(*transforms.inverse_park(id_,iq,phase-P*wm*TS)))
    polarity=stale if branch=="stale_sign" else signs
    pre,loss=eq_eval(model,currents,ideal,polarity,td)
    desired=cmd if branch=="uncompensated" else cmd+loss
    # Do not let saturation masquerade as successful compensation.
    if np.linalg.norm(desired)>BUS/math.sqrt(3):
        return {"status":"compensated_linear_voltage_exceeded",
                "required_v":float(np.linalg.norm(desired))}
    _,_,duties=foc.average_svpwm(*desired,BUS)
    try:
        events=switching_events(duties,signs,td)
    except ValueError:
        return {"status":"deadtime_pulse_infeasible"}
    charge=0.
    ref=np.array([*state.as_array(),0.]) if check_reference else None
    midpoint=None
    same_sign=True
    power_parity=0.
    effective=np.zeros(3)
    for a,b,sw in events:
        v=np.asarray(transforms.clarke(*(BUS*sw))[:2])
        state,q,samples,error=physical_event(state,v,torque,b-a,sw)
        if ref is not None:
            ref=independent_event(ref,sw,torque,b-a)
        effective+=sw*(b-a)/TS
        charge+=q
        power_parity=max(power_parity,error)
        same_sign=bool(same_sign and all(np.array_equal(np.sign(x),signs) for x in samples))
        if b==TS/2:
            midpoint=samples[-1]
    if midpoint is None:
        raise ArithmeticError("missing center-aligned current sample")
    actual=charge/TS
    independent_error = None if ref is None else abs(float(ref[4])/TS-actual)
    independent_state = None if ref is None else float(np.max(abs(ref[:4]-state.as_array())))
    if ref is not None and (independent_error>1e-4 or independent_state>1e-6):
        raise ArithmeticError("Chen independent event state/charge parity")
    reference_center,_=eq_eval(model,midpoint,ideal,polarity,td)
    wrong_port,_=eq_eval(model,midpoint,duties,polarity,td)
    actual_duty_center,_=eq_eval(model,midpoint,effective,polarity,td)
    # Frozen sign and current identity independent of source Table4.
    frozen_error=float(np.dot(duties-effective,currents))
    frozen_expected=td/TS*sum(abs(currents))
    if abs(frozen_error-frozen_expected)>1e-10:
        raise ArithmeticError("Chen frozen-current duty loss parity")
    return {"status":"complete","fixed_sign_valid_at_nodes":same_sign,
            "actual_idc_a":actual,"reference_start_error_a":pre-actual,
            "precomp_reference_mid_error_a":reference_center-actual,
            "wrong_compensated_port_mid_error_a":wrong_port-actual,
            "effective_duty_mid_error_a":actual_duty_center-actual,
            "frozen_duty_loss_identity_a":frozen_error,
            "native_switch_ac_charge_max_parity_as":power_parity,
            "independent_augmented_charge_error_a":independent_error,
            "independent_augmented_state_error":independent_state,
            "relative_mid_error_if_abs_idc_ge_1a_pct":100*(reference_center-actual)/abs(actual)
            if abs(actual)>=1 else None,
            "stale_sign_disagrees":bool(np.any(stale!=signs)),"events":len(events)}


def run(pdf):
    source=checked_pdf(pdf)
    model=compiled_equations()
    cases=[]
    conditions=[(rpm,80.,-46.7,td) for rpm in (500,1000) for td in (0.,3e-6,6e-6)]
    conditions += [(1500,50.,-36.5,3e-6),(1500,80.,-46.7,3e-6),
                   (1800,80.,-46.7,3e-6),(1000,10.,0.,3e-6),(1000,-10.,0.,3e-6)]
    for rpm,torque,id_,td in conditions:
        for branch in ("uncompensated","source_precomp_reference","stale_sign"):
            trials=[native_aperture(model,rpm,torque,id_,td,(k+.25)*math.tau/36,branch,k%12==0)
                    for k in range(36)]
            valid=[r for r in trials if r["status"]=="complete" and r["fixed_sign_valid_at_nodes"]]
            completed=[r for r in trials if r["status"]=="complete"]
            keys=("reference_start_error_a","precomp_reference_mid_error_a",
                  "wrong_compensated_port_mid_error_a","effective_duty_mid_error_a")
            cases.append({"rpm":rpm,"torque_nm":torque,"id_fixture_a":id_,"deadtime_s":td,
                          "branch":branch,"trials":trials,"complete":len(completed),
                          "fixed_sign_valid":len(valid),"crossing_nodes":len(completed)-len(valid),
                          "valid_error_rmse_a":{k:float(np.sqrt(np.mean([r[k]**2 for r in valid])))
                                                if valid else None for k in keys},
                          "valid_max_relative_pct_abs_idc_ge_1a":max(
                              [abs(r["relative_mid_error_if_abs_idc_ge_1a_pct"]) for r in valid
                               if r["relative_mid_error_if_abs_idc_ge_1a_pct"] is not None],
                              default=None)})
    return {"doi":DOI,"source_pdf_sha256":PDF_SHA,"source_audit":source,
            "source_license":"CC BY 4.0",
            "native_pins":PINS,"entry_sha256":sha(Path(__file__).read_bytes()),
            "table_audit":table_audit(),"native_cases":cases,
            "source_reported_full_torque_max_error_pct":[1.89,2.04,1.99],
            "source_reported_full_torque_rpm":[500,1000,1800],
            "source_dc_voltage_known":False,"source_current_phase_and_threshold_known":False,
            "source_raw_hardware_available":False,"original_numerical_reproduction":False,
            "hardware_acceptance":False,
            "scope":"Independent one-period PMSM state holds, not full closed-loop test; "
                    "engineering 610V DC proxy, id choices, balanced currents, frozen diode signs, "
                    "continuous state charge, no capacitor/loss/network or threshold claim."}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source-pdf",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    args=p.parse_args()
    if args.out.exists() or args.out.is_symlink():
        raise ValueError("output must be new")
    raw=encode(run(args.source_pdf))
    with tempfile.TemporaryDirectory(dir=args.out.parent) as d:
        stage=Path(d)/"run"
        stage.mkdir()
        (stage/"result.json").write_bytes(raw)
        (stage/"receipt.json").write_bytes(encode({"result_sha256":sha(raw),
                                                   "source_pdf_sha256":PDF_SHA}))
        if args.out.exists() or args.out.is_symlink():
            raise ValueError("output must be new")
        stage.rename(args.out)


if __name__=="__main__":
    main()
